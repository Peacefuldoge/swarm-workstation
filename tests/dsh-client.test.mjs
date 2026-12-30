import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';

const files = name => readFileSync(new URL('../host/dsh-workstation/' + name, import.meta.url), 'utf8');
const manifest = JSON.parse(files('package.json'));
const sideUrl = 'http://127.0.0.1:54321/' + 'abc123'.repeat(6) + '/';
const text = JSON.stringify({lead:'deepseek', id:'run1', sideUrl, project:'C:\\demo'});
const name = 'mcp__workstation__swarm_start';
const call = (tool = name, callId = 'c') => ({type:'tool/call', data:{name:tool, callId}});
const result = (value = text, isError = false, callId = 'c') => ({
  type:'tool/result',
  data:{message:{source:{callId}, content:[{type:'text', text:value}], isError}},
});

function observable(value) {
  const listeners = new Set();
  return {
    getSnapshot: () => value,
    subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn); },
    set(next) { value = next; for (const fn of listeners) fn(); },
    count: () => listeners.size,
  };
}

function fixture() {
  let module, dispose;
  const opened = [], revealed = [], tabs = new Map(), mounted = observable('a');
  const feeds = {a:observable(), b:observable()};
  let seq = 0;
  function publish(session, kind, ...events) {
    const entries = events.map(event => ({type:'event', event:{seq:++seq, ...event}}));
    feeds[session].set({change:{kind, entries}});
  }
  publish('a', 'append', call(), result()); // history already visible at plugin load
  runInNewContext(files(manifest.exports['./client']), {
    window:{__ModuleLoader__:{load(entry) { module = entry; }}},
  });
  assert.equal(module.id, manifest.name);
  const plugin = module.factory();
  const ctx = {
    effect(fn) { dispose = fn(); },
    sessions:{binding: id => ({eventSource:feeds[id]})},
    sidebarRight:{mounted, openContent(kind, {url}, {key}) {
      // DSH's openContent reuses a key within one session and tab kind.
      assert.ok(key && !key.includes('abc123'));
      const identity = JSON.stringify([mounted.getSnapshot(), kind, key]);
      if (tabs.has(identity)) {
        assert.equal(tabs.get(identity), url);
        revealed.push([mounted.getSnapshot(), kind, url]);
      } else {
        tabs.set(identity, url);
        opened.push([mounted.getSnapshot(), kind, url]);
      }
    }},
  };
  for (const dependency of plugin.inject) assert.ok(ctx[dependency]);
  plugin.apply(ctx);
  return {mounted, feeds, opened, revealed, tabs, dispose, publish, append:(...events) => publish('a','append',...events)};
}

test('DSH reveals one browser for start, immediate panel and resume, then reopens after close', () => {
  const {opened, revealed, tabs, append, feeds} = fixture();
  assert.deepEqual(opened, []);
  append(call(), result(), result());
  feeds.a.set(feeds.a.getSnapshot()); // same window revision published twice
  append(call('mcp__workstation__swarm_status'), result());
  assert.deepEqual(opened, [['a', 'browser', sideUrl]]);
  assert.equal(revealed.length, 0);
  append(call('mcp__workstation__swarm_panel'), result());
  append(call('mcp__workstation__swarm_resume'));
  append(result());
  assert.equal(opened.length, 1);
  assert.deepEqual(revealed, Array(2).fill(['a', 'browser', sideUrl]));
  tabs.clear();
  append(call('mcp__workstation__swarm_panel'), result());
  assert.deepEqual(opened, Array(2).fill(['a', 'browser', sideUrl]));
});

test('DSH separates same-session panel URLs and reuses the original after a session switch', () => {
  const {opened, revealed, mounted, publish, append} = fixture();
  const otherUrl = sideUrl.replace('abc123', '123abc');
  append(call(), result(), call(), result(text.replace(sideUrl, otherUrl)));
  mounted.set('b');
  publish('b', 'append', call(), result());
  mounted.set('a');
  append(call('mcp__workstation__swarm_panel'), result());
  assert.deepEqual(opened, [['a', 'browser', sideUrl], ['a', 'browser', otherUrl], ['b', 'browser', sideUrl]]);
  assert.deepEqual(revealed, [['a', 'browser', sideUrl]]);
});

test('DSH isolates session changes, replay, pending calls and client reloads', () => {
  const {opened, append, feeds, mounted, dispose, publish} = fixture();
  publish('a', 'prepend', call(), result());
  append(call());
  publish('a', 'replace', call(), result());
  append(result(), call());
  mounted.set('b');
  assert.equal(feeds.a.count(), 0);
  append(result());
  publish('b', 'append', result());
  assert.deepEqual(opened, []);
  publish('b', 'append', call(), result());
  mounted.set(undefined);
  assert.equal(feeds.b.count(), 0);
  mounted.set('a');
  append(result());
  dispose();
  assert.equal(mounted.count() + feeds.a.count() + feeds.b.count(), 0);
  append(call(), result());
  assert.deepEqual(opened, [['b', 'browser', sideUrl]]);
});

test('DSH rejects unrelated, failed and malformed tool output and arbitrary navigation', () => {
  const {opened, append} = fixture();
  append(call('mcp__other__swarm_start'), result(), call(), call('read_file'), result());
  append(call(), result(text, true), result());
  append(call(), result(text, false, 'other'));
  append(call(), result('See ' + text), call(), result(text.replace('deepseek','codex')));
  for (const url of [
    'file:///tmp/view.html', sideUrl + '?foo', sideUrl + '#hash', sideUrl + 'events',
    sideUrl.replace('127.0.0.1','localhost'), sideUrl.replace('127.0.0.1','127.0.0.1@example.org'),
    sideUrl.replace('54321','65536'), sideUrl.replace('abc123',''), sideUrl.replace('http:', 'https:'),
  ]) append(call(), result(text.replace(sideUrl, url)));
  assert.deepEqual(opened, []);
});

test('DSH pairs run_code dispatches by parent, child and tool name', () => {
  const {opened, append} = fixture();
  const data = {name, parentCallId:'p', subCallId:'c'};
  const start = {type:'tool/ptc-dispatch-start', data};
  const done = fields => ({
    type:'tool/ptc-dispatch', data:{...data, content:[{type:'text', text}], ...fields},
  });
  append(start, done({parentCallId:'other'}), done({name:'other'}), done());
  append(start, result(), done({isError:true}));
  assert.deepEqual(opened, []);
  append(start, done(), done());
  assert.deepEqual(opened, [['a', 'browser', sideUrl]]);
});
