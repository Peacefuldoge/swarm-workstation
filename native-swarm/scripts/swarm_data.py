"""Read a single local Codex task tree. No state database, commands, or model calls."""
from __future__ import annotations

import bisect
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

UUID = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")
AGENT = re.compile(r"/root(?:/[\w.-]{1,96}){0,8}")
ROOT = "/root"
LIMIT = 4 * 1024 * 1024
ENDINGS = {"completed": "done", "failed": "failed", "errored": "failed",
           "interrupted": "stop", "cancelled": "stop", "stopped": "stop", "closed": "stop"}
ROLES = {
    "implement": "实现开发", "implementer": "实现开发", "oracle": "独立验收",
    "qa_native": "回归测试", "qa": "质量验证", "tester": "测试验证",
    "reviewer": "代码审查", "review": "交叉审查", "explorer": "问题调查",
    "worker": "执行成员", "analyst": "数据分析", "research": "资料研究",
    "planner": "方案设计", "checker": "质量核查", "producer": "交付实现",
    "late_review": "追加复核", "integrator": "集成验证", "audit": "独立审查",
}


def clean(value, size=520):
    """Only for explicit collaboration text. Keep secrets, absolute paths and code out."""
    if not isinstance(value, str) or value.strip().startswith("gAAAA"):
        return ""
    value = value[:12000]
    value = re.sub(r"(?s)\x60{3}.*?(?:\x60{3}|$)", "〔代码省略〕", value)
    value = re.sub(r"\[([^\]\n]{1,160})\]\([^\)\n]+\)", r"\1", value)
    value = re.sub(r"(?i)(?:https?://|file://|[A-Z]:[\\/]|/(?:home|Users|private|mnt|tmp)/)[^\s，。、；\x60]+", "〔路径省略〕", value)
    value = re.sub(r"(?i)\b(?:authorization|api[-_ ]?key|token|password|secret|cookie|access_key)\s*[:=]\s*(?:bearer\s+)?[^\s,，;；]+", "〔敏感项省略〕", value)
    value = re.sub(r"(?i)(?:\bbearer\s+[^\s,]+|\b(?:sk-|gh[pousr]_|github_pat_|eyJ)[a-z0-9_./+\-=]{8,}|\b[A-Za-z0-9_+/=-]{80,})", "〔凭据省略〕", value)
    value = re.sub(r"(?i)\b[a-f0-9]{40,64}\b", lambda m: m[0][:10] + "…", value)
    value = re.sub(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\x00-\x08\x0b-\x1f]", "", value)
    value = " ".join(value.replace("**", "").replace(chr(96), "").split())
    return value[:size].rstrip() + ("…" if len(value) > size else "")


def timestamp(value):
    if not isinstance(value, str):
        return 0
    try:
        return round(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp() * 1000)
    except (ValueError, OverflowError, OSError):
        return 0


def find_session(base: Path, key: str, hint=0):
    """Only use the exact session ID. No history listing or arbitrary file parameter."""
    if not isinstance(key, str) or not UUID.fullmatch(key):
        return None
    epochs = [int(key.replace("-", "")[:12], 16), hint]
    seen = set()
    for ms in epochs:
        if not ms:
            continue
        try:
            dt = datetime.fromtimestamp(ms / 1000, timezone.utc)
        except (ValueError, OverflowError, OSError):
            continue
        for add in (0, -1, 1):
            day = (dt + timedelta(days=add)).strftime("%Y/%m/%d")
            if day in seen:
                continue
            seen.add(day)
            folder = base / day
            for f in folder.glob("rollout-*-" + key + ".jsonl"):
                if f.resolve().is_relative_to(base.resolve()) and not f.is_symlink() and f.is_file():
                    return f
    return None


def envelope(data, current):
    """Parse delivered messages. Protected payloads stay opaque, even if views are mixed."""
    author, target = data.get("author"), data.get("recipient")
    if not all(isinstance(x, str) and AGENT.fullmatch(x) for x in (author, target)):
        return None
    if target != current or author == target:
        return None
    blocks = data.get("content")
    if not isinstance(blocks, list) or not blocks or not isinstance(blocks[0], dict):
        return None
    head = blocks[0].get("text", "")
    if not isinstance(head, str):
        return None
    match = re.match(r"Message Type: (MESSAGE|NEW_TASK|FINAL_ANSWER)\r?\nTask name: ([^\n]+)\nSender: ([^\n]+)\nPayload:\s*", head)
    if not match or match[2].strip() != target or match[3].strip() != author:
        return None
    sealed = any(not isinstance(x, dict) or x.get("type") not in ("input_text", "text")
                 or "encrypted_content" in x for x in blocks)
    visible = head[match.end():] + " ".join(str(x.get("text", "")) for x in blocks[1:] if isinstance(x, dict))
    return match[1], author, target, "" if sealed else clean(visible)


