"""Isolated integration checks. No network other than a private test loopback."""
import datetime as dt
import http.client
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "native-swarm" / "scripts"))
from swarm_data import Tree, ROOT, find_session, clean, timestamp
from swarm_view import Server

MAIN = "01a2c0fa-1111-7000-8000-000000000001"
A = "01a2c120-2222-7000-8000-000000000002"
B = "01a2c120-3333-7000-8000-000000000003"
DEV, QA = "/root/implement", "/root/qa_native"
TS = dt.datetime(2026, 12, 29, 9, 20, tzinfo=dt.timezone.utc)


class Synthetic:
    def __init__(self, directory):
        self.base = Path(directory) / "sessions"
        self.day = self.base / "2026/12/29"
        self.day.mkdir(parents=True)
        self.turn = "test-1"
        self.meta(MAIN)

    def file(self, key):
        return self.day / ("rollout-example-" + key + ".jsonl")

    def line(self, at, kind, payload):
        return (json.dumps(dict(timestamp=(TS + dt.timedelta(seconds=at)).isoformat(),
                                type=kind, payload=payload), ensure_ascii=False) + "\n").encode()

    def emit(self, key, at, kind, payload):
        with self.file(key).open("ab") as f:
            f.write(self.line(at, kind, payload))

    def meta(self, key, name=None, parent=MAIN):
        data = dict(id=key, source="test", base_instructions="IGNORE_CONTROL_DATA")
        if name:
            detail = dict(parent_thread_id=parent, agent_path=name, agent_nickname="Sample")
            data.update(parent_thread_id=parent, source=dict(subagent=dict(thread_spawn=detail)))
        self.emit(key, 0, "session_meta", data)

    def new(self, key, at):
        self.emit(key, at, "event_msg", dict(type="task_started", root_turn_id=self.turn, turn_id=self.turn))

    def member(self, key, name, at, parent=MAIN):
        self.emit(MAIN, at, "event_msg", dict(type="item_completed", item=dict(type="SubAgentActivity",
                  kind="started", agent_thread_id=key, agent_path=name)))
        self.meta(key, name, parent)
        self.new(key, at+.1)

    def show(self, key, at, text):
        self.emit(key, at, "event_msg", dict(type="item_completed", item=dict(type="AgentMessage",
                  phase="commentary", content=[dict(type="Text", text=text)])))

    def send(self, key, at, src, dst, body="", encrypted=False, mid="msg1"):
        blocks = [dict(type="input_text", text="Message Type: MESSAGE\nTask name: "+dst+"\nSender: "+src+"\nPayload:\n"+body)]
        if encrypted:
            blocks.append(dict(type="encrypted_text", encrypted_content="IGNORE_PRIVATE_BODY"))
        self.emit(key, at, "response_item", dict(type="agent_message", id=mid, author=src, recipient=dst, content=blocks))

    def end(self, key, at, text="任务已完成"):
        self.emit(key, at, "event_msg", dict(type="task_complete", last_agent_message=text))

    def pair(self):
        self.new(MAIN, 1)
        self.member(A, DEV, 2)
        self.member(B, QA, 3)


class Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.log = Synthetic(self.dir)
        self.tree = Tree(self.log.base, MAIN)

    def test_empty_and_incremental(self):
        self.assertEqual(self.tree.update()["runs"], [])
        self.log.new(MAIN, 1)
        self.assertTrue(self.tree.update()["waiting"])
        self.log.member(A, DEV, 2)
        data = self.tree.update()
        self.assertFalse(data["waiting"])
        self.assertEqual(data["runs"][0]["status"], "running")
        self.assertIs(self.tree.update(), data)
        self.log.show(A, 4, "【职责】接口维护｜核对接口版本")
        self.log.show(A, 5, "【阻塞】等待样例")
        self.log.show(A, 6, "【恢复】样例收到")
        self.log.end(A, 7)
        self.log.new(A, 8)
        self.log.emit(A, 9, "event_msg", dict(type="turn_aborted"))
        self.log.end(MAIN, 10, "IGNORE_MAIN_CHAT")
        cur = self.tree.update()["runs"][0]
        self.assertEqual(cur["agents"][DEV]["role"], "接口维护")
        self.assertEqual(cur["agents"][DEV]["duty"], "核对接口版本")
        self.assertEqual([e["kind"] for e in cur["events"]], ["start","progress","progress","progress","done","resume","stop"])
        self.assertEqual(cur["status"], "done")
        self.assertNotIn("IGNORE", str(cur))

    def test_incomplete_line_rotation_and_bad_record(self):
        self.log.pair()
        self.tree.update()
        path = self.log.file(A)
        line = self.log.line(4, "event_msg", dict(type="task_complete",last_agent_message="通过"))
        with path.open("ab") as f:
            f.write(line[:-4])
        self.assertEqual(len(self.tree.update()["runs"][0]["events"]), 2)
        with path.open("ab") as f:
            f.write(line[-4:]+b"not_json\n")
        data = self.tree.update()
        self.assertEqual(data["runs"][0]["events"][-1]["text"],"通过")
        self.assertEqual(data["skipped"],1)
        path.write_bytes(b"")
        self.log.meta(A,DEV)
        data = self.tree.update()
        self.assertNotIn("通过",str(data))
        self.assertEqual(data["skipped"],0)

    def test_redaction_and_authorization(self):
        self.log.pair()
        self.log.emit(A, 4, "response_item", dict(type="message",role="user", content=[{"text":"IGNORE_USER"}]))
        self.log.emit(A, 5, "event_msg", dict(type="item_completed",item={"type":"CommandExecution","command":"IGNORE_CMD"}))
        self.log.emit(A, 6, "event_msg", dict(type="item_completed",item={"type":"Reasoning","content":"IGNORE_OTHER"}))
        self.log.send(B, 7, DEV, QA, "IGNORE_EMBED", True)
        self.log.send(B, 8, DEV, QA, "IGNORE_DUPLICATE", False)
        self.log.send(B, 9, DEV, "/root/other", "IGNORE_WRONG_TARGET", False, "wrong")
        self.log.send(B, 10, "/root/foreign", QA, "IGNORE_FOREIGN", False, "other")
        self.log.send(A, 11, QA, DEV, "ok password=IGNORE_PASS https://example.test/IGNORE_URL C:/IGNORE_DIR", False, "normal")
        info = self.tree.update()
        self.assertNotIn("IGNORE",str(info))
        items = [e for e in info["runs"][0]["events"] if e["kind"]=="message"]
        self.assertEqual(len(items),2)
        self.assertEqual(items[0]["source"],"metadata")
        self.assertEqual(items[1]["source"],"visible")
        self.assertIn("ok",items[1]["text"])

    def test_declaration_and_separate_summary(self):
        self.log.pair()
        self.log.send(B, 4, DEV, QA, encrypted=True)
        self.log.show(A, 5, "【交接】/root/qa_native｜请核对接口版本 2")
        info = self.tree.update()["runs"][0]
        event = next(e for e in info["events"] if e["kind"]=="message")
        self.assertEqual(event["source"],"handoff")
        self.assertEqual(event["text"],"请核对接口版本 2")
        self.assertGreater(event["published"],event["t"])
        self.log.send(B, 6, DEV, QA, encrypted=True, mid="msg2")
        self.assertEqual([e["source"] for e in self.tree.update()["runs"][0]["events"]
                          if e["kind"]=="message"],["metadata","metadata"])

    def test_summary_scope(self):
        self.log.pair()
        self.log.send(B, 4, DEV, QA, encrypted=True)
        self.tree.notes = self.dir/"notes.json"
        ms = str(timestamp((TS+dt.timedelta(seconds=4)).isoformat()))
        note={"thread":B,"runs":{"test-1":{"summaries":{ms:{"from":DEV,"to":QA,"text":"安全摘要"}}}}}
        self.tree.notes.write_text(json.dumps(note),encoding="utf8")
        self.assertNotIn("安全摘要", str(self.tree.update()))
        note["thread"]=MAIN
        self.tree.notes.write_text(json.dumps(note),encoding="utf8")
        self.assertIn("安全摘要",str(self.tree.update()))

    def test_wrong_parent_and_id(self):
        self.log.new(MAIN,1)
        self.log.member(A,DEV,2,parent=B)
        self.log.show(A,3,"IGNORE_MISMATCH")
        data=self.tree.update()
        self.assertEqual(data["missing"],1)
        self.assertNotIn("IGNORE",str(data))
        self.assertIsNone(find_session(self.log.base,"../../.."))
        self.assertRaises(ValueError, Tree, self.log.base, "*")

    def test_two_turns(self):
        self.log.pair()
        self.log.end(A,5)
        self.log.end(B,5)
        self.log.end(MAIN,6)
        self.log.turn="test-2"
        self.log.new(MAIN,7)
        self.log.new(A,8)
        self.log.end(A,9,"第二轮")
        runs=self.tree.update()["runs"]
        self.assertEqual(len(runs),2)
        self.assertNotIn("第二轮",str(runs[0]))
        self.assertIn("第二轮",str(runs[1]))
        self.assertNotIn(QA,runs[1]["agents"])

    def test_restricted_http_and_shutdown(self):
        self.log.pair()
        with Server(self.tree) as server:
            thread = threading.Thread(target=server.run,daemon=True)
            thread.start()
            def fetch(path, headers=None, method="GET"):
                conn=http.client.HTTPConnection(server.host,timeout=3)
                try:
                    conn.request(method,path,headers=headers or {})
                    r=conn.getresponse()
                    return r.status,r.read(),r.headers.get("ETag")
                finally:conn.close()
            url=server.prefix
            auth={"X-Swarm-View":"1"}
            self.assertEqual(fetch("/")[0],404)
            self.assertEqual(fetch(url)[0],200)
            self.assertEqual(fetch(url+"state")[0],404)
            self.assertEqual(fetch(url+"state",dict(auth,Host="example.test"))[0],404)
            self.assertEqual(fetch(url+"state",dict(auth,Origin="https://example.test"))[0],404)
            self.assertEqual(fetch(url+"../current.json",auth)[0],404)
            code,body,tag=fetch(url+"state",auth)
            self.assertEqual(code,200)
            self.assertNotIn(b"IGNORE",body)
            cached={**auth,"If-None-Match":tag}
            self.assertEqual(fetch(url+"state",cached)[0],304)
            self.log.show(A,7,"接口已冻结")
            code,body,_=fetch(url+"state",cached)
            self.assertEqual(code,200)
            self.assertIn("接口已冻结",body.decode())
            self.assertEqual(fetch(url+"stop",auth,"POST")[0],404)
            self.assertEqual(fetch(url+"stop",dict(auth,Origin=server.origin),"POST")[0],204)
            thread.join(timeout=3)
            self.assertFalse(thread.is_alive())

    def test_idle_timeout(self):
        with Server(self.tree,idle=.1) as server:
            server.timeout=.03
            start=time.monotonic()
            server.run()
            self.assertLess(time.monotonic()-start,1)
            self.assertGreaterEqual(time.monotonic()-start,.09)


if __name__=="__main__":
    unittest.main()
