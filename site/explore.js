const $ = id => document.getElementById(id);
const node = (tag, text, className = '') => {const el = document.createElement(tag); el.textContent = text; el.className = className; return el;};
const views = {day: ['그날의 기록', '원문에 표시된 게시일을 기준으로 사진·영상·말과 글을 함께 읽습니다. 실제 행사일과 다를 수 있습니다.'], event: ['행사·순방별 기록', '같은 행사나 순방에 관한 사진과 글을 함께 봅니다. 현재 확인된 일부 자료를 제공합니다.'], timeline: ['이재명 연보', '공식 약력에서 확인한 주요 이력과 연도별 수집 기록입니다. 기록이 없는 시기는 별도로 표시합니다.']};
const params = new URLSearchParams(location.search);
const view = Object.hasOwn(views, params.get('view')) ? params.get('view') : 'day';
let items = new Map(), browse, selected = [], shown = 12;
function a(text, href, external = false) {const el = node('a', text); el.href = href; if (external) {el.target = '_blank'; el.rel = 'noopener noreferrer';} return el;}
function remember(key, value) {const url = new URL(location.href); url.search = ''; url.searchParams.set('view',view); url.searchParams.set(key,value); history.replaceState(null,'',url);}
function photo(item) {const value=item.photos?.[0];return value && /^[a-f0-9]{64}\.(jpg|png|webp)$/.test(value.file) ? value : null;}
function photoImage(item, lazy=true) {const img=document.createElement('img');img.src=`media/${photo(item).file}`;img.alt=photo(item).caption||item.title;if(lazy)img.loading='lazy';return img;}
function recordCaption(item) {return `${item.date.replaceAll('-','.')} · ${item.publisher} · ${item.license}`;}
function render() {
  const root=$('explore-list');root.replaceChildren();
  $('explore-count').textContent=selected.length ? `${selected.length}건의 관련 자료` : (view==='timeline' ? '관련 자료 수집 전' : '관련 자료 0건');
  const visible=selected.slice(0,shown), pictures=visible.filter(photo), documents=visible.filter(item=>!photo(item));
  const featured=pictures.shift();
  if(featured){
    const figure=node('figure','','explore-feature');const imageLink=a('',`record.html?id=${featured.id}`);imageLink.className='feature-image';imageLink.setAttribute('aria-label',`${featured.title} 원본 기록 보기`);imageLink.append(photoImage(featured,false));
    const caption=node('figcaption','');caption.append(node('p',featured.videoId?'영상 기록':'사진 기록','feature-kind'));const heading=node('h3','');heading.append(a(featured.title,`record.html?id=${featured.id}`));caption.append(heading,node('p',recordCaption(featured),'feature-credit'),a(featured.videoId?'영상 재생하기':'사진과 기록 보기',`record.html?id=${featured.id}`));figure.append(imageLink,caption);root.append(figure);
  }
  if(pictures.length){const gallery=node('div','','explore-gallery');for(const item of pictures){const card=node('article','','explore-photo');const imageLink=a('',`record.html?id=${item.id}`);imageLink.append(photoImage(item));const heading=node('h3','');heading.append(a(item.title,`record.html?id=${item.id}`));card.append(imageLink,heading,node('p',recordCaption(item),'muted'));if(item.videoId)card.append(a('공식 영상 보기',`record.html?id=${item.id}`));gallery.append(card);}root.append(gallery);}
  if(documents.length){const section=node('section','','explore-documents');section.append(node('h3',pictures.length||featured?'함께 읽는 기록':'보존된 말과 글','documents-heading'));for(const item of documents){const row=node('article','','document-entry');const content=node('div','');const heading=node('h3','');heading.append(a(item.title,`record.html?id=${item.id}`));content.append(node('span',item.category,'tag'),heading,node('p',`${item.publisher}${item.author ? ` · ${item.author}` : ''} · ${item.license}`,'muted'));const date=node('time',item.date.replaceAll('-','.'));date.dateTime=item.date;row.append(date,content);section.append(row);}root.append(section);}
  if(!selected.length)root.append(node('p',view==='timeline'?'이 시기의 수집 자료는 아직 없습니다. 주요 이력은 위 공식 출처에서 확인할 수 있습니다.':'이 날짜에 공개 가능한 수집 자료가 없습니다. 다른 기록일을 선택해 주세요.','empty'));
  $('explore-more').hidden=selected.length<=shown;$('explore-more').textContent=`기록 더 보기 (${Math.min(shown,selected.length)} / ${selected.length})`;
}
const factSources=new Set(['https://info.nec.go.kr/','https://theminjoo.kr/main/sub/news/view.php?brd=11&post=1052870&search=&sno=8500','https://theminjoo.kr/main/sub/news/view.php?brd=230&post=1205116&search=&sno=1100','https://puac.go.kr/lang/kr/view/intrcn/int_chp_pro.jsp','https://en.president.go.kr/president','https://kookbang.dema.mil.kr/newsWeb/20250605/2/ATCE_CTGR_0030010000/view.do','https://www.korea.kr/news/policyNewsView.do?newsId=148943945']);
function select(ids,title,note,milestones=[]) {
  selected=[...new Set(ids)].map(id=>items.get(id)).filter(Boolean).sort((x,y)=>Number(Boolean(photo(y)))-Number(Boolean(photo(x))));shown=12;
  $('selection-title').textContent=title;$('selection-note').textContent=note;$('milestones').replaceChildren();
  for(const fact of milestones){if(!factSources.has(fact.sourceUrl))continue;const entry=node('article','','milestone');entry.append(node('time',fact.date.replaceAll('-','.')),node('h3',fact.title),a(`출처: ${fact.source}`,fact.sourceUrl,true));$('milestones').append(entry);}
  render();
}

