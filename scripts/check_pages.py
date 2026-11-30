"""Check the static Pages artifact without deploying or reading private storage."""
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup

SITE = Path(__file__).resolve().parents[1] / 'site'
HELD_PHOTOS = {'bio-mayor-2015.jpg', 'bio-governor-2018.jpg'}


def check(site):
    site = Path(site).resolve()
    errors = []
    media_files = set()
    for name in ('index.html', 'biography.html', 'explore.html', 'record.html', 'about.html', 'pledges.html',
                 'CNAME', 'data/archive.json', 'film-preview/lee-life-pencil-preview.mp4',
                 'film-preview/poster.jpg'):
        if not (site / name).is_file():
            errors.append(f'필수 파일 누락: {name}')
    for path in site.rglob('*'):
        if path.is_symlink():
            errors.append(f'심볼릭 링크 허용 안 됨: {path.relative_to(site)}')
        if not path.is_file():
            continue
        relative = path.relative_to(site)
        if (path.name.lower().endswith(('.sqlite', '.db', '.sha256', '-wal', '-shm', '-journal'))
                or any(part in {'.archive', '.git', '_archive_private_state'} for part in relative.parts)):
            errors.append(f'비공개 파일이 공개 폴더에 있음: {path.relative_to(site)}')
        if path.name.lower() in HELD_PHOTOS:
            errors.append(f'사진 이용조건 별도 확인 필요: {relative}')
        if relative.parts[0] == 'media':
            media_files.add(relative.relative_to('media').as_posix())
    for page in site.glob('*.html'):
        soup = BeautifulSoup(page.read_text(encoding='utf-8'), 'html.parser')
        # The source labels the article, not explicitly its third-party city photos.
        for img in soup.select('img[src]'):
            if Path(unquote(urlsplit(img['src']).path)).name.lower() in HELD_PHOTOS:
                errors.append(f'{page.name}: 사진 이용조건 별도 확인 필요: {img["src"]}')
        for element in soup.select('[src],link[href]'):
            ref = element.get('src') or element.get('href')
            url = urlsplit(ref)
            if url.scheme or url.netloc or not url.path or url.path.startswith('/'):
                continue
            target = (page.parent / unquote(url.path)).resolve()
            if not target.is_relative_to(site) or not target.is_file():
                errors.append(f'{page.name}: 참조 파일 없음: {url.path}')
    data = site / 'data/archive.json'
    if data.is_file():
        try:
            obj = json.loads(data.read_text(encoding='utf-8'))
            if obj.get('version') != 2 or not isinstance(obj.get('items'), list):
                raise ValueError('공개 데이터 형식 오류')
            for item in obj['items']:
                for photo in item.get('photos', []):
                    name = photo.get('file', '')
                    if not re.fullmatch(r'[a-f0-9]{64}\.(?:jpg|png|webp)', name) or not (site / 'media' / name).is_file():
                        errors.append('공개 자료 사진 누락 또는 이름 오류')
                    media_files.discard(name)
            for name in sorted(media_files):
                errors.append(f'공개 자료에 연결되지 않은 파일: media/{name}')
        except (ValueError, TypeError, AttributeError) as exc:
            errors.append(f'공개 데이터 오류: {exc}')
    return errors


if __name__ == '__main__':
    problems = check(SITE)
    if problems:
        raise SystemExit('\n'.join(problems))
    print('Pages 필수 파일·참조·공개 사진 확인 통과')
