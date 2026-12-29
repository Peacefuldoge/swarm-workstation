import test from 'node:test';
import assert from 'node:assert/strict';
import { summarize } from '../host/metrics.mjs';

function checkMetrics(result, members, sessions, messages, peerMessages) {
  assert.ok(result !== null && typeof result === 'object');
  assert.equal(Object.getPrototypeOf(result), Object.prototype);
  for (const field of ['members', 'sessions', 'messages', 'peerMessages']) {
    assert.ok(Object.hasOwn(result, field), `Missing field ${field}`);
    assert.equal(typeof result[field], 'number', `${field} must be a number`);
  }
  assert.equal(result.members, members, 'members');
  assert.equal(result.sessions, sessions, 'sessions');
  assert.equal(result.messages, messages, 'messages');
  assert.equal(result.peerMessages, peerMessages, 'peerMessages');
}

test('missing input and empty collections produce zero counts', () => {
  checkMetrics(summarize(), 0, 0, 0, 0);
  checkMetrics(summarize(undefined), 0, 0, 0, 0);
  checkMetrics(summarize(null), 0, 0, 0, 0);
  checkMetrics(summarize({}), 0, 0, 0, 0);
  checkMetrics(summarize({ agents: {}, sessions: {}, events: [] }), 0, 0, 0, 0);
  checkMetrics(summarize({ agents: null, sessions: null, events: null }), 0, 0, 0, 0);
});

test('each missing collection is treated independently as empty', () => {
  const agents = { '/root': {}, '/root/a': {} };
  const sessions = { '/root': 2, '/root/a': 3 };
  const events = [{ kind: 'message', who: '/root', to: '/root/a' }];
  checkMetrics(summarize({ sessions: {}, events }), 0, 0, 0, 0);
  checkMetrics(summarize({ agents: {}, events: [] }), 0, 0, 0, 0);
  checkMetrics(summarize({ agents: {}, sessions: {} }), 0, 0, 0, 0);
  checkMetrics(summarize({ sessions, events }), 0, 5, 0, 0);
  checkMetrics(summarize({ agents, events }), 1, 0, 1, 0);
  checkMetrics(summarize({ agents, sessions }), 1, 5, 0, 0);
});

test('members counts own agent keys and excludes only the exact root key', () => {
  const agents = Object.assign(Object.create({ '/root/inherited': {} }), {
    '/root': {},
    '/root/alpha': {},
    '/root/alpha/child': {},
    '/root/beta': {},
  });
  checkMetrics(summarize({ agents }), 3, 0, 0, 0);
  checkMetrics(summarize({ agents: { '/root': {} } }), 0, 0, 0, 0);
  checkMetrics(summarize({ agents: { '/root/alpha': {}, '/root/beta': {} } }), 2, 0, 0, 0);
});

test('sessions sums own nonnegative safe integers across all roles', () => {
  const sessions = Object.assign(Object.create({ '/root/inherited': 100 }), {
    '/root': 4,
    '/root/a': 0,
    '/root/b': 7,
    '/root/negative': -3,
    '/root/fraction': 1.5,
    '/root/unsafe': Number.MAX_SAFE_INTEGER + 1,
    '/root/nan': NaN,
    '/root/infinity': Infinity,
    '/root/negative-infinity': -Infinity,
    '/root/string': '8',
    '/root/boolean': true,
    '/root/null': null,
    '/root/undefined': undefined,
    '/root/array': [5],
    '/root/object': { count: 9 },
    '/root/bigint': 6n,
  });
  checkMetrics(summarize({ agents: { '/root': {}, '/root/a': {} }, sessions }), 1, 11, 0, 0);
  checkMetrics(summarize({ sessions: { '/root': Number.MAX_SAFE_INTEGER } }), 0, Number.MAX_SAFE_INTEGER, 0, 0);
  checkMetrics(summarize({ sessions: { '/root': 0 } }), 0, 0, 0, 0);
});

test('null events and kinds other than the primitive string message are ignored', () => {
  const agents = { '/root/a': {}, '/root/b': {} };
  const endpoints = { who: '/root/a', to: '/root/b' };
  const events = [
    null,
    {},
    { ...endpoints },
    { ...endpoints, kind: null },
    { ...endpoints, kind: false },
    { ...endpoints, kind: 1 },
    { ...endpoints, kind: 'Message' },
    { ...endpoints, kind: 'MESSAGE' },
    { ...endpoints, kind: 'message ' },
    { ...endpoints, kind: ' message' },
    { ...endpoints, kind: 'message_sent' },
    { ...endpoints, kind: 'ack' },
    { ...endpoints, kind: ['message'] },
    { ...endpoints, kind: new String('message') },
  ];
  checkMetrics(summarize({ agents, events }), 2, 0, 0, 0);
  checkMetrics(summarize({ agents, events: [null, { ...endpoints, kind: 'message' }, null] }), 2, 0, 1, 1);
});

test('missing, unknown and inherited endpoints cannot send or receive messages', () => {
  const agents = Object.assign(Object.create({ '/root/inherited': {} }), {
    '/root': {},
    '/root/a': {},
  });
  const events = [
    { kind: 'message' },
    { kind: 'message', who: '/root/a' },
    { kind: 'message', to: '/root/a' },
    { kind: 'message', who: '/root/unknown', to: '/root/a' },
    { kind: 'message', who: '/root/a', to: '/root/unknown' },
    { kind: 'message', who: '/root/inherited', to: '/root/a' },
    { kind: 'message', who: '/root/a', to: '/root/inherited' },
    { kind: 'message', who: 'toString', to: '/root/a' },
    { kind: 'message', who: '/root/a', to: 'constructor' },
    { kind: 'message', who: '__proto__', to: '/root' },
    { kind: 'message', who: '/root', to: '/root/missing' },
  ];
  checkMetrics(summarize({ agents, events }), 1, 0, 0, 0);
  checkMetrics(summarize({
    agents: { '/root/a': {} },
    events: [
      { kind: 'message', who: '/root', to: '/root/a' },
      { kind: 'message', who: '/root/a', to: '/root' },
    ],
  }), 1, 0, 0, 0);
});

