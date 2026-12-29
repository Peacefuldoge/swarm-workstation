"""Drive synthetic incremental records for the browser without touching actual sessions."""
from test_feed import Synthetic, MAIN, A, B, QA, DEV, Tree, Server
from pathlib import Path
import sys
import tempfile
import threading


with tempfile.TemporaryDirectory() as scratch:
    feed = Synthetic(scratch)
    with Server(Tree(feed.base, MAIN), idle=35) as server:
        print(server.url, flush=True)
        worker = threading.Thread(target=server.run, daemon=True)
        worker.start()
        for cmd in sys.stdin:
            cmd = cmd.strip()
            if cmd == "begin":
                feed.pair()
                feed.show(A, 3.5, "【职责】维护接口｜核对接口输入")
                feed.show(B, 3.6, "【职责】质量检查｜独立验证样例")
                feed.show(B, 4, "【阻塞】等待输入")
            elif cmd == "link":
                feed.send(B, 5, DEV, QA, encrypted=True)
                feed.show(A, 5.1, "【交接】/root/qa_native｜接口版本二，请重新验证")
                feed.show(B, 5.2, "【恢复】已收到新版本")
                feed.send(A, 6, QA, DEV, '<img onerror="void 0"> 已收到', mid="02")
            elif cmd == "done":
                feed.end(A, 7)
                feed.end(B, 8)
                feed.end(MAIN, 9)
            elif cmd == "repeat":
                feed.turn = "batch-2"
                feed.new(MAIN, 10)
                feed.new(A, 11)
                feed.show(A, 12, "【职责】复验接口｜逐项排查")
            elif cmd == "abort":
                feed.emit(A, 13, "event_msg", {"type":"turn_aborted"})
                feed.emit(MAIN, 14, "event_msg", {"type":"turn_aborted"})
            elif cmd == "stop":
                server.stopping = True
                worker.join(timeout=3)
                break
