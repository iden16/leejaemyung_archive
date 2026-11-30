"""Durable local collection. No deployment or scheduling is performed by this command."""
import argparse
import hashlib
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import collect as c
import gyeonggi
import media
import official
from archive_store import Store, exclusive_run, mirror_backup, restore, verify_backup
from bs4 import BeautifulSoup

NETWORK_ERRORS = (HTTPError, URLError, TimeoutError, OSError)
INAUGURAL_ADDRESS = {'url': official.BASE + '/speeches/Bzz5ajsK', 'category': '연설문',
                     'dedicated': True, 'textOnly': True}


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    temporary.replace(path)


def discover_official(store, robots, get, post, pause):
    results = []
    for path, name in official.BOARDS.items():
        try:
            url = official.BASE + '/' + path
            if not robots.can_fetch(c.AGENT, url):
                raise ValueError('목록 로봇 접근 제한')
            pause(0.7)
            html = get(url)
            cursor = store.get('page:' + path, 2)
            for page in (1, cursor):
                pause(0.7)
                rows, has_rows = official.board_page(path, html, page, robots, post)
                for row in rows:
                    store.enqueue(row)
                if page == cursor:
                    store.set('page:' + path, cursor + 1 if has_rows else 2)
            results.append({'category': name, 'status': 'ok', 'nextPage': store.get('page:' + path)})
        except (*NETWORK_ERRORS, ValueError, KeyError, TypeError):
            results.append({'category': name, 'status': 'paused'})
    try:
        url = official.BASE + '/presidential-travels'
        if not robots.can_fetch(c.AGENT, url):
            raise ValueError('순방 로봇 접근 제한')
        pause(0.7)
        html = get(url)
        cursor = store.get('trip:index', 1)
        for index in dict.fromkeys((0, cursor)):
            pause(0.7)
            rows, next_index = official.travel_page(html, index, robots, post)
            for row in rows:
                store.enqueue(row)
            if index == cursor:
                store.set('trip:index', next_index)
        results.append({'category': '순방 기록', 'status': 'ok'})
    except (*NETWORK_ERRORS, ValueError, KeyError, TypeError):
        results.append({'category': '순방 기록', 'status': 'paused'})
    return results


