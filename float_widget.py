#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
量力（Liangli）桌面置顶待办浮窗（V1.4.1）
- 基于 pywebview (Windows 原生 WebView2) + pywin32 原生右下角系统托盘
- 启动窗口后 100% 零跨线程 .NET/self.window.* 调用：所有显示/隐藏/缩放/置顶/拖拽/关闭均走纯 ctypes 异步 Win32 API（自动释放 GIL）
- 最小化彻底隐藏进任务栏右下角折叠托盘（不占主任务栏），左键小猫图标随时唤起/收起
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import webview
import win32api
import win32con
import win32gui

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
POS_PATH = DATA_DIR / "widget_pos.json"
RUNTIME_PATH = DATA_DIR / "widget_runtime.json"
ICO_PATH = APP_DIR / "liangli.ico"
LAUNCH_PS1 = APP_DIR / "launch_liangli.ps1"
PORT = int(os.environ.get("LIANGLI_PORT", "18765"))
SERVER_URL = f"http://127.0.0.1:{PORT}"
WIDGET_URL = f"{SERVER_URL}/widget.html"
WIDGET_TITLE = "量力 · 桌面浮窗"

WIDGET_WIDTH = 364
INIT_HEIGHT = 420
ALPHAS = [1.0, 0.90, 0.78]

WM_TRAYICON = win32con.WM_USER + 20
WM_UPDATE_TIP = win32con.WM_USER + 21
CMD_TOGGLE = 1001
CMD_WORKBENCH = 1002
CMD_TOPMOST = 1003
CMD_QUIT = 1004

_LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

_user32 = ctypes.windll.user32
_dwmapi = ctypes.windll.dwmapi

GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
WS_EX_LAYERED = 0x00080000
HWND_TOPMOST = ctypes.c_void_p(-1)
HWND_NOTOPMOST = ctypes.c_void_p(-2)
HWND_TOP = ctypes.c_void_p(0)
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020
SWP_SHOWWINDOW = 0x0040
SWP_ASYNCWINDOWPOS = 0x4000
WM_CLOSE = 0x0010
WM_NCLBUTTONDOWN = 0x00A1
HTCAPTION = 2


# --- 纯 ctypes Win32 辅助（自动释放 GIL，永不阻塞 UI 线程）---
def _find_hwnd(title: str) -> int:
    try:
        return int(_user32.FindWindowW(None, title) or 0)
    except Exception:
        return 0


def _is_window(hwnd: int) -> bool:
    if not hwnd:
        return False
    try:
        return bool(_user32.IsWindow(ctypes.c_void_p(hwnd)))
    except Exception:
        return False


def _get_dpi(hwnd: int) -> int:
    if hwnd:
        try:
            dpi = int(_user32.GetDpiForWindow(ctypes.c_void_p(hwnd)))
            if dpi > 0:
                return dpi
        except Exception:
            pass
    return 96


def _get_window_rect(hwnd: int) -> list[int] | None:
    if not hwnd:
        return None
    try:
        rect = wintypes.RECT()
        if _user32.GetWindowRect(ctypes.c_void_p(hwnd), ctypes.byref(rect)):
            return [int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)]
    except Exception:
        pass
    return None


def _apply_win32_style(hwnd: int, topmost: bool, alpha: float) -> None:
    if not hwnd:
        return
    h = ctypes.c_void_p(hwnd)
    # 1. Win11 原生圆角 (DWMWA_WINDOW_CORNER_PREFERENCE = 33, DWMWCP_ROUND = 2)
    try:
        pref = ctypes.c_int(2)
        _dwmapi.DwmSetWindowAttribute(h, ctypes.c_uint(33), ctypes.byref(pref), ctypes.sizeof(pref))
    except Exception:
        pass
    # 2. 隐藏主任务栏图标（只留在右下角托盘）+ 按需透明度
    try:
        ex = int(_user32.GetWindowLongW(h, GWL_EXSTYLE))
        ex = (ex & ~WS_EX_APPWINDOW) | WS_EX_TOOLWINDOW
        if alpha < 0.99:
            ex |= WS_EX_LAYERED
        else:
            ex &= ~WS_EX_LAYERED
        _user32.SetWindowLongW(h, GWL_EXSTYLE, ex)
        if alpha < 0.99:
            _user32.SetLayeredWindowAttributes(h, 0, int(round(alpha * 255)), 0x02)
        z = HWND_TOPMOST if topmost else HWND_NOTOPMOST
        _user32.SetWindowPos(
            h, z, 0, 0, 0, 0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_FRAMECHANGED | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS,
        )
    except Exception:
        pass


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        if path.is_file():
            obj = json.loads(path.read_text(encoding="utf-8"))
            return obj if isinstance(obj, dict) else None
    except Exception:
        pass
    return None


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


