import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from check_pages import check


class PagesCheckTests(unittest.TestCase):
    def test_profile_gallery_explains_unlicensed_images_and_cites_embedded_photo(self):
        page = (Path(__file__).resolve().parents[1] / 'site/biography.html').read_text(encoding='utf-8')
        self.assertIn('13개 프로필 시기', page)
        self.assertIn('중앙선거관리위원회 도서관 저작권 안내', page)
        self.assertIn('사진 출처 · 경기도 열린도지사실', page)
        self.assertEqual(page.count('이용조건 미확인<br>원문에서 보기'), 12)

    def test_pledges_page_and_home_navigation_are_shipped(self):
        site = Path(__file__).resolve().parents[1] / 'site'
        self.assertTrue((site / 'pledges.html').is_file())
        self.assertIn('pledges.html', (site / 'index.html').read_text(encoding='utf-8'))
        page = (site / 'pledges.html').read_text(encoding='utf-8')
        self.assertIn('중앙선거관리위원회 당선인공약', page)
        self.assertIn('국익 중심의 외교안보', page)

    def test_root_404_recovers_known_routes_into_site_prefix(self):
        fallback = (Path(__file__).resolve().parents[1] / '404.html').read_text(encoding='utf-8')
        self.assertIn("'/explore.html'", fallback)
        self.assertIn("location.replace(`/site${location.pathname}${location.search}${location.hash}`)", fallback)

    def test_legacy_site_path_redirects_to_homepage(self):
        redirect = (Path(__file__).resolve().parents[1] / 'site/site/index.html').read_text(encoding='utf-8')
        self.assertIn('content="0;url=/"', redirect)
        self.assertIn('href="https://leejaemyung.co.kr/"', redirect)

    def test_home_life_film_autoplays_without_native_controls(self):
        page = (Path(__file__).resolve().parents[1] / 'site/index.html').read_text(encoding='utf-8')
        video = page.split('<video id="life-film"', 1)[1].split('</video>', 1)[0]
        self.assertNotRegex(video, r'\scontrols(?:\s|>)')
        for attribute in ('autoplay', 'muted', 'loop', 'playsinline', 'disablepictureinpicture'):
            self.assertRegex(video, rf'\s{attribute}(?:\s|>)')

    def test_site_font_subset_keeps_fallback_and_small_payload(self):
        site = Path(__file__).resolve().parents[1] / 'site'
        css = (site / 'style.css').read_text(encoding='utf-8')
        total = sum((site / 'fonts' / name).stat().st_size for name in ('ArchiveText-Medium.woff2', 'ArchiveText-SemiBold.woff2'))
        self.assertIn('font-family:"Archive Text",system-ui,sans-serif', css)
        self.assertLess(total, 200_000)
        self.assertIn('character-subset web fonts are renamed Archive Text', (site / 'THIRD_PARTY_NOTICES.txt').read_text(encoding='utf-8'))

    def test_home_filters_fit_two_columns_on_mobile(self):
        site = Path(__file__).resolve().parents[1] / 'site'
        styles = (site / 'style.css').read_text(encoding='utf-8')
        self.assertIn('.filters{grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px}', styles)
        self.assertIn('.filters .search-field,.filters .reset{grid-column:1/-1}', styles)
        self.assertIn('.words-layout{grid-template-columns:minmax(0,1fr);gap:24px}', styles)

    def test_creator_statement_precedes_contact_on_every_contact_page(self):
        site = Path(__file__).resolve().parents[1] / 'site'
        statement = '제작자는 어떠한 정치 성향도 갖고 있지 않습니다.'
        for page in site.glob('*.html'):
            text = page.read_text(encoding='utf-8')
            if 'idencorp@naver.com' in text:
                self.assertIn(statement, text, page.name)
                self.assertLess(text.index(statement), text.index('idencorp@naver.com'), page.name)

    def test_unlinked_files_still_ship_in_pages_artifact(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'data').mkdir()
            (root / 'data/archive.json').write_text('{"version":2,"items":[]}', encoding='utf-8')
            (root / 'media').mkdir()
            orphan = 'a' * 64 + '.jpg'
            (root / 'media' / orphan).touch()
            for name in ('bio-mayor-2015.jpg', 'archive.sqlite-wal'):
                (root / name).touch()
            errors = '\n'.join(check(root))
            for name in (orphan, 'bio-mayor-2015.jpg', 'archive.sqlite-wal'):
                self.assertIn(name, errors)

    def test_missing_video_private_file_and_missing_photo_fail_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ('index.html', 'biography.html', 'explore.html', 'record.html', 'about.html', 'CNAME', 'film-preview/poster.jpg'):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('', encoding='utf-8')
            (root / 'data').mkdir()
            (root / 'data/archive.json').write_text(json.dumps({'version': 2, 'items': [{'photos': [{'file': 'a' * 64 + '.jpg'}]}]}), encoding='utf-8')
            (root / 'private.sqlite').write_bytes(b'private')
            errors = '\n'.join(check(root))
            self.assertIn('lee-life-pencil-preview.mp4', errors)
            self.assertIn('private.sqlite', errors)
            self.assertIn('사진 누락', errors)

    def test_article_only_license_does_not_clear_photo(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'biography.html').write_text('<img src="bio-mayor-2015.jpg">', encoding='utf-8')
            (root / 'bio-mayor-2015.jpg').write_bytes(b'image')
            self.assertIn('사진 이용조건 별도 확인 필요', '\n'.join(check(root)))


if __name__ == '__main__':
    unittest.main()
