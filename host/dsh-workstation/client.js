// DSH's client module format. No build step, network bridge or host permissions needed.
window.__ModuleLoader__.load({
  id: 'dsh-workstation',
  factory() {
    const tools = new Set([
      'mcp__workstation__swarm_start',
      'mcp__workstation__swarm_resume',
      'mcp__workstation__swarm_panel',
    ]);

    function panelUrl(message) {
      if (message.isError || !Array.isArray(message.content)) return;
      for (const block of message.content) {
        if (block.type !== 'text' || typeof block.text !== 'string') continue;
        let result;
        try { result = JSON.parse(block.text); } catch { continue; }
        if (result?.lead !== 'deepseek' || !result.id) continue;
        // Accept only the exact loopback capability URLs produced by host/card.mjs.
        const url = result.sideUrl;
        if (typeof url !== 'string') continue;
        const match = /^http:\/\/127\.0\.0\.1:([1-9]\d{0,4})\/[a-f0-9]{36}\/$/.exec(url);
        if (match && Number(match[1]) <= 65535) return url;
      }
    }

    function handleTool(event, pending) {
      const { type, data } = event;
      // A native result carries only its callId. A run_code dispatch includes the
      // nested tool name and scopes the subCallId to its parent.
      if (type === 'tool/call') {
        const key = 'native:' + data.callId;
        pending.delete(key);
        if (tools.has(data.name)) pending.set(key, data.name);
      } else if (type === 'tool/result') {
        if (pending.delete('native:' + data.message.source.callId)) return panelUrl(data.message);
      } else if (type === 'tool/ptc-dispatch-start' || type === 'tool/ptc-dispatch') {
        const key = JSON.stringify([data.parentCallId, data.subCallId]);
        const name = pending.get(key);
        pending.delete(key);
        if (type === 'tool/ptc-dispatch-start') {
          if (tools.has(data.name)) pending.set(key, data.name);
        } else if (name && name === data.name) return panelUrl(data);
      }
    }

    function apply(ctx) {
      const { sidebarRight, sessions } = ctx;
      // openContent targets the mounted session. Follow that exact surface, including
      // session changes in a single project, and never replay a restored transcript.
      const { mounted } = sidebarRight;
      ctx.effect(() => {
        // DSH uses (session, kind, key) to reveal a live tab or recreate a closed
        // one. Keep the capability URL out of the tab's contentId.
        const keys = new Map();
        const prefix = 'dsh-workstation-' + Date.now() + '-';
        function show(url) {
          if (!keys.has(url)) keys.set(url, prefix + keys.size);
          sidebarRight.openContent('browser', { url }, { key: keys.get(url) });
        }

        let unsubscribe;
        function attach() {
          unsubscribe?.();
          const id = mounted.getSnapshot();
          const source = id && sessions.binding(id)?.eventSource;
          if (!source) return;
          const pending = new Map();
          let lastSeq = -1;
          unsubscribe = source.subscribe(() => {
            if (mounted.getSnapshot() !== id) return;
            const { change } = source.getSnapshot();
            if (change.kind === 'replace') pending.clear();
            if (change.kind !== 'append') return;
            for (const { type, event } of change.entries) {
              if (type !== 'event' || event.seq <= lastSeq) continue;
              lastSeq = event.seq;
              const url = handleTool(event, pending);
              if (url) show(url);
            }
          });
        }
        const stop = mounted.subscribe(attach);
        attach();
        return () => { stop(); unsubscribe?.(); };
      }, 'dsh-workstation: follow foreground tool results');
    }

    return { inject: ['sessions', 'sidebarRight'], apply };
  },
});
