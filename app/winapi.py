# -*- coding: utf-8 -*-
"""Windows 层工具：窗口枚举、后台点击、取色、进程树、精准关闭。

只依赖 pywin32 + ctypes（系统自带），不读写游戏内存。
"""
from __future__ import annotations

import ctypes
import os
import socket
import subprocess
import time
from ctypes import wintypes

import win32con
import win32gui
import win32process
import win32api

# ---------------- ctypes 基础 ----------------
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

TH32CS_SNAPPROCESS = 0x00000002
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SYNCHRONIZE = 0x00100000
PROCESS_TERMINATE = 0x0001
WAIT_TIMEOUT = 0x00000102
MAX_PATH = 260
CREATE_NO_WINDOW = 0x08000000
CLR_INVALID = 0xFFFFFFFF


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),  # ULONG_PTR
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * MAX_PATH),
    ]


kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
kernel32.Process32FirstW.restype = wintypes.BOOL
kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
kernel32.Process32NextW.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel32.WaitForSingleObject.restype = wintypes.DWORD
kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
kernel32.TerminateProcess.restype = wintypes.BOOL

user32.GetDC.argtypes = [wintypes.HWND]
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.ReleaseDC.restype = ctypes.c_int
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostMessageW.restype = wintypes.BOOL
user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetClientRect.restype = wintypes.BOOL
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.SetWindowPos.argtypes = [
    wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
    ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.SetWindowPos.restype = wintypes.BOOL
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = wintypes.LONG
user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
user32.SetWindowLongW.restype = wintypes.LONG
user32.SetLayeredWindowAttributes.argtypes = [
    wintypes.HWND, wintypes.COLORREF, wintypes.BYTE, wintypes.DWORD]
user32.SetLayeredWindowAttributes.restype = wintypes.BOOL

gdi32.GetPixel.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
gdi32.GetPixel.restype = wintypes.DWORD
gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = ctypes.c_void_p
gdi32.SelectObject.argtypes = [wintypes.HDC, ctypes.c_void_p]
gdi32.SelectObject.restype = ctypes.c_void_p
gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
gdi32.DeleteObject.restype = wintypes.BOOL
gdi32.DeleteDC.argtypes = [wintypes.HDC]
gdi32.DeleteDC.restype = wintypes.BOOL
user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
user32.PrintWindow.restype = wintypes.BOOL

user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SendMessageW.restype = ctypes.c_ssize_t
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowRect.restype = wintypes.BOOL
user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
user32.ClientToScreen.restype = wintypes.BOOL
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
user32.AttachThreadInput.restype = wintypes.BOOL
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.SetCursorPos.restype = wintypes.BOOL
user32.mouse_event.argtypes = [wintypes.DWORD, wintypes.LONG, wintypes.LONG, wintypes.DWORD, ctypes.c_size_t]
user32.mouse_event.restype = None

gdi32.BitBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                         wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
gdi32.BitBlt.restype = wintypes.BOOL
gdi32.GetDIBits.restype = ctypes.c_int

kernel32.GetCurrentThreadId.restype = wintypes.DWORD

MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
SRCCOPY = 0x00CC0020
BI_RGB = 0

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
WS_EX_NOACTIVATE = 0x08000000
LWA_ALPHA = 0x00000002
HWND_BOTTOM = 1
SWP_FRAMECHANGED = 0x0020

AF_INET = 2
TCP_TABLE_OWNER_PID_ALL = 5
MIB_TCP_STATE_ESTAB = 5
ERROR_INSUFFICIENT_BUFFER = 122

try:
    iphlpapi = ctypes.WinDLL("iphlpapi", use_last_error=True)
except Exception:
    iphlpapi = None


class MIB_TCPROW_OWNER_PID(ctypes.Structure):
    _fields_ = [
        ("dwState", wintypes.DWORD),
        ("dwLocalAddr", wintypes.DWORD),
        ("dwLocalPort", wintypes.DWORD),
        ("dwRemoteAddr", wintypes.DWORD),
        ("dwRemotePort", wintypes.DWORD),
        ("dwOwningPid", wintypes.DWORD),
    ]


if iphlpapi is not None:
    iphlpapi.GetExtendedTcpTable.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD), wintypes.BOOL,
        wintypes.ULONG, ctypes.c_int, wintypes.ULONG]
    iphlpapi.GetExtendedTcpTable.restype = wintypes.DWORD


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


