# -*- coding: utf-8 -*-
"""后台模板识图引擎与模板文件管理。

优先使用 OpenCV (cv2.matchTemplate TM_CCOEFF_NORMED)；
若环境未安装 cv2，则自动回退纯 numpy 归一化互相关（NCC）。
所有读写路径均兼容 Windows 中文路径（不使用 cv2.imread/imwrite）。
"""
from __future__ import annotations

import math
import os
import re
import shutil
import threading
import time

import numpy as np
from PIL import Image

from . import winapi

try:
    import cv2  # type: ignore
except Exception:
    cv2 = None

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
TEMPLATE_DIR = os.path.join(DATA_DIR, "templates")

_CACHE_LOCK = threading.Lock()
_TEMPLATE_CACHE: dict[str, tuple[int, int, np.ndarray]] = {}
_CACHE_MAX = 64


def _safe_prefix(prefix: str) -> str:
    s = re.sub(r"[^A-Za-z0-9_\u4e00-\u9fff-]", "_", str(prefix or "tpl"))
    return s.strip("_") or "tpl"


def resolve_template_path(path: str) -> str:
    """把配置里的模板路径解析为绝对路径（相对路径基于 BASE_DIR）。"""
    p = str(path or "").strip()
    if not p:
        return ""
    if os.path.isabs(p):
        return os.path.normpath(p)
    return os.path.normpath(os.path.join(BASE_DIR, p))


def template_exists(path: str) -> bool:
    ap = resolve_template_path(path)
    return bool(ap and os.path.isfile(ap))


def to_config_relpath(abs_path: str) -> str:
    ap = os.path.abspath(abs_path)
    try:
        rel = os.path.relpath(ap, BASE_DIR)
        if not rel.startswith(".."):
            return rel
    except Exception:
        pass
    return ap


def save_template_qimage(qimg, prefix: str = "tpl") -> str:
    """把 QImage 保存为 PNG 到 data/templates/，返回相对 BASE_DIR 的路径。"""
    if qimg is None or qimg.isNull():
        raise ValueError("模板截图为空")
    os.makedirs(TEMPLATE_DIR, exist_ok=True)
    name = f"{_safe_prefix(prefix)}_{int(time.time() * 1000)}.png"
    dest = os.path.join(TEMPLATE_DIR, name)
    if not qimg.save(dest, "PNG"):
        raise OSError(f"保存模板截图失败：{dest}")
    return to_config_relpath(dest)


def import_template_file(src_path: str, prefix: str = "tpl") -> str:
    """把外部图片导入（转为 PNG 或复制）到 data/templates/，返回相对 BASE_DIR 的路径。"""
    src = str(src_path or "").strip()
    if not src or not os.path.isfile(src):
        raise FileNotFoundError(f"找不到模板图片：{src}")
    os.makedirs(TEMPLATE_DIR, exist_ok=True)
    ext = os.path.splitext(src)[1].lower()
    ts = int(time.time() * 1000)
    safe = _safe_prefix(prefix)
    if ext == ".png":
        dest = os.path.join(TEMPLATE_DIR, f"{safe}_{ts}.png")
        shutil.copy2(src, dest)
    else:
        dest = os.path.join(TEMPLATE_DIR, f"{safe}_{ts}.png")
        with Image.open(src) as im:
            im.convert("RGBA").save(dest, format="PNG")
    return to_config_relpath(dest)


def _load_template(abs_path: str) -> np.ndarray | None:
    """安全加载模板为 BGR uint8 ndarray（兼容中文路径）。"""
    if not abs_path or not os.path.isfile(abs_path):
        return None
    try:
        st = os.stat(abs_path)
        mtime_ns = int(st.st_mtime_ns)
        size = int(st.st_size)
    except Exception:
        return None

    with _CACHE_LOCK:
        cached = _TEMPLATE_CACHE.get(abs_path)
        if cached and cached[0] == mtime_ns and cached[1] == size:
            return cached[2]

    arr = None
    if cv2 is not None:
        try:
            raw = np.fromfile(abs_path, dtype=np.uint8)
            if raw.size > 0:
                img = cv2.imdecode(raw, cv2.IMREAD_COLOR)
                if img is not None and img.ndim == 3 and img.shape[2] >= 3:
                    arr = np.ascontiguousarray(img[:, :, :3])
        except Exception:
            arr = None

    if arr is None:
        try:
            with Image.open(abs_path) as im:
                rgb = np.asarray(im.convert("RGB"), dtype=np.uint8)
                arr = np.ascontiguousarray(rgb[:, :, ::-1])  # RGB -> BGR
        except Exception:
            return None

    if arr is None or arr.size == 0:
        return None

    with _CACHE_LOCK:
        if len(_TEMPLATE_CACHE) >= _CACHE_MAX:
            _TEMPLATE_CACHE.pop(next(iter(_TEMPLATE_CACHE)))
        _TEMPLATE_CACHE[abs_path] = (mtime_ns, size, arr)
    return arr