class Feed:
    def __init__(self, file, sid, parent=None, path=ROOT):
        self.file, self.sid, self.parent, self.path = file, sid, parent, path
        self.reset()

    def reset(self):
        self.offset = 0
        self.good = False
        self.nickname = ""
        self.turn = ""
        self.rows = []
        self.links = {}
        self.seen = set()
        self.errors = 0
        self.skipping = False
        self.stamp = None

    def refresh(self):
        stat = self.file.stat()
        sig = (stat.st_size, stat.st_mtime_ns)
        if sig == self.stamp:
            return False
        if (stat.st_size < self.offset or (self.stamp and stat.st_size <= self.stamp[0]
                                         and stat.st_mtime_ns != self.stamp[1])):
            self.reset()
        with self.file.open("rb") as stream:
            stream.seek(self.offset)
            while True:
                chunk = stream.readline(LIMIT + 1)
                if not chunk:
                    break
                if not chunk.endswith(b"\n"):
                    if len(chunk) <= LIMIT:
                        break  # partial last line, read it next time
                    self.skipping = True
                    self.errors += 1
                    self.offset = stream.tell()
                    continue
                start = self.offset
                self.offset = stream.tell()
                if self.skipping:
                    self.skipping = False
                    continue
                if not self.good and start:
                    break
                if not chunk.lstrip().startswith(b"{") or not chunk.rstrip().endswith(b"}"):
                    self.errors += 1
                    continue
                if start and not any(tag in chunk[:288] for tag in (b"event_msg", b"response_item")):
                    continue
                if b"response_item" in chunk[:100] and b"agent_message" not in chunk[:320]:
                    continue
                try:
                    obj = json.loads(chunk)
                    if not isinstance(obj, dict) or not isinstance(obj.get("payload"), dict):
                        continue
                    if not start:
                        self.check_meta(obj)
                    elif self.good:
                        self.accept(obj)
                except (ValueError, TypeError, AttributeError, RecursionError, KeyError):
                    self.errors += 1
        self.stamp = sig
        return True

    def check_meta(self, obj):
        p = obj["payload"]
        if obj.get("type") != "session_meta" or p.get("id") != self.sid:
            return
        if self.parent:
            src = p.get("source") or {}
            spawn = src.get("subagent", {}).get("thread_spawn", {}) if isinstance(src, dict) else {}
            if (spawn.get("parent_thread_id", p.get("parent_thread_id")) != self.parent
                    or spawn.get("agent_path", p.get("agent_path")) != self.path
                    or p.get("parent_thread_id", self.parent) != self.parent):
                return
            self.nickname = clean(spawn.get("agent_nickname", p.get("agent_nickname")), 28)
        elif p.get("parent_thread_id"):
            return
        self.good = True

    def accept(self, obj):
        p = obj["payload"]
        sub = p.get("type")
        t = timestamp(obj.get("timestamp"))
        if not t:
            return
        if obj["type"] == "event_msg":
            if sub == "task_started":
                self.turn = p.get("root_turn_id") if self.parent else p.get("turn_id")
                self.turn = self.turn or p.get("turn_id") or str(t)
                if not isinstance(self.turn, str):
                    self.turn = str(t)
                self.rows.append((t, self.turn, "start", self.path, "", ""))
            elif sub in ("task_complete", "turn_aborted", "task_failed"):
                kind = {"task_complete": "done", "turn_aborted": "stop", "task_failed": "failed"}[sub]
                text = clean(p.get("last_agent_message")) if self.parent else ""
                self.rows.append((t, self.turn, kind, self.path, "", text))
            elif sub == "item_completed":
                item = p.get("item", {})
                if item.get("type") == "SubAgentActivity" and not self.parent:
                    who, uid, kind = item.get("agent_path"), item.get("agent_thread_id"), item.get("kind")
                    if not (AGENT.fullmatch(who or "") and who != ROOT and UUID.fullmatch(uid or "")):
                        return
                    if kind == "started":
                        self.links[uid] = (who, t)
                        self.rows.append((t, self.turn, "spawn", who, "", ""))
                    elif kind in ENDINGS:
                        self.rows.append((t, self.turn, "fallback_" + ENDINGS[kind], who, "", ""))
                elif self.parent and item.get("type") == "AgentMessage" and item.get("phase") == "commentary":
                    text = clean(" ".join(x.get("text", "") for x in item.get("content", []) if x.get("type") == "Text"))
                    if text:
                        self.rows.append((t, self.turn, "progress", self.path, "", text))
        elif obj["type"] == "response_item" and sub == "agent_message":
            msg = envelope(p, self.path)
            if not msg:
                return
            mid = p.get("id")
            if mid and mid in self.seen:
                return
            if mid:
                self.seen.add(mid)
            what, sender, target, text = msg
            kind = {"NEW_TASK": "assignment", "FINAL_ANSWER": "report", "MESSAGE": "message"}[what]
            self.rows.append((t, self.turn, kind, sender, target, text))


