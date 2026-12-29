"""Serve a fictional, read-only replay. No Codex account or session data needed."""
from datetime import datetime, timedelta
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "native-swarm" / "scripts"))
from swarm_view import Server

LEAD, REVIEW, DEV, QA = "/root", "/root/review", "/root/dev", "/root/qa"
START = datetime(2026, 1, 8, 10, 0)


def at(second):
    return round((START + timedelta(seconds=second)).timestamp() * 1000)


def build_example():
    agents = {
        LEAD: {"role": "总协调", "name": "Codex", "duty": "确认导入规则，协调实现、验证和最终交付。"},
        REVIEW: {"role": "独立验收", "name": "Iris", "duty": "独立手算边界样例，复核最终导入结果。"},
        DEV: {"role": "实现开发", "name": "Atlas", "duty": "实现表格导入，保留原行号，按字段值去重。"},
        QA: {"role": "回归测试", "name": "Nova", "duty": "准备空行和重复记录的反例，验证修复前后的行为。"},
    }
    events = []

    def record(second, kind, sender, text, receiver=""):
        events.append({"t": at(second), "kind": kind, "who": sender, "to": receiver,
                       "text": text, "source": "visible"})

    record(1, "start", REVIEW, "仅依据导入规则推导预期。")
    record(3, "start", DEV, "按编号去重，保留第一次出现的行号。")
    record(6, "start", QA, "构造独立边界用例。")
    record(10, "message", LEAD, "空行不计入重复记录。", DEV)
    record(14, "message", QA, "同一编号前后带空格时，应当视作重复记录。", DEV)
    record(17, "message", DEV, "已收到反例，我会先统一空白字符，再判断重复。", QA)
    record(20, "message", REVIEW, "已独立推算 4 组预期，等待最终版本。", LEAD)
    record(22, "done", REVIEW, "预期结果已交接。")
    record(31, "message", DEV, "已修正编号比较逻辑，请重跑空行与重复记录用例。", QA)
    record(36, "message", QA, "回归测试全部通过，原始行号也已核对。", DEV)
    record(38, "done", DEV, "已交付导入实现与修复说明。")
    record(40, "message", QA, "8 项回归测试通过，请进行独立验收。", LEAD)
    record(41, "done", QA, "空行、重复编号与原行号均符合预期。")
    record(43, "resume", REVIEW, "对照预先记录的样例复验最终版本。")
    record(50, "message", REVIEW, "独立复验 4 组样例，输出与预期一致。", LEAD)
    record(52, "done", REVIEW, "验收完成，4 组样例全部通过。")
    stages = [
        (1, "并行分工", "实现、回归测试与独立验收分别启动。"),
        (14, "反例交接", "测试成员指出空白字符引起的重复导入。"),
        (31, "修复复测", "实现成员交付修复，测试成员验证边界行为。"),
        (43, "独立验收", "唤回复核成员，逐条比对预期。"),
        (55, "交付完成", "导入规则和行号均已核对。"),
    ]
    run = {"id": str(at(0)), "title": "合成演示 · 表格导入", "start": at(0),
           "end": at(55), "status": "done", "agents": agents, "events": events,
           "stages": [{"t": at(t), "label": label, "detail": detail}
                      for t, label, detail in stages]}
    return {"runs": [run], "waiting": False, "missing": 0, "skipped": 0}


class Demo:
    def __init__(self):
        self.data = build_example()

    def update(self):
        return self.data


if __name__ == "__main__":
    try:
        with Server(Demo()) as server:
            print(server.url, flush=True)
            print("Synthetic demo only. Open the local URL above. Press Ctrl+C to stop.", flush=True)
            server.run()
    except KeyboardInterrupt:
        pass
