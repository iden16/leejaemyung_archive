"""Collect only licensed, directly relevant record metadata; never copy media."""
import hashlib
import json
import re
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser

import gyeonggi
from bs4 import BeautifulSoup
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

ROOT = Path(__file__).resolve().parents[1]
SOURCES = json.loads((ROOT / 'scripts/sources.json').read_text(encoding='utf-8'))
AGENT = 'LeeJaemyungArchive/1.0 (+https://leejaemyung.co.kr/about.html)'
HOSTS = {'www.president.go.kr', 'www.korea.kr', 'leejaemyung.co.kr', 'gnews.gg.go.kr', 'www.kogl.or.kr'}
MAX_BYTES = 4_000_000


def safe_url(url):
    parts = urlsplit(url)
    return (parts.scheme == 'https' and parts.hostname in HOSTS
            and not parts.username and not parts.password and parts.port in (None, 443))


class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not safe_url(newurl):
            raise ValueError('외부 호스트 이동 차단')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, data=None):
    if not safe_url(url):
        raise ValueError('허용되지 않은 주소')
    for attempt in range(2):
        try:
            with build_opener(SafeRedirect()).open(
                Request(url, data=data, headers={'User-Agent': AGENT}), timeout=20
            ) as response:
                payload = response.read(MAX_BYTES + 1)
                if len(payload) > MAX_BYTES:
                    raise ValueError('응답 크기 제한')
                return payload.decode('utf-8-sig')
        except (HTTPError, URLError, TimeoutError):
            if attempt:
                raise
            time.sleep(2)
    raise RuntimeError('요청 실패')


def digest_policy(html, selector):
    node = BeautifulSoup(html, 'html.parser').select_one(selector)
    if node is None:
        raise ValueError('이용 정책 구조 변경')
    return hashlib.sha256(node.get_text(' ', strip=True).encode()).hexdigest()


def article_url(source, url):
    if not safe_url(url):
        return False
    if source == 'president':
        return bool(re.fullmatch(r'https://www\.president\.go\.kr/(briefings|speeches|social-media|photos/president|videos)/[A-Za-z0-9]+', url))
    if source == 'gyeonggi':
        return gyeonggi.article_url(url)
    return source == 'korea' and bool(re.fullmatch(r'https://www\.korea\.kr/news/policyNewsView\.do\?newsId=\d+', url))


def source_for_url(url):
    return next((source for source in SOURCES if article_url(source, url)), None)


def discover(source, html):
    if source == 'president':
        soup = BeautifulSoup(html, 'html.parser')
        links = [urljoin(SOURCES[source]['base'], a['href']) for a in soup.select('a[href]')]
    else:
        root = ElementTree.fromstring(html)
        links = [e.text for e in root.iter() if e.tag.endswith('}loc') and e.text]
    return list(dict.fromkeys(url for url in links if article_url(source, url)))[:40]


