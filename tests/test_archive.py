import json
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.robotparser import RobotFileParser

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import archive as a
import collect as c
import official as o
from archive_store import Store, exclusive_run, mirror_backup, restore, verify_backup

NOW = datetime(2026, 11, 30, tzinfo=UTC)
URL = o.BASE + '/speeches/test123'
RECORD = {'id': 'abc', 'url': URL, 'title': '시험용 연설문', 'date': '2026-11-28',
          'source': 'president', 'category': '연설문', 'text': '시험용 원문 전체입니다.', 'checkedAt': NOW.isoformat()}
FORM = '''<a href="/photos/president">이재명 대통령</a><form id="sendForm">
<input name="CONTENTS_CD" value="test"><input name="SHORT_URL" value="speeches"></form>
<ul class="visit_list"><li data-seq="1">시험 순방</li></ul>'''
DETAIL = '''<div class="board_area"><div class="txtL"><p>시험용 연설</p></div>
<span class="date"><em class="data">2026.11.28</em></span>
<div class="view_txt"><div class="txtArea"><p>첫 문단입니다.</p><p>두 번째 문단입니다.</p></div></div>
<div class="board_view_banner">공공누리 제 4유형</div></div>'''


def robots():
    value = RobotFileParser()
    value.parse(['User-agent: *', 'Allow: /'])
    return value


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = Store(self.root / 'data/archive.sqlite')
        self.store.enqueue({'url': URL, 'category': '연설문', 'dedicated': True})

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def save(self):
        return self.store.save(RECORD, {'licenseText': '제4유형'}, NOW.isoformat())

    def test_duplicate_snapshot_and_revision(self):
        first = self.save()
        self.assertEqual(first, self.save())
        self.store.save({**RECORD, 'text': '변경된 원문'}, {'licenseText': '제4유형'}, NOW.isoformat())
        self.assertEqual(self.store.db.execute('SELECT COUNT(*) FROM versions').fetchone()[0], 2)
        self.assertEqual(self.store.db.execute('SELECT COUNT(*) FROM records').fetchone()[0], 1)

    def test_missing_source_and_expiry_do_not_erase(self):
        self.save()
        self.store.outcome(URL, 'missing', NOW.isoformat())
        result = self.store.export((NOW + timedelta(days=3650)).isoformat(), [])
        self.assertEqual(result['items'][0]['text'], RECORD['text'])
        self.assertEqual(result['items'][0]['sourceState'], 'missing')
        self.assertNotIn('validUntil', result['items'][0])

    def test_rights_hold_hides_public_but_preserves_evidence(self):
        self.save()
        self.store.outcome(URL, 'restricted', NOW.isoformat())
        self.assertEqual(self.store.export(NOW.isoformat(), [])['items'], [])
        self.assertEqual(self.store.db.execute('SELECT COUNT(*) FROM versions').fetchone()[0], 1)

    def test_policy_hold_hides_source(self):
        self.save()
        self.store.set('hold:president', True)
        self.assertEqual(self.store.export(NOW.isoformat(), [])['items'], [])

    def test_only_verified_save_can_release_restricted_record(self):
        self.save()
        self.store.outcome(URL, 'restricted', NOW.isoformat())
        for outcome in ('missing', 'unreachable'):
            self.store.outcome(URL, outcome, NOW.isoformat())
            self.assertEqual(self.store.export(NOW.isoformat(), [])['items'], [])
            self.assertEqual(self.store.db.execute('SELECT outcome FROM queue').fetchone()[0], outcome)
        self.save()
        self.assertEqual(len(self.store.export(NOW.isoformat(), [])['items']), 1)

    def test_unavailable_source_does_not_consume_run_limit(self):
        url = 'https://www.korea.kr/news/policyNewsView.do?newsId=123'
        self.store.enqueue({'url': url, 'category': '정책 소식'})
        def get(target):
            if target.startswith('https://www.korea.kr'):
                if target.endswith('robots.txt'):
                    return 'User-agent: *\nAllow: /'
                if target == c.SOURCES['korea']['policy']:
                    return '<div class="copyright_box">policy</div>'
                return '<urlset/>'
            raise c.URLError('offline')
        with patch.object(c, 'digest_policy', return_value=c.SOURCES['korea']['policy_hash']):
            result = a.run(self.store, limit=1, get=get, pause=lambda _: None, now=NOW)
        korea = next(s for s in result['sources'] if s['source'] == 'korea')
        self.assertEqual(korea['checked'], 1)

    def test_homepage_cannot_bypass_identity_or_overwrite_board_category(self):
        photo_url = o.BASE + '/photos/president/test1'
        self.store.enqueue({'url': photo_url, 'category': '대통령 사진', 'dedicated': True})
        def get(url):
            if url.endswith('robots.txt'):
                return 'User-agent: *\nAllow: /'
            if url == c.SOURCES['president']['policy']:
                return '<div class="infoSystem">policy</div>'
            if url == c.SOURCES['president']['list']:
                return '<a href="/speeches/next">연설</a><a href="/photos/president/test1">사진</a>'
            return FORM.replace('이재명 대통령', '다른 대통령')
        with patch.object(c, 'digest_policy', return_value=c.SOURCES['president']['policy_hash']):
            result = a.run(self.store, selected_source='president', limit=1, get=get, pause=lambda _: None, now=NOW)
        queued = [json.loads(row[0]) for row in self.store.db.execute('SELECT context FROM queue')]
        self.assertNotIn(o.BASE + '/speeches/next', [entry['url'] for entry in queued])
        self.assertEqual(next(entry['category'] for entry in queued if entry['url'] == photo_url), '대통령 사진')
        self.assertEqual(result['sources'][0]['status'], 'partial')

    def test_removed_policy_holds_previous_records_until_revalidated(self):
        self.save()
        def get(url):
            if url.endswith('robots.txt'):
                return 'User-agent: *\nAllow: /'
            raise c.HTTPError(url, 410, 'removed', {}, None)
        result = a.run(self.store, selected_source='president', get=get, pause=lambda _: None, now=NOW)
        self.assertEqual(result['items'], [])
        self.assertTrue(self.store.get('hold:president'))

    def test_backup_mirror_restore_and_offline_export(self):
        self.save()
        backup = self.store.backup(self.root / 'backup')
        verify_backup(backup)
        copy = mirror_backup(backup, self.root / 'mirror')
        target = self.root / 'restored/archive.sqlite'
        restore(copy, target)
        restored = Store(target)
        try:
            self.assertEqual(restored.export(NOW.isoformat(), [])['items'][0]['text'], RECORD['text'])
        finally:
            restored.close()
        with self.assertRaises(FileExistsError):
            restore(copy, target)

    def test_corruption_blocks_restore(self):
        self.save()
        backup = self.store.backup(self.root / 'backup')
        with backup.open('ab') as stream:
            stream.write(b'corrupt')
        target = self.root / 'must-not-exist.sqlite'
        with self.assertRaises(ValueError):
            restore(backup, target)
        self.assertFalse(target.exists())

    def test_cursor_survives_restart(self):
        self.store.set('page:speeches', 15)
        self.store.close()
        self.store = Store(self.root / 'data/archive.sqlite')
        self.assertEqual(self.store.get('page:speeches'), 15)

    def test_queue_fairness_and_retry(self):
        for index in range(20):
            self.store.enqueue({'url': o.BASE + f'/photos/president/{index}', 'category': '대통령 사진'})
        self.store.enqueue({'url': o.BASE + '/videos/vid1', 'category': '영상'})
        pending = self.store.pending(NOW.isoformat(), 3)
        self.assertEqual({x['category'] for x in pending}, {'연설문', '대통령 사진', '영상'})
        self.save()
        self.assertNotIn(URL, [x['url'] for x in self.store.pending(NOW.isoformat(), 100)])
        self.assertIn(URL, [x['url'] for x in self.store.pending((NOW + timedelta(days=31)).isoformat(), 100)])

    def test_trips_merge_without_duplicate_records(self):
        self.save()
        self.store.enqueue({'url': URL, 'trips': [{'id': '1', 'title': '순방1'}]})
        self.store.enqueue({'url': URL, 'trips': [{'id': '2', 'title': '순방2'}]})
        self.assertEqual(len(self.store.export(NOW.isoformat(), [])['items'][0]['trips']), 2)

    def test_repeated_discovery_performs_no_writes(self):
        before = self.store.db.total_changes
        self.store.enqueue({'url': URL, 'category': '연설문', 'dedicated': True})
        self.assertEqual(self.store.db.total_changes, before)

    def test_small_runs_rotate_between_categories_and_due_rechecks(self):
        self.save()
        now = (NOW + timedelta(days=31)).isoformat()
        for i in range(6):
            for path, category in [('videos', '영상'), ('speeches', '연설문')]:
                self.store.enqueue({'url': f'{o.BASE}/{path}/new{i}', 'category': category})
        picked = []
        for _ in range(3):
            item, = self.store.pending(now, 1, advance=True)
            picked.append(item)
            self.store.outcome(item['url'], 'unreachable', now)
            self.store.close()
            self.store = Store(self.root / 'data/archive.sqlite')
        self.assertIn(URL, [item['url'] for item in picked])
        self.assertEqual({item['category'] for item in picked}, {'영상', '연설문'})

    def test_media_upgrade_requeues_existing_records_only_once(self):
        self.save()
        self.assertEqual(self.store.pending(NOW.isoformat(), 10), [])
        self.store.queue_media_upgrade()
        self.assertEqual(self.store.pending(NOW.isoformat(), 10)[0]['url'], URL)
        self.save()
        self.store.queue_media_upgrade()
        self.assertEqual(self.store.pending(NOW.isoformat(), 10), [])

    def test_offline_collection_preserves_archive(self):
        self.save()
        result = a.run(self.store, get=lambda _: (_ for _ in ()).throw(c.URLError('offline')), pause=lambda _: None, now=NOW)
        self.assertEqual(len(result['items']), 1)
        self.assertTrue(all(x['status'] == 'paused' for x in result['sources']))

    def test_policy_change_quarantines_existing(self):
        self.save()
        def get(url):
            return 'User-agent: *\nAllow: /' if url.endswith('robots.txt') else '<div class="infoSystem">changed</div>'
        result = a.run(self.store, get=get, pause=lambda _: None, now=NOW)
        self.assertEqual(result['items'], [])

    def test_concurrent_run_is_rejected_and_lock_released(self):
        with exclusive_run(self.root / 'lock'), self.assertRaises(OSError), exclusive_run(self.root / 'lock'):
            self.fail('두 수집기가 동시에 실행되었습니다')
        with exclusive_run(self.root / 'lock'):
            pass

    def test_http_404_retains_licensed_content_through_collector(self):
        self.save()
        def get(url):
            if url.endswith('robots.txt'):
                return 'User-agent: *\nAllow: /'
            if url == URL:
                raise c.HTTPError(url, 404, 'gone', {}, None)
            if 'copyright' in url.lower():
                return '<div class="infoSystem">policy</div><div class="copyright_box">policy</div>'
            return '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"></urlset>'
        with patch.object(a, 'discover_official', return_value=[]), patch.object(c, 'digest_policy', side_effect=lambda _, selector: next(x['policy_hash'] for x in c.SOURCES.values() if x['selector'] == selector)):
            result = a.run(self.store, get=get, pause=lambda _: None, now=NOW + timedelta(days=31))
        self.assertEqual(result['items'][0]['sourceState'], 'missing')
        self.assertEqual(result['items'][0]['text'], RECORD['text'])


