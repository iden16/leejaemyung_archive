import sys
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import collect as c

NOW = datetime(2026, 11, 30, tzinfo=UTC)
URL = 'https://www.president.go.kr/briefings/abcd1234'
HTML = '''<div class="board_area"><div class="lineList_v"><dt><div class="txtL"><p>이재명 대통령, 현장 방문</p></div><div class="txtInfo"><span class="date"><em class="data">2026.11.28.</em></span></div></dt></div><div class="view_txt"><p>이재명 대통령은 현장을 방문했습니다.</p></div><div class="board_view_banner">공공누리 제 4유형 : 출처표시, 비상업적 이용만 가능, 변경금지</div></div>'''
class CollectionTests(unittest.TestCase):
    def parse(self, html=HTML): return c.parse_article('president', URL, html, NOW)
    def test_approved_metadata_only(self):
        item=self.parse(); self.assertEqual(item['title'],'이재명 대통령, 현장 방문'); self.assertNotIn('body',item); self.assertNotIn('image',item)
    def test_missing_license(self): self.assertIsNone(self.parse(HTML.replace('제 4유형','')))
    def test_license_outside_article(self): self.assertIsNone(self.parse(HTML.replace('board_view_banner','footer')))
    def test_unrelated_body(self): self.assertIsNone(self.parse(HTML.replace('이재명 대통령은 현장을 방문했습니다.','다른 대통령의 활동입니다.')))
    def test_unrelated_title(self): self.assertIsNone(self.parse(HTML.replace('이재명 대통령, 현장 방문','다른 인물의 활동')))
    def test_future_date(self): self.assertIsNone(self.parse(HTML.replace('2026.11.28.','2028.11.28.')))
    def test_caption_cannot_establish_relevance(self):
        self.assertIsNone(self.parse(HTML.replace('<p>이재명 대통령은 현장을 방문했습니다.</p>','<figure>이재명 대통령</figure><p>다른 사람의 활동</p>')))
    def test_third_party_restriction(self): self.assertIsNone(self.parse(HTML.replace('방문했습니다.','방문했습니다. 무단 전재 금지')))
    def test_url_boundaries(self):
        for url in ['http://www.president.go.kr/','https://www.president.go.kr.evil.test/','https://user@www.korea.kr/','https://127.0.0.1/','https://www.korea.kr:8080/']:
            self.assertFalse(c.safe_url(url))
    def test_discovery_deduplication(self):
        self.assertEqual(c.discover('president',f'<a href="{URL}"></a><a href="{URL}"></a><a href="https://evil.test/"></a>'),[URL])
    def test_policy_change_removes_previous(self):
        def get(url):
            if url.endswith('robots.txt'):return 'User-agent: *\nAllow: /'
            return '<div class="infoSystem">changed</div><div class="copyright_box">changed</div>'
        result=c.collect({'items':[self.parse()]},get=get,pause=lambda _:None,now=NOW)
        self.assertEqual(result['items'],[]);self.assertTrue(all(s['status']=='paused' for s in result['sources']))
    def test_failed_recheck_never_retains_old_item(self):
        def get(url):
            if url.endswith('robots.txt'):return 'User-agent: *\nAllow: /'
            if 'copyright' in url.lower():return 'policy'
            if url == c.SOURCES['president']['list']:return f'<a href="{URL}"></a>'
            if url == URL:raise c.URLError('offline')
            return '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"></urlset>'
        with patch.object(c,'digest_policy',side_effect=lambda html,selector: next(v['policy_hash'] for v in c.SOURCES.values() if v['selector']==selector)):
            result=c.collect({'items':[self.parse()]},get=get,pause=lambda _:None,now=NOW)
        self.assertEqual(result['items'],[])
    def test_robot_block(self):
        result=c.collect(get=lambda url:'User-agent: *\nDisallow: /',pause=lambda _:None,now=NOW)
        self.assertEqual(result['items'],[])
    def test_xml_entities_rejected(self):
        with self.assertRaises(c.DefusedXmlException):
            c.discover("korea", '<!DOCTYPE x [<!ENTITY a "bad">]><urlset><loc>&a;</loc></urlset>')
    def test_type_four_never_excerpted(self):
        self.assertNotIn('quote', self.parse())
    def test_quote_requires_type_one_and_named_speaker(self):
        url = 'https://www.korea.kr/news/policyNewsView.do?newsId=123'
        html = '<meta property="og:title" content="이 대통령 현장 방문"><div class="article_head"><div class="info"><span>2026.11.28</span></div></div><div class="article_body"><div class="view_cont"><p>이재명 대통령은 28일 "시민의 생활을 세심하게 살피겠습니다"라고 말했다.</p></div></div><div class="article_footer"><div class="kogl_wrap">공공누리 제1유형</div></div>'
        item = c.parse_article('korea', url, html, NOW)
        self.assertEqual(item['quote']['text'], '시민의 생활을 세심하게 살피겠습니다')
        self.assertIn('이재명 대통령은', item['quote']['context'])
        self.assertIsNone(c.parse_article('korea', url, html.replace('제1유형', '제4유형'), NOW))
    def test_quotes_are_not_combined(self):
        url = 'https://www.korea.kr/news/policyNewsView.do?newsId=123'
        html = '<meta property="og:title" content="이 대통령 현장 방문"><div class="article_head"><div class="info"><span>2026.11.28</span></div></div><div class="article_body"><div class="view_cont"><p>이재명 대통령은 "시민의 생활을 세심하게 살피겠습니다"라며 "두 번째 문장입니다"라고 말했다.</p></div></div><div class="article_footer"><div class="kogl_wrap">공공누리 제1유형</div></div>'
        self.assertNotIn('quote', c.parse_article('korea', url, html, NOW))
    def test_expiry(self): self.assertEqual(self.parse()['validUntil'],'2026-12-01T00:00:00+00:00')
if __name__ == '__main__': unittest.main()