gdi32.GetDIBits.argtypes = [wintypes.HDC, ctypes.c_void_p, wintypes.UINT, wintypes.UINT,
                            ctypes.c_void_p, ctypes.POINTER(BITMAPINFO), wintypes.UINT]


# ---------------- 进程 ----------------
def snapshot_processes() -> dict[int, tuple[int, str]]:
    """返回 {pid: (ppid, exe_name)}。失败返回空 dict。"""
    result: dict[int, tuple[int, str]] = {}
    snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snap or int(snap) == INVALID_HANDLE_VALUE:
        return result
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        ok = kernel32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            result[int(entry.th32ProcessID)] = (
                int(entry.th32ParentProcessID), str(entry.szExeFile))
            ok = kernel32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snap)
    return result


def process_tree(root_pid: int) -> set[int]:
    """root 进程 + 其所有子孙进程 PID。用于判断游戏窗口归属。

    不包含祖先：本工具自己也是被 explorer/powershell 启动的，把祖先算进来
    会误把上号器自己的窗口（标题里也有“奶块”）当成游戏窗口。
    """
    try:
        root_pid = int(root_pid)
    except Exception:
        return set()
    if root_pid <= 0:
        return set()
    procs = snapshot_processes()
    if not procs:
        return {root_pid}
    children: dict[int, set[int]] = {}
    for pid, (ppid, _name) in procs.items():
        children.setdefault(ppid, set()).add(pid)

    tree = {root_pid}
    # 向下 BFS
    queue = [root_pid]
    while queue:
        cur = queue.pop(0)
        for child in children.get(cur, ()):
            if child not in tree:
                tree.add(child)
                queue.append(child)
    return tree


def image_path(pid: int) -> str:
    """取进程完整 exe 路径；取不到返回空串（权限不足很常见）。"""
    try:
        pid = int(pid)
    except Exception:
        return ""
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(1024)
        buf = ctypes.create_unicode_buffer(1024)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return buf.value
    except Exception:
        pass
    finally:
        kernel32.CloseHandle(handle)
    return ""


def process_alive(pid: int) -> bool:
    try:
        pid = int(pid)
    except Exception:
        return False
    if pid <= 0:
        return False
    handle = kernel32.OpenProcess(SYNCHRONIZE, False, pid)
    if not handle:
        return False
    try:
        return kernel32.WaitForSingleObject(handle, 0) == WAIT_TIMEOUT
    finally:
        kernel32.CloseHandle(handle)


def tree_contains_process(root_pid: int, name: str) -> bool:
    """进程树里是否有指定 exe 名的子进程（不依赖读取 exe 路径）。"""
    name = (name or "").lower()
    if not name:
        return False
    procs = snapshot_processes()
    tree = process_tree(root_pid)
    return any(pid in tree and exe.lower() == name for pid, (_ppid, exe) in procs.items())


def processes_for_dir(root: str) -> list[tuple[int, str, str]]:
    """返回目录下 netcraft.exe / updater.exe 进程 [(pid, exe, name)]。"""
    root_norm = os.path.normcase(os.path.abspath(root)).rstrip("\\")
    if not root_norm:
        return []
    found = []
    for pid, (_ppid, name) in snapshot_processes().items():
        if name.lower() not in ("netcraft.exe", "updater.exe"):
            continue
        path = image_path(pid)
        if not path:
            continue
        path_norm = os.path.normcase(os.path.abspath(path))
        if path_norm.startswith(root_norm + "\\"):
            found.append((pid, path, name))
    return found


def kill_process_tree(pid: int) -> bool:
    """结束进程及其子孙。优先 TerminateProcess（比 taskkill 稳定），失败再 taskkill。"""
    try:
        pid = int(pid)
    except Exception:
        return False
    tree = process_tree(pid) or {pid}
    for p in tree:
        handle = kernel32.OpenProcess(PROCESS_TERMINATE | SYNCHRONIZE, False, p)
        if not handle:
            continue
        try:
            kernel32.TerminateProcess(handle, 1)
        except Exception:
            pass
        finally:
            kernel32.CloseHandle(handle)

    deadline = time.time() + 3.0
    while time.time() < deadline:
        if not any(process_alive(p) for p in tree):
            return True
        time.sleep(0.1)

    # 兜底：还有残留就交给 taskkill /T
    try:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(pid)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW, timeout=15,
        )
    except Exception:
        pass
    time.sleep(0.5)
    return not any(process_alive(p) for p in tree)


