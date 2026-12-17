# -*- coding: utf-8 -*-
"""后台上号引擎：账号持久化、4399 登录、cookie 写入、客户端拉起、后台窗口处理。"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
from collections import deque
from dataclasses import dataclass, field

from PySide6.QtCore import QObject, Signal

from . import naikuai_login
from . import vision
from . import winapi

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
LOG_DIR = os.path.join(BASE_DIR, "logs")
COOKIE_DIR = os.path.join(DATA_DIR, "cookies")
CONFIG_FILE = os.path.join(DATA_DIR, "config.json")
LIBRARY_DIR = os.path.join(BASE_DIR, "账号库")
ACCOUNTS_FILE = os.path.join(BASE_DIR, "账号列表.txt")  # 旧版单文件，仅用于迁移
LOG_FILE = os.path.join(LOG_DIR, "app.log")

ACCENT = "#0067C0"
AUTHOR = "白银与学渣12"
AUTHOR_QQ = "3289118419"

DEFAULT_CLICK_STEPS = [
    {"name": "登入区服", "enabled": True, "mode": "coord", "point": [1183, 463],
     "template": "", "threshold": 0.85, "offset": [0, 0],
     "target": "game", "row_height": 0, "delay": 2.0},
    {"name": "登入游戏", "enabled": True, "mode": "coord", "point": [903, 865],
     "template": "", "threshold": 0.85, "offset": [0, 0],
     "target": "game", "row_height": 0, "delay": 4.0},
    {"name": "步骤三", "enabled": False, "mode": "coord", "point": [-1, -1],
     "template": "", "threshold": 0.85, "offset": [0, 0],
     "target": "game", "row_height": 0, "delay": 1.5},
    {"name": "步骤四", "enabled": False, "mode": "coord", "point": [-1, -1],
     "template": "", "threshold": 0.85, "offset": [0, 0],
     "target": "game", "row_height": 0, "delay": 1.5},
    {"name": "步骤五", "enabled": False, "mode": "coord", "point": [-1, -1],
     "template": "", "threshold": 0.85, "offset": [0, 0],
     "target": "game", "row_height": 0, "delay": 1.5},
    {"name": "步骤六", "enabled": False, "mode": "coord", "point": [-1, -1],
     "template": "", "threshold": 0.85, "offset": [0, 0],
     "target": "game", "row_height": 0, "delay": 1.5},
]

DEFAULT_CONFIG = {
    "game_exe": "",
    "instance_root": "",
    "concurrent": 4,
    "reuse_cookie": True,
    "disclaimer_accepted": False,
    "use_updater": False,
    "hide_login_window": True,
    "auto_login_click": True,
    "auto_notice": True,
    "login_topmost": False,
    "quiet_launch": True,
    "theme": "light",
    "accent": ACCENT,
    "window_class": "CIrrDeviceWin32",
    "window_title": "奶块",
    "login_point": [357, 418],
    "login_color": "#ffffff",
    "notice_point": [1513, 203],
    "done_point": [522, 648],
    "done_color": "#e3cc0c",
    "login_detect": {
        "mode": "color",
        "template": "",
        "threshold": 0.85,
        "offset": [0, 0],
        "point": [357, 418],
        "color": "#ffffff",
    },
    "notice_detect": {
        "mode": "coord",
        "template": "",
        "threshold": 0.85,
        "offset": [0, 0],
        "point": [1513, 203],
    },
    "done_detect": {
        "mode": "combo",
        "port": 4001,
        "template": "",
        "threshold": 0.85,
        "point": [522, 648],
        "color": "#e3cc0c",
    },
    "active_library": "默认.txt",
    "rename_windows": True,
    "click_mode": "auto",
    "click_steps": [dict(s) for s in DEFAULT_CLICK_STEPS],
    "step_retries": 0,
    "extra_instances": [],
    "icon_path": "",
    "window": {"w": 1160, "h": 820},
}

_GAME_CANDIDATES = [
    r"C:\Program Files (x86)\netcraft_m4399\bin\netcraft.exe",
    r"C:\Program Files\netcraft_m4399\bin\netcraft.exe",
    r"D:\奶块\bin\netcraft.exe",
    r"E:\奶块\bin\netcraft.exe",
    os.path.join(os.path.dirname(BASE_DIR), "netcraft_m4399", "bin", "netcraft.exe"),
    r"C:\Program Files (x86)\netcraft_m4399\bin\updater.exe",
    r"C:\Program Files\netcraft_m4399\bin\updater.exe",
    r"D:\奶块\bin\updater.exe",
    r"E:\奶块\bin\updater.exe",
    os.path.join(os.path.dirname(BASE_DIR), "netcraft_m4399", "bin", "updater.exe"),
]

_INSTANCE_ROOT_CANDIDATES = [
    r"D:\奶块自动上号",
    r"D:\奶块多开",
    r"E:\奶块自动上号",
]

# 状态
ST_IDLE = "待机"
ST_QUEUED = "排队中"
ST_LOGIN = "登录中"
ST_STARTING = "启动中"
ST_WAIT = "等待窗口"
ST_POPUP = "处理弹窗"
ST_STEP = "执行步骤"
ST_RUNNING = "已上号"
ST_STOPPING = "停止中"
ST_STOPPED = "已停止"
ST_FAILED = "失败"
ST_EXITED = "已退出"


def cn_number(n: int) -> str:
    """1 -> 一，10 -> 十，12 -> 十二，20 -> 二十。"""
    digits = "零一二三四五六七八九"
    try:
        n = int(n)
    except Exception:
        return str(n)
    if n <= 0:
        return str(n)
    if n < 10:
        return digits[n]
    if n == 10:
        return "十"
    if n < 20:
        return "十" + digits[n - 10]
    if n < 100:
        return digits[n // 10] + "十" + (digits[n % 10] if n % 10 else "")
    return str(n)


# ======================= 文件 / 路径 =======================
def ensure_dirs():
    for d in (DATA_DIR, LOG_DIR, COOKIE_DIR):
        os.makedirs(d, exist_ok=True)


def _natural_key(name: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def sanitize_library_name(name: str) -> str:
    name = os.path.basename(str(name or "").strip())
    name = re.sub(r'[<>:"/\\|?*]', "_", name).strip(" .")
    if not name:
        name = "默认.txt"
    if not name.lower().endswith(".txt"):
        name += ".txt"
    return name[:80]


def ensure_library_dir() -> list[str]:
    """账号库目录：首次运行把旧的 账号列表.txt 迁进来，没有就建 默认.txt。"""
    os.makedirs(LIBRARY_DIR, exist_ok=True)
    marker = os.path.join(DATA_DIR, "library_migrated.flag")
    files = [f for f in os.listdir(LIBRARY_DIR)
             if os.path.isfile(os.path.join(LIBRARY_DIR, f)) and f.lower().endswith(".txt")]
    if not files:
        if not os.path.exists(marker) and os.path.isfile(ACCOUNTS_FILE):
            try:
                shutil.copy2(ACCOUNTS_FILE, os.path.join(LIBRARY_DIR, "账号列表.txt"))
            except Exception:
                pass
        files = [f for f in os.listdir(LIBRARY_DIR)
                 if os.path.isfile(os.path.join(LIBRARY_DIR, f)) and f.lower().endswith(".txt")]
        if not files and not os.path.isfile(os.path.join(LIBRARY_DIR, "默认.txt")):
            try:
                open(os.path.join(LIBRARY_DIR, "默认.txt"), "w", encoding="utf-8").close()
            except Exception:
                pass
    try:
        open(marker, "a", encoding="utf-8").close()
    except Exception:
        pass
    files = [f for f in os.listdir(LIBRARY_DIR)
             if os.path.isfile(os.path.join(LIBRARY_DIR, f)) and f.lower().endswith(".txt")]
    return sorted(files, key=_natural_key)


def library_files() -> list[str]:
    try:
        return ensure_library_dir()
    except Exception:
        return []


def library_path(name: str) -> str:
    return os.path.join(LIBRARY_DIR, sanitize_library_name(name))


def unique_library_name(name: str) -> str:
    name = sanitize_library_name(name)
    stem, ext = os.path.splitext(name)
    n = 1
    candidate = name
    while os.path.exists(os.path.join(LIBRARY_DIR, candidate)):
        n += 1
        candidate = f"{stem}_{n}{ext}"
    return candidate


def _step_template(i: int) -> dict:
    base = DEFAULT_CLICK_STEPS[i] if 0 <= i < len(DEFAULT_CLICK_STEPS) else DEFAULT_CLICK_STEPS[-1]
    return {
        "name": base["name"],
        "enabled": bool(base["enabled"]),
        "mode": str(base.get("mode", "coord")),
        "point": list(base["point"]),
        "template": str(base.get("template", "")),
        "threshold": float(base.get("threshold", 0.85)),
        "offset": list(base.get("offset", [0, 0])),
        "target": base["target"],
        "row_height": int(base["row_height"]),
        "delay": float(base["delay"]),
    }


def normalize_click_steps(raw, legacy: dict | None = None) -> list[dict]:
    """把配置里的点击步骤整理成固定 6 个；兼容旧版 server_* / enter_* 配置。"""
    legacy = legacy if isinstance(legacy, dict) else {}
    out = []
    src = raw if isinstance(raw, list) else None

    if src is None:
        # 旧版：server/enter 两个固定步骤
        out = [_step_template(i) for i in range(6)]
        pairs = (("server", 0), ("enter", 1))
        for prefix, idx in pairs:
            pt = legacy.get(f"{prefix}_point", [-1, -1])
            out[idx]["enabled"] = bool(legacy.get(f"{prefix}_enabled", True))
            out[idx]["point"] = _point_value(pt, -1)
            out[idx]["target"] = "login" if legacy.get(f"{prefix}_target") == "login" else "game"
            out[idx]["row_height"] = _clamp_int(legacy.get(f"{prefix}_row_height", 0), 0, 300)
            out[idx]["delay"] = _clamp_float(legacy.get(f"{prefix}_delay", 2.0), 0.0, 30.0)
        return out

    for i in range(6):
        item = _step_template(i)
        if i < len(src) and isinstance(src[i], dict):
            n = src[i]
            name = str(n.get("name", "") or "").strip()
            if name:
                item["name"] = name[:20]
            item["enabled"] = bool(n.get("enabled", item["enabled"]))
            item["mode"] = "image" if str(n.get("mode", item["mode"])) == "image" else "coord"
            item["point"] = _point_value(n.get("point", item["point"]), -1)
            item["template"] = str(n.get("template", item["template"]) or "").strip()
            item["threshold"] = _clamp_float(n.get("threshold", item["threshold"]), 0.50, 0.99)
            item["offset"] = _point_value(n.get("offset", item["offset"]), 0)
            item["target"] = "login" if str(n.get("target", item["target"])) == "login" else "game"
            item["row_height"] = _clamp_int(n.get("row_height", item["row_height"]), 0, 300)
            item["delay"] = _clamp_float(n.get("delay", item["delay"]), 0.0, 30.0)
        out.append(item)
    return out


def _point_value(value, default=-1):
    try:
        return [int(value[0]), int(value[1])]
    except Exception:
        return [int(default), int(default)]


def _clamp_int(value, lo, hi):
    try:
        return max(lo, min(hi, int(value)))
    except Exception:
        return lo


def _clamp_float(value, lo, hi):
    try:
        return max(lo, min(hi, float(value)))
    except Exception:
        return lo


def _norm_color(value, default: str) -> str:
    s = str(value or "").strip().lstrip("#").lower()
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) == 6 and all(c in "0123456789abcdef" for c in s):
        return "#" + s
    return default


def _merge_config(raw: dict) -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if not isinstance(raw, dict):
        return cfg
    for k, v in raw.items():
        if k == "window" and isinstance(v, dict):
            cfg["window"].update(v)
        elif k == "click_steps":
            cfg["click_steps"] = normalize_click_steps(v, raw)
        elif k in ("login_detect", "notice_detect", "done_detect") and isinstance(v, dict):
            cfg[k].update(v)
        elif k in cfg:
            cfg[k] = v
    if "click_steps" not in raw:
        cfg["click_steps"] = normalize_click_steps(None, raw)

    # 兼容旧配置扁平键 -> 嵌套结构
    ld = cfg["login_detect"]
    if "login_detect" not in raw:
        ld["point"] = _point_value(cfg.get("login_point"), 0)
        ld["color"] = _norm_color(cfg.get("login_color"), "#ffffff")
    ld["mode"] = str(ld.get("mode", "image")) if ld.get("mode") in ("image", "color", "off") else "image"
    ld["template"] = str(ld.get("template", "") or "").strip()
    ld["threshold"] = _clamp_float(ld.get("threshold", 0.85), 0.50, 0.99)
    ld["offset"] = _point_value(ld.get("offset", [0, 0]), 0)
    ld["point"] = _point_value(ld.get("point", cfg.get("login_point")), 0)
    ld["color"] = _norm_color(ld.get("color", cfg.get("login_color")), "#ffffff")
    cfg["login_point"] = list(ld["point"])
    cfg["login_color"] = ld["color"]

    nd = cfg["notice_detect"]
    if "notice_detect" not in raw:
        nd["point"] = _point_value(cfg.get("notice_point"), 0)
    nd["mode"] = str(nd.get("mode", "image")) if nd.get("mode") in ("image", "coord", "off") else "image"
    nd["template"] = str(nd.get("template", "") or "").strip()
    nd["threshold"] = _clamp_float(nd.get("threshold", 0.85), 0.50, 0.99)
    nd["offset"] = _point_value(nd.get("offset", [0, 0]), 0)
    nd["point"] = _point_value(nd.get("point", cfg.get("notice_point")), 0)
    cfg["notice_point"] = list(nd["point"])

    dd = cfg["done_detect"]
    if "done_detect" not in raw:
        dd["point"] = _point_value(cfg.get("done_point"), 0)
        dd["color"] = _norm_color(cfg.get("done_color"), "#e3cc0c")
    dd["mode"] = str(dd.get("mode", "combo")) if dd.get("mode") in ("combo", "tcp", "image", "color", "timeout") else "combo"
    dd["port"] = _clamp_int(dd.get("port", 4001), 1, 65535)
    dd["template"] = str(dd.get("template", "") or "").strip()
    dd["threshold"] = _clamp_float(dd.get("threshold", 0.85), 0.50, 0.99)
    dd["point"] = _point_value(dd.get("point", cfg.get("done_point")), 0)
    dd["color"] = _norm_color(dd.get("color", cfg.get("done_color")), "#e3cc0c")
    cfg["done_point"] = list(dd["point"])
    cfg["done_color"] = dd["color"]

    cfg["use_updater"] = bool(cfg.get("use_updater", False))
    cfg["disclaimer_accepted"] = bool(cfg.get("disclaimer_accepted", False))
    if "hide_login_window" not in raw and raw.get("login_topmost"):
        cfg["hide_login_window"] = False
    cfg["hide_login_window"] = bool(cfg.get("hide_login_window", True))
    if cfg["hide_login_window"]:
        cfg["login_topmost"] = False

    if not isinstance(cfg.get("extra_instances"), list):
        cfg["extra_instances"] = []
    cfg["extra_instances"] = [str(p) for p in cfg["extra_instances"] if str(p).strip()]
    cfg["icon_path"] = str(cfg.get("icon_path", "") or "")
    return cfg


def load_config() -> dict:
    ensure_dirs()
    cfg = None
    changed = False
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = _merge_config(json.load(f))
        except Exception:
            cfg = None
    if cfg is None:
        cfg = json.loads(json.dumps(DEFAULT_CONFIG))
        changed = True
    # 首次运行、或配置里的路径为空（例如发布包里的预设配置）：自动找客户端和现成的多开目录
    if not str(cfg.get("game_exe", "") or "").strip():
        for cand in _GAME_CANDIDATES:
            if os.path.isfile(cand):
                cfg["game_exe"] = cand
                changed = True
                break
    if not str(cfg.get("instance_root", "") or "").strip():
        for cand in _INSTANCE_ROOT_CANDIDATES:
            if os.path.isdir(cand) and len(scan_instances(cand)) >= 2:
                cfg["instance_root"] = cand
                changed = True
                break
    if changed:
        save_config(cfg)
    return cfg


def save_config(cfg: dict):
    ensure_dirs()
    tmp = CONFIG_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, CONFIG_FILE)


def find_game_exe(root: str) -> str:
    """在游戏根目录里找直启游戏本体 netcraft.exe。"""
    if not root:
        return ""
    for cand in (os.path.join(root, "bin", "netcraft.exe"), os.path.join(root, "netcraft.exe")):
        if os.path.isfile(cand):
            return cand
    return ""


def find_updater_exe(root: str) -> str:
    """在游戏根目录里找启动器 updater.exe。"""
    if not root:
        return ""
    for cand in (os.path.join(root, "bin", "updater.exe"), os.path.join(root, "updater.exe")):
        if os.path.isfile(cand):
            return cand
    return ""


def find_client_exe(root: str) -> str:
    """在游戏根目录里找可启动的客户端 exe（优先 netcraft.exe，其次 updater.exe）。"""
    return find_game_exe(root) or find_updater_exe(root)


def client_root_from_exe(exe: str) -> str:
    if not exe:
        return ""
    root = os.path.dirname(os.path.abspath(exe))
    if os.path.basename(root).lower() == "bin":
        root = os.path.dirname(root)
    return root


def scan_instances(root: str) -> list[str]:
    """扫描根目录下所有含 netcraft.exe / updater.exe 的游戏目录。"""
    if not root or not os.path.isdir(root):
        return []
    found: list[str] = []
    # 如果传入的就是一个游戏目录，只返回它本身，不再把 bin 当副本
    if find_client_exe(root):
        if os.path.basename(os.path.abspath(root)).lower() != "bin":
            return [os.path.abspath(root)]
        return []
    def _natural(name: str):
        return [int(t) if t.isdigit() else t.lower()
                for t in re.split(r"(\d+)", name)]

    try:
        for name in sorted(os.listdir(root), key=_natural):
            if name.lower() == "bin":
                continue
            p = os.path.join(root, name)
            if os.path.isdir(p) and find_client_exe(p):
                found.append(os.path.abspath(p))
    except Exception:
        pass
    # 去重
    out = []
    seen = set()
    for p in found:
        key = os.path.normcase(p)
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def _safe_name(account: str) -> str:
    safe = "".join(c for c in str(account) if c.isalnum() or c in "._-@")
    return safe or "unknown"


def cookie_archive_path(account: str) -> str:
    return os.path.join(COOKIE_DIR, _safe_name(account) + ".json")


def load_cookie_archive(account: str):
    p = cookie_archive_path(account)
    if not os.path.exists(p):
        return None
    try:
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
        cookies = data.get("cookies") if isinstance(data, dict) else None
        if naikuai_login.cookie_is_valid(cookies):
            return cookies
    except Exception:
        pass
    return None


def save_cookie_archive(account: str, cookies: dict):
    ensure_dirs()
    try:
        with open(cookie_archive_path(account), "w", encoding="utf-8") as f:
            json.dump({"account": account, "saved_at": time.time(),
                       "cookies": dict(cookies)}, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def clear_cookie_archive(account: str) -> bool:
    p = cookie_archive_path(account)
    try:
        if os.path.exists(p):
            os.remove(p)
            return True
    except Exception:
        pass
    return False


def _split_account_line(line: str):
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    if "|" in line:
        parts = [p.strip() for p in line.split("|")]
    elif "\t" in line:
        parts = [p.strip() for p in line.split("\t")]
    elif "," in line and len(line.split(",")) >= 2:
        parts = [p.strip() for p in line.split(",")]
    else:
        parts = [p.strip() for p in re.split(r"\s+", line)]
    parts = [p for p in parts if p]
    if len(parts) < 2:
        return None
    account, password = parts[0], parts[1]
    server = parts[2] if len(parts) >= 3 and parts[2] else "1"
    server = re.sub(r"[^0-9]", "", server) or "1"
    return account, password, server


def parse_accounts_text(text: str) -> list[tuple[str, str, str]]:
    out = []
    seen = set()
    for raw in str(text or "").replace("\ufeff", "").splitlines():
        item = _split_account_line(raw)
        if not item:
            continue
        account, password, server = item
        key = account.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append((account, password, server))
    return out


def load_accounts_from(path: str) -> list["Account"]:
    if not path or not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            text = f.read()
    except Exception:
        return []
    library = os.path.basename(path)
    return [Account(a, p, s, library=library) for a, p, s in parse_accounts_text(text)]


def count_accounts_in(path: str) -> int:
    if not path or not os.path.isfile(path):
        return 0
    try:
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            return len(parse_accounts_text(f.read()))
    except Exception:
        return 0


# ======================= 账号 =======================
@dataclass(eq=False)
class Account:
    account: str
    password: str
    server: str = "1"
    library: str = ""

    status: str = ST_IDLE
    action: str = "未启动"
    instance: str = ""
    pid: int = 0
    hwnd: int = 0
    cached: bool = False
    running: bool = False
    completed: bool = False
    window_no: int = 0
    window_name: str = ""

    stop_event: threading.Event = field(default_factory=threading.Event, repr=False)
    thread: threading.Thread | None = field(default=None, repr=False)
    login_seen: bool = field(default=False, repr=False)
    bind_time: float = field(default=0.0, repr=False)
    # 本账号启动出来的进程（updater / netcraft / 子进程），停止时只关这些，绝不误伤同目录其它账号的窗口
    owned_pids: set = field(default_factory=set, repr=False)
    launch_before: set = field(default_factory=set, repr=False)
    launch_claiming: bool = field(default=False, repr=False)
    # 当前是否占着并发位 / 实例目录（上号完成后两者都会释放，但窗口保留）
    slot_held: bool = field(default=False, repr=False)
    instance_held: bool = field(default=False, repr=False)

    def snapshot(self) -> dict:
        return {
            "account": self.account,
            "server": self.server,
            "library": self.library,
            "status": self.status,
            "action": self.action,
            "instance": self.instance,
            "pid": self.pid,
            "window_name": self.window_name,
            "cached": self.cached,
            "running": self.running,
            "completed": self.completed,
        }


# ======================= 引擎 =======================
class Engine(QObject):
    row_changed = Signal(object)
    log_line = Signal(str)
    stats_changed = Signal(object)
    running_changed = Signal(int)
    library_changed = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        ensure_dirs()
        self._rotate_log()
        self.config = load_config()
        ensure_library_dir()
        self.library_path = self._resolve_library(self.config.get("active_library", ""))
        self.config["active_library"] = os.path.basename(self.library_path)
        save_config(self.config)
        self.accounts: list[Account] = load_accounts_from(self.library_path)
        for a in self.accounts:
            a.cached = load_cookie_archive(a.account) is not None

        self._lock = threading.RLock()
        self._hwnd_lock = threading.Lock()
        self._used_hwnds: set[int] = set()
        self._free_instances: list[str] = []
        self._busy_instances: set[str] = set()
        self._last_instances: list[str] = []
        # 并发/排队：令牌队列保证按选中顺序上号，_active_slots 是当前正在上号的账号数。
        # 不用 BoundedSemaphore，这样界面里改「并发」能立即对排队中的账号生效。
        self._slot_cond = threading.Condition(self._lock)
        self._slot_waiters: deque[tuple[object, threading.Event]] = deque()
        self._active_slots = 0
        self._threads: set[threading.Thread] = set()
        self._running_accounts: set["Account"] = set()
        self._window_numbers: set[int] = set()
        self._running_count = 0
        self._closing = False
        self._step_hint_logged = False

        self.refresh_instances()

    # ---------- 日志 ----------
    def _rotate_log(self):
        try:
            if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > 4 * 1024 * 1024:
                os.replace(LOG_FILE, LOG_FILE + ".1")
        except Exception:
            pass

    def log(self, msg: str):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        try:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass
        self.log_line.emit(line)

    # ---------- 配置 ----------
    def update_config(self, cfg: dict):
        self.config = _merge_config(cfg)
        save_config(self.config)
        self.refresh_instances()
        self.notify_concurrency_changed()
        for a in self.accounts:
            a.cached = load_cookie_archive(a.account) is not None
            self._emit_row(a)

    def save_config(self):
        save_config(self.config)

    # ---------- 账号库 ----------
    def _resolve_library(self, name: str) -> str:
        files = library_files()
        target = sanitize_library_name(name) if str(name or "").strip() else ""
        lower_map = {f.lower(): f for f in files}
        if target and target.lower() in lower_map:
            return os.path.join(LIBRARY_DIR, lower_map[target.lower()])
        for pref in ("账号列表.txt", "默认.txt"):
            if pref.lower() in lower_map:
                return os.path.join(LIBRARY_DIR, lower_map[pref.lower()])
        if files:
            return os.path.join(LIBRARY_DIR, files[0])
        path = os.path.join(LIBRARY_DIR, "默认.txt")
        try:
            open(path, "a", encoding="utf-8").close()
        except Exception:
            pass
        return path

    def library_name(self) -> str:
        return os.path.basename(self.library_path)

    def list_libraries(self) -> list[str]:
        return library_files()

    def count_library(self, name: str) -> int:
        return count_accounts_in(library_path(name))

    def library_info(self) -> dict:
        return {
            "name": self.library_name(),
            "path": self.library_path,
            "count": len(self.accounts),
        }

    def _activate_library(self, path: str, log: bool = True):
        self.library_path = path
        self.config["active_library"] = os.path.basename(path)
        save_config(self.config)
        self.accounts = load_accounts_from(path)
        for a in self.accounts:
            a.cached = load_cookie_archive(a.account) is not None
        self.refresh_instances()
        if log:
            name = os.path.basename(path)
            msg = f"已切换账号库：{name}（{len(self.accounts)} 个账号）"
            others = [a for a in self.running_accounts() if a.library != name]
            if others:
                msg += f"；其他账号库仍在运行 {len(others)} 个账号，不会中断"
            self.log(msg)
        self.library_changed.emit(self.library_info())

    def switch_library(self, name: str):
        """切换账号库。其他账号库正在运行的账号保留在后台继续，不受影响。"""
        name = sanitize_library_name(name)
        if name not in self.list_libraries():
            return False, f"账号库不存在：{name}"
        if name == self.library_name():
            return True, ""
        self._activate_library(os.path.join(LIBRARY_DIR, name))
        return True, ""

    def import_library(self, src_path: str):
        if not src_path or not os.path.isfile(src_path):
            return None, "文件不存在"
        name = unique_library_name(os.path.basename(src_path))
        dest = os.path.join(LIBRARY_DIR, name)
        try:
            shutil.copy2(src_path, dest)
        except Exception as e:
            return None, f"导入失败：{e}"
        self.log(f"已导入账号库：{name}（{count_accounts_in(dest)} 个账号）")
        return name, ""

    def create_library(self, name: str):
        name = sanitize_library_name(name)
        path = os.path.join(LIBRARY_DIR, name)
        if os.path.exists(path):
            return None, f"已存在：{name}"
        try:
            open(path, "w", encoding="utf-8").close()
        except Exception as e:
            return None, f"创建失败：{e}"
        self.log(f"已新建账号库：{name}")
        return name, ""

    def rename_library(self, old: str, new: str):
        old = sanitize_library_name(old)
        new = sanitize_library_name(new)
        if old == new:
            return True, ""
        old_path = os.path.join(LIBRARY_DIR, old)
        new_path = os.path.join(LIBRARY_DIR, new)
        if not os.path.isfile(old_path):
            return False, f"账号库不存在：{old}"
        if os.path.exists(new_path):
            return False, f"目标文件已存在：{new}"
        if self.library_has_running(old):
            return False, "该账号库仍有账号在运行，请先停止后再重命名"
        try:
            os.rename(old_path, new_path)
        except Exception as e:
            return False, f"重命名失败：{e}"
        if old == self.library_name():
            self._activate_library(new_path, log=False)
            self.log(f"账号库已重命名：{old} → {new}")
        return True, ""

    def delete_library(self, name: str):
        name = sanitize_library_name(name)
        path = os.path.join(LIBRARY_DIR, name)
        if not os.path.isfile(path):
            return False, f"账号库不存在：{name}"
        if self.library_has_running(name):
            return False, "该账号库仍有账号在运行，请先停止后再删除"
        try:
            os.remove(path)
        except Exception as e:
            return False, f"删除失败：{e}"
        self.log(f"已删除账号库：{name}")
        if name == self.library_name():
            files = ensure_library_dir()
            self._activate_library(os.path.join(LIBRARY_DIR, files[0]))
        return True, ""

    # ---------- 实例 ----------
    def resolve_instances(self) -> list[str]:
        roots: list[str] = []
        root = str(self.config.get("instance_root", "") or "").strip()
        if root and os.path.isdir(root):
            roots.extend(scan_instances(root))
        for p in self.config.get("extra_instances", []) or []:
            p = str(p or "").strip()
            if p and os.path.isdir(p) and find_client_exe(p):
                roots.append(os.path.abspath(p))
        if not roots:
            exe = str(self.config.get("game_exe", "") or "").strip()
            source_root = client_root_from_exe(exe)
            if source_root and find_client_exe(source_root):
                roots.append(os.path.abspath(source_root))
        out = []
        seen = set()
        for p in roots:
            key = os.path.normcase(os.path.abspath(p))
            if key not in seen:
                seen.add(key)
                out.append(os.path.abspath(p))
        return out

    def refresh_instances(self) -> list[str]:
        roots = self.resolve_instances()
        with self._lock:
            self._last_instances = roots
            busy = set(self._busy_instances)
            self._free_instances = [r for r in roots if os.path.normcase(r) not in busy]
        return roots

    def instances(self) -> list[str]:
        return list(self._last_instances)

    def _acquire_instance(self, stop_event: threading.Event) -> str:
        while not stop_event.is_set() and not self._closing:
            with self._lock:
                if self._free_instances:
                    root = self._free_instances.pop(0)
                    self._busy_instances.add(os.path.normcase(root))
                    return root
            time.sleep(0.25)
        return ""

    def _release_instance(self, root: str):
        if not root:
            return
        with self._lock:
            self._busy_instances.discard(os.path.normcase(root))
            if (root and os.path.isdir(root)
                    and os.path.normcase(root) not in {os.path.normcase(p) for p in self._free_instances}):
                self._free_instances.append(root)

    # ---------- 账号持久化 ----------
    def save_accounts(self):
        path = self.library_path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        lines = [f"{a.account}|{a.password}|{a.server}" for a in self.accounts]
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines))
            if lines:
                f.write("\n")
        os.replace(tmp, path)

    def find_account(self, name: str):
        for a in self.accounts:
            if a.account == name:
                return a
        return None

    def add_accounts(self, rows: list[tuple[str, str, str]]) -> tuple[int, int]:
        """返回 (新增数, 跳过数)。"""
        existing = {a.account.lower() for a in self.accounts}
        added = skipped = 0
        for account, password, server in rows:
            account = str(account).strip()
            if not account or not password:
                skipped += 1
                continue
            if account.lower() in existing:
                skipped += 1
                continue
            a = Account(account, str(password), str(server or "1"),
                        library=self.library_name())
            a.cached = load_cookie_archive(account) is not None
            self.accounts.append(a)
            existing.add(account.lower())
            added += 1
        if added:
            self.save_accounts()
        return added, skipped

    def update_account(self, old: Account, account: str, password: str, server: str):
        old.account = account.strip()
        old.password = password
        old.server = str(server or "1")
        old.cached = load_cookie_archive(old.account) is not None
        self.save_accounts()
        self._emit_row(old)

    def remove_accounts(self, rows: list[Account]):
        for a in rows:
            if a.running:
                a.stop_event.set()
            if a in self.accounts:
                self.accounts.remove(a)
        self.save_accounts()

    # ---------- 缓存 ----------
    def clear_account_cache(self, rows: list[Account]) -> int:
        n = 0
        for a in rows:
            if clear_cookie_archive(a.account):
                n += 1
            a.cached = False
            self._emit_row(a)
        return n

    # ---------- 信号 ----------
    def _emit_row(self, a: Account):
        self.row_changed.emit(a.snapshot())

    def _set_status(self, a: Account, status: str, action: str | None = None):
        changed = (a.status != status) or (action is not None and a.action != action)
        a.status = status
        if action is not None:
            a.action = action
        if changed:
            self.row_changed.emit(a.snapshot())

    def _set_action(self, a: Account, action: str):
        if a.action != action:
            a.action = action
            self.row_changed.emit(a.snapshot())

    # ---------- 运行状态 ----------
    def running_accounts(self) -> list[Account]:
        """所有账号库中当前仍在排队/上号的账号（切换账号库后旧账号也算）。"""
        with self._lock:
            return [a for a in self._running_accounts if a.running]

    def library_has_running(self, name: str) -> bool:
        name = sanitize_library_name(name).lower()
        return any(str(a.library or "").lower() == name
                   for a in self.running_accounts())

    # ---------- 启动 / 停止 ----------
    def _concurrent_limit(self) -> int:
        try:
            return max(1, min(50, int(self.config.get("concurrent", 5))))
        except Exception:
            return 1

    def notify_concurrency_changed(self):
        """界面改了并发数：叫醒排队线程，立即按新并发继续上号。"""
        try:
            with self._slot_cond:
                self._slot_cond.notify_all()
        except Exception:
            pass

    def _acquire_slot(self, stop_event: threading.Event, token) -> bool:
        """按令牌队列轮到自己、且当前并发数未满时才进入上号。"""
        with self._slot_cond:
            try:
                while True:
                    if stop_event.is_set() or self._closing:
                        return False
                    # 被停止的排队账号直接丢弃，后面的账号自动补位
                    while self._slot_waiters and self._slot_waiters[0][1].is_set():
                        self._slot_waiters.popleft()
                    if (self._slot_waiters and self._slot_waiters[0][0] is token
                            and self._active_slots < self._concurrent_limit()):
                        self._slot_waiters.popleft()
                        self._active_slots += 1
                        return True
                    self._slot_cond.wait(timeout=0.25)
            finally:
                if any(t is token for t, _s in self._slot_waiters):
                    self._slot_waiters = deque(
                        x for x in self._slot_waiters if x[0] is not token)
                    self._slot_cond.notify_all()

    def _release_slot(self):
        with self._slot_cond:
            self._active_slots = max(0, self._active_slots - 1)
            self._slot_cond.notify_all()

    def start(self, rows: list[Account]):
        if self._closing:
            return
        instances = self.refresh_instances()
        if not instances:
            self.log("无法启动：没有找到游戏客户端。请在「设置」里选择 updater.exe 或 netcraft.exe")
            return

        concurrent = self._concurrent_limit()
        if len(instances) < concurrent:
            self.log(f"提示：可用实例 {len(instances)} 个，少于并发 {concurrent}，"
                     f"多出的账号会排队等待空闲实例（上完一个会释放实例，窗口保留）")

        started = 0
        for a in rows:
            if a.running:
                continue
            a.stop_event = threading.Event()
            a.running = True
            a.completed = False
            a.status = ST_QUEUED
            a.action = "等待空闲实例"
            a.instance = ""
            a.pid = 0
            a.hwnd = 0
            a.login_seen = False
            a.owned_pids = set()
            a.launch_before = set()
            a.launch_claiming = False
            a.slot_held = False
            a.instance_held = False
            self._emit_row(a)
            token = object()
            # 在启动线程前登记排队令牌，保证按账号选中顺序上号
            with self._slot_cond:
                self._slot_waiters.append((token, a.stop_event))
            t = threading.Thread(target=self._run_account,
                                 args=(a, a.stop_event, token), daemon=True)
            a.thread = t
            with self._lock:
                self._threads.add(t)
            t.start()
            started += 1
        if started:
            self.log(f"已加入启动队列：{started} 个账号")

    def stop(self, rows: list[Account]):
        n = 0
        for a in rows:
            if a.running:
                a.stop_event.set()
                self._set_status(a, ST_STOPPING, "正在停止…")
                n += 1
        if n:
            self.notify_concurrency_changed()
            self.log(f"正在停止 {n} 个账号…")

    def stop_all(self):
        self.stop(self.running_accounts())

    def shutdown(self, join_timeout: float = 4.0):
        """退出程序：停掉线程但保留已启动的游戏窗口，方便接着用群控。"""
        self._closing = True
        with self._lock:
            threads = list(self._threads)
            rows = list(self._running_accounts)
        for a in rows:
            a.stop_event.set()
        deadline = time.time() + join_timeout
        for t in threads:
            remain = deadline - time.time()
            if remain <= 0:
                break
            try:
                t.join(timeout=remain)
            except Exception:
                pass

    # ---------- 单账号流程 ----------
    def _run_account(self, a: Account, stop: threading.Event, token=None):
        instance = ""
        with self._lock:
            self._running_count += 1
            self._running_accounts.add(a)
            self.running_changed.emit(self._running_count)
        try:
            self._set_status(a, ST_QUEUED, "等待并发槽…")
            if not self._acquire_slot(stop, token):
                self._set_status(a, ST_STOPPED, "未启动")
                return
            a.slot_held = True

            instance = self._acquire_instance(stop)
            if not instance:
                self._set_status(a, ST_FAILED, "没有可用的游戏实例")
                self.log(f"[{a.account}] 没有可用的游戏实例，已跳过")
                return
            a.instance = instance
            a.instance_held = True
            self._emit_row(a)

            # 记录启动前该实例里已有的客户端进程：它们的窗口属于其它账号，不能动
            try:
                a.launch_before = {int(pid) for pid, _p, _n in winapi.processes_for_dir(instance)}
            except Exception:
                a.launch_before = set()
            # 清掉实例目录里的旧 cookies.dat，避免登录失败时串到上一个账号
            try:
                if naikuai_login.clear_cookies(self._bin_dir(instance)):
                    self.log(f"[{a.account}] 已清空实例里的旧登录态")
            except Exception:
                pass

            self._set_status(a, ST_LOGIN, "准备登录 4399…")
            cookies = self._prepare_cookies(a, stop)
            if stop.is_set() or self._closing:
                return
            if not cookies:
                self._set_status(a, ST_FAILED, "登录失败，请检查账号密码 / 验证码")
                self.log(f"[{a.account}] 登录失败，不启动客户端")
                return

            if not self._write_cookies(a, instance, cookies):
                self._set_status(a, ST_FAILED, "写入 cookies.dat 失败")
                return
            if stop.is_set() or self._closing:
                return

            self._set_status(a, ST_STARTING, "正在启动奶块…")
            if not self._launch(a, instance):
                self._set_status(a, ST_FAILED, "启动客户端失败")
                return
            a.launch_claiming = True
            self._refresh_owned(a, instance)

            if not self._wait_game_process(a, instance, stop):
                if not stop.is_set():
                    self._set_status(a, ST_FAILED, "客户端启动超时（未出现 netcraft.exe）")
                return

            self._set_status(a, ST_WAIT, "等待游戏窗口…")
            if not self._wait_window(a, instance, stop):
                if not stop.is_set():
                    self._set_status(a, ST_FAILED, "未找到游戏窗口（检查窗口类名/标题）")
                return

            self.log(f"[{a.account}] 已绑定游戏窗口 hwnd={a.hwnd}，开始后台处理登录弹窗")
            self._monitor(a, instance, stop)
        except Exception as e:
            self._set_status(a, ST_FAILED, f"异常：{e}")
            self.log(f"[{a.account}] 运行异常：{e!r}")
        finally:
            self._finish_account(a, instance)

    def _prepare_cookies(self, a: Account, stop: threading.Event):
        if self.config.get("reuse_cookie", True):
            cookies = load_cookie_archive(a.account)
            if cookies:
                puser = str(cookies.get("Puser") or "")
                if "@" not in a.account and puser and puser != a.account:
                    self.log(f"[{a.account}] 缓存属于 {puser}，已丢弃并重新登录")
                    clear_cookie_archive(a.account)
                else:
                    a.cached = True
                    self._emit_row(a)
                    self.log(f"[{a.account}] 复用登录缓存（跳过 4399 登录）")
                    return cookies

        self.log(f"[{a.account}] 开始自动登录 4399（首次识别验证码稍慢）…")

        def _log(msg):
            self.log(f"[{a.account}] {msg}")

        try:
            cookies = naikuai_login.do_login(
                a.account, a.password, logger=_log,
                should_stop=lambda: stop.is_set() or self._closing)
        except Exception as e:
            self.log(f"[{a.account}] 登录异常：{e}")
            cookies = None
        if cookies:
            save_cookie_archive(a.account, cookies)
            a.cached = True
            self._emit_row(a)
            self.log(f"[{a.account}] 登录成功，已缓存登录态")
        return cookies or None

    def _bin_dir(self, instance: str) -> str:
        exe = find_client_exe(instance)
        if exe:
            return os.path.dirname(os.path.abspath(exe))
        return os.path.join(instance, "bin")

    def _write_cookies(self, a: Account, instance: str, cookies: dict) -> bool:
        bin_dir = self._bin_dir(instance)
        try:
            naikuai_login.clear_cookies(bin_dir)
            n = naikuai_login.write_cookies_to_naikuai(cookies, bin_dir)
            target = naikuai_login.cookie_path(bin_dir)
            if n <= 0 or not os.path.exists(target) or os.path.getsize(target) <= 0:
                self.log(f"[{a.account}] cookies.dat 写入校验失败：{target}")
                return False
            self.log(f"[{a.account}] 已写入 {n} 条 cookies → {target}")
            return True
        except Exception as e:
            self.log(f"[{a.account}] 写入 cookies.dat 异常：{e}")
            return False

    def _launch(self, a: Account, instance: str) -> bool:
        use_updater = bool(self.config.get("use_updater", False))
        game_exe = find_game_exe(instance)
        upd_exe = find_updater_exe(instance)
        if use_updater:
            exe = upd_exe or game_exe
            cmd = [exe] if (exe and os.path.basename(exe).lower() == "updater.exe") else ([exe, "updater=1"] if exe else [])
        else:
            exe = game_exe or upd_exe
            cmd = [exe, "updater=1"] if (exe and os.path.basename(exe).lower() == "netcraft.exe") else ([exe] if exe else [])
        if not exe:
            self.log(f"[{a.account}] 实例目录里找不到 netcraft.exe / updater.exe：{instance}")
            return False
        try:
            si = subprocess.STARTUPINFO()
            if self.config.get("quiet_launch", True):
                si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                si.wShowWindow = 4  # SW_SHOWNOACTIVATE，尽量不抢焦点
            proc = subprocess.Popen(
                cmd, cwd=os.path.dirname(os.path.abspath(exe)),
                startupinfo=si, close_fds=True,
            )
            a.pid = int(proc.pid)
            mode_tip = "（跳过启动器）" if len(cmd) > 1 else "（经启动器）"
            self.log(f"[{a.account}] 启动客户端：{exe} {mode_tip}（pid={a.pid}）")
            return True
        except Exception as e:
            msg = str(e)
            if "740" in msg or "提升" in msg or "elevat" in msg.lower():
                self.log(f"[{a.account}] 启动失败：客户端需要管理员权限，"
                         f"请重新运行「启动.bat」并在授权弹窗点「是」")
            else:
                self.log(f"[{a.account}] 启动客户端失败：{e}")
            return False

    def _refresh_owned(self, a: Account, instance: str) -> set[int]:
        """刷新「属于本账号」的进程 PID。

        同一实例目录在窗口保留的情况下会被下一个账号继续使用，所以不能再用
        「目录下所有 netcraft.exe」判断归属；只认本账号启动的 updater 进程树，
        以及本次启动后新出现的 netcraft/updater（排除启动前就在的旧账号进程树）。
        """
        try:
            procs = winapi.snapshot_processes()
        except Exception:
            procs = {}

        def _descendants(roots: set[int]) -> set[int]:
            roots = {int(p) for p in roots if p}
            if not procs:
                return set(roots)
            children: dict[int, set[int]] = {}
            for pid, (ppid, _name) in procs.items():
                children.setdefault(int(ppid), set()).add(int(pid))
            out = set(roots)
            stack = list(roots)
            while stack:
                cur = stack.pop()
                for child in children.get(cur, ()):
                    if child not in out:
                        out.add(child)
                        stack.append(child)
            return out

        roots = set(a.owned_pids)
        if a.pid:
            roots.add(int(a.pid))
        if not a.launch_claiming:
            # 已绑定窗口后不再保留已经退出的旧 PID，避免 PID 被系统复用后误认
            try:
                roots = {p for p in roots if winapi.process_alive(p)}
            except Exception:
                pass
        owned = _descendants(roots)
        if a.launch_claiming and procs:
            before = {int(p) for p in a.launch_before}
            old_tree = _descendants(before)
            try:
                dir_pids = {int(pid) for pid, _p, _n in winapi.processes_for_dir(instance)}
            except Exception:
                dir_pids = set()
            for pid in dir_pids:
                if pid in owned or pid in before or pid in old_tree:
                    continue
                if pid in procs and procs[pid][1].lower() in ("netcraft.exe", "updater.exe"):
                    owned.add(pid)
            owned = _descendants(owned)
        a.owned_pids = owned
        return owned

    def _wait_game_process(self, a: Account, instance: str, stop: threading.Event,
                           timeout: float = 45.0) -> bool:
        deadline = time.time() + timeout
        last_note = 0.0
        while time.time() < deadline:
            if stop.is_set() or self._closing:
                return False
            owned = self._refresh_owned(a, instance)
            try:
                procs = winapi.snapshot_processes()
            except Exception:
                procs = {}
            found = any(pid in owned and name.lower() == "netcraft.exe"
                        for pid, (_ppid, name) in procs.items())
            if not found:
                # 万一客户端进程改名 / updater 自己建窗口，只要出现属于本账号的游戏窗口也算就绪
                try:
                    wins = winapi.find_windows(
                        self.config.get("window_class", ""),
                        self.config.get("window_title", ""))
                    found = any(w["pid"] in owned and not winapi.is_non_game_window(w["hwnd"])
                                for w in wins)
                except Exception:
                    found = False
            if found:
                time.sleep(2.0)  # 给窗口创建留时间
                self._refresh_owned(a, instance)
                return True
            now = time.time()
            if now - last_note > 5:
                last_note = now
                left = int(deadline - now)
                self._set_action(a, f"等待 netcraft.exe 出现（剩余 {left}s）")
            time.sleep(0.4)
        return False

    def _owned_pids(self, a: Account, instance: str) -> set[int]:
        return self._refresh_owned(a, instance)

    def _wait_window(self, a: Account, instance: str, stop: threading.Event,
                     timeout: float = 30.0) -> bool:
        deadline = time.time() + timeout
        last_note = 0.0
        while time.time() < deadline:
            if stop.is_set() or self._closing:
                return False
            pids = self._owned_pids(a, instance)
            wins = winapi.find_windows(
                self.config.get("window_class", ""), self.config.get("window_title", ""))
            for w in wins:
                if w["pid"] not in pids:
                    continue
                if winapi.is_non_game_window(w["hwnd"]):
                    continue
                with self._hwnd_lock:
                    if w["hwnd"] in self._used_hwnds:
                        continue
                    self._used_hwnds.add(w["hwnd"])
                a.hwnd = int(w["hwnd"])
                a.pid = int(w["pid"]) or a.pid
                self._refresh_owned(a, instance)
                a.launch_claiming = False
                try:
                    winapi.show_no_activate(a.hwnd)
                except Exception:
                    pass
                self._assign_window_name(a)
                self._emit_row(a)
                self.log(f"[{a.account}] 窗口：class={w['cls']} title={w['title'][:40]!r}")
                return True
            now = time.time()
            if now - last_note > 5:
                last_note = now
                left = int(deadline - now)
                self._set_action(a, f"等待游戏窗口（剩余 {left}s）")
            time.sleep(0.5)
        return False

    def _release_hwnd(self, a: Account):
        if not a.hwnd:
            return
        with self._hwnd_lock:
            self._used_hwnds.discard(int(a.hwnd))
        a.hwnd = 0

    # ---------- 窗口改名 / 登录步骤 ----------
    def _assign_window_name(self, a: Account):
        if not self.config.get("rename_windows", True):
            return
        with self._hwnd_lock:
            n = 1
            while n in self._window_numbers:
                n += 1
            self._window_numbers.add(n)
        a.window_no = n
        a.window_name = f"窗口{cn_number(n)}"
        try:
            winapi.set_window_title(a.hwnd, a.window_name)
            self.log(f"[{a.account}] 游戏窗口标题 → {a.window_name}")
        except Exception:
            pass

    def _release_window_name(self, a: Account):
        if a.window_no:
            with self._hwnd_lock:
                self._window_numbers.discard(a.window_no)
            a.window_no = 0
        a.window_name = ""

    def click_steps(self) -> list[dict]:
        """返回已启用且配置有效的点击步骤（最多 6 个，保持顺序）。"""
        out = []
        raw = self.config.get("click_steps") or []
        for i, s in enumerate(raw[:6]):
            if not isinstance(s, dict) or not s.get("enabled"):
                continue
            step_mode = "image" if str(s.get("mode", "coord")) == "image" else "coord"
            try:
                x, y = int(s.get("point", [-1, -1])[0]), int(s.get("point", [-1, -1])[1])
            except Exception:
                x = y = -1
            tpl = str(s.get("template", "") or "").strip()
            if step_mode == "image":
                if not vision.template_exists(tpl):
                    continue
            else:
                if x < 0 or y < 0:
                    continue
            out.append({
                "index": i,
                "name": str(s.get("name") or f"步骤{i + 1}")[:20],
                "mode": step_mode,
                "point": (x, y),
                "template": tpl,
                "threshold": _clamp_float(s.get("threshold", 0.85), 0.50, 0.99),
                "offset": _point_value(s.get("offset", [0, 0]), 0),
                "target": "login" if str(s.get("target", "game")) == "login" else "game",
                "row_height": _clamp_int(s.get("row_height", 0), 0, 300),
                "delay": _clamp_float(s.get("delay", 1.5), 0.0, 30.0),
            })
        return out

    def _click_step(self, a: Account, step: dict, wke_child: int = 0) -> str:
        """执行单步点击；返回 'ok' | 'wait' | 'fail'。"""
        target = step.get("target", "game")
        if target == "login":
            hwnd = int(wke_child or 0)
            target_label = "登录窗口"
        else:
            hwnd = int(a.hwnd or 0)
            target_label = "游戏窗口"
        if not hwnd or not winapi.window_alive(hwnd):
            return "fail"

        label = str(step.get("name") or "步骤")
        step_mode = step.get("mode", "coord")
        score_info = ""
        if step_mode == "image":
            tpl = str(step.get("template", "") or "")
            thr = float(step.get("threshold", 0.85) or 0.85)
            off = step.get("offset", [0, 0])
            res = vision.match_window_template(hwnd, tpl, threshold=thr, offset=off)
            if not res["ok"]:
                return "fail" if "不存在" in res.get("error", "") else "wait"
            if not res["matched"]:
                return "wait"
            x, y = int(res["x"]), int(res["y"])
            score_info = f" 识图={res['score']:.2f}"
        else:
            x, y = step.get("point", (0, 0))

        row_h = int(step.get("row_height", 0) or 0)
        if row_h > 0:
            try:
                server_no = int(str(a.server or "1").strip() or "1")
            except Exception:
                server_no = 1
            if server_no > 1:
                y += (server_no - 1) * row_h

        mode = str(self.config.get("click_mode", "auto") or "auto")
        try:
            ok, err, used = winapi.click(hwnd, x, y, mode)
        except Exception as e:
            ok, err, used = False, -1, mode
            self.log(f"[{a.account}] 点击步骤【{label}】异常：{e}")
        if not ok:
            hint = ""
            if err == 5:
                hint = "（权限不足：本程序必须管理员运行，否则消息会被 UIPI 拦截）"
            elif err == 0xFFFF:
                hint = "（窗口已失效）"
            self.log(f"[{a.account}] 点击步骤【{label}】失败："
                     f"({x},{y}) @ {target_label} mode={used} err={err}{hint}")
            return "fail"
        self.log(f"[{a.account}] 点击步骤【{label}】→ ({x},{y}) @ {target_label} [{used}]{score_info}")
        self._set_status(a, ST_STEP, f"执行【{label}】")
        return "ok"

    # ---------- 登录窗口 / 公告处理 ----------
    def _monitor(self, a: Account, instance: str, stop: threading.Event):
        a.bind_time = time.time()
        login_seen = False
        login_since = 0.0
        login_warned = False
        no_login_since = 0.0
        first_wke_seen = 0.0
        wke_gone_time = 0.0
        last_login_click = 0.0
        last_notice_click = 0.0
        topmost_hwnds: set[int] = set()
        hidden_wke: dict[int, dict] = {}
        empty_wke_scans = 0

        ld = dict(self.config.get("login_detect") or {})
        l_mode = str(ld.get("mode", "image") or "image")
        l_tpl = str(ld.get("template", "") or "")
        l_thr = float(ld.get("threshold", 0.85) or 0.85)
        l_off = ld.get("offset", [0, 0])
        lp = list(ld.get("point") or self.config.get("login_point") or [357, 418])
        lx, ly = int(lp[0]), int(lp[1])
        login_color = str(ld.get("color") or self.config.get("login_color") or "#ffffff")
        login_has_tpl = (l_mode == "image" and vision.template_exists(l_tpl))
        login_fallback_logged = False

        nd = dict(self.config.get("notice_detect") or {})
        n_mode = str(nd.get("mode", "image") or "image")
        n_tpl = str(nd.get("template", "") or "")
        n_thr = float(nd.get("threshold", 0.85) or 0.85)
        n_off = nd.get("offset", [0, 0])
        np_ = list(nd.get("point") or self.config.get("notice_point") or [1480, 188])
        nx, ny = int(np_[0]), int(np_[1])
        notice_has_tpl = (n_mode == "image" and vision.template_exists(n_tpl))
        notice_fallback_logged = False
        notice_seen_any = False
        notice_gone_since = 0.0

        dd = dict(self.config.get("done_detect") or {})
        d_mode = str(dd.get("mode", "combo") or "combo")
        d_port = int(dd.get("port", 4001) or 4001)
        d_tpl = str(dd.get("template", "") or "")
        d_thr = float(dd.get("threshold", 0.85) or 0.85)
        dp = list(dd.get("point") or self.config.get("done_point") or [522, 648])
        dx, dy = int(dp[0]), int(dp[1])
        done_color = str(dd.get("color") or self.config.get("done_color") or "#e3cc0c")
        done_has_tpl = (d_mode == "image" and vision.template_exists(d_tpl))
        done_fallback_logged = False
        tcp_first_seen = 0.0

        steps = self.click_steps()
        steps_active = bool(steps)
        click_mode = str(self.config.get("click_mode", "auto") or "auto")
        step_idx = 0
        steps_done = not steps_active
        steps_done_time = a.bind_time if steps_done else 0.0
        step_ready_at = a.bind_time
        step_wait_start = 0.0
        img_wait_start = 0.0
        retry_used = 0
        step_fail = 0
        try:
            step_retries = max(0, int(self.config.get("step_retries", 0) or 0))
        except Exception:
            step_retries = 0

        missing_steps = []
        raw_steps = self.config.get("click_steps") or []
        for i, s in enumerate(raw_steps[:6]):
            if not isinstance(s, dict) or not s.get("enabled"):
                continue
            sm = "image" if str(s.get("mode", "coord")) == "image" else "coord"
            if sm == "image":
                if not vision.template_exists(s.get("template", "")):
                    missing_steps.append(str(s.get("name") or f"步骤{i + 1}"))
            else:
                try:
                    px, py = int(s.get("point", [-1, -1])[0]), int(s.get("point", [-1, -1])[1])
                except Exception:
                    px = py = -1
                if px < 0 or py < 0:
                    missing_steps.append(str(s.get("name") or f"步骤{i + 1}"))
        if missing_steps and not self._step_hint_logged:
            self._step_hint_logged = True
            self.log(f"[点击步骤] {'/'.join(missing_steps)} 未配置坐标或模板图，将跳过；"
                     f"请到「设置 → 点击步骤」配置")
        if steps:
            self.log(f"[{a.account}] 点击步骤："
                     + " → ".join(s["name"] for s in steps))

        try:
            while not stop.is_set() and not self._closing:
                if not winapi.window_alive(a.hwnd):
                    self.log(f"[{a.account}] 游戏窗口已关闭")
                    self._set_status(a, ST_EXITED, "游戏窗口已关闭")
                    break
                if not winapi.window_visible(a.hwnd):
                    time.sleep(1.0)
                    continue
                if a.window_name and winapi.window_title(a.hwnd) != a.window_name:
                    try:
                        winapi.set_window_title(a.hwnd, a.window_name)
                    except Exception:
                        pass

                if a.completed:
                    time.sleep(1.0)
                    continue

                pids = self._owned_pids(a, instance)
                wke = winapi.find_wke_windows(pids)
                if not wke:
                    # 偶发全量扫描：CEF 登录窗口挂在别的顶层窗口下时也能兜住
                    empty_wke_scans += 1
                    if empty_wke_scans >= 8:
                        empty_wke_scans = 0
                        wke = [w for w in winapi.find_wke_windows() if w["pid"] in pids]
                else:
                    empty_wke_scans = 0
                now = time.time()

                if wke:
                    if first_wke_seen == 0.0:
                        first_wke_seen = now
                    if login_since == 0.0:
                        login_since = now

                    hide_login = bool(self.config.get("hide_login_window", True))
                    if hide_login:
                        if topmost_hwnds:
                            for h in list(topmost_hwnds):
                                winapi.set_topmost(h, False)
                            topmost_hwnds.clear()
                        for w in wke:
                            top = int(w["top"])
                            if top not in hidden_wke:
                                saved = winapi.stealth_hide_window(top)
                                if saved is not None:
                                    hidden_wke[top] = saved
                    else:
                        if hidden_wke:
                            for h, saved in list(hidden_wke.items()):
                                winapi.restore_window_style(h, saved)
                            hidden_wke.clear()
                        if self.config.get("login_topmost", False):
                            for w in wke:
                                if w["top"] not in topmost_hwnds:
                                    winapi.set_topmost(w["top"], True)
                                    topmost_hwnds.add(w["top"])

                    if not login_seen:
                        login_seen = True
                        self._set_status(a, ST_POPUP, "处理 4399 登录窗口…")
                        try:
                            cw, ch = winapi.client_size(wke[0]["child"])
                        except Exception:
                            cw = ch = 0
                        if l_mode == "off" or not self.config.get("auto_login_click", True):
                            self.log(f"[{a.account}] 检测到登录窗口 {len(wke)} 个（尺寸={cw}×{ch}，自动处理已关闭）")
                        elif login_has_tpl:
                            self.log(f"[{a.account}] 检测到登录窗口 {len(wke)} 个（尺寸={cw}×{ch}，识图模式，阈值 {l_thr:.2f}）")
                        else:
                            try:
                                _px = winapi.get_pixel_robust(wke[0]["child"], lx, ly, login_color)
                            except Exception:
                                _px = None
                            self.log(f"[{a.account}] 检测到登录窗口 {len(wke)} 个（尺寸={cw}×{ch}），"
                                     f"白点像素={_px}（期望 {login_color}）")
                            if cw > 0 and ch > 0 and (lx < 0 or ly < 0 or lx >= cw or ly >= ch):
                                self.log(f"[{a.account}] ⚠️ 登录白点坐标 ({lx},{ly}) 超出登录窗口尺寸 ({cw}×{ch})，"
                                         f"请在「设置 → 高级 → 登录白点」重新拾取 4399 登录窗口或恢复默认 (357,418)")
                    elif not login_warned and now - login_since > 15:
                        login_warned = True
                        self.log(f"[{a.account}] 登录窗口已存在 15s 未关闭："
                                 f"如登录缓存失效，右键「清除登录缓存」后再启动")
                        self._set_action(a, "登录窗口未关闭（可清除缓存重试）")
                    no_login_since = 0.0

                    if self.config.get("auto_login_click", True) and l_mode != "off":
                        if login_has_tpl:
                            for w in wke:
                                child = w["child"]
                                res = vision.match_window_template(
                                    child, l_tpl, threshold=l_thr, offset=l_off)
                                if res["matched"]:
                                    if now - last_login_click >= 1.5:
                                        last_login_click = now
                                        winapi.post_click(child, res["x"], res["y"])
                                        self.log(f"[{a.account}] 登录识图命中 ({res['score']:.2f}) → ({res['x']},{res['y']})")
                                        self._set_action(a, "处理 4399 登录窗口…（已识图点击）")
                                    break
                        else:
                            if l_mode == "image" and not login_fallback_logged:
                                login_fallback_logged = True
                                self.log(f"[{a.account}] 登录白点未配置模板图，回退到坐标取色 ({lx},{ly})")
                            for w in wke:
                                child = w["child"]
                                if winapi.color_matches(child, lx, ly, login_color, 0.92):
                                    if now - last_login_click >= 1.5:
                                        last_login_click = now
                                        winapi.post_click(child, lx, ly)
                                        self._set_action(a, "处理 4399 登录窗口…（已点击白点）")
                                    break

                    # 当前步骤如果点在登录窗口里，就在这里执行（白点登录之后）
                    if steps_active and not steps_done:
                        step = steps[step_idx]
                        if step["target"] == "login":
                            step_wait_start = 0.0
                            ready = (max(step_ready_at, first_wke_seen)
                                     + max(2.0, float(step["delay"])))
                            if now >= ready:
                                st_res = self._click_step(a, step, wke[0]["child"])
                                if st_res == "ok":
                                    step_idx += 1
                                    step_ready_at = time.time()
                                    img_wait_start = 0.0
                                    step_fail = 0
                                elif st_res == "wait":
                                    if img_wait_start == 0.0:
                                        img_wait_start = now
                                    elif now - img_wait_start >= 15.0:
                                        self.log(f"[{a.account}] 点击步骤【{step['name']}】识图超时，跳过")
                                        step_idx += 1
                                        step_ready_at = time.time()
                                        img_wait_start = 0.0
                                        step_fail = 0
                                else:
                                    step_fail += 1
                                    if step_fail >= 3:
                                        self.log(f"[{a.account}] 点击步骤【{step['name']}】连续失败 {step_fail} 次，跳过该步")
                                        step_idx += 1
                                        step_ready_at = time.time()
                                        img_wait_start = 0.0
                                        step_fail = 0
                                if step_idx >= len(steps):
                                    steps_done = True
                                    steps_done_time = time.time()
                                    self._set_status(a, ST_POPUP, "等待进入游戏…")
                                    self.log(f"[{a.account}] 点击步骤执行完毕，等待游戏主界面")
                    time.sleep(0.4)
                    continue
                else:
                    if topmost_hwnds:
                        for h in topmost_hwnds:
                            winapi.set_topmost(h, False)
                        topmost_hwnds.clear()
                    if hidden_wke:
                        for h, saved in list(hidden_wke.items()):
                            winapi.restore_window_style(h, saved)
                        hidden_wke.clear()

                if login_seen and no_login_since == 0:
                    no_login_since = now
                    wke_gone_time = now
                    login_since = 0.0
                    login_warned = False
                    if steps_active and steps_done and steps_done_time <= first_wke_seen:
                        steps_done = False
                        step_idx = 0
                        step_ready_at = now
                        step_fail = 0
                        img_wait_start = 0.0
                        step_wait_start = 0.0
                        self.log(f"[{a.account}] 4399 登录窗口已关闭，重新执行游戏内点击步骤")
                    if not a.completed:
                        if steps_active and not steps_done:
                            self._set_status(a, ST_POPUP, "处理登录步骤…")
                        else:
                            self._set_status(a, ST_POPUP, "处理公告弹窗…")

                if wke_gone_time > 0:
                    step_ready_at = max(step_ready_at, wke_gone_time)

                if steps_active and not steps_done:
                    step = steps[step_idx]
                    if step["target"] == "login":
                        if login_seen:
                            self.log(f"[{a.account}] 跳过点击步骤【{step['name']}】"
                                     f"（登录窗口已关闭）")
                            step_idx += 1
                            step_ready_at = time.time()
                            step_wait_start = 0.0
                            img_wait_start = 0.0
                        else:
                            if step_wait_start == 0.0:
                                step_wait_start = now
                            if now - step_wait_start >= 10.0:
                                self.log(f"[{a.account}] 跳过点击步骤【{step['name']}】"
                                         f"（未出现登录窗口）")
                                step_idx += 1
                                step_ready_at = time.time()
                                step_wait_start = 0.0
                                img_wait_start = 0.0
                    else:
                        if now >= step_ready_at + max(0.0, float(step["delay"])):
                            st_res = self._click_step(a, step)
                            if st_res == "ok":
                                step_idx += 1
                                step_ready_at = time.time()
                                step_fail = 0
                                img_wait_start = 0.0
                            elif st_res == "wait":
                                if img_wait_start == 0.0:
                                    img_wait_start = now
                                elif now - img_wait_start >= 15.0:
                                    self.log(f"[{a.account}] 点击步骤【{step['name']}】识图超时，跳过该步")
                                    step_idx += 1
                                    step_ready_at = time.time()
                                    step_fail = 0
                                    img_wait_start = 0.0
                            else:
                                step_fail += 1
                                if step_fail >= 3:
                                    self.log(f"[{a.account}] 点击步骤【{step['name']}】"
                                             f"连续失败 {step_fail} 次，跳过该步")
                                    step_idx += 1
                                    step_ready_at = time.time()
                                    step_fail = 0
                                    img_wait_start = 0.0
                    if step_idx >= len(steps):
                        steps_done = True
                        steps_done_time = time.time()
                        self._set_status(a, ST_POPUP, "等待进入游戏…")
                        self.log(f"[{a.account}] 点击步骤执行完毕，等待游戏主界面")
                if not steps_done:
                    time.sleep(0.4)
                    continue

                now = time.time()

                # 点击步骤没把游戏带进去时，按配置重试
                if (steps_active and step_retries > retry_used and not a.completed
                        and now - steps_done_time >= 10
                        and now - a.bind_time < 120):
                    if not (d_mode in ("tcp", "combo") and winapi.has_tcp_connection(pids, d_port)):
                        retry_used += 1
                        self.log(f"[{a.account}] 未检测到游戏主界面，重试点击步骤"
                                 f"（{retry_used}/{step_retries}）")
                        step_idx = 0
                        steps_done = False
                        step_ready_at = time.time()
                        step_wait_start = 0.0
                        img_wait_start = 0.0
                        continue

                # 公告弹窗检测与点击
                notice_enabled = bool(self.config.get("auto_notice", True)) and n_mode != "off"
                if notice_enabled:
                    if notice_has_tpl:
                        if now - last_notice_click >= 0.7:
                            res = vision.match_window_template(
                                a.hwnd, n_tpl, threshold=n_thr, offset=n_off)
                            if res["matched"]:
                                last_notice_click = now
                                notice_seen_any = True
                                notice_gone_since = 0.0
                                ok, err, _used = winapi.click(a.hwnd, res["x"], res["y"], click_mode)
                                if ok:
                                    self.log(f"[{a.account}] 公告识图点击 ({res['score']:.2f}) → ({res['x']},{res['y']})")
                                elif not getattr(self, "_notice_click_warned", False):
                                    self._notice_click_warned = True
                                    self.log(f"[{a.account}] 公告点击失败 err={err}（点击方式={click_mode}）；"
                                             f"可在设置 → 点击方式里改成「前台模拟」")
                                self._set_action(a, "处理公告弹窗…（识图点击）")
                            else:
                                if notice_gone_since == 0.0:
                                    notice_gone_since = now
                    else:
                        if n_mode == "image" and not notice_fallback_logged:
                            notice_fallback_logged = True
                            self.log(f"[{a.account}] 公告检测未配置模板图，回退到固定坐标 ({nx},{ny})")
                        if (now >= steps_done_time + 2.5
                                and now < steps_done_time + 22
                                and now - last_notice_click >= 0.8):
                            last_notice_click = now
                            ok, err, _used = winapi.click(a.hwnd, nx, ny, click_mode)
                            if not ok and not getattr(self, "_notice_click_warned", False):
                                self._notice_click_warned = True
                                self.log(f"[{a.account}] 公告点击失败 err={err}（点击方式={click_mode}）；"
                                         f"可在设置 → 点击方式里改成「前台模拟」")
                            self._set_action(a, "处理公告弹窗…")

                # 完成判定
                if not a.completed:
                    if d_mode == "tcp":
                        if winapi.has_tcp_connection(pids, d_port):
                            self._complete(a, f"已连接游戏服 (TCP:{d_port})")
                            continue
                    elif d_mode == "combo":
                        if winapi.has_tcp_connection(pids, d_port):
                            if tcp_first_seen == 0.0:
                                tcp_first_seen = now
                                self.log(f"[{a.account}] 检测到游戏服 TCP:{d_port} 已连接，确认公告状态…")
                            if not notice_enabled:
                                self._complete(a, f"已进入游戏 (TCP:{d_port})")
                                continue
                            elif notice_has_tpl:
                                gone_ok = (notice_gone_since > 0.0 and now - notice_gone_since >= 2.0
                                           and now - tcp_first_seen >= 2.0)
                                quiet_ok = (not notice_seen_any and now - tcp_first_seen >= 6.0)
                                max_ok = (now - tcp_first_seen >= 15.0)
                                if gone_ok or quiet_ok or max_ok:
                                    self._complete(a, f"已进入游戏 (TCP:{d_port} + 公告已处理)")
                                    continue
                            else:
                                if now - tcp_first_seen >= 4.0:
                                    self._complete(a, f"已进入游戏 (TCP:{d_port} + 公告已处理)")
                                    continue
                    elif d_mode == "image":
                        if done_has_tpl:
                            res = vision.match_window_template(a.hwnd, d_tpl, threshold=d_thr)
                            if res["matched"]:
                                self._complete(a, f"已进入游戏主界面 (识图 {res['score']:.2f})")
                                continue
                        else:
                            if not done_fallback_logged:
                                done_fallback_logged = True
                                self.log(f"[{a.account}] 完成判定未配置模板图，回退到坐标取色 ({dx},{dy})")
                            if winapi.color_matches(a.hwnd, dx, dy, done_color, 0.92):
                                self._complete(a)
                                continue
                    elif d_mode == "color":
                        if winapi.color_matches(a.hwnd, dx, dy, done_color, 0.92):
                            self._complete(a)
                            continue

                if not a.completed:
                    login_fallback_wait = 20 if steps_active else 12
                    if (login_seen and no_login_since
                            and now - no_login_since >= login_fallback_wait
                            and now >= steps_done_time + 8):
                        self._complete(a, "登录窗口已关闭，按已登录处理")
                    elif now >= steps_done_time + 40:
                        self._complete(a, "窗口已就绪（超时兜底，按已登录处理）")

                time.sleep(0.5)
        finally:
            for h in topmost_hwnds:
                winapi.set_topmost(h, False)
            for h, saved in list(hidden_wke.items()):
                winapi.restore_window_style(h, saved)

    def _complete(self, a: Account, action: str = "已进入游戏主界面"):
        if a.completed:
            return
        a.completed = True
        a.status = ST_RUNNING
        a.action = action
        self.log(f"[{a.account}] ✅ 上号完成：{action}")
        # 实例和并发位立即释放，队列继续上后面的号；当前游戏窗口保留，不关闭
        self._release_login_resources(a, log=True)
        self.row_changed.emit(a.snapshot())

    def _release_login_resources(self, a: Account, log: bool = False):
        """释放账号占用的实例目录和并发位（不关闭游戏窗口）。"""
        if a.instance_held:
            a.instance_held = False
            self._release_instance(a.instance)
        if a.slot_held:
            a.slot_held = False
            self._release_slot()
        if log:
            self.log(f"[{a.account}] 已释放实例与并发位，游戏窗口保留，继续队列里的下一个账号")

    def _kill_account_processes(self, a: Account) -> int:
        """只结束本账号启动的进程树，同实例其它账号的窗口不受影响。"""
        pids = self._refresh_owned(a, a.instance or "")
        alive = []
        for pid in pids:
            try:
                if int(pid) > 0 and winapi.process_alive(int(pid)):
                    alive.append(int(pid))
            except Exception:
                pass
        for pid in alive:
            try:
                winapi.kill_process_tree(pid)
            except Exception:
                pass
        return len(alive)

    # ---------- 收尾 ----------
    def _finish_account(self, a: Account, instance: str):
        keep = self._closing
        try:
            if instance and not keep:
                n = self._kill_account_processes(a)
                if n:
                    self.log(f"[{a.account}] 已关闭本账号客户端进程 {n} 个")
        except Exception:
            pass

        self._release_hwnd(a)
        self._release_window_name(a)
        a.pid = 0
        a.owned_pids = set()
        a.launch_before = set()
        a.launch_claiming = False
        self._release_login_resources(a)

        with self._lock:
            self._running_accounts.discard(a)
            self._running_count = max(0, self._running_count - 1)
            self._threads.discard(threading.current_thread())
            remaining = self._running_count

        a.running = False
        a.thread = None
        if a.status not in (ST_FAILED, ST_EXITED):
            if a.completed:
                a.status = ST_STOPPED
                a.action = "已停止（客户端已关闭）"
            else:
                a.status = ST_STOPPED
                a.action = "已停止"
        self._emit_row(a)
        self.running_changed.emit(remaining)
        if remaining == 0:
            self.log("所有任务已结束")

    # ---------- 其它 ----------
    def stats(self) -> dict:
        total = len(self.accounts)
        running = self._running_count
        done = sum(1 for a in self.accounts if a.running and a.completed)
        failed = sum(1 for a in self.accounts if a.status == ST_FAILED)
        cached = sum(1 for a in self.accounts if a.cached)
        return {"total": total, "running": running, "done": done,
                "failed": failed, "cached": cached}
