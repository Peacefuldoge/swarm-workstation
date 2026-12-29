"""Local read-only viewer for one Codex root session. Python 3.10+, standard library only."""
import argparse
import json
import os
import queue
import secrets
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from swarm_data import Tree, UUID

ASSETS = Path(__file__).resolve().parents[1] / "assets" / "panel"
FILES = {"": ("index.html", "text/html; charset=utf-8"),
         "panel.js": ("panel.js", "text/javascript; charset=utf-8"),
         "panel.css": ("panel.css", "text/css; charset=utf-8")}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
       "connect-src 'self'; img-src 'self' data:; base-uri 'none'; object-src 'none'; "
       "form-action 'none'; frame-ancestors 'none'")


class Handler(BaseHTTPRequestHandler):
    server_version = "SwarmView"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(4)

    def log_message(self, fmt, *args):
        pass  # Never write paths or collaboration data to HTTP logs.

    def send_body(self, code=200, body=b"", mime="text/plain; charset=utf-8", etag=None):
        try:
            self.send_response(code)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
            if etag:
                self.send_header("ETag", etag)
            self.end_headers()
            if body:
                self.wfile.write(body)
        except (ConnectionError, TimeoutError, OSError):
            pass

    def route(self):
        srv = self.server
        path = urlsplit(self.path)
        if (self.headers.get("Host") != srv.host or path.query or path.netloc
                or self.headers.get("Origin", srv.origin) != srv.origin
                or not path.path.startswith(srv.prefix)):
            return None
        return path.path[len(srv.prefix):]

    def do_GET(self):
        route = self.route()
        srv = self.server
        if route in srv.assets:
            data, mime = srv.assets[route]
            srv.last_visit = time.monotonic()
            return self.send_body(200, data, mime)
        if route != "state" or self.headers.get("X-Swarm-View") != "1":
            return self.send_body(404)
        try:
            with srv.lock:
                srv.last_visit = time.monotonic()
                srv.refresh()
                if self.headers.get("If-None-Match") == srv.etag:
                    return self.send_body(304, etag=srv.etag)
                return self.send_body(200, srv.data, "application/json; charset=utf-8", srv.etag)
        except (ValueError, OSError):
            self.send_body(503)

    def do_POST(self):
        if (self.route() != "stop" or self.headers.get("Origin") != self.server.origin
                or self.headers.get("X-Swarm-View") != "1"):
            return self.send_body(404)
        self.send_body(204)
        self.server.stopping = True


class Server(ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True

    def __init__(self, tree, idle=600):
        self.assets = {k: ((ASSETS / filename).read_bytes(), mime)
                       for k, (filename, mime) in FILES.items()}
        self.tree = tree
        self.lock = threading.Lock()
        self.stopping = False
        self.idle = idle
        self.data = None
        self.version = 0
        self.previous = None
        self.refresh()
        super().__init__(("127.0.0.1", 0), Handler)
        self.host = "127.0.0.1:" + str(self.server_address[1])
        self.origin = "http://" + self.host
        self.prefix = "/" + secrets.token_urlsafe(24) + "/"
        self.url = self.origin + self.prefix
        self.last_visit = time.monotonic()
        self.timeout = 1

    def refresh(self):
        snapshot = self.tree.update()
        if snapshot is self.previous:
            return
        blob = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if blob != self.data:
            self.version += 1
            self.etag = '"v%d"' % self.version
            self.data = blob
        self.previous = snapshot

    def run(self):
        while not self.stopping and time.monotonic() - self.last_visit < self.idle:
            self.handle_request()

    def handle_error(self, request, client_address):
        pass


def launch(args):
    """Keep only the local preview alive. No startup hook, scheduled task, or log files."""
    argv = [sys.executable, "-B", str(Path(__file__).resolve()), "--serve", "--thread", args.thread]
    if args.notes:
        argv.extend(["--notes", str(args.notes.resolve())])
    flags = {}
    if os.name == "nt":
        flags["creationflags"] = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        flags["start_new_session"] = True
    proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, close_fds=True, **flags)
    lines = queue.Queue()
    threading.Thread(target=lambda: lines.put(proc.stdout.readline(512)), daemon=True).start()
    try:
        url = lines.get(timeout=20).decode("ascii").strip()
        if not url.startswith("http://127.0.0.1:"):
            raise ValueError("本机面板未能启动，请检查当前主对话是否有可读的本地记录。")
    except (queue.Empty, ValueError, UnicodeDecodeError) as e:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=3)
        raise ValueError("本机面板未能启动，请检查会话记录或使用 --check。") from e
    proc.stdout.close()
    print(url, flush=True)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--launch", action="store_true", help="start a hidden local preview and print its private URL")
    mode.add_argument("--serve", action="store_true", help="run in foreground")
    mode.add_argument("--check", action="store_true", help="verify the current source without starting a server")
    parser.add_argument("--thread", default=os.getenv("CODEX_THREAD_ID", ""))
    parser.add_argument("--notes", type=Path, help="optional per-conversation public summary file")
    args = parser.parse_args()
    if not UUID.fullmatch(args.thread):
        parser.error("缺少当前主对话 ID")
    if args.launch:
        return launch(args)
    home = Path(os.environ.get("CODEX_HOME") or (Path.home() / ".codex"))
    tree = Tree(home / "sessions", args.thread, args.notes)
    if args.notes is None:
        day = tree.main.file.parent.relative_to(home / "sessions")
        tree.notes = home / "visualizations" / day / args.thread / "swarm-panel" / "current.json"
    if args.check:
        state = tree.update()
        print(json.dumps({"runs": len(state["runs"]), "missing": state["missing"],
                          "skipped": state["skipped"], "waiting": state["waiting"],
                          "assets": all((ASSETS / f).is_file() for f, _ in FILES.values())}))
        return
    with Server(tree) as srv:
        print(srv.url, flush=True)
        srv.run()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError) as error:
        sys.exit(str(error))
