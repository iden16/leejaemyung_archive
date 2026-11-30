"""Verify that the deployed archive matches the generated public files."""
import argparse
import hashlib
import json
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

ROUTES = ('', 'biography.html', 'explore.html?view=timeline', 'explore.html?view=day',
          'explore.html?view=event', 'pledges.html', 'government.html', 'about.html')


def fetch(url, opener=urlopen):
    request = Request(url, headers={'Cache-Control': 'no-cache',
                                    'User-Agent': 'LeeJaemyungArchiveDeploymentCheck/1.0'})
    with opener(request, timeout=45) as response:
        if response.status != 200:
            raise ValueError(f'HTTP {response.status}: {url}')
        return response.read()


def verify(base, expected_path, media_names=(), opener=urlopen):
    base = base.rstrip('/') + '/'
    expected = json.loads(Path(expected_path).read_text(encoding='utf-8'))
    actual = json.loads(fetch(urljoin(base, 'data/archive.json?deployment-check=1'), opener))
    if actual != expected:
        raise ValueError('Live archive data does not match the deployed source')
    for route in ROUTES:
        if not fetch(urljoin(base, route), opener):
            raise ValueError(f'Empty deployed page: {route or "/"}')
    names = list(dict.fromkeys(media_names))
    if not names:
        names = [photo['file'] for item in expected['items'] for photo in item.get('photos', [])][:3]
    for name in names:
        if not name.startswith('media/'):
            name = 'media/' + name
        payload = fetch(urljoin(base, name), opener)
        digest = Path(name).stem
        if hashlib.sha256(payload).hexdigest() != digest:
            raise ValueError(f'Live photo hash mismatch: {name}')
    return {'records': len(actual['items']), 'photosChecked': len(names),
            'generatedAt': actual['generatedAt']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True)
    parser.add_argument('--expected', type=Path, required=True)
    parser.add_argument('--media', nargs='*', default=[])
    parser.add_argument('--attempts', type=int, default=12)
    args = parser.parse_args()
    for attempt in range(args.attempts):
        try:
            result = verify(args.base, args.expected, args.media)
            print(json.dumps(result, ensure_ascii=False))
            return
        except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            if attempt + 1 == args.attempts:
                raise
            print(f'Deployment not ready ({attempt + 1}/{args.attempts}): {exc}', flush=True)
            time.sleep(10)


if __name__ == '__main__':
    main()
