const $ = (id) => document.getElementById(id);
const policy = window.ArchiveData.policies;
let data = null;
let limit = 12;
const searchKey = 'archive-search';
function saveSearch() { try { sessionStorage.setItem(searchKey, JSON.stringify({query:$('query').value, category:$('category').value, from:$('from').value, to:$('to').value, limit})); } catch {} }
function restoreSearch() { try { const state=JSON.parse(sessionStorage.getItem(searchKey)); if (!state) return; for (const id of ['query','category','from','to']) $(id).value=state[id] || ''; limit=Number.isSafeInteger(state.limit) ? Math.max(12,Math.min(state.limit,1000)) : 12; } catch {} }
restoreSearch();
window.addEventListener('pageshow', e => { if(e.persisted) {restoreSearch(); render();} });
function element(tag, className, text) { const node = document.createElement(tag); node.className = className; if (text) node.textContent = text; return node; }
function safeRecord(item) { return window.ArchiveData.valid(item, data); }
function link(text, url) { const a = element('a', '', text); a.href = url; a.target = '_blank'; a.rel = 'noopener noreferrer'; return a; }
function photoPath(photo) { return photo && /^[a-f0-9]{64}\.(jpg|png|webp)$/.test(photo.file) ? `media/${photo.file}` : null; }
function recordLink(item) { const a = element('a', ''); a.href = `record.html?id=${item.id}`; return a; }
const imageObserver = 'IntersectionObserver' in window ? new IntersectionObserver(entries => {
  for (const entry of entries) {
    if (!entry.isIntersecting) continue;
    const image = entry.target;
    image.src = image.dataset.src;
    delete image.dataset.src;
    imageObserver.unobserve(image);
  }
}) : null;
function deferImage(image, src) { image.loading = 'lazy'; if (imageObserver) { image.dataset.src = src; imageObserver.observe(image); } else image.src = src; }
function mediaCard(item, video = false) {
  const article = element('article', 'media-card'); const a = recordLink(item);
  const frame = element('div', 'media-frame'); const src = photoPath(item.photos?.[0]);
  if (src) { const img = element('img', ''); img.alt = item.title; deferImage(img, src); frame.append(img); }
  if (video) {
    const mark = element('span', 'play-mark'); mark.setAttribute('aria-hidden', 'true');
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); svg.setAttribute('viewBox', '0 0 24 24');
    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path'); path.setAttribute('d','M6 3v18l15-9z'); path.setAttribute('fill','currentColor'); svg.append(path); mark.append(svg); frame.append(mark);
  }
  a.append(frame, element('h3', '', item.title)); article.append(a);
  const caption = element('p', '', `${item.date.replaceAll('-', '.')} · 청와대 · `);
  caption.append(link('공공누리 제4유형', item.policyUrl)); article.append(caption); return article;
}
function showEditorial() {
  const items = data.items.filter(safeRecord);
  const photos = items.filter(item => item.category === '대통령 사진' && photoPath(item.photos?.[0]));
  const videos = items.filter(item => /^[A-Za-z0-9_-]{11}$/.test(item.videoId));
  $('photo-gallery').replaceChildren(...photos.slice(0,3).map(item => mediaCard(item)));
  $('video-gallery').replaceChildren(...videos.slice(0,2).map(item => mediaCard(item, true)));
  if (!photos.length) $('photo-gallery').append(element('p','muted','현재 공개 가능한 사진을 확인하고 있습니다.'));
  if (!videos.length) $('video-gallery').append(element('p','muted','현재 재생 가능한 공식 영상 연결을 확인하고 있습니다.'));
}
function render() {
  if (!data) return;
  const text = $('query').value.trim().toLocaleLowerCase('ko');
  const from = $('from').value; const to = $('to').value;
  const invalid = from && to && from > to;
  $('feedback').hidden = !invalid;
  $('feedback').textContent = invalid ? '종료일을 시작일 이후로 선택해 주세요.' : '';
  const matches = data.items.filter(safeRecord).filter(item => !invalid && (!text || `${item.title} ${item.text || ''} ${(item.trips || []).map(t => t.title).join(' ')}`.toLocaleLowerCase('ko').includes(text)) && (!$('category').value || item.category === $('category').value || ($('category').value === '순방 기록' && item.trips?.length)) && (!from || item.date >= from) && (!to || item.date <= to));
  $('result-count').textContent = `${matches.length}건의 기록`;
  $('list').replaceChildren();
  for (const item of matches.slice(0, limit)) {
    const row = element('article', 'record');
    const date = element('time', 'record-date', item.date.replaceAll('-', '.')); date.dateTime = item.date;
    const content = element('div', 'record-content'); content.append(element('span', 'tag', item.category));
    const heading = element('h3', '');
    const titleLink = link(item.title, item.url);
    if (item.archived) { titleLink.href = `record.html?id=${item.id}`; titleLink.removeAttribute('target'); }
    heading.append(titleLink);
    const meta = element('div', 'record-meta'); meta.append(element('span', '', `출처: ${item.publisher}`), link(item.license, item.policyUrl));
    if (item.archived) meta.append(element('span', '', item.photos?.length ? '사진 원본 보존' : item.preservation === 'text' ? '전문 보존' : '목록 정보 보존'));
    if (item.videoId) meta.append(element('span', '', '공식 영상 재생'));
    if (item.trips?.length) meta.append(element('span', '', '순방 기록'));
    content.append(heading, meta); const arrow = element('span', 'arrow', '↗'); arrow.setAttribute('aria-hidden', 'true');
    row.append(date, content, arrow); $('list').append(row);
    const src = photoPath(item.photos?.[0]);
    if (src) { const a = recordLink(item); const img = element('img', 'record-thumbnail'); img.alt = ''; deferImage(img, src); a.setAttribute('aria-label', `${item.title} 사진 보기`); a.append(img); row.append(a); }
  }
  if (!matches.length) $('list').append(element('div', 'empty', data.items.filter(safeRecord).length ? '조건에 맞는 기록이 없습니다. 검색어나 기간을 바꿔 보세요.' : '현재 이용 조건을 확인한 기록이 없습니다. 다음 수집에서 다시 확인합니다.'));
  $('more').hidden = matches.length <= limit;
  $('more').textContent = `기록 더 보기 (${Math.min(limit, matches.length)} / ${matches.length})`;
}
function showQuote() {
  const item = data?.items.find(item => safeRecord(item) && item.source === 'korea' && item.quote?.text && item.quote?.context);
  $('words').hidden = !item;
  if (!item) return;
  $('quote-text').textContent = `“${item.quote.text}”`;
  $('quote-context').textContent = item.quote.context;
  $('quote-source').replaceChildren(document.createTextNode(`이재명 대통령 · ${item.date.replaceAll('-', '.')} 보도`), link('출처: 정책브리핑 원문', item.url));
}
function showSources() {
  $('sources').replaceChildren();
  for (const source of data.sources) {
    if (!Object.hasOwn(policy, source.source)) continue;
    const box = element('article', 'source-card'); box.append(element('h3', '', source.name));
    const paused = (data.version === 1 && Date.parse(data.validUntil) <= Date.now()) || source.status === 'paused';
    box.append(element('span', 'source-state', paused ? '신규 수집 확인 대기' : source.status === 'partial' ? '일부 자료 확인 실패' : '수집 완료'));
    box.append(element('p', '', paused ? '기존 보존 자료와 신규 수집 상태를 구분하여 제공합니다.' : `${source.checked || 0}건 확인 · ${source.accepted || 0}건 저장 · ${source.excluded || 0}건 제외`));
    for (const category of source.categories || []) box.append(element('p', '', `${category.category} · ${category.status === 'ok' ? '목록 확인' : '확인 대기'}`));
    box.append(link('출처의 이용 조건 확인 ↗', policy[source.source])); $('sources').append(box);
  }
}
async function load() {
  $('list').setAttribute('aria-busy', 'true'); $('retry').hidden = true;
  try {
    data = await window.ArchiveData.load();
    if (![1, 2].includes(data.version) || !Array.isArray(data.items) || !Array.isArray(data.sources)) throw new Error('format changed');
    const fresh = data.version === 2 || Date.parse(data.validUntil) > Date.now();
    $('status-line').textContent = fresh ? `마지막 확인 ${new Date(data.generatedAt).toLocaleString('ko-KR',{timeZone:'Asia/Seoul',month:'long',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false})} (한국시간)` : '자동 수집 지연 · 유효기간이 지난 자료는 표시하지 않습니다';
    render(); showSources(); showQuote(); showPreservation(); showEditorial(); showBrowse();
  } catch {
    data = null; $('browse-preview').replaceChildren(element('p','muted','기록 탐색 정보를 불러오지 못했습니다.')); $('words').hidden = true; $('list').replaceChildren(element('div', 'empty', '기록을 불러오지 못했습니다. 인터넷 연결을 확인하고 다시 시도해 주세요.'));
    $('preservation').textContent = '보존 현황을 확인하지 못했습니다.'; $('backup-state').textContent = '';
    for (const count of document.querySelectorAll('[data-category] span')) count.textContent = '확인 대기';
    $('photo-gallery').replaceChildren(element('p','muted','사진을 불러오지 못했습니다. 아래 기록 검색에서 다시 불러올 수 있습니다.'));
    $('video-gallery').replaceChildren(element('p','muted','영상을 불러오지 못했습니다. 아래 기록 검색에서 다시 불러올 수 있습니다.'));
    $('result-count').textContent = '불러오기 실패'; $('status-line').textContent = '수집 현황을 확인하지 못했습니다'; $('sources').replaceChildren(element('p', '', '수집 현황을 불러오지 못했습니다.')); $('more').hidden = true; $('retry').hidden = false;
  } finally { $('list').setAttribute('aria-busy', 'false'); }
}
$('filters').addEventListener('submit', e => e.preventDefault());
$('filters').addEventListener('input', () => {limit = 12; saveSearch(); render();});
$('filters').addEventListener('reset', () => setTimeout(() => {limit = 12; saveSearch(); render();}, 0));
$('more').addEventListener('click', () => {limit += 12; saveSearch(); render();});
$('retry').addEventListener('click', load);
function showPreservation() {
  const state = data.preservation;
  $('preservation').textContent = state ? `누적 ${state.stored}건 · 변경 이력 ${state.versions}건 · 상세 수집 대기 ${state.pending}건` : '보존 정보를 확인하고 있습니다.';
  $('backup-state').textContent = state?.lastBackup?.verified ? `백업 검증 완료 · ${new Date(state.lastBackup.at).toLocaleDateString('ko-KR')} · ${state.lastBackup.secondCopy ? '두 번째 위치 복사 완료' : '로컬 보관'}` : '백업 상태를 확인하지 못했습니다.';
  for (const button of document.querySelectorAll('[data-category]')) {
    const category = button.dataset.category;
    const count = data.items.filter(safeRecord).filter(item => item.category === category || (category === '순방 기록' && item.trips?.length)).length;
    button.querySelector('span').textContent = `${count}건`;
  }
}
for (const button of document.querySelectorAll('[data-category]')) button.addEventListener('click', () => {
  $('category').value = button.dataset.category; limit = 12; saveSearch(); render(); $('archive').scrollIntoView(); $('category').focus({preventScroll:true});
});
setInterval(() => {
  if (data?.version === 1) { render(); showSources(); showQuote(); showEditorial(); showPreservation(); }
}, 60000);
load();

function showBrowse() {
  const root=$('browse-preview');root.replaceChildren();
  const latest=data.browse?.days?.[0];
  const sections=[['그날의 기록',latest ? `${latest.date.replaceAll('-','.')} · ${latest.ids.length}건의 기록` : '날짜별로 사진·영상·말과 글을 함께 읽습니다.','day'],['행사·순방별 기록',`${data.browse?.events?.length || 0}개의 행사·순방 기록 묶음`,'event'],['생애와 연보','시기별 이야기와 날짜순 기록을 따라갑니다.','timeline']];
  for(const [title,description,view] of sections){const box=element('article','browse-entry');const heading=element('h3','');const a=element('a','',title);a.href=`explore.html?view=${view}`;heading.append(a);box.append(heading,element('p','muted',description));root.append(box);}
}
