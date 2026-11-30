"""Deterministic navigation over public records; never alters or summarizes source text."""
import hashlib
import re
import unicodedata
from collections import defaultdict

PROFILE = 'https://puac.go.kr/lang/kr/view/intrcn/int_chp_pro.jsp'
BIO = 'https://en.president.go.kr/president'
DEMA = 'https://kookbang.dema.mil.kr/newsWeb/20250605/2/ATCE_CTGR_0030010000/view.do'
# Historical facts verified against the official profile on 2026-11-30; not scraped biography prose.
MILESTONES = [
    {'date': '1964-12-22', 'title': '출생'},
    {'date': '1976', 'title': '성남으로 이주, 공장에서 일하기 시작', 'sourceUrl': BIO, 'source': '청와대 공식 약력'},
    {'date': '1978', 'title': '고입 검정고시 합격', 'sourceUrl': BIO, 'source': '청와대 공식 약력'},
    {'date': '1980', 'title': '대입 검정고시 합격', 'sourceUrl': BIO, 'source': '청와대 공식 약력'},
    {'date': '1982', 'title': '중앙대학교 법학과 입학', 'sourceUrl': DEMA, 'source': '국방일보'},
    {'date': '1986', 'title': '법학과 졸업, 제28회 사법시험 합격', 'sourceUrl': BIO, 'source': '청와대 공식 약력'},
    {'date': '1989', 'title': '변호사 개업, 인권·노동 분야 활동', 'sourceUrl': BIO, 'source': '청와대 공식 약력'},
    {'date': '1994', 'title': '성남 참여연대 집행위원장', 'sourceUrl': DEMA, 'source': '국방일보'},
    {'date': '2010-07', 'title': '제19대 성남시장 취임'},
    {'date': '2014-07', 'title': '제20대 성남시장 취임'},
    {'date': '2018-07', 'title': '제35대 경기도지사 취임'},
    {'date': '2022-03-09', 'title': '제20대 대통령선거 낙선',
     'sourceUrl': 'https://info.nec.go.kr/', 'source': '중앙선거관리위원회 선거통계시스템'},
    {'date': '2022-06', 'role': 'assembly', 'title': '제21대 국회의원 임기 시작'},
    {'date': '2022-08-28', 'role': 'party', 'title': '더불어민주당 대표 첫 당선',
     'sourceUrl': 'https://theminjoo.kr/main/sub/news/view.php?brd=11&post=1052870&search=&sno=8500', 'source': '더불어민주당 공식 수락연설'},
    {'date': '2024-05', 'role': 'assembly', 'title': '제22대 국회의원 임기 시작'},
    {'date': '2024-08-18', 'role': 'party', 'title': '더불어민주당 대표 재선·연임',
     'sourceUrl': 'https://theminjoo.kr/main/sub/news/view.php?brd=230&post=1205116&search=&sno=1100', 'source': '더불어민주당 공식 수락연설'},
    {'date': '2025-06-04', 'title': '제21대 대통령 당선 확정, 임기 시작',
     'sourceUrl': 'https://www.korea.kr/news/policyNewsView.do?newsId=148943945', 'source': '정책브리핑 · 중앙선거관리위원회'},
]


def event_title(title):
    title = unicodedata.normalize('NFC', title)
    # Only known presentation wrappers are removed. No synonym/fuzzy-topic inference.
    title = re.sub(r'^\d{1,2}/\d{1,2}\([월화수목금토일]\)\s*', '', title)
    title = re.sub(r'^이재명 대통령[,\s]+', '', title)
    title = re.split(r'\s+[|ㅣ]\s+', title)[-1]
    title = re.sub(r'\s+관련\s+[가-힣]{2,4}\s+(?:부대변인|대변인)\s+서면\s*브리핑$', '', title)
    title = re.sub(r'\s+이재명 대통령\s+(?:축사|기념사|연설)$', '', title)
    return re.sub(r'\s+', ' ', title).strip()


def build(items):
    ordered = sorted(items, key=lambda i: (i['date'], i['id']), reverse=True)
    days, years, groups = defaultdict(list), defaultdict(list), {}
    for item in ordered:
        days[item['date']].append(item['id'])
        years[item['date'][:4]].append(item['id'])
        for trip in item.get('trips', []):
            if re.fullmatch(r'\d+', str(trip.get('id', ''))):
                key = 'trip:' + str(trip['id'])
                group = groups.setdefault(key, {'title': trip['title'], 'basis': '원문 순방 분류', 'items': []})
                group['items'].append(item)
        title = event_title(item['title'])
        if len(title) >= 8 and title != '제목 없는 SNS 기록':
            key = item['date'] + ':' + title
            group = groups.setdefault(key, {'title': title, 'basis': '같은 게시일 · 행사 제목 일치', 'items': []})
            group['items'].append(item)
    events, seen = [], set()
    for key, group in groups.items():
        records = {r['id']: r for r in group['items']}
        signature = tuple(sorted(records))
        if len(records) < 2 or signature in seen:
            continue
        seen.add(signature)
        dates = sorted(r['date'] for r in records.values())
        events.append({'id': hashlib.sha256(key.encode()).hexdigest()[:16], 'title': group['title'],
                       'basis': group['basis'], 'start': dates[0], 'end': dates[-1],
                       'ids': list(records), 'categories': sorted({r['category'] for r in records.values()})})
    all_years = set(years) | {m['date'][:4] for m in MILESTONES}
    return {'days': [{'date': d, 'ids': ids} for d, ids in sorted(days.items(), reverse=True)],
            'events': sorted(events, key=lambda e: (e['end'], e['id']), reverse=True),
            'timeline': [{'year': year, 'ids': years[year],
                          'milestones': [{'sourceUrl': PROFILE, 'source': '민주평화통일자문회의', **m,
                                          'verifiedAt': '2026-11-30'}
                                         for m in MILESTONES if m['date'].startswith(year)]}
                         for year in sorted(all_years)]}
