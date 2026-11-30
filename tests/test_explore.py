import json
import sys
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import archive
import archive_index
import collect
import gyeonggi
from archive_store import Store

NOW = datetime(2026, 11, 30, tzinfo=UTC)
URL = 'https://gnews.gg.go.kr/news/news_detail.do?number=201807011359537055C048&s_code=C048'
HTML = '''<div id="contents"><section id="wrap-layout"><div class="wrap">
<h3>이재명 지사 취임</h3><p>경기도지사 취임 소식</p>
<div class="postinfo"><div><span>작성자</span>기록담당</div><div>2018.07.01 13:59</div></div>
<div class="postbody"><p>이재명 경기도지사가 취임했습니다.</p><img src="https://evil.test/a.jpg">
<div class="picDescription">사진 설명</div><p>보존할 두 번째 문단.</p></div></div></section>
<div class="cc">위 기사는 공공누리 <a href="https://www.kogl.or.kr/info/licenseType1.do">제1유형:출처표시 조건</a>에 따라 이용할 수 있습니다.</div></div>'''


class RightsTests(unittest.TestCase):
    def parse(self, html=HTML, url=URL):
        return gyeonggi.parse(url, html, collect.SOURCES['gyeonggi'], NOW)

    def test_licensed_text_author_and_date_preserved_no_media(self):
        item, evidence = self.parse()
        self.assertEqual(item['date'], '2018-07-01')
        self.assertEqual(item['author'], '기록담당')
        self.assertEqual(item['text'], '이재명 경기도지사가 취임했습니다.\n보존할 두 번째 문단.')
        self.assertNotIn('photos', item)
        self.assertNotIn('photoCandidates', item)
        self.assertIn('제1유형', evidence)

    def test_license_missing_conflicting_or_forged_excluded(self):
        for html in (HTML.replace('class="cc"', 'class="other"'),
                     HTML.replace('제1유형', '제4유형'),
                     HTML.replace('www.kogl.or.kr', 'kogl.evil.test'),
                     HTML.replace('제1유형', '제1유형, 제2유형')):
            with self.subTest(html=html):
                self.assertIsNone(self.parse(html))

    def test_third_party_and_restrictions_excluded(self):
        for word in ('연합뉴스', '별도 허락', '무단 전재', '재배포 금지'):
            self.assertIsNone(self.parse(HTML.replace('보존할 두 번째 문단.', word)))

    def test_incidental_name_or_historical_namesake_excluded(self):
        self.assertIsNone(self.parse(HTML.replace('이재명 지사 취임', '다른 지사 현장 방문')))
        self.assertIsNone(self.parse(HTML.replace('이재명 경기도지사', '독립운동가 이재명')))

    def test_future_invalid_date_and_unknown_hosts(self):
        self.assertIsNone(self.parse(HTML.replace('2018.07.01', '2099.07.01')))
        self.assertIsNone(self.parse(url=URL.replace('gnews.gg.go.kr','evil.test')))
        self.assertIsNone(collect.source_for_url('https://www.korea.kr/unknown'))
        self.assertEqual(collect.source_for_url(URL), 'gyeonggi')

    def test_search_only_article_links_and_historical_pagination(self):
        html = f'<input name="kwd" value="이재명"><a href="{URL}">기사</a><a href="https://evil.test/x">x</a>'
        self.assertEqual(gyeonggi.discover(html), [URL])
        query = parse_qs(urlsplit(gyeonggi.search_url(3, True)).query)
        self.assertEqual(query['pageNum'], ['3'])
        self.assertEqual(query['date'], ['day'])
        self.assertEqual(query['endDate'], ['20211231'])
        self.assertEqual(query['srchFd'], ['title'])
        with self.assertRaises(ValueError):
            gyeonggi.discover('<html>구조 변경</html>')

    def test_pipeline_backup_and_policy_change_hold(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / 'archive.sqlite')
            try:
                cfg = collect.SOURCES['gyeonggi']
                policy = '<div id="popLicense">시험 정책</div>'
                test_cfg = {**cfg, 'policy_hash': collect.digest_policy(policy, '#popLicense')}
                def get(url):
                    if url.endswith('/robots.txt'):
                        return 'User-agent: *\nAllow: /'
                    if url == cfg['policy']:
                        return policy
                    if url == URL:
                        return HTML
                    return f'<input name="kwd" value="이재명"><a href="{URL}">자료</a>'
                with patch.dict(collect.SOURCES, {'gyeonggi': test_cfg}):
                    result = archive.run(store, get=get, pause=lambda _: None, now=NOW, selected_source='gyeonggi')
                    self.assertEqual(len(result['items']), 1)
                    self.assertEqual(len(result['browse']['days']), 1)
                    self.assertEqual(store.get('page:gyeonggi-history'), 2)
                    store.backup(Path(tmp) / 'backup')
                    test_cfg['policy_hash'] = 'changed'
                    held = archive.run(store, get=get, pause=lambda _: None, now=NOW, selected_source='gyeonggi')
                    self.assertEqual(held['items'], [])
                    self.assertEqual(held['browse']['days'], [])
                    self.assertEqual(store.db.execute('SELECT COUNT(*) FROM versions').fetchone()[0], 1)
                    test_cfg['policy_hash'] = collect.digest_policy(policy, '#popLicense')
                    store.set('hold:gyeonggi', False)
                    policy = '<div>정책 구조 변경</div>'
                    changed = archive.run(store, get=get, pause=lambda _: None, now=NOW, selected_source='gyeonggi')
                    self.assertEqual(changed['items'], [])
                    self.assertTrue(store.get('hold:gyeonggi'))
            finally:
                store.close()