def role_for(path):
    leaf = path.split("/")[-1]
    return ROLES.get(leaf, ROLES.get(leaf.split("_")[0], leaf.replace("_", " ")))[:24]


def get_notes(path, sid):
    if not path:
        return {}
    try:
        if path.stat().st_size > 256 * 1024:
            return {}
        data = json.loads(path.read_text("utf-8-sig"))
        if not isinstance(data, dict) or data.get("thread") != sid or not isinstance(data.get("runs"), dict):
            return {}
        return data["runs"]
    except (OSError, ValueError, RecursionError):
        return {}


def asdict(v):
    return v if isinstance(v, dict) else {}


class Tree:
    """Follow only child IDs explicitly attached to this root by SubAgentActivity."""
    def __init__(self, base, sid, notes=None):
        self.base, self.sid, self.notes = base, sid, notes
        file = find_session(base, sid)
        if not file:
            raise ValueError("未找到当前对话的本地协作记录")
        self.main = Feed(file, sid)
        self.children = {}
        self.payload = None
        self.note_stamp = None

    def update(self):
        changed = self.main.refresh()
        if not self.main.good:
            raise ValueError("当前记录不属于该主对话")
        missing = 0
        for key in list(self.children):
            if key not in self.main.links or self.main.links[key][0] != self.children[key].path:
                del self.children[key]
                changed = True
        for key, (name, when) in self.main.links.items():
            if key not in self.children:
                f = find_session(self.base, key, when)
                if f:
                    self.children[key] = Feed(f, key, self.sid, name)
            feed = self.children.get(key)
            if feed:
                try:
                    changed = feed.refresh() or changed
                    if feed.good:
                        continue
                except OSError:
                    del self.children[key]
                    changed = True
            missing += 1
        stamp = self.notes.stat().st_mtime_ns if self.notes and self.notes.is_file() else 0
        if changed or self.payload is None or self.note_stamp != stamp or missing != self.payload["missing"]:
            self.note_stamp = stamp
            self.payload = self.combine(get_notes(self.notes, self.sid))
            self.payload["missing"] = missing
        return self.payload

    def combine(self, notes):
        root_rows = self.main.rows
        turns = {tid: {"start": t, "end": None, "state": "running", "rows": []}
                 for t, tid, kind, who, _, _ in root_rows if kind == "start" and who == ROOT}
        keys = list(turns)
        starts = [turns[k]["start"] for k in keys]
        for t, tid, kind, who, target, text in root_rows:
            if tid not in turns:
                continue
            if who == ROOT:
                if kind in ("done", "failed", "stop"):
                    turns[tid].update(end=t, state=kind)
                continue
            turns[tid]["rows"].append((t, kind, who, target, text))
        who_names = {}
        for key, feed in self.children.items():
            if not feed.good:
                continue
            who_names[feed.path] = feed.nickname
            earliest = self.main.links[key][1]
            for t, tid, kind, who, target, text in feed.rows:
                if t + 1500 < earliest or not starts:
                    continue
                if tid not in turns:
                    i = bisect.bisect_right(starts, t) - 1
                    if i < 0 or (turns[keys[i]]["end"] or t) + 2000 < t:
                        continue
                    tid = keys[i]
                turns[tid]["rows"].append((t, kind, who, target, text))
        result = []
        for i, tid in enumerate(keys):
            turn = turns[tid]
            if not turn["rows"]:
                continue
            if not turn["end"] and i + 1 < len(keys):
                turn.update(end=starts[i+1], state="unknown")
            run = self.build_run(turn, who_names, asdict(notes.get(tid)))
            if run:
                result.append(run)
        current = bool(keys and not turns[keys[-1]]["end"] and not turns[keys[-1]]["rows"])
        return {"runs": result[-12:], "waiting": current,
                "skipped": self.main.errors + sum(f.errors for f in self.children.values())}

    def build_run(self, turn, nicknames, note):
        rows = sorted(turn["rows"], key=lambda row: row[0])
        meta = asdict(note.get("members"))
        summaries = asdict(note.get("summaries"))
        times = {}
        tasks = {}
        results = {}
        # Pair parent lifecycle records with child records. Keep a single start/finish.
        for t, kind, who, target, text in rows:
            if kind == "assignment":
                tasks.setdefault(target, []).append((t, text))
            if kind == "start":
                times.setdefault(who, []).append(t)
            if kind in ("done", "failed", "stop"):
                results.setdefault(who, []).append(t)
        allowed = {k for k, _ in self.main.links.values()} | {ROOT}
        members, events, started = {}, [], set()
        ended = set()

        def member(who):
            if who in members:
                return
            data = asdict(meta.get(who))
            role = "主协调" if who == ROOT else role_for(who)
            duty = "拆分任务、协调依赖并验收最终交付" if who == ROOT else ""
            members[who] = {"role": clean(data.get("role"), 25) or role,
                            "name": nicknames.get(who, "") if who != ROOT else "Codex",
                            "duty": clean(data.get("duty"), 160) or duty}

        member(ROOT)
        for t, kind, who, target, text in rows:
            if who not in allowed or (target and target not in allowed):
                continue
            origin = "visible" if text else ""
            if kind == "spawn" and any(abs(v-t) < 5000 for v in times.get(who, [])):
                continue
            if kind.startswith("fallback_"):
                if any(abs(v-t) < 5000 for v in results.get(who, [])) or who in ended:
                    continue
                kind = kind[9:]
            if kind == "report":
                if who in ended or any(abs(v-t) < 15000 for v in results.get(who, [])):
                    continue
                kind, target = "done", ""
            if kind == "assignment":
                if any(abs(v-t) < 5000 for v in times.get(target, [])):
                    continue
                if target in started and target not in ended:
                    kind = "message"
                else:
                    who, target, kind = target, "", "start"
            if kind in ("start", "spawn"):
                if who in started and who not in ended:
                    continue
                kind = "resume" if who in started else "start"
                started.add(who)
                ended.discard(who)
                for at, task in tasks.get(who, []):
                    if abs(at-t) < 5000 and task:
                        text = task
                        origin = "visible"
                        break
            if kind in ("done", "stop", "failed"):
                ended.add(who)
            member(who)
            if target:
                member(target)
            if kind == "progress":
                tag = re.match(r"^【职责】\s*([^｜|]{1,24})[｜|]\s*(.+)", text)
                if tag:
                    members[who].update(role=tag[1].strip(), duty=tag[2].strip()[:160])
                elif not members[who]["duty"]:
                    members[who]["duty"] = text[:160]
            annotation = asdict(summaries.get(str(t)))
            if (annotation.get("from") == who and annotation.get("to", "") == target
                    and not text and clean(annotation.get("text"), 280)):
                text = clean(annotation["text"], 280)
                origin = "summary"
            events.append({"t": t, "kind": kind, "who": who, "to": target, "text": text,
                           "source": origin or ("metadata" if kind == "message" else "")})
        if len(members) <= 1 or not events:
            return None
        # A visible handoff can describe one nearby directed delivery. Require a
        # unique matching pair and never replace a visible body or a curated note.
        deliveries = {}
        for event in events:
            if event["kind"] == "message":
                deliveries.setdefault((event["who"], event["to"]), []).append(event)
        for event in events:
            if event["kind"] != "progress":
                continue
            hand = re.match(r"^【交接】\s*(/root(?:/[\w.-]+)*)\s*[｜|]\s*(.+)", event["text"])
            if hand and hand[1] in members:
                matches = [x for x in deliveries.get((event["who"], hand[1]), [])
                           if not x["text"] and abs(x["t"] - event["t"]) < 45000]
                if len(matches) == 1:
                    matches[0].update(text=clean(hand[2], 250), source="handoff",
                                      published=event["t"])
        stages = []
        if isinstance(note.get("stages"), list):
            for phase in note["stages"][:20]:
                phase = asdict(phase)
                when = timestamp(phase.get("at"))
                if when and clean(phase.get("label")):
                    stages.append({"t": when, "label": clean(phase["label"], 22),
                                   "detail": clean(phase.get("detail"), 160)})
        if not stages:
            for ev in events:
                if ev["kind"] == "start" and not stages:
                    stages.append({"t": ev["t"], "label": "并行分工", "detail": ""})
                elif ev["kind"] == "message" and ROOT not in (ev["who"], ev["to"]) and len(stages) == 1:
                    stages.append({"t": ev["t"], "label": "同伴协作", "detail": ""})
                elif ev["kind"] == "resume" and not any(x["label"] == "继续任务" for x in stages):
                    stages.append({"t": ev["t"], "label": "继续任务", "detail": ""})
            if turn["state"] == "done":
                stages.append({"t": turn["end"], "label": "本轮结束", "detail": ""})
        return {"id": str(turn["start"]), "start": turn["start"], "end": turn["end"],
                "status": turn["state"], "title": clean(note.get("title"), 50) or "多智能体协作",
                "agents": members, "events": events,
                "stages": sorted(stages, key=lambda v: v["t"])}