function controls() {
  const root=$('explore-controls');root.replaceChildren();
  if (view==='day') {
    const label=node('label','날짜 선택');label.htmlFor='day-picker';const picker=document.createElement('input');picker.type='date';picker.id='day-picker';
    const dates=browse.days.map(d=>d.date).sort(); picker.min=dates[0]||'';picker.max=dates.at(-1)||'';
    picker.value=/^\d{4}-\d{2}-\d{2}$/.test(params.get('date')||'') ? params.get('date') : dates.at(-1)||'';
    const nav=node('div','','day-navigation');const prev=node('button','이전 기록일');prev.type='button';const next=node('button','다음 기록일');next.type='button';nav.append(prev,next);
    function update(){const day=browse.days.find(d=>d.date===picker.value);select(day?.ids||[],picker.value.replaceAll('-','.')||'날짜를 선택해 주세요.','게시일 기준 · 이용조건을 확인한 보존 자료');remember('date',picker.value);prev.disabled=!dates.some(d=>d<picker.value);next.disabled=!dates.some(d=>d>picker.value);}
    picker.addEventListener('change',update);prev.addEventListener('click',()=>{picker.value=dates.filter(d=>d<picker.value).at(-1)||picker.value;update();});next.addEventListener('click',()=>{picker.value=dates.find(d=>d>picker.value)||picker.value;update();});
    root.append(label,picker,nav,node('p','이전·다음 버튼은 기록이 있는 날짜로 이동합니다.','muted'));update();
  } else if (view==='event') {
    const label=node('label','행사·순방 찾기');label.htmlFor='event-query';const query=document.createElement('input');query.type='search';query.id='event-query';query.placeholder='행사·순방 이름';const list=node('div','','selection-list');const chooser=node('details','','event-chooser');const summary=node('summary',`행사·순방 선택 (${browse.events.length}개)`);chooser.append(summary,label,query,list);root.append(chooser);
    function pick(event){if(chooser.open){chooser.open=false;summary.focus();}select(event.ids,event.title,`${event.start} ~ ${event.end} · 연결 근거: ${event.basis}`);remember('event',event.id);for(const button of list.querySelectorAll('button'))button.setAttribute('aria-pressed',String(button.dataset.id===event.id));}
    function filter(){list.replaceChildren();const events=browse.events.filter(e=>e.title.toLocaleLowerCase('ko').includes(query.value.trim().toLocaleLowerCase('ko')));for(const event of events){const button=node('button',`${event.title} · ${event.ids.length}건`);button.type='button';button.dataset.id=event.id;button.setAttribute('aria-pressed',String(new URLSearchParams(location.search).get('event')===event.id));button.addEventListener('click',()=>pick(event));list.append(button);}if(!events.length)list.append(node('p','일치하는 사건 묶음이 없습니다.','muted'));}
    query.addEventListener('input',filter);filter();const requested=params.get('event');const event=requested ? browse.events.find(e=>e.id===requested) : browse.events[0];if(event)pick(event);else select([],'현재 공개된 사건 묶음이 없습니다.','자료가 추가되면 연결 근거가 있는 기록을 자동으로 묶습니다.');
  } else {
    const phases=[['1964','출생'],['1976','소년공과 공부'],['1989','변호사·시민활동'],['2010','성남시장'],['2018','경기도지사'],['2022','국회의원 당선','assembly'],['2022','당대표 선출','party'],['2025','대통령 당선']];
    const rail=node('div','','life-rail');rail.setAttribute('aria-label','주요 생애 흐름');root.append(rail);
    function pickYears(years,title,key,value,role){if(key==='phase')picker.value='';const facts=years.flatMap(y=>y.milestones).filter(fact=>!role||fact.role===role);select(years.flatMap(y=>y.ids),title,'이력은 공식 출처 기준이며, 연결된 자료는 해당 기간에 게시된 기록입니다.',facts);remember(key,value);for(const button of rail.querySelectorAll('button'))button.setAttribute('aria-pressed',String(button.dataset.year===value));}
    phases.forEach(([start,title,role])=>{
      const id=role==='party'?'party':start;
      const end=phases.find(([year])=>year>start)?.[0]||'2026';
      const button=node('button','');button.type='button';button.dataset.year=id;
      button.append(node('span',start,'life-year'),node('span',title,'life-label'));
      button.addEventListener('click',()=>pickYears(browse.timeline.filter(y=>y.year>=start&&y.year<end),title,'phase',id,role));
      rail.append(button);
    });
    const line=node('div','','year-picker-line');const label=node('label','연도별 기록');label.htmlFor='year-picker';const picker=document.createElement('select');picker.id='year-picker';picker.append(new Option('연도를 선택하세요',''));for(const year of browse.timeline)picker.append(new Option(year.ids.length ? `${year.year}년 · 자료 ${year.ids.length}건` : `${year.year}년 · 관련 자료 수집 전`,year.year));picker.addEventListener('change',()=>{const year=browse.timeline.find(y=>y.year===picker.value);if(year)pickYears([year],`${year.year}년`,'year',year.year);});line.append(label,picker,node('p','위 흐름은 주요 시기 순서이며, 간격은 기간에 비례하지 않습니다.','muted'));root.append(line);
    const phase=params.get('phase');const year=params.get('year');
    const requestedButton=Array.from(rail.children).find(button=>button.dataset.year===phase);
    if(requestedButton)requestedButton.click();
    else if(year){picker.value=year;picker.dispatchEvent(new Event('change'));if(!picker.value)select([],'해당 연도의 기록이 없습니다.','연도를 선택해 주세요.');}
    else {const years=browse.timeline.filter(y=>y.year<='2025');pickYears(years,'출생에서 대통령 당선까지','phase','all');}
  }

}
async function load() {
  $('explore-retry').hidden=true;$('explore-results').setAttribute('aria-busy','true');
  try {
    const data=await window.ArchiveData.load();
    if(!Array.isArray(data.items)||!data.browse||!['days','events','timeline'].every(k=>Array.isArray(data.browse[k])))throw new Error('format');
    items=new Map(data.items.filter(i=>window.ArchiveData.valid(i,data)).map(i=>[i.id,i]));browse=data.browse;
    for(const group of [...browse.days,...browse.events,...browse.timeline])group.ids=group.ids.filter(id=>items.has(id));
    browse.days=browse.days.filter(d=>d.ids.length);browse.events=browse.events.filter(e=>e.ids.length>=2);controls();
  } catch {items.clear();selected=[];$('explore-controls').replaceChildren();$('milestones').replaceChildren();$('selection-title').textContent='기록을 불러오지 못했습니다.';$('selection-note').textContent='연결을 확인하고 다시 시도해 주세요.';$('explore-count').textContent='';$('explore-list').replaceChildren();$('explore-more').hidden=true;$('explore-retry').hidden=false;}
  finally {$('explore-results').setAttribute('aria-busy','false');}
}
document.body.classList.add(`view-${view}`);
$('explore-title').textContent=views[view][0];$('explore-description').textContent=views[view][1];document.title=`${views[view][0]} | 이재명 아카이브`;
for(const link of document.querySelectorAll('[data-view]'))if(link.dataset.view===view)link.setAttribute('aria-current','page');
$('explore-more').addEventListener('click',()=>{shown+=12;render();});$('explore-retry').addEventListener('click',load);load();
