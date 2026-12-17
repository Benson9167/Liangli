#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
量力（Liangli）本地轻量 Web 服务
- 默认监听 http://127.0.0.1:8765（零外部依赖，纯 Python 3.12 标准库）
- 提供静态前端 + REST API，直接读写 data/liangli_state.json
"""
from __future__ import annotations

import argparse
import ctypes
import json
import mimetypes
import subprocess
import sys
import time
import urllib.error
import urllib.request
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

APP_DIR = Path(__file__).resolve().parent
WEB_DIR = APP_DIR / "web"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import core  # noqa: E402

WIDGET_RUNTIME_PATH = APP_DIR / "data" / "widget_runtime.json"
WIDGET_SCRIPT = APP_DIR / "float_widget.py"
_LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _is_pid_alive(pid: int) -> bool:
    if pid <= 0 or sys.platform != "win32":
        return False
    try:
        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
            return code.value == 259
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    except Exception:
        return False


def _widget_http(port: int, path: str, method: str = "GET", timeout: float = 0.4) -> dict | None:
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=b"{}" if method == "POST" else None,
        headers={"Content-Type": "application/json"} if method == "POST" else {},
        method=method,
    )
    try:
        with _LOCAL_OPENER.open(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception:
        return None


def get_widget_runtime() -> dict | None:
    try:
        if not WIDGET_RUNTIME_PATH.is_file():
            return None
        rt = json.loads(WIDGET_RUNTIME_PATH.read_text(encoding="utf-8"))
        if not isinstance(rt, dict):
            return None
        pid = int(rt.get("pid") or 0)
        port = int(rt.get("port") or 0)
        if not pid or not port or not _is_pid_alive(pid):
            return None
        res = _widget_http(port, "/status", "GET", timeout=0.45)
        if res and res.get("ok"):
            rt["visible"] = bool(res.get("visible", rt.get("visible", True)))
            rt["hwnd"] = int(res.get("hwnd") or rt.get("hwnd") or 0)
            return rt
    except Exception:
        pass
    return None


def get_widget_state() -> tuple[bool, bool, dict | None]:
    rt = get_widget_runtime()
    if not rt:
        return False, False, None
    return True, bool(rt.get("visible", True)), rt


def is_widget_open() -> bool:
    _, visible, _ = get_widget_state()
    return visible


def open_or_focus_widget() -> dict:
    running, visible, rt = get_widget_state()
    if running and rt:
        _widget_http(int(rt["port"]), "/show", "POST", timeout=0.8)
        return {"ok": True, "open": True, "running": True, "action": "focused" if visible else "shown"}
    pyw = Path(sys.executable).with_name("pythonw.exe")
    exe = str(pyw if pyw.is_file() else sys.executable)
    flags = (0x08000000 | 0x00000008) if sys.platform == "win32" else 0
    subprocess.Popen(
        [exe, "-X", "utf8", str(WIDGET_SCRIPT)],
        cwd=str(APP_DIR),
        creationflags=flags,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
    )
    for _ in range(70):
        time.sleep(0.1)
        running, visible, _ = get_widget_state()
        if running and visible:
            return {"ok": True, "open": True, "running": True, "action": "opened"}
    running, visible, _ = get_widget_state()
    return {"ok": running, "open": visible, "running": running, "action": "opened"}


def hide_widget() -> dict:
    running, _, rt = get_widget_state()
    if running and rt:
        _widget_http(int(rt["port"]), "/hide", "POST", timeout=0.8)
        for _ in range(12):
            time.sleep(0.05)
            running, visible, _ = get_widget_state()
            if not visible:
                break
    running, visible, _ = get_widget_state()
    return {"ok": True, "open": visible, "running": running, "action": "hidden"}


def quit_widget() -> dict:
    running, _, rt = get_widget_state()
    if running and rt:
        _widget_http(int(rt["port"]), "/quit", "POST", timeout=0.8)
        for _ in range(15):
            time.sleep(0.06)
            running, _, _ = get_widget_state()
            if not running:
                break
    running, visible, _ = get_widget_state()
    return {"ok": True, "open": visible, "running": running, "action": "quit"}

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


class LiangliHandler(BaseHTTPRequestHandler):
    server_version = "LiangliHTTP/1.0"

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        # 仅在控制台输出简短日志，避免噪音
        return

    def _send_json(self, payload: dict, status: int = 200) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(min(length, 1024 * 256))
        try:
            obj = json.loads(raw.decode("utf-8"))
            return obj if isinstance(obj, dict) else {}
        except Exception:
            return {}

    def _serve_static(self, rel_path: str) -> None:
        clean = rel_path.lstrip("/") or "index.html"
        target = (WEB_DIR / clean).resolve()
        if not str(target).startswith(str(WEB_DIR.resolve())) or not target.is_file():
            self._send_json({"ok": False, "error": "Not found"}, status=HTTPStatus.NOT_FOUND)
            return
        ctype, _ = mimetypes.guess_type(str(target))
        if target.suffix == ".js":
            ctype = "application/javascript; charset=utf-8"
        elif target.suffix == ".css":
            ctype = "text/css; charset=utf-8"
        elif target.suffix == ".html":
            ctype = "text/html; charset=utf-8"
        elif not ctype:
            ctype = "application/octet-stream"
        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/api/health":
            self._send_json({"ok": True, "app": "liangli", "version": 1})
            return
        if path == "/api/state":
            payload = core.get_payload()
            if "from=widget" not in parsed.query:
                running, visible, _ = get_widget_state()
                payload["widget_open"] = visible
                payload["widget_running"] = running
            self._send_json(payload)
            return
        if path == "/api/widget/status":
            running, visible, _ = get_widget_state()
            self._send_json({"ok": True, "open": visible, "running": running})
            return
        self._serve_static(path)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        body = self._read_json_body()

        if path == "/api/tasks":
            res = core.add_task(
                title=str(body.get("title") or ""),
                minutes=int(body.get("minutes") or 30),
                category=str(body.get("category") or "学习复习"),
                pool=str(body.get("pool") or "today"),
                urgent=bool(body.get("urgent")),
                actor=str(body.get("actor") or "user"),
                note=str(body.get("note") or ""),
                auto_backlog=bool(body.get("auto_backlog")),
            )
            status = 200 if (res.get("ok") or res.get("code") == "CAPACITY_FULL") else 400
            self._send_json(res, status=status)
            return

        if path == "/api/settings":
            res = core.update_settings(
                daily_cap_minutes=body.get("daily_cap_minutes"),
                course_load_factor=body.get("course_load_factor"),
                theme=body.get("theme"),
                actor=str(body.get("actor") or "user"),
            )
            self._send_json(res)
            return

        if path == "/api/rollover":
            res = core.rollover_day(actor=str(body.get("actor") or "user"))
            self._send_json(res)
            return

        if path == "/api/widget/open":
            self._send_json(open_or_focus_widget())
            return

        if path in ("/api/widget/hide", "/api/widget/close"):
            self._send_json(hide_widget())
            return

        if path == "/api/widget/quit":
            self._send_json(quit_widget())
            return

        if path == "/api/widget/toggle":
            res = hide_widget() if is_widget_open() else open_or_focus_widget()
            self._send_json(res)
            return

        if path == "/api/courses":
            res = core.add_today_course(
                title=str(body.get("title") or ""),
                minutes=int(body.get("minutes") or 85),
                start=str(body.get("start") or "14:00"),
                end=str(body.get("end") or "15:25"),
                location=str(body.get("location") or ""),
                teacher=str(body.get("teacher") or ""),
                actor=str(body.get("actor") or "user"),
            )
            self._send_json(res, status=200 if res.get("ok") else 400)
            return

        # /api/courses/<id>/<action>
        parts = [unquote(p) for p in path.strip("/").split("/")]
        if len(parts) == 4 and parts[0] == "api" and parts[1] == "courses":
            course_id, action = parts[2], parts[3]
            if action == "skip":
                skip_val = body.get("skipped") if "skipped" in body else None
                res = core.toggle_skip_course(
                    course_id,
                    skipped=skip_val,
                    actor=str(body.get("actor") or "user"),
                )
                self._send_json(res, status=200 if res.get("ok") else 404)
                return
            if action == "factor":
                res = core.set_course_load_factor(
                    course_id,
                    factor=body.get("load_factor"),
                    actor=str(body.get("actor") or "user"),
                )
                self._send_json(res, status=200 if res.get("ok") else 404)
                return
            if action == "delete":
                res = core.delete_today_course(course_id, actor=str(body.get("actor") or "user"))
                self._send_json(res, status=200 if res.get("ok") else 404)
                return

        # /api/tasks/<id>/<action>
        if len(parts) == 4 and parts[0] == "api" and parts[1] == "tasks":
            task_id, action = parts[2], parts[3]
            if action == "toggle":
                done_val = body.get("done") if "done" in body else None
                res = core.toggle_task(task_id, done=done_val, actor=str(body.get("actor") or "user"))
                self._send_json(res, status=200 if res.get("ok") else 404)
                return
            if action == "move":
                res = core.move_task(
                    task_id,
                    to_pool=str(body.get("to") or "backlog"),
                    actor=str(body.get("actor") or "user"),
                    force_urgent=bool(body.get("force_urgent")),
                )
                status = 200 if (res.get("ok") or res.get("code") == "CAPACITY_FULL") else 404
                self._send_json(res, status=status)
                return
            if action == "edit":
                res = core.edit_task(
                    task_id,
                    title=body.get("title"),
                    minutes=body.get("minutes"),
                    category=body.get("category"),
                    urgent=body.get("urgent"),
                    note=body.get("note"),
                    actor=str(body.get("actor") or "user"),
                )
                status = 200 if (res.get("ok") or res.get("code") == "CAPACITY_FULL") else 404
                self._send_json(res, status=status)
                return
            if action == "delete":
                res = core.delete_task(task_id, actor=str(body.get("actor") or "user"))
                self._send_json(res, status=200 if res.get("ok") else 404)
                return

        self._send_json({"ok": False, "error": f"Unknown endpoint: {path}"}, status=404)


def run_server(host: str = "127.0.0.1", port: int = 18765) -> None:
    core.load_state()
    httpd = ThreadingHTTPServer((host, port), LiangliHandler)
    print(f"[量力] 服务已启动：http://{host}:{port}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


def main() -> int:
    ap = argparse.ArgumentParser(description="量力本地工作台服务")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=18765)
    args = ap.parse_args()
    run_server(args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