class OfficialTests(unittest.TestCase):
    def test_all_four_board_paths_and_pagination(self):
        for path in o.BOARDS:
            called = []
            def post(url, fields, called=called):
                called.append((url, fields['pageNo']))
                return json.dumps({'data': {'list': [{'BBS_CD': 'abc', 'WRITE_DATE': '2026.11.28'}]}})
            rows, more = o.board_page(path, FORM.replace('value="speeches"', f'value="{path}"'), 3, robots(), post)
            self.assertEqual(rows[0]['url'], o.BASE + '/' + path + '/abc')
            self.assertTrue(more)
            self.assertEqual(called[0][1], '3')

    def test_new_president_identity_rejected(self):
        with self.assertRaises(ValueError):
            o.form_fields(FORM.replace('이재명 대통령', '다른 대통령'))

    def test_trips_exclude_spouse_and_other_hosts(self):
        rows = [{'SHORT_URL': '/speeches', 'BBS_CD': 'abc'},
                {'SHORT_URL': '/speeches', 'BBS_CD': 'hidden', 'SECRET_YN': 'Y'},
                {'SHORT_URL': '/videos', 'BBS_CD': 'unused', 'USE_YN': 'N'},
                {'SHORT_URL': '/photos/first-lady', 'BBS_CD': 'other'},
                {'SHORT_URL': 'https://evil.test', 'BBS_CD': 'other'}]
        items, cursor = o.travel_page(FORM, 0, robots(), lambda *_: json.dumps({'data': rows}))
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['trips'][0]['id'], '1')
        self.assertEqual(cursor, 0)

    def test_complete_text_and_license_required(self):
        context = {'category': '연설문', 'dedicated': True}
        item, _ = o.parse(URL, DETAIL, context, NOW)
        self.assertEqual(item['text'], '첫 문단입니다.\n두 번째 문단입니다.')
        self.assertIsNone(o.parse(URL, DETAIL.replace('제 4유형', ''), context, NOW))
        self.assertIsNone(o.parse(URL, DETAIL.replace('2026.11.28', '2025.05.01'), context, NOW))

    def test_missing_dedicated_context_rejected(self):
        self.assertIsNone(o.parse(URL, DETAIL, {'category': '연설문'}, NOW))

    def test_image_area_before_text_does_not_hide_speech(self):
        html = DETAIL.replace('<div class="view_txt">', '<div class="view_txt"><div class="txtArea"><img src="/image.jpg"></div>')
        item, _ = o.parse(URL, html, {'category': '연설문', 'dedicated': True}, NOW)
        self.assertEqual(item['text'], '첫 문단입니다.\n두 번째 문단입니다.')

    def test_photo_metadata_never_downloads_media(self):
        item, _ = o.parse(o.BASE + '/photos/president/abc', DETAIL,
                          {'category': '대통령 사진', 'dedicated': True}, NOW)
        self.assertEqual(item['preservation'], 'metadata')
        self.assertEqual(item['text'], '')

    def test_robots_prevents_post(self):
        robot = RobotFileParser()
        robot.parse(['User-agent: *', 'Disallow: /ajaxf/'])
        with patch.object(o, 'post') as request:
            with self.assertRaises(ValueError):
                o.board_page('speeches', FORM, 1, robot, request)
            request.assert_not_called()


if __name__ == '__main__':
    unittest.main()