class IndexTests(unittest.TestCase):
    def item(self, id, date, title, **extra):
        return {'id': id, 'date': date, 'title': title, 'category': '연설문', **extra}

    def test_days_and_years_use_posting_dates_not_inferred_event_dates(self):
        items = [self.item('a', '2026-01-01', '지난해 12월 행사'), self.item('b', '2018-07-01', '취임')]
        result = archive_index.build(items)
        self.assertEqual(result['days'][0], {'date': '2026-01-01', 'ids': ['a']})
        self.assertEqual(next(y for y in result['timeline'] if y['year']=='2018')['ids'], ['b'])
        self.assertEqual(next(y for y in result['timeline'] if y['year']=='2010')['ids'], [])

    def test_same_title_different_dates_and_similar_topics_not_merged(self):
        items = [self.item('a','2026-01-01','공적주택 공급 확대 간담회'),
                 self.item('b','2026-01-02','공적주택 공급 확대 간담회'),
                 self.item('c','2026-01-01','공적주택 현장 방문 간담회')]
        self.assertEqual(archive_index.build(items)['events'], [])

    def test_exact_event_wrappers_merge_without_altering_record(self):
        title='이재명 대통령, 사회대개혁위원회 출범 1주년 간담회 관련 안귀령 부대변인 서면브리핑'
        items=[self.item('a','2026-11-27',title), self.item('b','2026-11-27','사회대개혁위원회 출범 1주년 간담회'),
               self.item('c','2026-11-27','광장의 약속 ㅣ 사회대개혁위원회 출범 1주년 간담회')]
        result=archive_index.build(items)
        self.assertEqual(len(result['events']),1)
        self.assertEqual(len(result['events'][0]['ids']),3)
        self.assertEqual(items[0]['title'],title)
        self.assertEqual(result,archive_index.build(list(reversed(items))))

    def test_trip_identity_not_title_reused_and_singletons_hidden(self):
        trip={'id':'1','title':'공식 순방'}
        items=[self.item('a','2026-01-01','첫 행사',trips=[trip]),self.item('b','2026-01-02','다른 행사',trips=[trip]),
               self.item('c','2026-02-02','다른 순방',trips=[{'id':'2','title':'공식 순방'}])]
        events=archive_index.build(items)['events']
        self.assertEqual(len(events),1)
        self.assertEqual(set(events[0]['ids']),{'a','b'})

    def test_empty_export_keeps_sourced_milestones_without_invented_records(self):
        result=archive_index.build([])
        self.assertEqual(result['days'],[])
        self.assertEqual(result['events'],[])
        self.assertTrue(all(not y['ids'] for y in result['timeline']))
        self.assertIn('1964',json.dumps(result))

    def test_presidential_election_loss_is_displayed_by_timeline_source_filter(self):
        script = (Path(__file__).resolve().parents[1] / 'site/explore.js').read_text(encoding='utf-8')
        self.assertIn("'https://info.nec.go.kr/'", script)
        result = archive_index.build([])
        facts = {m['date']: m for year in result['timeline'] for m in year['milestones']}
        self.assertIn('제20대 대통령선거 낙선', facts['2022-03-09']['title'])

    def test_party_elections_and_early_life_have_separate_dates_and_sources(self):
        facts = {m['date']: m for m in archive_index.MILESTONES}
        self.assertIn('검정고시', facts['1978']['title'])
        self.assertIn('변호사', facts['1989']['title'])
        self.assertIn('낙선', facts['2022-03-09']['title'])
        self.assertEqual(facts['2022-03-09']['sourceUrl'], 'https://info.nec.go.kr/')
        self.assertIn('첫 당선', facts['2022-08-28']['title'])
        self.assertIn('연임', facts['2024-08-18']['title'])
        self.assertIn('당선', facts['2025-06-04']['title'])
        for date in ('2022-08-28', '2024-08-18'):
            self.assertTrue(facts[date]['sourceUrl'].startswith('https://theminjoo.kr/'))


if __name__ == '__main__':
    unittest.main()
