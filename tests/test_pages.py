import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from check_pages import check


class PagesCheckTests(unittest.TestCase):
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
