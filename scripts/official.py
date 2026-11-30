"""Public presidential boards: paginated discovery and licensed text snapshots."""
import json
import re
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import collect as c
import media
from bs4 import BeautifulSoup

BASE = 'https://www.president.go.kr'
BOARDS = {'speeches': '연설문', 'social-media': 'SNS 글',
          'photos/president': '대통령 사진', 'videos': '영상'}
ENDPOINTS = {'speeches': 'bbsViewGalleryList', 'social-media': 'bbsViewGalleryList',
             'photos/president': 'bbsViewList', 'videos': 'bbsViewList'}


def post(url, fields):
    return c.fetch(url, data=urlencode(fields).encode())


def form_fields(html):
    soup = BeautifulSoup(html, 'html.parser')
    identity = soup.select('a[href="/photos/president"]')
    if not identity or not all(a.get_text(' ', strip=True) == '이재명 대통령' for a in identity):
        raise ValueError('대통령 변경 또는 인물 식별 구조 변경: 신규 수집 중지')
    fields = {n['name']: n.get('value', '') for n in soup.select('#sendForm input[name]')}
    if not fields.get('CONTENTS_CD'):
        raise ValueError('목록 양식 변경')
    return soup, fields


def board_page(path, html, page, robots, request=post):
    _, fields = form_fields(html)
    if fields.get('SHORT_URL') != path:
        raise ValueError('게시판 식별 불일치')
    fields['pageNo'] = str(page)
    endpoint = BASE + '/ajaxf/frBoard/' + ENDPOINTS[path] + '.do'
    if not robots.can_fetch(c.AGENT, endpoint):
        raise ValueError('목록 로봇 접근 제한')
    data = json.loads(request(endpoint, fields))['data']
    rows = data['list']
    if not isinstance(rows, list):
        raise TypeError('목록 형식 변경')
    result = []
    for row in rows:
        code = str(row.get('BBS_CD', ''))
        if not re.fullmatch('[A-Za-z0-9]+', code):
            continue
        if row.get('SECRET_YN') == 'Y' or row.get('USE_YN') == 'N':
            continue
        result.append({'url': f'{BASE}/{path}/{code}', 'category': BOARDS[path],
                       'date': row.get('WRITE_DATE', ''), 'dedicated': True})
    return result, bool(rows)


def travel_page(html, index, robots, request=post):
    soup, fields = form_fields(html)
    visits = soup.select('.visit_list li[data-seq]')
    if not visits:
        raise ValueError('순방 목록 구조 변경')
    visit = visits[index % len(visits)]
    seq = visit['data-seq']
    if not seq.isdigit():
        raise ValueError('순방 식별자 오류')
    fields['pVisitSeq'] = seq
    url = BASE + '/ajaxf/frVisit/getVisitDetailList.do'
    if not robots.can_fetch(c.AGENT, url):
        raise ValueError('순방 로봇 접근 제한')
    rows = json.loads(request(url, fields))['data']
    if not isinstance(rows, list):
        raise TypeError('순방 응답 변경')
    trip = {'id': seq, 'title': visit.get_text(' ', strip=True),
            'url': BASE + '/presidential-travels?pVisitSeq=' + seq}
    result = []
    for row in rows:
        path = str(row.get('SHORT_URL', '')).strip('/')
        code = str(row.get('BBS_CD', ''))
        if row.get('SECRET_YN') == 'Y' or row.get('USE_YN') == 'N':
            continue
        # Exclude spouse-only and unrelated boards even when a trip contains them.
        if path in BOARDS and re.fullmatch('[A-Za-z0-9]+', code):
            result.append({'url': f'{BASE}/{path}/{code}', 'category': BOARDS[path],
                           'date': row.get('REG_DATE', ''), 'dedicated': True, 'trips': [trip]})
    return result, (index + 1) % len(visits)


def parse(url, html, context, now):
    if not c.article_url('president', url):
        return None
    soup = BeautifulSoup(html, 'html.parser')
    area = soup.select_one('.board_area')
    if area is None:
        return None
    title_node = area.select_one('.txtL p')
    license_node = area.select_one('.board_view_banner')
    date_node = area.select_one('.date .data')
    if license_node is None:
        return None
    license_text = license_node.get_text(' ', strip=True)
    if not re.search(r'제\s*4\s*유형', license_text):
        return None
    if any(s in area.get_text(' ', strip=True) for s in
           ('무단 전재', '무단전재', '재배포 금지', '별도 이용허락', '별도 허락', '이용 불가')):
        return None
    # Some official SNS records have no subject. Label the absence, never invent a quote.
    title = title_node.get_text(' ', strip=True) if title_node else ''
    if not title:
        if context.get('category') != 'SNS 글':
            return None
        title = '제목 없는 SNS 기록'
    date_text = date_node.get_text() if date_node else context.get('date', '')
    match = re.search(r'(20\d{2})[.\-](\d{2})[.\-](\d{2})', date_text)
    if not match:
        return None
    date = '-'.join(match.groups())
    published = datetime.fromisoformat(date).replace(tzinfo=UTC)
    if published < datetime(2025, 6, 4, tzinfo=UTC) or published > now + timedelta(days=1):
        return None
    path = url.removeprefix(BASE + '/').rsplit('/', 1)[0]
    if path not in BOARDS or context.get('category') != BOARDS[path] or not context.get('dedicated'):
        return None
    if path == 'videos' and not re.search(r'이재명|이\s*대통령', area.get_text(' ', strip=True)):
        return None
    text = ''
    photos = media.photo_candidates(area)
    video = media.video_id(area) if path == 'videos' else None
    if path in ('speeches', 'social-media'):
        body = area.select_one('.view_txt')
        if body is None:
            return None
        # Preserve the entire text, without summarizing or recombining quotations.
        for node in body.select('script,style,.photoWrap,iframe,button'):
            node.decompose()
        text = body.get_text('\n', strip=True)
    cfg = c.SOURCES['president']
    record = {'id': c.hashlib.sha256(url.encode()).hexdigest()[:16], 'url': url,
              'title': title, 'date': date, 'source': 'president', 'publisher': cfg['name'],
              'category': BOARDS[path], 'license': cfg['license'], 'policyUrl': cfg['policy'],
              'checkedAt': now.isoformat(), 'text': text,
              'preservation': 'text' if text else 'metadata', 'trips': context.get('trips', [])}
    record['photoCandidates'] = photos
    if video:
        record['videoId'] = video
    return record, license_text