def _http_json(url: str, method: str = "GET", body: dict[str, Any] | None = None, timeout: float = 1.5) -> dict[str, Any] | None:
    data = None
    headers: dict[str, str] = {}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with _LOCAL_OPENER.open(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception:
        return None


def check_existing_widget() -> bool:
    rt = _read_json(RUNTIME_PATH)
    if not rt:
        return False
    pid = int(rt.get("pid") or 0)
    port = int(rt.get("port") or 0)
    if not pid or not port or pid == os.getpid() or not _is_pid_alive(pid):
        return False
    res = _http_json(f"http://127.0.0.1:{port}/ping", timeout=0.6)
    if res and res.get("ok"):
        _http_json(f"http://127.0.0.1:{port}/show", method="POST", body={}, timeout=0.8)
        return True
    return False


def ensure_server_running() -> None:
    res = _http_json(f"{SERVER_URL}/api/health", timeout=0.6)
    if res and res.get("ok"):
        return
    pyw = Path(sys.executable).with_name("pythonw.exe")
    exe = str(pyw if pyw.is_file() else sys.executable)
    flags = 0x08000000 | 0x00000008
    subprocess.Popen(
        [exe, "-X", "utf8", str(APP_DIR / "server.py"), "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=str(APP_DIR),
        creationflags=flags,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
    )
    for _ in range(18):
        time.sleep(0.15)
        res = _http_json(f"{SERVER_URL}/api/health", timeout=0.5)
        if res and res.get("ok"):
            return


class WidgetBridge:
    """暴露给 widget.html 的 JS Bridge（全部异步/纯内存或 ctypes，绝不反向 Invoke WinForms）。"""

    def __init__(self, ctrl: "WidgetController") -> None:
        self._ctrl = ctrl

    def resize_height(self, height: int) -> dict[str, Any]:
        self._ctrl.resize_height(int(height))
        return {"ok": True}

    def toggle_topmost(self) -> dict[str, Any]:
        return {"ok": True, "topmost": self._ctrl.toggle_topmost()}

    def cycle_alpha(self) -> dict[str, Any]:
        return {"ok": True, "alpha": self._ctrl.cycle_alpha()}

    def open_workbench(self) -> dict[str, Any]:
        self._ctrl.open_workbench()
        return {"ok": True}

    def hide_to_tray(self) -> dict[str, Any]:
        threading.Thread(target=self._ctrl.hide_to_tray, daemon=True).start()
        return {"ok": True}

    def quit_app(self) -> dict[str, Any]:
        threading.Thread(target=self._ctrl.quit_app, daemon=True).start()
        return {"ok": True}

    def start_drag(self) -> dict[str, Any]:
        self._ctrl.start_drag()
        return {"ok": True}

    def save_position(self) -> dict[str, Any]:
        self._ctrl.save_position()
        return {"ok": True}

    def get_ui_flags(self) -> dict[str, Any]:
        return {"ok": True, "topmost": self._ctrl.topmost}

    def update_tray_tip(self, text: str) -> dict[str, Any]:
        self._ctrl.update_tray_tip(str(text or "量力 · 桌面待办浮窗"))
        return {"ok": True}


class TrayIconThread(threading.Thread):
    """独立消息泵线程托管 Windows 右下角系统托盘图标（仅在本线程内操作托盘）。"""

    def __init__(self, ctrl: "WidgetController") -> None:
        super().__init__(daemon=True)
        self.ctrl = ctrl
        self.hwnd: int = 0
        self.hicon: int = 0
        self.tip: str = "量力 · 桌面待办浮窗"
        self._pending_tip: str = self.tip
        self.wm_taskbar_created = win32gui.RegisterWindowMessage("TaskbarCreated")
        self._registered = False

    def run(self) -> None:
        wc = win32gui.WNDCLASS()
        wc.hInstance = win32api.GetModuleHandle(None)
        wc.lpszClassName = f"LiangliTrayClass_{os.getpid()}"
        wc.lpfnWndProc = self._wnd_proc
        try:
            class_atom = win32gui.RegisterClass(wc)
        except Exception:
            class_atom = wc.lpszClassName

        self.hwnd = win32gui.CreateWindow(
            class_atom,
            "LiangliTrayWindow",
            0,
            0,
            0,
            win32con.CW_USEDEFAULT,
            win32con.CW_USEDEFAULT,
            0,
            0,
            wc.hInstance,
            None,
        )
        self._load_icon()
        self._add_tray_icon()
        win32gui.PumpMessages()

    def _load_icon(self) -> None:
        if ICO_PATH.is_file():
            try:
                self.hicon = win32gui.LoadImage(
                    0,
                    str(ICO_PATH),
                    win32con.IMAGE_ICON,
                    0,
                    0,
                    win32con.LR_LOADFROMFILE | win32con.LR_DEFAULTSIZE,
                )
                return
            except Exception:
                pass
        self.hicon = win32gui.LoadIcon(0, win32con.IDI_APPLICATION)

    def _add_tray_icon(self) -> None:
        if not self.hwnd:
            return
        flags = win32gui.NIF_ICON | win32gui.NIF_MESSAGE | win32gui.NIF_TIP
        nid = (self.hwnd, 0, flags, WM_TRAYICON, self.hicon, self.tip[:120])
        try:
            win32gui.Shell_NotifyIcon(win32gui.NIM_ADD, nid)
            self._registered = True
        except Exception:
            pass

    def update_tip(self, text: str) -> None:
        cleaned = (text or "量力 · 桌面待办浮窗")[:120]
        if cleaned == self.tip:
            return
        self._pending_tip = cleaned
        if self.hwnd and self._registered:
            try:
                win32gui.PostMessage(self.hwnd, WM_UPDATE_TIP, 0, 0)
            except Exception:
                pass

    def remove(self) -> None:
        if self.hwnd and self._registered:
            try:
                win32gui.Shell_NotifyIcon(win32gui.NIM_DELETE, (self.hwnd, 0))
            except Exception:
                pass
            self._registered = False
        if self.hwnd:
            try:
                win32gui.PostMessage(self.hwnd, win32con.WM_CLOSE, 0, 0)
            except Exception:
                pass

    def _show_menu(self) -> None:
        menu = win32gui.CreatePopupMenu()
        toggle_label = "收进右下角托盘" if self.ctrl.visible else "显示待办浮窗"
        win32gui.AppendMenu(menu, win32con.MF_STRING, CMD_TOGGLE, toggle_label)
        win32gui.AppendMenu(menu, win32con.MF_STRING, CMD_WORKBENCH, "打开完整量力工作台")
        top_flags = win32con.MF_STRING | (win32con.MF_CHECKED if self.ctrl.topmost else 0)
        win32gui.AppendMenu(menu, top_flags, CMD_TOPMOST, "桌面置顶显示")
        win32gui.AppendMenu(menu, win32con.MF_SEPARATOR, 0, "")
        win32gui.AppendMenu(menu, win32con.MF_STRING, CMD_QUIT, "退出量力浮窗")

        pos = win32gui.GetCursorPos()
        win32gui.SetForegroundWindow(self.hwnd)
        win32gui.TrackPopupMenu(
            menu,
            win32con.TPM_LEFTALIGN | win32con.TPM_BOTTOMALIGN | win32con.TPM_RIGHTBUTTON,
            pos[0],
            pos[1],
            0,
            self.hwnd,
            None,
        )
        win32gui.PostMessage(self.hwnd, win32con.WM_NULL, 0, 0)
        win32gui.DestroyMenu(menu)

    def _wnd_proc(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        if msg == self.wm_taskbar_created:
            self._add_tray_icon()
            return 0
        if msg == WM_UPDATE_TIP:
            self.tip = self._pending_tip
            if self._registered:
                nid = (self.hwnd, 0, win32gui.NIF_TIP, WM_TRAYICON, self.hicon, self.tip)
                try:
                    win32gui.Shell_NotifyIcon(win32gui.NIM_MODIFY, nid)
                except Exception:
                    pass
            return 0
        if msg == WM_TRAYICON:
            if lparam == win32con.WM_LBUTTONUP:
                threading.Thread(target=self.ctrl.toggle_visibility, daemon=True).start()
            elif lparam == win32con.WM_RBUTTONUP:
                self._show_menu()
            return 0
        if msg == win32con.WM_COMMAND:
            cmd = win32gui.LOWORD(wparam)
            if cmd == CMD_TOGGLE:
                threading.Thread(target=self.ctrl.toggle_visibility, daemon=True).start()
            elif cmd == CMD_WORKBENCH:
                self.ctrl.open_workbench()
            elif cmd == CMD_TOPMOST:
                threading.Thread(target=self.ctrl.toggle_topmost, daemon=True).start()
            elif cmd == CMD_QUIT:
                threading.Thread(target=self.ctrl.quit_app, daemon=True).start()
            return 0
        if msg == win32con.WM_CLOSE:
            win32gui.DestroyWindow(hwnd)
            return 0
        if msg == win32con.WM_DESTROY:
            win32gui.PostQuitMessage(0)
            return 0
        return win32gui.DefWindowProc(hwnd, msg, wparam, lparam)


class WidgetController:
    def __init__(self, init_x: int = 0, init_y: int = 0) -> None:
        self.window: webview.Window | None = None
        self.hwnd: int = 0
        self.visible: bool = True
        self.topmost: bool = True
        self.alpha_idx: int = 0
        self.cur_x: int = init_x
        self.cur_y: int = init_y
        self.cur_h: int = INIT_HEIGHT
        self.control_port: int = 0
        self.httpd: ThreadingHTTPServer | None = None
        self.tray: TrayIconThread | None = None
        self._closing = False
        self._dragging = False
        self._lock = threading.Lock()

    def _get_hwnd(self) -> int:
        if self.hwnd and _is_window(self.hwnd):
            return self.hwnd
        h = _find_hwnd(WIDGET_TITLE)
        if h:
            self.hwnd = h
        return self.hwnd

    def _refresh_hwnd_and_style(self) -> None:
        hwnd = self._get_hwnd()
        if hwnd:
            _apply_win32_style(hwnd, self.topmost, ALPHAS[self.alpha_idx])
        self._write_runtime()

    def on_shown(self) -> None:
        threading.Timer(0.06, self._refresh_hwnd_and_style).start()

    def on_loaded(self) -> None:
        threading.Timer(0.08, self._refresh_hwnd_and_style).start()

    def _write_runtime(self) -> None:
        if self._closing:
            return
        hwnd = self._get_hwnd()
        rect = _get_window_rect(hwnd)
        _atomic_write_json(
            RUNTIME_PATH,
            {
                "pid": os.getpid(),
                "port": self.control_port,
                "hwnd": hwnd,
                "visible": self.visible,
                "topmost": self.topmost,
                "x": self.cur_x,
                "y": self.cur_y,
                "w": WIDGET_WIDTH,
                "h": self.cur_h,
                "rect": rect,
            },
        )

    def start_drag(self) -> None:
        if self._dragging or self._closing:
            return
        hwnd = self._get_hwnd()
        if not hwnd:
            return
        rect = _get_window_rect(hwnd)
        if not rect:
            return
        pt = wintypes.POINT()
        _user32.GetCursorPos(ctypes.byref(pt))
        ox = int(pt.x) - rect[0]
        oy = int(pt.y) - rect[1]
        vx = int(_user32.GetSystemMetrics(76))
        vy = int(_user32.GetSystemMetrics(77))
        vw = int(_user32.GetSystemMetrics(78)) or int(_user32.GetSystemMetrics(0)) or 1920
        vh = int(_user32.GetSystemMetrics(79)) or int(_user32.GetSystemMetrics(1)) or 1080
        self._dragging = True

        def _drag_loop() -> None:
            last_x, last_y = rect[0], rect[1]
            h_ptr = ctypes.c_void_p(hwnd)
            cur = wintypes.POINT()
            try:
                while not self._closing and self.visible:
                    if not (_user32.GetAsyncKeyState(0x01) & 0x8000):
                        break
                    _user32.GetCursorPos(ctypes.byref(cur))
                    nx = max(vx, min(int(cur.x) - ox, vx + vw - 60))
                    ny = max(vy, min(int(cur.y) - oy, vy + vh - 40))
                    if nx != last_x or ny != last_y:
                        last_x, last_y = nx, ny
                        _user32.SetWindowPos(
                            h_ptr,
                            0,
                            nx,
                            ny,
                            0,
                            0,
                            SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS,
                        )
                    time.sleep(0.008)
            finally:
                self._dragging = False
                self.save_position()

        threading.Thread(target=_drag_loop, daemon=True).start()

    def save_position(self) -> None:
        if not self.visible:
            return
        hwnd = self._get_hwnd()
        rect = _get_window_rect(hwnd)
        if not rect:
            return
        dpi = _get_dpi(hwnd)
        scale = dpi / 96.0
        self.cur_x = int(round(rect[0] / scale))
        self.cur_y = int(round(rect[1] / scale))
        _atomic_write_json(POS_PATH, {"x": self.cur_x, "y": self.cur_y})
        self._write_runtime()

    def resize_height(self, height: int) -> None:
        if not self.visible:
            return
        h = max(290, min(560, int(height)))
        if abs(h - self.cur_h) < 3:
            return
        hwnd = self._get_hwnd()
        if not hwnd:
            return
        self.cur_h = h
        dpi = _get_dpi(hwnd)
        scale = dpi / 96.0
        phys_w = int(round(WIDGET_WIDTH * scale))
        phys_h = int(round(h * scale))
        _user32.SetWindowPos(
            ctypes.c_void_p(hwnd),
            0,
            0,
            0,
            phys_w,
            phys_h,
            SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS,
        )
        self._write_runtime()

    def toggle_topmost(self) -> bool:
        self.topmost = not self.topmost
        hwnd = self._get_hwnd()
        if hwnd:
            z = HWND_TOPMOST if self.topmost else HWND_NOTOPMOST
            _user32.SetWindowPos(
                ctypes.c_void_p(hwnd), z, 0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS,
            )
        self._write_runtime()
        return self.topmost

    def cycle_alpha(self) -> float:
        self.alpha_idx = (self.alpha_idx + 1) % len(ALPHAS)
        alpha = ALPHAS[self.alpha_idx]
        hwnd = self._get_hwnd()
        if hwnd:
            _apply_win32_style(hwnd, self.topmost, alpha)
        return alpha

    def hide_to_tray(self) -> None:
        with self._lock:
            self.save_position()
            self.visible = False
            hwnd = self._get_hwnd()
            if hwnd:
                try:
                    _user32.ShowWindowAsync(ctypes.c_void_p(hwnd), 0)
                except Exception:
                    pass
            self._write_runtime()

    def show_from_tray(self) -> None:
        with self._lock:
            self.visible = True
            hwnd = self._get_hwnd()
            if hwnd:
                try:
                    _user32.ShowWindowAsync(ctypes.c_void_p(hwnd), 5)
                except Exception:
                    pass
                _apply_win32_style(hwnd, self.topmost, ALPHAS[self.alpha_idx])
                try:
                    z = HWND_TOPMOST if self.topmost else HWND_TOP
                    _user32.SetWindowPos(
                        ctypes.c_void_p(hwnd), z, 0, 0, 0, 0,
                        SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW | SWP_ASYNCWINDOWPOS,
                    )
                    _user32.SetForegroundWindow(ctypes.c_void_p(hwnd))
                except Exception:
                    pass
            self._write_runtime()

    def toggle_visibility(self) -> bool:
        if self.visible:
            self.hide_to_tray()
        else:
            self.show_from_tray()
        return self.visible

    def open_workbench(self) -> None:
        if LAUNCH_PS1.is_file():
            subprocess.Popen(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-WindowStyle",
                    "Hidden",
                    "-File",
                    str(LAUNCH_PS1),
                    "-Mode",
                    "app",
                ],
                cwd=str(APP_DIR),
                creationflags=0x08000000,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=True,
            )

    def update_tray_tip(self, text: str) -> None:
        if self.tray:
            self.tray.update_tip(text)

    def start_control_server(self) -> None:
        ctrl = self

        class ControlHandler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def _send(self, obj: dict[str, Any], code: int = 200) -> None:
                raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:
                if self.path == "/ping":
                    self._send({"ok": True, "pid": os.getpid()})
                elif self.path == "/status":
                    self._send({"ok": True, "pid": os.getpid(), "visible": ctrl.visible, "hwnd": ctrl.hwnd})
                else:
                    self._send({"ok": False}, HTTPStatus.NOT_FOUND)

            def do_POST(self) -> None:
                if self.path in ("/show", "/focus"):
                    ctrl.show_from_tray()
                    self._send({"ok": True, "visible": True})
                elif self.path in ("/hide", "/close"):
                    ctrl.hide_to_tray()
                    self._send({"ok": True, "visible": False})
                elif self.path == "/toggle":
                    vis = ctrl.toggle_visibility()
                    self._send({"ok": True, "visible": vis})
                elif self.path == "/quit":
                    self._send({"ok": True})
                    threading.Thread(target=ctrl.quit_app, daemon=True).start()
                else:
                    self._send({"ok": False}, HTTPStatus.NOT_FOUND)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), ControlHandler)
        self.control_port = int(self.httpd.server_address[1])
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def quit_app(self) -> None:
        if self._closing:
            return
        self._closing = True
        try:
            rt = _read_json(RUNTIME_PATH) or {}
            if int(rt.get("pid") or 0) == os.getpid():
                RUNTIME_PATH.unlink(missing_ok=True)
        except Exception:
            pass
        if self.tray:
            self.tray.remove()
        if self.httpd:
            try:
                self.httpd.shutdown()
            except Exception:
                pass
        hwnd = self._get_hwnd()
        if hwnd:
            try:
                _user32.PostMessageW(ctypes.c_void_p(hwnd), WM_CLOSE, 0, 0)
            except Exception:
                pass


