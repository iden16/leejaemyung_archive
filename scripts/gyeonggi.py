"""Article-level KOGL-1 text from Gyeonggi's public news search, not its restricted API."""
import hashlib
import re
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode, urljoin

from bs4 import BeautifulSoup

BASE = 'https://gnews.gg.go.kr'
PATTERN = r'https://gnews\.gg\.go\.kr/news/news_detail\.do\?number=\d{18}C\d{3}&s_code=C\d{3}'


def article_url(url):
    return bool(re.fullmatch(PATTERN, url))


def search_url(page, historical=False):
    fields = {'kwd': '이재명', 'category': 'NEWS', 'pageNum': page, 'sort': 'd', 'srchFd': 'title'}
    if historical:
        fields.update(date='day', startDate='20100101', endDate='20211231', detailSearch='false')
    return BASE + '/search/search.do?' + urlencode(fields)


def discover(html):
    soup = BeautifulSoup(html, 'html.parser')
    # Fail closed if a redesigned search no longer identifies the requested person/category.
    if not soup.select_one('input[name="kwd"][value="이재명"]'):
        raise ValueError('경기도 검색 구조 변경')
    links = [urljoin(BASE, a['href']) for a in soup.select('a[href]')]
    return list(dict.fromkeys(url for url in links if article_url(url)))


def parse(url, html, cfg, now):
    if not article_url(url):
        return None
    soup = BeautifulSoup(html, 'html.parser')
    area = soup.select_one('#wrap-layout > .wrap')
    if area is None:
        return None
    title = area.select_one('h3')
    body = area.select_one('.postbody')
    info = area.select_one('.postinfo')
    license_node = soup.select_one('#contents > .cc')
    if any(n is None for n in (title, body, info, license_node)):
        return None
    license_text = license_node.get_text(' ', strip=True)
    grants = license_node.select('a[href]')
    if not any(a['href'] in ('http://www.kogl.or.kr/info/licenseType1.do',
                            'https://www.kogl.or.kr/info/licenseType1.do') for a in grants):
        return None
    if not re.search(r'제\s*1\s*유형', license_text) or re.search(r'제\s*[234]\s*유형', license_text):
        return None
    all_text = body.get_text(' ', strip=True) + ' ' + license_text
    if re.search(r'무단\s*전재|재배포\s*금지|별도\s*(?:이용)?허락|이용\s*불가|연합뉴스|뉴스1|뉴시스|Reuters|Getty', all_text, re.IGNORECASE):
        return None
    heading = title.get_text(' ', strip=True)
    subtitle = area.select_one('h3 + p')
    lead = heading + ' ' + (subtitle.get_text(' ', strip=True) if subtitle else '')
    # A passing mention of the name (or a historical namesake) is not a personal record.
    if not re.search(r'이재명|이\s*(?:지사|대통령|시장)', lead):
        return None
    if not re.search(r'이재명\s*(?:신임\s*)?(?:경기도지사|도지사|지사|성남시장|시장|대통령|국회의원)', all_text[:1800]):
        return None
    match = re.search(r'(20\d{2})\.(\d{2})\.(\d{2})', info.get_text(' ', strip=True))
    if not match:
        return None
    date = '-'.join(match.groups())
    published = datetime.fromisoformat(date).replace(tzinfo=UTC)
    if published < datetime(2000, 1, 1, tzinfo=UTC) or published > now + timedelta(days=1):
        return None
    author_node = info.select_one('div')
    author = author_node.get_text(' ', strip=True).removeprefix('작성자').strip() if author_node else ''
    # Text permission is not treated as permission for photos, videos or attachments.
    for node in body.select('script,style,img,iframe,video,audio,figure,.picDescription,.popular_news'):
        node.decompose()
    text = body.get_text('\n', strip=True)
    if not text or not author:
        return None
    return ({'id': hashlib.sha256(url.encode()).hexdigest()[:16], 'url': url,
             'title': heading, 'date': date, 'source': 'gyeonggi', 'publisher': cfg['name'],
             'author': author, 'category': '경기도 기록', 'license': cfg['license'],
             'policyUrl': cfg['policy'], 'text': text, 'preservation': 'text',
             'rightsScope': 'text-only', 'checkedAt': now.isoformat()}, license_text)
