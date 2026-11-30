import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import media
from archive_store import Store, mirror_backup, restore, verify_backup

PNG = b'\x89PNG\r\n\x1a\nsynthetic-test-image'


class MediaTests(unittest.TestCase):
    def test_official_paths_only_and_third_party_exclusion(self):
        html = '<div class="view_txt"><div class="goodsImg"><img src="/images/2026/11/photo.jpg" alt="시험 사진"><img src="https://evil.test/a.jpg"><img src="/images/../secret.jpg"></div></div>'
        soup = BeautifulSoup(html, 'html.parser')
        self.assertEqual(len(media.photo_candidates(soup)), 1)
        soup.append(BeautifulSoup('<p>사진: 연합뉴스</p>', 'html.parser'))
        self.assertEqual(media.photo_candidates(soup), [])

    def test_download_rejects_host_and_active_content(self):
        for url in ['https://127.0.0.1/a.jpg', 'https://www.president.go.kr.evil.test/images/a.jpg', 'https://www.president.go.kr/images/a.svg']:
            with self.assertRaises(ValueError):
                media.download(url)
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(ValueError):
            media.save_image(folder, b'<svg onload="alert(1)"></svg>')

    def test_credit_in_image_attributes_excludes_third_party_photo(self):
        for attr in ('alt', 'title'):
            area = BeautifulSoup(f'<div class="view_txt"><div class="goodsImg">'
                                 f'<img src="/images/test.jpg" {attr}="사진 제공 Reuters">'
                                 '</div></div>', 'html.parser')
            self.assertEqual(media.photo_candidates(area), [])

    def test_size_limit(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(media, 'MAX_IMAGE_BYTES', 8), self.assertRaises(ValueError):
            media.save_image(folder, PNG)

    def test_video_only_official_embed_id(self):
        good = BeautifulSoup('<iframe src="https://www.youtube.com/embed/dBWIkyH-9R8?enablejsapi=1"></iframe>', 'html.parser')
        self.assertEqual(media.video_id(good), 'dBWIkyH-9R8')
        bad = BeautifulSoup('<iframe src="https://evil.test/embed/dBWIkyH-9R8"></iframe>', 'html.parser')
        self.assertIsNone(media.video_id(bad))

    def test_images_are_deduplicated_backed_up_and_restored(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            store = Store(root / 'data/archive.sqlite')
            try:
                name = media.save_image(root / 'data/objects', PNG)
                self.assertEqual(name, media.save_image(root / 'data/objects', PNG))
                record = {'url': 'https://www.president.go.kr/photos/president/abc', 'id': 'abc',
                          'title': '시험', 'source': 'president', 'date': '2026-11-30', 'photos': [{'file': name}]}
                store.save(record, {'licenseText': '공공누리 제4유형'}, '2026-11-30')
                first = store.backup(root / 'backup')
                second = store.backup(root / 'backup')
                self.assertEqual(len(list((root / 'backup/objects').iterdir())), 1)
                verify_backup(first)
                mirror = mirror_backup(second, root / 'mirror')
                restore(mirror, root / 'restored/archive.sqlite')
                self.assertEqual((root / 'restored/objects' / name).read_bytes(), PNG)
                store.export_media([record], root / 'public')
                self.assertTrue((root / 'public' / name).exists())
                store.export_media([], root / 'public')
                self.assertFalse((root / 'public' / name).exists())
                self.assertTrue((root / 'data/objects' / name).exists())
                (root / 'backup/objects' / name).write_bytes(b'corrupted')
                with self.assertRaises(ValueError):
                    verify_backup(first)
            finally:
                store.close()

    def test_missing_original_blocks_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            store = Store(root / 'data/archive.sqlite')
            try:
                name = media.save_image(root / 'data/objects', PNG)
                store.save({'url': 'https://example.test', 'photos': [{'file': name}]}, {}, '2026-11-30')
                (root / 'data/objects' / name).unlink()
                with self.assertRaises(FileNotFoundError):
                    store.backup(root / 'backup')
                self.assertFalse(list((root / 'backup').glob('*.sqlite')))
            finally:
                store.close()

    def test_malicious_object_name_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / 'data/archive.sqlite')
            try:
                record = {'photos': [{'file': '../secret.txt'}]}
                with self.assertRaises(ValueError):
                    store.export_media([record], Path(folder) / 'public')
            finally:
                store.close()


if __name__ == '__main__':
    unittest.main()