def compute_initial_pos() -> tuple[int, int]:
    screens = webview.screens
    if screens:
        sw, sh = screens[0].width, screens[0].height
    else:
        sw, sh = 1440, 900
    pos = _read_json(POS_PATH) or {}
    x = int(pos.get("x", sw - WIDGET_WIDTH - 24))
    y = int(pos.get("y", 42))
    x = max(8, min(x, sw - WIDGET_WIDTH - 8))
    y = max(8, min(y, sh - 120))
    return x, y


def main() -> int:
    if check_existing_widget():
        return 0
    ensure_server_running()

    x, y = compute_initial_pos()
    ctrl = WidgetController(init_x=x, init_y=y)
    ctrl.start_control_server()
    ctrl._write_runtime()

    ctrl.tray = TrayIconThread(ctrl)
    ctrl.tray.start()

    bridge = WidgetBridge(ctrl)
    win = webview.create_window(
        WIDGET_TITLE,
        WIDGET_URL,
        js_api=bridge,
        width=WIDGET_WIDTH,
        height=INIT_HEIGHT,
        x=x,
        y=y,
        resizable=False,
        frameless=True,
        easy_drag=False,
        shadow=True,
        on_top=True,
        background_color="#fffefa",
    )
    ctrl.window = win
    win.events.shown += ctrl.on_shown
    win.events.loaded += ctrl.on_loaded
    win.events.closed += ctrl.quit_app

    webview.start(gui="edgechromium", debug=False)
    ctrl.quit_app()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
