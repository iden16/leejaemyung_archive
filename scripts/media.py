"""Preserve licensed official images unchanged; videos use the official embed only."""
import hashlib
import re
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import HTTPRedirectHandler, Request, build_opener

import collect as c

MAX_IMAGE_BYTES = 20_000_000
IMAGE_URL = re.compile(r'https://www\.president\.go\.kr/images/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.(?:jpg|jpeg|png|webp)', re.IGNORECASE)
OBJECT_NAME = re.compile(r'[a-f0-9]{64}\.(?:jpg|png|webp)')
RIGHTS_WARNING = re.compile(r'연합뉴스|뉴스1|뉴시스|Getty|Reuters|AP통신|별도\s*허락|무단\s*전재', re.IGNORECASE)


def photo_candidates(area):
    if RIGHTS_WARNING.search(area.get_text(' ', strip=True)):
        return []
    values = []
    for img in area.select('.view_txt .goodsImg img[src]'):
        if any(RIGHTS_WARNING.search(img.get(attr, '')) for attr in ('alt', 'title')):
            continue
        values.append((img['src'], img.get('alt', '')))
    poster = area.select_one('.playImg[style]')
    if poster:
        match = re.search(r'url\([\'\"]?([^\)\'\"]+)', poster['style'])
        if match:
            values.append((match[1].replace('/images//', '/images/'), '영상 표지'))
    result, seen = [], set()
    for src, caption in values:
        url = urljoin('https://www.president.go.kr', src)
        if IMAGE_URL.fullmatch(url) and url not in seen:
            seen.add(url)
            result.append({'sourceUrl': url, 'caption': caption})
    return result


def video_id(area):
    frame = area.select_one('iframe[src]')
    if not frame:
        return None
    match = re.fullmatch(r'https://www\.youtube(?:-nocookie)?\.com/embed/([A-Za-z0-9_-]{11})(?:\?[^\s]*)?', frame['src'])
    return match[1] if match else None


class ImageRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not IMAGE_URL.fullmatch(newurl):
            raise ValueError('공식 이미지 경로 밖의 이동 차단')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url):
    if not IMAGE_URL.fullmatch(url):
        raise ValueError('공식 이미지 주소만 허용')
    with build_opener(ImageRedirect()).open(Request(url, headers={'User-Agent': c.AGENT}), timeout=25) as response:
        if response.headers.get_content_type() not in ('image/jpeg', 'image/png', 'image/webp'):
            raise ValueError('이미지 응답 형식 불일치')
        data = response.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError('이미지 크기 제한')
    return data


def save_image(directory, data):
    if data.startswith(b'\xff\xd8\xff'):
        extension = 'jpg'
    elif data.startswith(b'\x89PNG\r\n\x1a\n'):
        extension = 'png'
    elif data.startswith(b'RIFF') and data[8:12] == b'WEBP':
        extension = 'webp'
    else:
        raise ValueError('지원하지 않는 실제 이미지 형식')
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError('이미지 크기 제한')
    digest = hashlib.sha256(data).hexdigest()
    name = digest + '.' + extension
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    if not path.exists():
        temporary = path.with_suffix('.tmp')
        temporary.write_bytes(data)
        temporary.replace(path)
    elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError('기존 보존 이미지 손상')
    return name


def preserve(record, store, robots, pause, get=download):
    stored = []
    for photo in record.pop('photoCandidates', []):
        url = photo['sourceUrl']
        if not robots.can_fetch(c.AGENT, url):
            continue
        pause(0.7)
        name = save_image(store.path.parent / 'objects', get(url))
        stored.append({**photo, 'file': name})
    record['photos'] = stored
    if stored:
        record['preservation'] = 'photos-text' if record.get('text') else 'photos'