def kill_dir_processes(root: str) -> int:
    """只结束指定游戏目录下的客户端进程，绝不误伤其它副本。"""
    killed = 0
    seen = set()
    for pid, _path, _name in processes_for_dir(root):
        if pid in seen:
            continue
        seen.add(pid)
        if kill_process_tree(pid):
            killed += 1
    return killed


def wait_dir_gone(root: str, timeout: float = 5.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not processes_for_dir(root):
            return True
        time.sleep(0.2)
    return not processes_for_dir(root)


# ---------------- 窗口 ----------------
def window_process_id(hwnd: int) -> int:
    try:
        return int(win32process.GetWindowThreadProcessId(hwnd)[1])
    except Exception:
        return 0


def cursor_pos() -> tuple[int, int]:
    try:
        return win32api.GetCursorPos()
    except Exception:
        return 0, 0


def window_at_point(x: int, y: int) -> int:
    try:
        return int(win32gui.WindowFromPoint((int(x), int(y))))
    except Exception:
        return 0


def screen_to_client(hwnd: int, x: int, y: int):
    try:
        return win32gui.ScreenToClient(int(hwnd), (int(x), int(y)))
    except Exception:
        return None


# 这些类名里的窗口即使标题带「奶块」也绝不是游戏窗口：
# 浏览器（DSH 网页/4399 登录页）、资源管理器（文件夹标题就叫「奶块后台上号器」）等。
# 以前按标题关键字放行，会把它们当成游戏，拾取出来的坐标就成了别的窗口的客户区坐标。
_NON_GAME_CLASS_HINTS = (
    "chrome", "wke", "cabinetwclass", "mozillawindow", "ieframe",
    "applicationframewindow", "msedge", "electron", "qt5", "qt6",
    "netcraftlauncher", "wails", "webview2", "chrome_widgetwin",
)


def is_non_game_window(hwnd: int) -> bool:
    """判断窗口是否明确属于启动器/浏览器/资源管理器等非游戏本体窗口。"""
    low = window_class(hwnd).lower()
    return any(hint in low for hint in _NON_GAME_CLASS_HINTS)


def is_login_window(hwnd: int) -> bool:
    """4399 登录 webview（类名含 wke）。"""
    return "wke" in window_class(hwnd).lower()


def is_game_window(hwnd: int, game_class: str = "") -> bool:
    """严格判断是不是游戏窗口。

    只认类名：配置的类名关键字（默认 CIrrDeviceWin32）、以 cirr 开头、或含 irrlicht。
    标题不参与判断——标题里带「奶块」的还有浏览器标签页和资源管理器窗口。
    """
    cls = window_class(hwnd)
    if not cls:
        return False
    low = cls.lower()
    for hint in _NON_GAME_CLASS_HINTS:
        if hint in low:
            return False
    ck = (game_class or "").strip().lower()
    if ck and ck in low:
        return True
    return low.startswith("cirr") or "irrlicht" in low


def resolve_click_target(hwnd: int, game_class: str = "", game_title: str = ""):
    """把鼠标位置下的窗口解析成 (可点击窗口, 'game'/'login', 类名)。
    只接受「游戏窗口」或「4399 登录窗口」；别的窗口一律返回 (0, '', 类名)。
    game_title 仅为兼容旧调用保留，已不参与判断。"""
    if not hwnd:
        return 0, "", ""
    cur = int(hwnd)
    for _ in range(8):
        if is_login_window(cur):
            return cur, "login", window_class(cur)
        if is_game_window(cur, game_class):
            return cur, "game", window_class(cur)
        try:
            parent = int(win32gui.GetParent(cur))
        except Exception:
            parent = 0
        if not parent:
            break
        cur = parent
    try:
        root = int(win32gui.GetAncestor(int(hwnd), win32con.GA_ROOT) or hwnd)
    except Exception:
        root = int(hwnd)
    if is_login_window(root):
        return root, "login", window_class(root)
    if is_game_window(root, game_class):
        return root, "game", window_class(root)
    return 0, "", window_class(root or hwnd)


def window_alive(hwnd: int) -> bool:
    try:
        return bool(win32gui.IsWindow(hwnd))
    except Exception:
        return False


def window_visible(hwnd: int) -> bool:
    try:
        return bool(win32gui.IsWindow(hwnd) and win32gui.IsWindowVisible(hwnd))
    except Exception:
        return False


def window_class(hwnd: int) -> str:
    try:
        return win32gui.GetClassName(hwnd)
    except Exception:
        return ""


def window_title(hwnd: int) -> str:
    try:
        return win32gui.GetWindowText(hwnd)
    except Exception:
        return ""


def client_size(hwnd: int) -> tuple[int, int]:
    rect = wintypes.RECT()
    try:
        if user32.GetClientRect(hwnd, ctypes.byref(rect)):
            return int(rect.right - rect.left), int(rect.bottom - rect.top)
    except Exception:
        pass
    return 0, 0


def enum_top_windows(visible_only: bool = False) -> list[dict]:
    """枚举顶层窗口。返回 [{hwnd, cls, title, pid, visible, width, height}]"""
    result: list[dict] = []

    def _cb(hwnd, _):
        try:
            visible = bool(win32gui.IsWindowVisible(hwnd))
            if visible_only and not visible:
                return True
            title = win32gui.GetWindowText(hwnd)
            cls = win32gui.GetClassName(hwnd)
            try:
                left, top, right, bottom = win32gui.GetWindowRect(hwnd)
                width, height = right - left, bottom - top
            except Exception:
                width = height = 0
            result.append({
                "hwnd": int(hwnd), "cls": cls, "title": title,
                "pid": window_process_id(hwnd), "visible": visible,
                "width": width, "height": height,
            })
        except Exception:
            pass
        return True

    try:
        win32gui.EnumWindows(_cb, None)
    except Exception:
        pass
    return result


def find_windows(class_key: str, title_key: str, visible_only: bool = True,
                 min_size: tuple[int, int] = (200, 150)) -> list[dict]:
    """按类名/标题关键字（不区分大小写）找游戏窗口。"""
    ck = (class_key or "").strip().lower()
    tk = (title_key or "").strip().lower()
    if not ck and not tk:
        return []
    found = []
    for w in enum_top_windows(visible_only=visible_only):
        if w["width"] < min_size[0] or w["height"] < min_size[1]:
            continue
        low_cls = w["cls"].lower()
        if any(hint in low_cls for hint in _NON_GAME_CLASS_HINTS):
            continue
        hit = (ck and ck in low_cls) or (tk and tk in w["title"].lower())
        if hit:
            found.append(w)
    return found


def find_wke_windows(pids: set[int] | None = None) -> list[dict]:
    """找 4399 登录 webview（类名含 wke）的可见窗口。
    返回 [{child, top, pid}]，child 是实际取色/点击的客户区窗口。
    pids 不为空时只枚举这些进程的顶层窗口，避免每次都扫全系统子窗口。"""
    pid_filter = {int(p) for p in pids} if pids else None
    results: list[dict] = []
    seen: set[int] = set()

    def _add(hwnd):
        if int(hwnd) in seen:
            return
        cls = window_class(hwnd)
        if "wke" not in cls.lower():
            return
        seen.add(int(hwnd))
        try:
            top = win32gui.GetAncestor(hwnd, win32con.GA_ROOT) or hwnd
        except Exception:
            top = hwnd
        results.append({"child": int(hwnd), "top": int(top), "pid": window_process_id(hwnd)})

    def _cb_child(hwnd, _):
        try:
            if win32gui.IsWindowVisible(hwnd):
                _add(hwnd)
        except Exception:
            pass
        return True

    def _cb_top(hwnd, _):
        try:
            if not win32gui.IsWindowVisible(hwnd):
                return True
            if pid_filter is not None and window_process_id(hwnd) not in pid_filter:
                return True
            _add(hwnd)
            win32gui.EnumChildWindows(hwnd, _cb_child, None)
        except Exception:
            pass
        return True

    try:
        win32gui.EnumWindows(_cb_top, None)
    except Exception:
        pass
    return results


def set_window_title(hwnd: int, title: str):
    try:
        win32gui.SetWindowText(hwnd, title)
    except Exception:
        pass


def close_window(hwnd: int):
    try:
        win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
    except Exception:
        pass


def show_no_activate(hwnd: int):
    """显示窗口但不抢焦点。"""
    try:
        user32.ShowWindow(int(hwnd), 4)  # SW_SHOWNOACTIVATE
    except Exception:
        pass


def set_dark_titlebar(hwnd: int, dark: bool):
    """让原生标题栏跟随深色主题（Win10 1809+ / Win11）。"""
    try:
        dwm = ctypes.WinDLL("dwmapi")
        value = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE 新旧编号
            try:
                if dwm.DwmSetWindowAttribute(
                        int(hwnd), attr, ctypes.byref(value),
                        ctypes.sizeof(value)) == 0:
                    return
            except Exception:
                continue
    except Exception:
        pass


def set_topmost(hwnd: int, on: bool):
    try:
        flags = win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE
        target = win32con.HWND_TOPMOST if on else win32con.HWND_NOTOPMOST
        win32gui.SetWindowPos(hwnd, target, 0, 0, 0, 0, flags)
    except Exception:
        pass


def stealth_hide_window(hwnd: int) -> dict | None:
    """无痕隐藏窗口（透明 + 穿透 + 不占任务栏 + 不抢焦点 + 置底）。

    绝不用 SW_HIDE，否则 Windows 会暂停渲染导致 PrintWindow 抓图全黑。
    """
    hwnd = int(hwnd or 0)
    if not hwnd or not window_alive(hwnd):
        return None
    try:
        ex = int(user32.GetWindowLongW(hwnd, GWL_EXSTYLE))
        saved = {"exstyle": ex}
        new_ex = (ex | WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE) & ~WS_EX_APPWINDOW
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_ex)
        user32.SetLayeredWindowAttributes(hwnd, 0, 1, LWA_ALPHA)
        flags = win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE | SWP_FRAMECHANGED
        user32.SetWindowPos(hwnd, HWND_BOTTOM, 0, 0, 0, 0, flags)
        return saved
    except Exception:
        return None


