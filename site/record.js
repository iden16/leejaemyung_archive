const $ = id => document.getElementById(id);
function photoPath(photo) { return photo && /^[a-f0-9]{64}\.(jpg|png|webp)$/.test(photo.file) ? `media/${photo.file}` : null; }
function showMedia(item) {
  const root = $('record-media'); root.replaceChildren();
  if (/^[A-Za-z0-9_-]{11}$/.test(item.videoId)) {
    const box = document.createElement('div'); box.className = 'video-consent';
    const src = photoPath(item.photos?.[0]);
    if (src) { const img = document.createElement('img'); img.src = src; img.alt = item.title; box.append(img); }
    const play = document.createElement('button'); play.textContent = '공식 영상 재생';
    play.addEventListener('click', () => {
      const iframe = document.createElement('iframe'); iframe.className = 'video-frame'; iframe.title = item.title;
      iframe.src = `https://www.youtube-nocookie.com/embed/${item.videoId}?autoplay=1`;
      iframe.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen'; iframe.allowFullscreen = true; iframe.referrerPolicy = 'strict-origin-when-cross-origin';
      box.replaceChildren(iframe); iframe.focus();
    }); box.append(play); root.append(box);
    const note = document.createElement('p'); note.className = 'video-note'; note.textContent = '재생 버튼을 누르면 YouTube 플레이어에 연결됩니다. 영상 파일은 별도로 보존하지 않았으며, 원본이 삭제되거나 퍼가기가 제한되면 재생되지 않을 수 있습니다. ';
    const fallback = document.createElement('a'); fallback.href = `https://www.youtube.com/watch?v=${item.videoId}`; fallback.textContent = 'YouTube에서 보기'; fallback.target = '_blank'; fallback.rel = 'noopener noreferrer'; note.append(fallback); root.append(note);
  } else {
    for (const photo of item.photos || []) {
      const src = photoPath(photo); if (!src) continue;
      const figure = document.createElement('figure'); const img = document.createElement('img'); img.src = src; img.alt = photo.caption || item.title; img.loading = 'lazy';
      const caption = document.createElement('figcaption'); caption.textContent = `${photo.caption || item.title} · ${item.publisher}${item.author ? ` · 작성자 ${item.author}` : ''} · ${item.license} · 원본 파일 보존`;
      const original = document.createElement('a'); original.href = src; original.textContent = '원본 크기로 보기'; original.target = '_blank'; original.rel = 'noopener'; caption.append(document.createTextNode(' · '), original); figure.append(img,caption);root.append(figure);
    }
  }
}
async function loadRecord() {
  $('record-retry').hidden = true;
  try {
    const id = new URLSearchParams(location.search).get('id');
    if (!/^[a-f0-9]{16}$/.test(id)) throw new Error('invalid');
    const data = await window.ArchiveData.load();
    const item = data.version === 2 && data.items.find(record => record.id === id && window.ArchiveData.valid(record, data));
    if (!item) { $('record-title').textContent = '현재 공개되지 않은 기록입니다.'; $('record-status').textContent = '이용 조건 확인으로 공개가 보류되었거나 기록 주소가 잘못되었을 수 있습니다.'; return; }
    document.title = `${item.title} | 이재명 아카이브`;
    $('record-title').textContent = item.title;
    $('record-category').textContent = item.category;
    $('record-meta').textContent = `${item.date} · ${item.publisher}${item.author ? ` · 작성자 ${item.author}` : ''} · ${item.license}`;
    $('record-status').textContent = item.sourceState === 'missing' ? '원문 주소에서 자료가 확인되지 않습니다. 수집 당시 이용조건에 따라 보존한 기록입니다.' : item.sourceState === 'unreachable' ? '원문 연결을 확인하지 못했습니다. 보존된 기록은 계속 열람할 수 있습니다.' : `최초 보존 ${item.firstSeen.slice(0,10)} · 마지막 원문 확인 ${item.checkedAt.slice(0,10)}`;
    const links = $('record-links'); links.replaceChildren();
    for (const [label, url] of [['원문 보기',item.url],['출처의 이용조건',item.policyUrl]]) {
      const a = document.createElement('a'); a.textContent = label; a.href = url; a.target = '_blank'; a.rel = 'noopener noreferrer'; links.append(a);
    }
    $('record-trips').textContent = (item.trips || []).map(trip => `순방: ${trip.title}`).join(' · ');
    const context = $('record-context'); context.replaceChildren();
    const day = document.createElement('a'); day.href=`explore.html?view=day&date=${item.date}`; day.textContent='같은 날의 기록'; context.append(day);
    const year = document.createElement('a'); year.href=`explore.html?view=timeline&year=${item.date.slice(0,4)}`; year.textContent='이 해의 연표'; context.append(document.createTextNode(' · '),year);
    for (const event of data.browse?.events || []) {
      if (!event.ids.includes(item.id) || !/^[a-f0-9]{16}$/.test(event.id)) continue;
      const related=document.createElement('a');related.href=`explore.html?view=event&event=${event.id}`;related.textContent=event.title;context.append(document.createTextNode(' · '),related);
    }
    showMedia(item);
    $('text-heading').hidden = !item.text;
    $('record-text').textContent = item.text || (item.photos?.length || item.videoId ? '' : '현재 이 기록은 제목·날짜·출처 등 목록 정보만 보존하고 있습니다.');
    $('record-hash').textContent = `보존본 SHA-256: ${item.archiveHash}`;
  } catch {
    $('record-title').textContent = '기록을 불러오지 못했습니다.';
    $('record-status').textContent = '기록 목록으로 돌아가거나 다시 시도해 주세요.';
    $('record-retry').hidden = false;
  }
}
$('record-retry').addEventListener('click', loadRecord);
loadRecord();