def run(store, limit=60, get=c.fetch, post=official.post, pause=time.sleep, now=None, selected_source=None):
    now = now or datetime.now(UTC)
    store.queue_media_upgrade()
    stamp = now.isoformat()
    policies, robots_by_source, statuses = {}, {}, []
    for source, cfg in c.SOURCES.items():
        if selected_source and source != selected_source:
            continue
        status = {'source': source, 'name': cfg['name'], 'status': 'ok', 'checked': 0, 'accepted': 0, 'excluded': 0}
        try:
            robots = RobotFileParser()
            robots.parse(get(cfg['base'] + '/robots.txt').splitlines())
            policy_base = 'https://' + urlsplit(cfg['policy']).netloc
            policy_robots = robots
            if policy_base != cfg['base']:
                policy_robots = RobotFileParser()
                policy_robots.parse(get(policy_base + '/robots.txt').splitlines())
            if not policy_robots.can_fetch(c.AGENT, cfg['policy']):
                store.set('hold:' + source, True)
                raise ValueError('정책 로봇 접근 제한')
            try:
                html = get(cfg['policy'])
            except HTTPError as exc:
                if exc.code in (401, 403, 404, 410):
                    store.set('hold:' + source, True)
                raise
            try:
                policy_hash = c.digest_policy(html, cfg['selector'])
            except ValueError:
                store.set('hold:' + source, True)
                raise
            if policy_hash != cfg['policy_hash']:
                store.set('hold:' + source, True)
                raise ValueError('저작권정책 변경: 자동 게시 보류')
            policy_node = BeautifulSoup(html, 'html.parser').select_one(cfg['selector'])
            if policy_node is None:
                store.set('hold:' + source, True)
                raise ValueError('이용 정책 본문 누락')
            policies[source] = policy_node.get_text(' ', strip=True)
            robots_by_source[source] = robots
            store.set('hold:' + source, False)
            if source == 'president':
                store.enqueue(INAUGURAL_ADDRESS)
                status['categories'] = discover_official(store, robots, get, post, pause)
                if any(category['status'] != 'ok' for category in status['categories']):
                    status['status'] = 'partial'
            if source == 'gyeonggi':
                for cursor_key, historical, default in ((None, False, 1), ('page:gyeonggi', False, 2),
                                                        ('page:gyeonggi-history', True, 1)):
                    page = store.get(cursor_key, default) if cursor_key else 1
                    url = gyeonggi.search_url(page, historical)
                    if not robots.can_fetch(c.AGENT, url):
                        raise ValueError('경기도 검색 로봇 접근 제한')
                    pause(0.7)
                    urls = gyeonggi.discover(get(url))
                    for url in urls:
                        store.enqueue({'url': url, 'category': '경기도 기록'})
                    if cursor_key:
                        store.set(cursor_key, page + 1 if urls else default)
            elif robots.can_fetch(c.AGENT, cfg['list']):
                for url in c.discover(source, get(cfg['list'])):
                    # Dedicated boards check the president's identity before enqueuing.
                    if source == 'president' and not urlsplit(url).path.startswith('/briefings/'):
                        continue
                    store.enqueue({'url': url, 'category': '공식 브리핑' if source == 'president' else '정책 소식'})
        except (*NETWORK_ERRORS, ValueError, KeyError, TypeError, c.ElementTree.ParseError, c.DefusedXmlException) as exc:
            if isinstance(exc, HTTPError):
                exc.close()
            status['status'] = 'paused'
        statuses.append(status)
    status_map = {s['source']: s for s in statuses}
    for context in store.pending(stamp, limit, selected_source, available_sources=policies, advance=True):
        url = context['url']
        source = c.source_for_url(url)
        status = status_map[source]
        status['checked'] += 1
        try:
            if not c.article_url(source, url) or not robots_by_source[source].can_fetch(c.AGENT, url):
                store.outcome(url, 'restricted', stamp)
                status['excluded'] += 1
                continue
            pause(0.7)
            html = get(url)
            if source == 'gyeonggi':
                parsed = gyeonggi.parse(url, html, c.SOURCES[source], now)
                record, license_text = parsed if parsed else (None, '')
            elif context.get('dedicated'):
                parsed = official.parse(url, html, context, now)
                record, license_text = parsed if parsed else (None, '')
            else:
                record = c.parse_article(source, url, html, now)
                soup = BeautifulSoup(html, 'html.parser')
                node = soup.select_one('.board_area .board_view_banner' if source == 'president' else '.article_footer .kogl_wrap')
                license_text = node.get_text(' ', strip=True) if node else ''
                if record:
                    record['preservation'] = 'metadata'
            if record:
                if record.get('photoCandidates') and not context.get('textOnly'):
                    media.preserve(record, store, robots_by_source[source], pause)
                record.pop('photoCandidates', None)
                store.save(record, {'licenseText': license_text, 'policyText': policies[source],
                                    'policyHash': c.SOURCES[source]['policy_hash'],
                                    'sourceHtmlHash': hashlib.sha256(html.encode()).hexdigest()}, stamp)
                status['accepted'] += 1
            else:
                store.outcome(url, 'restricted', stamp)
                status['excluded'] += 1
        except HTTPError as exc:
            store.outcome(url, 'missing' if exc.code in (404, 410) else 'unreachable', stamp)
            status['status'] = 'partial'
            exc.close()
        except NETWORK_ERRORS:
            store.outcome(url, 'unreachable', stamp)
            status['status'] = 'partial'
        except (ValueError, KeyError, TypeError):
            store.outcome(url, 'restricted', stamp)
            status['excluded'] += 1
    if selected_source:
        statuses = [s for s in store.get('statuses', []) if s['source'] != selected_source] + statuses
    return store.export(stamp, statuses)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=Path(os.environ.get('ARCHIVE_DATA_DIR', c.ROOT / '.archive')))
    parser.add_argument('--backup-dir', type=Path, default=c.ROOT.parent / 'leejaemyung_archive_backups')
    parser.add_argument('--mirror-dir', type=Path)
    parser.add_argument('--limit', type=int, default=60)
    parser.add_argument('--verify-backup', type=Path)
    parser.add_argument('--restore', type=Path)
    parser.add_argument('--target', type=Path)
    parser.add_argument('--export-only', action='store_true')
    parser.add_argument('--source', choices=list(c.SOURCES), help='선택한 출처만 수집·재검증')
    args = parser.parse_args()
    if args.verify_backup:
        verify_backup(args.verify_backup)
        print('백업 체크섬·DB·보존 자료 해시 검증 통과')
        return
    if args.restore:
        if not args.target:
            parser.error('--restore는 새 --target 경로가 필요합니다')
        restore(args.restore, args.target)
        print('새 경로에 복원 및 무결성 검증 완료')
        return
    if not 1 <= args.limit <= 2000:
        parser.error('--limit 범위: 1..2000')
    with exclusive_run(args.data_dir):
        execute(args)


def execute(args):
    store = Store(args.data_dir / 'archive.sqlite')
    try:
        if args.export_only:
            result = store.export(datetime.now(UTC).isoformat(), store.get('statuses', []))
        else:
            result = run(store, limit=args.limit, selected_source=args.source)
            store.set('statuses', result['sources'])
        snapshot = store.backup(args.backup_dir)
        mirror = mirror_backup(snapshot, args.mirror_dir) if args.mirror_dir else None
        backup = {'at': datetime.now(UTC).isoformat(), 'verified': True, 'secondCopy': bool(mirror)}
        store.set('lastBackup', backup)
        result['preservation']['lastBackup'] = backup
        store.export_media(result['items'], c.ROOT / 'site/media')
        atomic_json(c.ROOT / 'site/data/archive.json', result)
        print(json.dumps({'published': len(result['items']), **result['preservation'],
                          'sources': result['sources']}, ensure_ascii=False))
    finally:
        store.close()


if __name__ == '__main__':
    main()