def parse_article(source, url, html, now):
    if not article_url(source, url):
        return None
    soup = BeautifulSoup(html, 'html.parser')
    cfg = SOURCES[source]
    if source == 'president':
        title_node = soup.select_one('.board_area .lineList_v dt .txtL p')
        date_node = soup.select_one('.board_area .txtInfo .date .data')
        body = soup.select_one('.board_area .view_txt')
        license_node = soup.select_one('.board_area .board_view_banner')
        license_type = '4'
    else:
        title_node = soup.select_one('meta[property="og:title"]')
        date_node = soup.select_one('.article_head .info span')
        body = soup.select_one('.article_body .view_cont')
        license_node = soup.select_one('.article_footer .kogl_wrap')
        license_type = '1'
    if any(n is None for n in (title_node, date_node, body, license_node)):
        return None
    license_text = license_node.get_text(' ', strip=True)
    if not re.search(r'제\s*' + license_type + r'\s*유형', license_text):
        return None
    if re.search(r'제\s*[234]\s*유형', license_text) and source == 'korea':
        return None
    if any(word in license_text for word in ('부착되지 않은', '별도 허락', '이용 불가')):
        return None
    # Evaluate actual article text, excluding unrelated navigation and photo captions.
    for node in body.select('script,style,figure,figcaption,.imageWrap,iframe'):
        node.decompose()
    text = body.get_text(' ', strip=True)
    title = title_node.get('content') if title_node.name == 'meta' else title_node.get_text(' ', strip=True)
    if not title or not re.search(r'이재명|이\s*대통령', title):
        return None
    if not re.search(r'이재명\s*대통령', text[:700]):
        return None
    if any(word in text for word in ('무단 전재', '무단전재', '재배포 금지', '별도 이용허락')):
        return None
    match = re.search(r'(20\d{2})[.\-](\d{2})[.\-](\d{2})', date_node.get_text())
    if not match:
        return None
    date = '-'.join(match.groups())
    published = datetime.fromisoformat(date).replace(tzinfo=UTC)
    if published.date() < datetime(2025, 6, 4).date() or published > now + timedelta(days=1):
        return None
    record = {
        'id': hashlib.sha256(url.encode()).hexdigest()[:16], 'title': title,
        'url': url, 'date': date, 'source': source, 'publisher': cfg['name'],
        'category': '공식 브리핑' if source == 'president' else '정책 소식',
        'license': cfg['license'], 'policyUrl': cfg['policy'],
        'checkedAt': now.isoformat(), 'validUntil': (now + timedelta(hours=24)).isoformat(),
    }
    # Only type-1 text may be excerpted; preserve the complete attribution paragraph.
    if source == 'korea':
        for paragraph in body.select('p'):
            context = paragraph.get_text(' ', strip=True)
            match = re.fullmatch(r'(?:이재명 대통령은(?: \d+일)?|이 대통령은) "([^"\n]{15,150})"([^"\n]+)', context)
            if match and len(context) <= 280 and not re.search(r'…|\.\.\.', context):
                record['quote'] = {'text': match[1], 'context': context}
                break
    return record


def collect(previous=None, get=fetch, pause=time.sleep, now=None):
    now = now or datetime.now(UTC)
    previous = previous or {'items': []}
    items, statuses = [], []
    # Compatibility API for the original two metadata feeds; archive.py owns new sources.
    for source in ('president', 'korea'):
        cfg = SOURCES[source]
        accepted, rejected, failures = [], 0, 0
        status = {'source': source, 'name': cfg['name'], 'status': 'ok'}
        try:
            robots = RobotFileParser()
            robots.parse(get(cfg['base'] + '/robots.txt').splitlines())
            if not robots.can_fetch(AGENT, cfg['policy']) or not robots.can_fetch(AGENT, cfg['list']):
                raise ValueError('수집 허용 조건 변경')
            if digest_policy(get(cfg['policy']), cfg['selector']) != cfg['policy_hash']:
                raise ValueError('이용 정책 변경: 해당 출처 게시 중지')
            urls = discover(source, get(cfg['list']))
            if not urls:
                raise ValueError('목록 구조 변경 또는 빈 목록')
            # Recheck previously published items; never trust stored license decisions.
            old_urls = [x.get('url', '') for x in previous.get('items', [])
                        if x.get('source') == source and article_url(source, x.get('url', ''))]
            urls = list(dict.fromkeys(urls + old_urls))[:200]
            for url in urls:
                if not robots.can_fetch(AGENT, url):
                    rejected += 1
                    continue
                pause(0.7)
                try:
                    item = parse_article(source, url, get(url), now)
                    if item:
                        accepted.append(item)
                    else:
                        rejected += 1
                except (HTTPError, URLError, TimeoutError, ValueError):
                    failures += 1
            status.update(checked=len(urls), accepted=len(accepted), excluded=rejected, errors=failures)
            if failures:
                status['status'] = 'partial'
        except (HTTPError, URLError, TimeoutError, ValueError, ElementTree.ParseError, DefusedXmlException):
            status.update(status='paused', accepted=0, message='출처 또는 이용 조건을 확인하지 못해 게시를 중지했습니다.')
        items.extend(accepted)
        statuses.append(status)
    return {'version': 1, 'generatedAt': now.isoformat(),
            'validUntil': (now + timedelta(hours=24)).isoformat(),
            'items': sorted(items, key=lambda x: (x['date'], x['id']), reverse=True), 'sources': statuses}



if __name__ == '__main__':
    from archive import main
    main()
