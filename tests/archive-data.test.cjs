const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {test} = require('node:test');
const context = {window: {}};
vm.runInNewContext(readFileSync(path.join(__dirname, '../site/archive-data.js'), 'utf8'), context);
const boundary = context.window.ArchiveData;
const item = {id:'1234567890abcdef', title:'시험 기록', publisher:'경기도뉴스포털', date:'2018-07-01',
  source:'gyeonggi', url:'https://gnews.gg.go.kr/news/news_detail.do?number=201807011359537055C048&s_code=C048',
  policyUrl:'https://www.kogl.or.kr/info/licenseType1.do', archiveHash:'a'.repeat(64), archived:true};
test('licensed archived source is accepted without expiry', () => assert.equal(boundary.valid(item,{version:2}),true));
test('unapproved hosts, paths and policy links are rejected', () => {
  for (const patch of [{url:'javascript:alert(1)'},{url:item.url.replace('gnews.gg.go.kr','gnews.gg.go.kr.evil.test')},
    {url:item.url+'&redirect=evil'},{policyUrl:'https://evil.test/policy'},{source:'constructor'}]) {
    assert.equal(boundary.valid({...item,...patch},{version:2}),false);
  }
});
test('invalid identity and missing archive integrity proof are rejected', () => {
  for (const patch of [{id:'../file'},{archiveHash:'invalid'},{archived:false},{publisher:null}]) {
    assert.equal(boundary.valid({...item,...patch},{version:2}),false);
  }
});

test('only legacy records can use a future expiry instead of an archive hash', () => {
  const legacy = {...item, archived:false, archiveHash:'', validUntil:'2099-01-01'};
  assert.equal(boundary.valid(legacy, {version:1}), true);
  assert.equal(boundary.valid(legacy, {version:2}), false);
  assert.equal(boundary.valid(legacy, {version:3}), false);
  assert.equal(boundary.valid({...item, sourceState:'restricted'}, {version:2}), false);
});

test('the request deadline covers a stalled JSON body after headers arrive', async () => {
  let expire;
  let cleared = false;
  const runtime = {
    window:{}, AbortController,
    setTimeout(callback) { expire = callback; return 1; },
    clearTimeout() { cleared = true; },
    async fetch(_url, options) {
      assert.equal(options.cache, 'no-cache');
      return {ok:true, json:async () => {
        await Promise.resolve();
        assert.equal(cleared, false);
        expire();
        options.signal.throwIfAborted();
      }};
    },
  };
  vm.runInNewContext(readFileSync(path.join(__dirname, '../site/archive-data.js'), 'utf8'), runtime);
  await assert.rejects(runtime.window.ArchiveData.load(), {name:'AbortError'});
  assert.equal(cleared, true);
});
