const ROOT_PATH = '/root';
const hasOwn = Object.prototype.hasOwnProperty;

function isRecord(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

export function summarize(run) {
  const source = isRecord(run) ? run : null;
  const agents = source && isRecord(source.agents) ? source.agents : null;
  const sessionMap = source && isRecord(source.sessions) ? source.sessions : null;
  const events = source && Array.isArray(source.events) ? source.events : null;

  let members = 0;
  if (agents !== null) {
    const agentKeys = Object.keys(agents);
    for (let i = 0; i < agentKeys.length; i += 1) {
      if (agentKeys[i] !== ROOT_PATH) {
        members += 1;
      }
    }
  }

  let sessions = 0;
  if (sessionMap !== null) {
    const sessionKeys = Object.keys(sessionMap);
    for (let i = 0; i < sessionKeys.length; i += 1) {
      const count = sessionMap[sessionKeys[i]];
      if (Number.isSafeInteger(count) && count > 0) {
        sessions += count;
      }
    }
  }

  let messages = 0;
  let peerMessages = 0;
  let pending = 0;
  if (agents !== null && events !== null) {
    for (let i = 0; i < events.length; i += 1) {
      const event = events[i];
      if (!isRecord(event) || event.kind !== 'message') {
        continue;
      }
      const { who, to } = event;
      if (typeof who !== 'string' || typeof to !== 'string' || who === to) {
        continue;
      }
      if (!hasOwn.call(agents, who) || !hasOwn.call(agents, to)) {
        continue;
      }
      messages += 1;
      if (who !== ROOT_PATH && to !== ROOT_PATH) {
        peerMessages += 1;
      }
      const { messageId, ack } = event;
      if (
        typeof messageId === 'string' &&
        messageId.length > 0 &&
        !(typeof ack === 'number' && Number.isFinite(ack) && ack >= 0)
      ) {
        pending += 1;
      }
    }
  }

  return {
    members,
    sessions,
    messages,
    peerMessages,
    pending,
  };
}
