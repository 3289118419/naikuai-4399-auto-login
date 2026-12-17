# -*- coding: utf-8 -*-
"""奶块后台上号器 — 入口

奶块 updater.exe 需要管理员权限，正常启动会自动请求 UAC；
用 --no-elevate / --debug 可以普通权限调试界面与登录流程。
"""
from __future__ import annotations

import ctypes
import json
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(ROOT, "logs")
CRASH_FILE = os.path.join(LOG_DIR, "crash.log")
APP_ID = "Naikuai.BackgroundLauncher.1"


def _hide_console():
    """被 python.exe 启动时隐藏控制台（调试 bat 会保留）。"""
    try:
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            ctypes.windll.user32.ShowWindow(ctypes.c_void_p(hwnd), 0)
    except Exception:
        pass


def _setup_logging():
    f = None
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        f = open(os.path.join(LOG_DIR, "main.log"), "a", encoding="utf-8", buffering=1)
    except Exception:
        f = None
    if f is not None:
        if sys.stdout is None:
            sys.stdout = f
        if sys.stderr is None:
            sys.stderr = f

    def hook(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            with open(CRASH_FILE, "w", encoding="utf-8") as out:
                out.write(text)
        except Exception:
            pass
        try:
            ctypes.windll.user32.MessageBoxW(
                None, f"程序出错：\n{exc}\n\n详细日志：{CRASH_FILE}", "奶块后台上号器", 0x10)
        except Exception:
            pass

    sys.excepthook = hook


def _is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _pythonw_exe() -> str:
    exe = sys.executable or ""
    d, _n = os.path.split(exe)
    cand = os.path.join(d, "pythonw.exe")
    return cand if os.path.exists(cand) else exe


def _relaunch_as_admin() -> bool:
    """返回 True 表示已拉起管理员进程（当前进程应退出）。"""
    args = " ".join('"%s"' % a for a in sys.argv)
    try:
        ret = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", _pythonw_exe(), args, ROOT, 1)
    except Exception:
        return False
    return ret > 32


def _app_icon_path() -> str:
    default = os.path.join(ROOT, "app", "assets", "icon.png")
    try:
        with open(os.path.join(ROOT, "data", "config.json"), "r", encoding="utf-8") as f:
            cfg = json.load(f)
        path = str(cfg.get("icon_path", "") or "")
        if path:
            if not os.path.isabs(path):
                path = os.path.join(ROOT, path)
            if os.path.isfile(path):
                return path
    except Exception:
        pass
    return default


def main() -> int:
    if sys.platform != "win32":
        print("本程序只能在 Windows 上运行。")
        return 1
    if "--debug" not in sys.argv:
        _hide_console()
    _setup_logging()

    # 奶块的 updater.exe 需要管理员权限；如果游戏以管理员运行，本工具也必须同级，
    # 否则 PostMessage 会被 UIPI 拦截。取消 UAC 时仍以普通权限继续。
    if (not _is_admin() and "--no-elevate" not in sys.argv
            and "--debug" not in sys.argv and not os.environ.get("NK_NO_ELEVATE")):
        if _relaunch_as_admin():
            return 0
        ctypes.windll.user32.MessageBoxW(
            None,
            "未获得管理员权限，程序将以普通权限继续运行。\n"
            "奶块的 updater.exe 需要管理员权限，启动客户端会失败；\n"
            "可以先调试界面和 4399 登录。\n\n"
            "正式使用时请重新打开并允许 UAC。",
            "奶块后台上号器", 0x30)

    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QFont, QIcon
        from PySide6.QtWidgets import QApplication
    except Exception as e:
        ctypes.windll.user32.MessageBoxW(
            None,
            f"缺少 PySide6：{e}\n\n请先双击「安装依赖.bat」，或执行：\n"
            "py -3.12 -m pip install -r requirements.txt",
            "奶块后台上号器", 0x10)
        return 3

    try:
        import win32gui  # noqa: F401
    except Exception:
        ctypes.windll.user32.MessageBoxW(
            None,
            "缺少 pywin32，请先双击「安装依赖.bat」。",
            "奶块后台上号器", 0x10)
        return 4

    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:
        pass

    os.chdir(ROOT)
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("奶块后台上号器")
    app.setOrganizationName("NaikuaiTools")
    app.setStyle("Fusion")
    app.setFont(QFont("Microsoft YaHei UI", 9))

    icon_path = _app_icon_path()
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    from app.main_window import MainWindow
    win = MainWindow()
    if os.path.exists(icon_path):
        win.setWindowIcon(QIcon(icon_path))
    if not win.ensure_disclaimer():
        return 0
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