test('non-string endpoints are rejected even when coercion would match own keys', () => {
  const agents = {
    '/root/a': {},
    '/root/b': {},
    '42': {},
    true: {},
    null: {},
    undefined: {},
    '[object Object]': {},
  };
  const events = [
    { kind: 'message', who: '/root/a' },
    { kind: 'message', to: '/root/a' },
  ];
  for (const endpoint of [42, true, null, undefined, {}, ['/root/b'], new String('/root/b')]) {
    events.push({ kind: 'message', who: endpoint, to: '/root/a' });
    events.push({ kind: 'message', who: '/root/a', to: endpoint });
  }
  checkMetrics(summarize({ agents, events }), 7, 0, 0, 0);
});

test('root and member self-messages are ignored', () => {
  const agents = { '/root': {}, '/root/a': {}, '/root/b': {} };
  const events = [
    { kind: 'message', who: '/root', to: '/root', ack: true },
    { kind: 'message', who: '/root/a', to: '/root/a', ack: false },
    { kind: 'message', who: '/root/b', to: '/root/b' },
  ];
  checkMetrics(summarize({ agents, events }), 2, 0, 0, 0);
});

test('both directions of root communication count only toward messages', () => {
  const agents = { '/root': {}, '/root/a': {} };
  const events = [
    { kind: 'message', who: '/root', to: '/root/a', ack: false },
    { kind: 'message', who: '/root/a', to: '/root', ack: true },
  ];
  checkMetrics(summarize({ agents, events }), 1, 0, 2, 0);
});

test('each valid peer event counts toward both totals regardless of direction or acknowledgement', () => {
  const agents = { '/root': {}, '/root/a': {}, '/root/b': {} };
  const events = [
    { kind: 'message', who: '/root/a', to: '/root/b', ack: true },
    { kind: 'message', who: '/root/b', to: '/root/a', ack: false },
    { kind: 'message', who: '/root/a', to: '/root/b' },
    { kind: 'message', who: '/root/a', to: '/root/b' },
  ];
  checkMetrics(summarize({ agents, events }), 2, 0, 4, 4);
});

test('mixed traffic with special-character paths returns only numeric metrics and exposes no private data', () => {
  const first = '/root/研发 [A]+?🚀';
  const second = '/root/成员#2/子组.$(x)';
  const identity = 'private-identity-7F31';
  const title = 'private-title-8A42';
  const body = 'private-body-9B53';
  const run = {
    title,
    agents: {
      '/root': { name: identity },
      [first]: { identity, title },
      [second]: { name: identity },
    },
    sessions: { '/root': 1, [first]: 2, [second]: 3 },
    events: [
      { kind: 'message', who: '/root', to: first, body, title, ack: true },
      { kind: 'message', who: first, to: second, body, title, ack: false },
      { kind: 'message', who: second, to: first, body, title },
      { kind: 'message', who: second, to: '/root', body },
      { kind: 'message', who: first, to: first, body },
      { kind: 'message', who: second, to: '/root/unknown', body },
      { kind: 'status', who: second, to: first, body },
      null,
    ],
  };
  const result = summarize(run);
  checkMetrics(result, 2, 6, 4, 2);
  const serialized = JSON.stringify(result);
  for (const key of Reflect.ownKeys(result)) {
    assert.equal(typeof key, 'string');
    assert.equal(typeof result[key], 'number', 'Every returned field must be numeric');
    for (const secret of ['/root', first, second, identity, title, body]) {
      assert.equal(key.includes(secret), false, 'Metric keys must not contain private data');
    }
  }
  for (const secret of ['/root', first, second, identity, title, body]) {
    assert.equal(serialized.includes(secret), false, 'Serialized metrics must not contain private data');
  }
});

test('summarize preserves the input, nested values, collection references and event order', () => {
  const run = {
    agents: {
      '/root': { name: 'controller' },
      '/root/z': { name: 'Z', metadata: { labels: ['one', 'two'] } },
      '/root/a': { name: 'A' },
    },
    sessions: { '/root/z': 3, '/root': 1, '/root/a': -2 },
    events: [
      { kind: 'message', who: '/root/z', to: '/root/a', ack: false, body: 'keep me' },
      null,
      { kind: 'other', who: '/root/a', to: '/root/z', title: 'unchanged' },
      { kind: 'message', who: '/root', to: '/root/z', ack: true },
    ],
  };
  const before = structuredClone(run);
  const { agents, sessions, events } = run;
  const agent = agents['/root/z'];
  const originalEvents = [...events];
  const result = summarize(run);
  assert.deepEqual(run, before);
  assert.equal(run.agents, agents);
  assert.equal(run.sessions, sessions);
  assert.equal(run.events, events);
  assert.equal(run.agents['/root/z'], agent);
  for (const [index, event] of originalEvents.entries()) {
    assert.equal(run.events[index], event);
  }
  checkMetrics(result, 2, 4, 2, 1);
});