def restore_window_style(hwnd: int, saved: dict | None = None):
    """恢复被 stealth_hide_window 修改的窗口样式。"""
    hwnd = int(hwnd or 0)
    if not hwnd or not window_alive(hwnd):
        return
    try:
        ex = int(user32.GetWindowLongW(hwnd, GWL_EXSTYLE))
        if ex & WS_EX_LAYERED:
            user32.SetLayeredWindowAttributes(hwnd, 0, 255, LWA_ALPHA)
        if saved and "exstyle" in saved:
            target_ex = int(saved["exstyle"])
        else:
            target_ex = ex & ~(WS_EX_TOOLWINDOW | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE)
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, target_ex)
        flags = win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE | SWP_FRAMECHANGED
        user32.SetWindowPos(hwnd, win32con.HWND_NOTOPMOST, 0, 0, 0, 0, flags)
    except Exception:
        pass


def list_tcp_ports(pids: set[int] | list[int] | None, state: int = MIB_TCP_STATE_ESTAB) -> set[int]:
    """返回指定 PID 集合当前处于指定状态（默认 ESTABLISHED）的所有远端端口。"""
    if iphlpapi is None or not pids:
        return set()
    pid_set = {int(p) for p in pids if int(p) > 0}
    if not pid_set:
        return set()
    ports: set[int] = set()
    size = wintypes.DWORD(0)
    for _ in range(3):
        buf = ctypes.create_string_buffer(max(4, size.value)) if size.value > 0 else None
        res = int(iphlpapi.GetExtendedTcpTable(
            buf, ctypes.byref(size), False, AF_INET, TCP_TABLE_OWNER_PID_ALL, 0))
        if res == ERROR_INSUFFICIENT_BUFFER:
            continue
        if res != 0 or buf is None:
            return ports
        count = int(ctypes.cast(buf, ctypes.POINTER(wintypes.DWORD)).contents.value)
        if count <= 0:
            return ports
        max_rows = max(0, (len(buf) - 4) // ctypes.sizeof(MIB_TCPROW_OWNER_PID))
        n = min(count, max_rows)
        rows = (MIB_TCPROW_OWNER_PID * n).from_buffer(buf, 4)
        for r in rows:
            if int(r.dwOwningPid) in pid_set and int(r.dwState) == int(state):
                ports.add(int(socket.ntohs(int(r.dwRemotePort) & 0xFFFF)))
        return ports
    return ports


def has_tcp_connection(pids: set[int] | list[int] | None, remote_port: int = 4001) -> bool:
    """判断指定 PID 集合是否已建立到 remote_port 的 ESTABLISHED TCP 连接。"""
    try:
        port = int(remote_port)
    except Exception:
        return False
    if port <= 0:
        return False
    return port in list_tcp_ports(pids, MIB_TCP_STATE_ESTAB)


def find_game_windows(game_class: str = "", visible_only: bool = True,
                      min_size: tuple[int, int] = (200, 150)) -> list[dict]:
    """严格按类名枚举游戏窗口（不按标题，避免把浏览器/资源管理器当成游戏）。"""
    out = []
    for w in enum_top_windows(visible_only=visible_only):
        if w["width"] < min_size[0] or w["height"] < min_size[1]:
            continue
        if is_game_window(w["hwnd"], game_class):
            out.append(w)
    return out


def capture_client(hwnd: int):
    """GDI 抓窗口客户区，返回 (w, h, BGRA bytes, top-down)；失败返回 None。

    被别的窗口挡住也能抓到（读的是该窗口的重定向表面），用于「截图拾取」。
    """
    w, h = client_size(hwnd)
    if w <= 0 or h <= 0 or w > 8000 or h > 8000:
        return None
    hdc = user32.GetDC(int(hwnd))
    if not hdc:
        return None
    mem = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    old = gdi32.SelectObject(mem, bmp)
    try:
        if not gdi32.BitBlt(mem, 0, 0, w, h, hdc, 0, 0, SRCCOPY):
            return None
        bi = BITMAPINFO()
        bi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bi.bmiHeader.biWidth = w
        bi.bmiHeader.biHeight = -h          # 负高度 = 自上而下
        bi.bmiHeader.biPlanes = 1
        bi.bmiHeader.biBitCount = 32
        bi.bmiHeader.biCompression = BI_RGB
        buf = ctypes.create_string_buffer(w * h * 4)
        got = gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
        if got != h:
            return None
        return w, h, buf.raw
    except Exception:
        return None
    finally:
        try:
            gdi32.SelectObject(mem, old)
            gdi32.DeleteObject(bmp)
            gdi32.DeleteDC(mem)
            user32.ReleaseDC(int(hwnd), hdc)
        except Exception:
            pass


def _capture_printwindow(hwnd: int, flags: int):
    """用 PrintWindow 抓取窗口客户区，返回 (w, h, BGRA bytes)；失败返回 None。"""
    w, h = client_size(hwnd)
    if w <= 0 or h <= 0 or w > 8000 or h > 8000:
        return None
    screen_dc = user32.GetDC(0)
    if not screen_dc:
        return None
    mem_dc = gdi32.CreateCompatibleDC(screen_dc)
    if not mem_dc:
        user32.ReleaseDC(0, screen_dc)
        return None
    bmp = gdi32.CreateCompatibleBitmap(screen_dc, w, h)
    if not bmp:
        gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(0, screen_dc)
        return None
    old = gdi32.SelectObject(mem_dc, bmp)
    try:
        if not user32.PrintWindow(int(hwnd), mem_dc, int(flags)):
            return None
        bi = BITMAPINFO()
        bi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bi.bmiHeader.biWidth = w
        bi.bmiHeader.biHeight = -h
        bi.bmiHeader.biPlanes = 1
        bi.bmiHeader.biBitCount = 32
        bi.bmiHeader.biCompression = BI_RGB
        buf = ctypes.create_string_buffer(w * h * 4)
        got = gdi32.GetDIBits(mem_dc, bmp, 0, h, buf, ctypes.byref(bi), 0)
        if got != h:
            return None
        return w, h, buf.raw
    except Exception:
        return None
    finally:
        try:
            gdi32.SelectObject(mem_dc, old)
            gdi32.DeleteObject(bmp)
            gdi32.DeleteDC(mem_dc)
            user32.ReleaseDC(0, screen_dc)
        except Exception:
            pass


def _is_mostly_black(w: int, h: int, buf: bytes) -> bool:
    total = int(w) * int(h)
    if total <= 0 or len(buf) < total * 4:
        return True
    step = max(1, total // 2000)
    for i in range(0, total, step):
        o = i * 4
        if buf[o] > 8 or buf[o + 1] > 8 or buf[o + 2] > 8:
            return False
    return True


def capture_client_robust(hwnd: int):
    """稳健抓取窗口客户区：PrintWindow(RENDERFULLCONTENT) -> BitBlt -> PrintWindow(1)。

    返回第一个非空且非全黑的 (w, h, bgra_bytes)；若全部全黑但非空则返回第一份非空数据。
    """
    first_non_empty = None
    for fn in (
        lambda: _capture_printwindow(hwnd, 3),
        lambda: capture_client(hwnd),
        lambda: _capture_printwindow(hwnd, 1),
    ):
        res = fn()
        if res is None:
            continue
        if first_non_empty is None:
            first_non_empty = res
        w, h, buf = res
        if not _is_mostly_black(w, h, buf):
            return res
    return first_non_empty


def foreground_root() -> int:
    try:
        fg = int(user32.GetForegroundWindow() or 0)
        if not fg:
            return 0
        return int(win32gui.GetAncestor(fg, win32con.GA_ROOT) or fg)
    except Exception:
        return 0


def force_foreground(hwnd: int) -> bool:
    """把窗口切到前台（前台模拟点击需要）。失败返回 False。"""
    hwnd = int(hwnd)
    try:
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            time.sleep(0.3)
    except Exception:
        pass
    try:
        user32.SetForegroundWindow(hwnd)
    except Exception:
        pass
    time.sleep(0.12)
    if foreground_root() == hwnd:
        return True
    # 常见失败：调用方不是前台进程 → 临时附加到前台线程再抢一次
    try:
        fg = int(user32.GetForegroundWindow() or 0)
        tid_fg = int(user32.GetWindowThreadProcessId(fg, None)) if fg else 0
        tid_me = int(kernel32.GetCurrentThreadId())
        attached = False
        if tid_fg and tid_fg != tid_me:
            attached = bool(user32.AttachThreadInput(tid_fg, tid_me, True))
        user32.SetForegroundWindow(hwnd)
        if attached:
            user32.AttachThreadInput(tid_fg, tid_me, False)
    except Exception:
        pass
    time.sleep(0.12)
    return foreground_root() == hwnd


def post_click(hwnd: int, x: int, y: int) -> tuple[bool, int]:
    """后台左键点击：向窗口 PostMessage，不抢焦点、不移动鼠标。
    返回 (是否成功, Win32 错误码)。错误码 5 = 被 UIPI 拦（本程序权限低于游戏）。"""
    try:
        lp = ((int(y) & 0xFFFF) << 16) | (int(x) & 0xFFFF)
        ctypes.set_last_error(0)
        # 先补一个移动事件：不少游戏要先收到 WM_MOUSEMOVE 才会更新“当前指向哪个按钮”
        user32.PostMessageW(int(hwnd), win32con.WM_MOUSEMOVE, 0, lp)
        time.sleep(0.01)
        ok1 = bool(user32.PostMessageW(int(hwnd), win32con.WM_LBUTTONDOWN,
                                       win32con.MK_LBUTTON, lp))
        err = ctypes.get_last_error()
        time.sleep(0.02)
        ctypes.set_last_error(0)
        ok2 = bool(user32.PostMessageW(int(hwnd), win32con.WM_LBUTTONUP, 0, lp))
        err = err or ctypes.get_last_error()
        return (ok1 and ok2), err
    except Exception:
        return False, -1


def send_click(hwnd: int, x: int, y: int) -> tuple[bool, int]:
    """同步版消息点击（SendMessage）。某些游戏只认同步消息。"""
    try:
        lp = ((int(y) & 0xFFFF) << 16) | (int(x) & 0xFFFF)
        ctypes.set_last_error(0)
        user32.SendMessageW(int(hwnd), win32con.WM_MOUSEMOVE, 0, lp)
        time.sleep(0.01)
        user32.SendMessageW(int(hwnd), win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lp)
        err = ctypes.get_last_error()
        time.sleep(0.02)
        user32.SendMessageW(int(hwnd), win32con.WM_LBUTTONUP, 0, lp)
        err = err or ctypes.get_last_error()
        return (err == 0), err
    except Exception:
        return False, -1


def input_click(hwnd: int, x: int, y: int) -> tuple[bool, int]:
    """前台模拟点击：窗口切前台 → 移动真实光标 → mouse_event 左键。
    游戏完全忽略合成消息时用这个，代价是会抢一次前台和鼠标。"""
    hwnd = int(hwnd)
    try:
        if not hwnd or not win32gui.IsWindow(hwnd):
            return False, 0xFFFF
    except Exception:
        return False, 0xFFFF
    if not force_foreground(hwnd):
        return False, 5
    try:
        sx, sy = win32gui.ClientToScreen(hwnd, (int(x), int(y)))
    except Exception:
        return False, 0
    try:
        user32.SetCursorPos(int(sx), int(sy))
        time.sleep(0.05)
        user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
        time.sleep(0.05)
        user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
        return True, 0
    except Exception:
        return False, -1


def click(hwnd: int, x: int, y: int, mode: str = "auto") -> tuple[bool, int, str]:
    """按模式点击，返回 (是否成功, 错误码, 实际用的模式)。

    post  = 后台消息（默认，不抢焦点）
    send  = 同步消息
    input = 前台模拟（抢前台，但游戏一定会认）
    auto  = 先 post；被 UIPI 拦住就自动转 input
    """
    mode = (mode or "auto").strip().lower()
    if mode == "post":
        ok, err = post_click(hwnd, x, y)
        return ok, err, "post"
    if mode == "send":
        ok, err = send_click(hwnd, x, y)
        return ok, err, "send"
    if mode == "input":
        ok, err = input_click(hwnd, x, y)
        return ok, err, "input"
    ok, err = post_click(hwnd, x, y)
    if ok:
        return True, 0, "post"
    if err == 5:
        ok2, err2 = input_click(hwnd, x, y)
        return ok2, err2, "input"
    ok2, err2 = send_click(hwnd, x, y)
    if ok2:
        return True, 0, "send"
    return False, err or err2, "post"


def get_pixel(hwnd: int, x: int, y: int):
    """读取窗口客户区坐标颜色，返回 (r,g,b)；失败返回 None。"""
    hdc = user32.GetDC(int(hwnd))
    if not hdc:
        return None
    try:
        v = int(gdi32.GetPixel(hdc, int(x), int(y)))
        if v == CLR_INVALID or v < 0:
            return None
        return (v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF)
    except Exception:
        return None
    finally:
        user32.ReleaseDC(int(hwnd), hdc)


def printwindow_pixel(hwnd: int, x: int, y: int):
    """用 PrintWindow 抓取窗口客户区并取色。

    用于 D3D/CEF 窗口：GetDC+GetPixel 在这种窗口上可能一直返回黑，
    PrintWindow(PW_RENDERFULLCONTENT) 能拿到实际渲染内容。
    """
    w, h = client_size(hwnd)
    if w <= 0 or h <= 0 or x < 0 or y < 0 or x >= w or y >= h:
        return None
    screen_dc = user32.GetDC(0)
    if not screen_dc:
        return None
    mem_dc = gdi32.CreateCompatibleDC(screen_dc)
    if not mem_dc:
        user32.ReleaseDC(0, screen_dc)
        return None
    bmp = gdi32.CreateCompatibleBitmap(screen_dc, w, h)
    if not bmp:
        gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(0, screen_dc)
        return None
    old = gdi32.SelectObject(mem_dc, bmp)
    px = None
    try:
        ok = user32.PrintWindow(int(hwnd), mem_dc, 3)  # CLIENTONLY | RENDERFULLCONTENT
        if not ok:
            ok = user32.PrintWindow(int(hwnd), mem_dc, 1)  # CLIENTONLY
        if ok:
            v = int(gdi32.GetPixel(mem_dc, int(x), int(y)))
            if v != CLR_INVALID:
                px = (v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF)
    except Exception:
        px = None
    finally:
        try:
            gdi32.SelectObject(mem_dc, old)
            gdi32.DeleteObject(bmp)
            gdi32.DeleteDC(mem_dc)
            user32.ReleaseDC(0, screen_dc)
        except Exception:
            pass
    return px


def get_pixel_robust(hwnd: int, x: int, y: int, expected: str | None = None):
    """优先 PrintWindow 读取窗口自身渲染内容（不受隐藏透明/置底遮挡影响），失败时回退 GetPixel。"""
    target = hex_to_rgb(expected) if expected else None
    px = printwindow_pixel(hwnd, x, y)
    if px is not None and px != (0, 0, 0):
        return px
    if px == (0, 0, 0) and target == (0, 0, 0):
        return px
    px2 = get_pixel(hwnd, x, y)
    return px2 if px2 is not None else px


def hex_to_rgb(color: str):
    s = str(color or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        return None
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except Exception:
        return None


def color_matches(hwnd: int, x: int, y: int, color: str, sim: float = 0.92) -> bool:
    target = hex_to_rgb(color)
    if target is None:
        return False
    px = get_pixel_robust(hwnd, x, y, color)
    if px is None:
        return False
    diff = max(abs(px[i] - target[i]) for i in range(3))
    return diff <= int(round((1.0 - float(sim)) * 255))


def cmp_color_hwnd(hwnd: int, x: int, y: int, color: str, sim: float = 0.92) -> bool:
    """兼容中控台 py_color.cmp_color_hwnd 的命名。"""
    return color_matches(hwnd, x, y, color, sim)