def _ncc_numpy(img_bgr: np.ndarray, tpl_bgr: np.ndarray) -> tuple[float, tuple[int, int]]:
    """无 OpenCV 时的纯 numpy 灰度 NCC 匹配（粗定位 + 精定位）。"""
    ih, iw = img_bgr.shape[:2]
    th, tw = tpl_bgr.shape[:2]
    g_img = (0.114 * img_bgr[:, :, 0] + 0.587 * img_bgr[:, :, 1] + 0.299 * img_bgr[:, :, 2]).astype(np.float32)
    g_tpl = (0.114 * tpl_bgr[:, :, 0] + 0.587 * tpl_bgr[:, :, 1] + 0.299 * tpl_bgr[:, :, 2]).astype(np.float32)

    def _score_patch(patch: np.ndarray, tpl: np.ndarray) -> float:
        t = tpl - tpl.mean()
        t_norm = float(np.sqrt(np.sum(t * t)))
        if t_norm < 1e-5:
            diff = float(np.mean(np.abs(patch - tpl)))
            return max(0.0, 1.0 - diff / 255.0)
        p = patch - patch.mean()
        p_norm = float(np.sqrt(np.sum(p * p)))
        if p_norm < 1e-5:
            return 0.0
        return float(np.sum(p * t) / (p_norm * t_norm))

    step = 2 if (iw > 320 and ih > 240 and tw >= 16 and th >= 16) else 1
    if step > 1:
        s_img = g_img[::step, ::step]
        s_tpl = g_tpl[::step, ::step]
        sh, sw = s_img.shape
        sth, stw = s_tpl.shape
        best_s = -1.0
        best_xy = (0, 0)
        st_m = s_tpl - s_tpl.mean()
        st_norm = float(np.sqrt(np.sum(st_m * st_m)))
        for y in range(0, sh - sth + 1):
            for x in range(0, sw - stw + 1):
                sub = s_img[y:y + sth, x:x + stw]
                if st_norm < 1e-5:
                    sc = max(0.0, 1.0 - float(np.mean(np.abs(sub - s_tpl))) / 255.0)
                else:
                    sm = sub - sub.mean()
                    sn = float(np.sqrt(np.sum(sm * sm)))
                    sc = float(np.sum(sm * st_m) / (sn * st_norm)) if sn >= 1e-5 else 0.0
                if sc > best_s:
                    best_s = sc
                    best_xy = (x * step, y * step)
        x0 = max(0, best_xy[0] - step * 2)
        y0 = max(0, best_xy[1] - step * 2)
        x1 = min(iw - tw, best_xy[0] + step * 2)
        y1 = min(ih - th, best_xy[1] + step * 2)
    else:
        x0, y0, x1, y1 = 0, 0, iw - tw, ih - th

    best_score = -1.0
    best_loc = (0, 0)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            sc = _score_patch(g_img[y:y + th, x:x + tw], g_tpl)
            if sc > best_score:
                best_score = sc
                best_loc = (x, y)
    return float(max(0.0, min(1.0, best_score))), best_loc


def match_template_bgra(
    w: int,
    h: int,
    bgra: bytes,
    template_path: str,
    threshold: float = 0.85,
    offset: tuple[int, int] = (0, 0),
) -> dict:
    """在 BGRA 客户区字节缓冲中匹配模板图片。

    返回:
      {
        "ok": bool,          # 匹配流程是否成功执行
        "matched": bool,     # score >= threshold
        "score": float,      # 0.0 ~ 1.0
        "x": int, "y": int,  # 命中中心 + 偏移（已裁剪到窗口内）
        "rect": (rx, ry, tw, th),
        "error": str,
      }
    """
    res = {
        "ok": False,
        "matched": False,
        "score": 0.0,
        "x": 0,
        "y": 0,
        "rect": (0, 0, 0, 0),
        "error": "",
    }
    abs_path = resolve_template_path(template_path)
    if not abs_path or not os.path.isfile(abs_path):
        res["error"] = "未设置模板图片或文件不存在"
        return res
    tpl = _load_template(abs_path)
    if tpl is None:
        res["error"] = "模板图片读取失败"
        return res
    if w <= 0 or h <= 0 or not bgra or len(bgra) < w * h * 4:
        res["error"] = "目标窗口画面数据无效"
        return res

    th, tw = tpl.shape[:2]
    if tw <= 0 or th <= 0:
        res["error"] = "模板尺寸无效"
        return res
    if tw > w or th > h:
        res["error"] = f"模板尺寸({tw}×{th})大于目标窗口({w}×{h})"
        return res

    try:
        frame = np.frombuffer(bgra, dtype=np.uint8, count=w * h * 4).reshape((h, w, 4))
        img_bgr = np.ascontiguousarray(frame[:, :, :3])
    except Exception as e:
        res["error"] = f"解析画面失败: {e}"
        return res

    try:
        if cv2 is not None:
            mat = cv2.matchTemplate(img_bgr, tpl, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(mat)
            score = float(max_val) if math.isfinite(float(max_val)) else 0.0
            score = max(0.0, min(1.0, score))
            rx, ry = int(max_loc[0]), int(max_loc[1])
        else:
            score, (rx, ry) = _ncc_numpy(img_bgr, tpl)
    except Exception as e:
        res["error"] = f"模板匹配异常: {e}"
        return res

    ox = int(offset[0]) if offset and len(offset) > 0 else 0
    oy = int(offset[1]) if offset and len(offset) > 1 else 0
    cx = max(0, min(w - 1, rx + tw // 2 + ox))
    cy = max(0, min(h - 1, ry + th // 2 + oy))

    res["ok"] = True
    res["score"] = score
    res["matched"] = score >= float(threshold)
    res["x"] = cx
    res["y"] = cy
    res["rect"] = (rx, ry, tw, th)
    return res


def match_window_template(
    hwnd: int,
    template_path: str,
    threshold: float = 0.85,
    offset: tuple[int, int] = (0, 0),
) -> dict:
    """抓取窗口客户区并匹配模板图片。"""
    cap = winapi.capture_client_robust(int(hwnd or 0))
    if not cap:
        return {
            "ok": False,
            "matched": False,
            "score": 0.0,
            "x": 0,
            "y": 0,
            "rect": (0, 0, 0, 0),
            "error": "窗口抓图失败（窗口已关闭、最小化或权限不足）",
        }
    w, h, buf = cap
    return match_template_bgra(w, h, buf, template_path, threshold=threshold, offset=offset)
