import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from verify_live_deployment import ROUTES, verify


class Response(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class LiveDeploymentTests(unittest.TestCase):
    def test_data_routes_and_new_photo_are_verified(self):
        photo = b'licensed photo'
        name = hashlib.sha256(photo).hexdigest() + '.jpg'
        data = {'version': 2, 'generatedAt': 'now',
                'items': [{'photos': [{'file': name}]}]}
        with tempfile.TemporaryDirectory() as folder:
            expected = Path(folder) / 'archive.json'
            expected.write_text(json.dumps(data), encoding='utf-8')

            def opener(request, timeout):
                self.assertEqual(timeout, 45)
                if '/data/archive.json' in request.full_url:
                    return Response(json.dumps(data).encode())
                if '/media/' in request.full_url:
                    return Response(photo)
                return Response(b'page')

            result = verify('https://example.test/', expected, [name], opener)
            self.assertEqual(result['photosChecked'], 1)
            self.assertEqual(result['records'], 1)
            self.assertEqual(len(ROUTES), 8)

    def test_mismatched_data_or_photo_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            expected = Path(folder) / 'archive.json'
            expected.write_text('{"version":2,"generatedAt":"now","items":[]}', encoding='utf-8')
            with self.assertRaises(ValueError):
                verify('https://example.test/', expected, [],
                       lambda *_args, **_kwargs: Response(b'{"items":[]}'))
