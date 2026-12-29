import test from 'node:test';
import assert from 'node:assert/strict';
import { summarize } from '../host/metrics.mjs';

function checkMetrics(result, members, sessions, messages, peerMessages, pending = 0) {
  assert.ok(result !== null && typeof result === 'object');
  assert.equal(Object.getPrototypeOf(result), Object.prototype);
  for (const field of ['members', 'sessions', 'messages', 'peerMessages', 'pending']) {
    assert.ok(Object.hasOwn(result, field), `Missing field ${field}`);
    assert.equal(typeof result[field], 'number', `${field} must be a number`);
  }
  assert.equal(result.members, members, 'members');
  assert.equal(result.sessions, sessions, 'sessions');
  assert.equal(result.messages, messages, 'messages');
  assert.equal(result.peerMessages, peerMessages, 'peerMessages');
  assert.equal(result.pending, pending, 'pending');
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

test('pending excludes historical messages and empty or non-string message IDs', () => {
  const agents = { '/root/a': {}, '/root/b': {} };
  const message = { kind: 'message', who: '/root/a', to: '/root/b' };
  const events = [
    { ...message },
    { ...message, ack: -1 },
    { ...message, ack: 0 },
    { ...message, messageId: '' },
    { ...message, messageId: undefined },
    { ...message, messageId: null },
    { ...message, messageId: 0 },
    { ...message, messageId: 42 },
    { ...message, messageId: true },
    { ...message, messageId: false },
    { ...message, messageId: ['id'] },
    { ...message, messageId: { id: 'id' } },
    { ...message, messageId: new String('id') },
  ];
  checkMetrics(summarize({ agents, events }), 2, 0, 13, 13, 0);
});

test('pending counts every unacknowledged message with a nonempty primitive string ID', () => {
  const agents = { '/root/a': {}, '/root/b': {} };
  const message = { kind: 'message', who: '/root/a', to: '/root/b' };
  const events = [
    { ...message, messageId: '0' },
    { ...message, messageId: ' ' },
    { ...message, messageId: '消息-🚀' },
    { ...message, messageId: 'repeated' },
    { ...message, messageId: 'repeated' },
    { ...message, messageId: 'repeated', ack: 0 },
  ];
  checkMetrics(summarize({ agents, events }), 2, 0, 6, 6, 5);
});

test('zero acknowledgement confirms a message even though zero is falsy', () => {
  const agents = { '/root': {}, '/root/a': {} };
  const events = [
    { kind: 'message', who: '/root', to: '/root/a', messageId: 'zero', ack: 0 },
    { kind: 'message', who: '/root/a', to: '/root', messageId: 'negative-zero', ack: -0 },
  ];
  checkMetrics(summarize({ agents, events }), 1, 0, 2, 0, 0);
});

test('all finite positive acknowledgements confirm messages including fractions and large numbers', () => {
  const agents = { '/root/a': {}, '/root/b': {} };
  const message = { kind: 'message', who: '/root/a', to: '/root/b' };
  const events = [
    { ...message, messageId: 'integer', ack: 1 },
    { ...message, messageId: 'fraction', ack: 0.25 },
    { ...message, messageId: 'smallest', ack: Number.MIN_VALUE },
    { ...message, messageId: 'unsafe-integer', ack: Number.MAX_SAFE_INTEGER + 1 },
    { ...message, messageId: 'largest', ack: Number.MAX_VALUE },
  ];
  checkMetrics(summarize({ agents, events }), 2, 0, 5, 5, 0);
});

test('missing, negative and non-finite acknowledgements leave identified messages pending', () => {
  const agents = { '/root/a': {}, '/root/b': {} };
  const message = { kind: 'message', who: '/root/a', to: '/root/b' };
  const events = [
    { ...message, messageId: 'missing' },
    { ...message, messageId: 'undefined', ack: undefined },
    { ...message, messageId: 'negative', ack: -1 },
    { ...message, messageId: 'negative-fraction', ack: -0.5 },
    { ...message, messageId: 'tiny-negative', ack: -Number.MIN_VALUE },
    { ...message, messageId: 'nan', ack: NaN },
    { ...message, messageId: 'infinity', ack: Infinity },
    { ...message, messageId: 'negative-infinity', ack: -Infinity },
  ];
  checkMetrics(summarize({ agents, events }), 2, 0, 8, 8, 8);
});

test('non-numeric acknowledgements never confirm messages through coercion', () => {
  const agents = { '/root': {}, '/root/a': {} };
  const message = { kind: 'message', who: '/root/a', to: '/root' };
  const events = [
    { ...message, messageId: 'null', ack: null },
    { ...message, messageId: 'true', ack: true },
    { ...message, messageId: 'false', ack: false },
    { ...message, messageId: 'string-zero', ack: '0' },
    { ...message, messageId: 'string-positive', ack: '123' },
    { ...message, messageId: 'empty-string', ack: '' },
    { ...message, messageId: 'array', ack: [0] },
    { ...message, messageId: 'object', ack: {} },
    { ...message, messageId: 'boxed-number', ack: new Number(1) },
    { ...message, messageId: 'bigint', ack: 0n },
  ];
  checkMetrics(summarize({ agents, events }), 1, 0, 10, 0, 10);
});

test('invalid messages cannot contribute to pending even with nonempty IDs and missing acknowledgements', () => {
  const agents = Object.assign(Object.create({ '/root/inherited': {} }), {
    '/root': {},
    '/root/a': {},
    '/root/b': {},
  });
  const events = [
    null,
    { kind: 'status', who: '/root/a', to: '/root/b', messageId: 'status' },
    { kind: 'Message', who: '/root/a', to: '/root/b', messageId: 'wrong-case' },
    { kind: ['message'], who: '/root/a', to: '/root/b', messageId: 'wrong-type' },
    { who: '/root/a', to: '/root/b', messageId: 'missing-kind' },
    { kind: 'message', who: '/root', to: '/root', messageId: 'root-self' },
    { kind: 'message', who: '/root/a', to: '/root/a', messageId: 'peer-self' },
    { kind: 'message', who: '/root/missing', to: '/root/a', messageId: 'unknown-sender' },
    { kind: 'message', who: '/root/a', to: '/root/missing', messageId: 'unknown-recipient' },
    { kind: 'message', who: '/root/inherited', to: '/root/b', messageId: 'inherited-sender' },
    { kind: 'message', who: '/root/b', to: '/root/inherited', messageId: 'inherited-recipient' },
    { kind: 'message', who: '/root/a', messageId: 'missing-recipient' },
    { kind: 'message', to: '/root/b', messageId: 'missing-sender' },
    { kind: 'message', who: ['/root/a'], to: '/root/b', messageId: 'array-sender' },
    { kind: 'message', who: '/root/a', to: ['/root/b'], messageId: 'array-recipient' },
  ];
  checkMetrics(summarize({ agents, events }), 2, 0, 0, 0, 0);
  checkMetrics(summarize({ events: [
    { kind: 'message', who: '/root/a', to: '/root/b', messageId: 'no-agents' },
  ] }), 0, 0, 0, 0, 0);
});

test('pending combines root and peer traffic without exposing IDs or changing the input', () => {
  const first = '/root/甲+统计[1]';
  const second = '/root/乙/分析🚀';
  const privateId = 'private-message-id-A7F9';
  const body = 'private-pending-body-C314';
  const title = 'private-pending-title-D525';
  const identity = 'private-pending-identity-E636';
  const run = {
    agents: { '/root': {}, [first]: { name: identity }, [second]: {} },
    sessions: { '/root': 2, [first]: 3, [second]: 1 },
    events: [
      { kind: 'message', who: '/root', to: first, messageId: privateId, body, title },
      { kind: 'message', who: first, to: '/root', messageId: 'reply', ack: false },
      { kind: 'message', who: first, to: second, messageId: 'peer-pending', ack: -1 },
      { kind: 'message', who: second, to: first, messageId: 'peer-confirmed', ack: 0 },
      { kind: 'message', who: '/root', to: second, messageId: 'root-confirmed', ack: 12.5 },
      { kind: 'message', who: second, to: first, body },
      { kind: 'message', who: first, to: first, messageId: 'self' },
      { kind: 'ack', who: second, to: first, messageId: 'other-kind' },
      null,
    ],
  };
  const before = structuredClone(run);
  const result = summarize(run);
  checkMetrics(result, 2, 6, 6, 3, 3);
  assert.deepEqual(run, before);
  const serialized = JSON.stringify(result);
  for (const key of Reflect.ownKeys(result)) {
    assert.equal(typeof key, 'string');
    assert.equal(typeof result[key], 'number', 'Every returned field must be numeric');
    for (const secret of ['/root', first, second, privateId, body, title, identity]) {
      assert.equal(key.includes(secret), false, 'Metric keys must not contain private data');
      assert.equal(serialized.includes(secret), false, 'Serialized metrics must not contain private data');
    }
  }
});
