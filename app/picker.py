# -*- coding: utf-8 -*-
"""截图拾取坐标与框选模板图片。

直接把目标窗口客户区抓成图片显示出来（不依赖窗口是否在前台，被遮挡也能抓），
支持两种模式：
1. PickPointDialog：点击图片拾取客户区坐标 (x, y) 并自动取该点颜色 (#rrggbb)；
2. PickTemplateDialog：鼠标拖拽框选区域裁剪保存为模板图片。
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
)

from . import winapi

MAX_W, MAX_H = 940, 600


class _ImageLabel(QLabel):
    clicked = Signal(int, int)
    point_picked = Signal(int, int, str)
    rect_picked = Signal(int, int, int, int)

    def __init__(self, mode: str = "point", parent=None):
        super().__init__(parent)
        self._mode = mode
        self.setAlignment(Qt.AlignCenter)
        self.setCursor(Qt.CrossCursor)
        self.setMinimumSize(320, 200)
        self.setStyleSheet("background:#111;border:1px solid #888;")
        self._scale = 1.0
        self._src = (0, 0)
        self._qimg: QImage | None = None
        self._point_src: tuple[int, int] | None = None
        self._dragging = False
        self._drag_start = QPoint()
        self._drag_end = QPoint()
        self._rect_src: tuple[int, int, int, int] | None = None

    def set_view(self, pix: QPixmap, src_w: int, src_h: int, scale: float, qimg: QImage | None = None):
        self._scale = scale or 1.0
        self._src = (src_w, src_h)
        self._qimg = qimg
        self._point_src = None
        self._rect_src = None
        self._dragging = False
        self.setPixmap(pix)
        self.setFixedSize(pix.size())
        self.update()

    def clear_view(self):
        self.clear()
        self._src = (0, 0)
        self._qimg = None
        self._point_src = None
        self._rect_src = None
        self._dragging = False
        self.update()

    def _widget_to_src(self, pt) -> tuple[int, int]:
        if self._scale <= 0 or self._src[0] <= 0 or self._src[1] <= 0:
            return 0, 0
        x = int(pt.x() / self._scale)
        y = int(pt.y() / self._scale)
        x = max(0, min(self._src[0] - 1, x))
        y = max(0, min(self._src[1] - 1, y))
        return x, y

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton or not self.pixmap() or self._scale <= 0 or self._src[0] <= 0:
            return
        if self._mode == "point":
            x, y = self._widget_to_src(e.position())
            self._point_src = (x, y)
            hex_color = "#ffffff"
            if self._qimg is not None and not self._qimg.isNull():
                try:
                    c = self._qimg.pixelColor(x, y)
                    hex_color = f"#{c.red():02x}{c.green():02x}{c.blue():02x}"
                except Exception:
                    pass
            self.update()
            self.clicked.emit(x, y)
            self.point_picked.emit(x, y, hex_color)
        else:
            self._dragging = True
            p = QPoint(
                max(0, min(self.width() - 1, int(e.position().x()))),
                max(0, min(self.height() - 1, int(e.position().y()))),
            )
            self._drag_start = p
            self._drag_end = p
            self._rect_src = None
            self.update()

    def mouseMoveEvent(self, e):
        if self._mode == "template" and self._dragging:
            self._drag_end = QPoint(
                max(0, min(self.width() - 1, int(e.position().x()))),
                max(0, min(self.height() - 1, int(e.position().y()))),
            )
            self.update()

    def mouseReleaseEvent(self, e):
        if self._mode != "template" or e.button() != Qt.LeftButton or not self._dragging:
            return
        self._dragging = False
        self._drag_end = QPoint(
            max(0, min(self.width() - 1, int(e.position().x()))),
            max(0, min(self.height() - 1, int(e.position().y()))),
        )
        x1, y1 = self._widget_to_src(self._drag_start)
        x2, y2 = self._widget_to_src(self._drag_end)
        rx, ry = min(x1, x2), min(y1, y2)
        rw, rh = abs(x2 - x1) + 1, abs(y2 - y1) + 1
        if rw >= 6 and rh >= 6:
            self._rect_src = (rx, ry, rw, rh)
            self.update()
            self.rect_picked.emit(rx, ry, rw, rh)
        else:
            self.update()

    def paintEvent(self, e):
        super().paintEvent(e)
        if not self.pixmap() or self._scale <= 0:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self._mode == "point" and self._point_src is not None:
            px = int(round(self._point_src[0] * self._scale))
            py = int(round(self._point_src[1] * self._scale))
            p.setPen(QPen(QColor("#FFFFFF"), 3))
            p.drawLine(px - 10, py, px + 10, py)
            p.drawLine(px, py - 10, px, py + 10)
            p.setPen(QPen(QColor("#FF3B30"), 1.5))
            p.drawLine(px - 10, py, px + 10, py)
            p.drawLine(px, py - 10, px, py + 10)
        elif self._mode == "template":
            rect = None
            if self._dragging:
                rect = QRect(self._drag_start, self._drag_end).normalized()
            elif self._rect_src is not None:
                rx, ry, rw, rh = self._rect_src
                rect = QRect(
                    int(round(rx * self._scale)),
                    int(round(ry * self._scale)),
                    max(2, int(round(rw * self._scale))),
                    max(2, int(round(rh * self._scale))),
                )
            if rect is not None and rect.width() >= 2 and rect.height() >= 2:
                p.fillRect(rect, QColor(0, 103, 192, 55))
                p.setPen(QPen(QColor("#0078D4"), 2))
                p.drawRect(rect)


def _capture_to_qimage(hwnd: int):
    data = winapi.capture_client_robust(hwnd)
    if not data:
        return None, False
    w, h, buf = data
    img = QImage(buf, w, h, w * 4, QImage.Format_ARGB32).copy()
    dark = winapi._is_mostly_black(w, h, buf)
    return img, dark


class PickPointDialog(QDialog):
    """candidates: [{"hwnd": int, "kind": "game"/"login", "label": str}]"""

    def __init__(self, candidates, parent=None):
        super().__init__(parent)
        self.setWindowTitle("拾取坐标与颜色")
        self.setModal(True)
        self.result = None            # (x, y, kind, hwnd)
        self.picked_color = "#ffffff"
        self._cands = list(candidates or [])

        v = QVBoxLayout(self)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(8)

        tip = QLabel("在下面的画面里点一下要点的位置（坐标会按该窗口客户区记录，"
                     "被别的窗口挡住或隐藏的窗口也能这样拾取）。")
        tip.setWordWrap(True)
        v.addWidget(tip)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(QLabel("目标窗口"))
        self.cmb = QComboBox()
        for c in self._cands:
            self.cmb.addItem(c["label"])
        self.cmb.setMinimumWidth(360)
        self.cmb.currentIndexChanged.connect(self._reload)
        row.addWidget(self.cmb, 1)
        btn_reload = QPushButton("重新截图")
        btn_reload.clicked.connect(self._reload)
        row.addWidget(btn_reload)
        v.addLayout(row)

        self.img = _ImageLabel(mode="point")
        self.img.point_picked.connect(self._on_picked)
        v.addWidget(self.img, 0, Qt.AlignCenter)

        self.lbl_msg = QLabel("")
        self.lbl_msg.setWordWrap(True)
        self.lbl_msg.setStyleSheet("color:#C42B1C;")
        v.addWidget(self.lbl_msg)

        info_row = QHBoxLayout()
        info_row.setSpacing(8)
        self.lbl_swatch = QLabel()
        self.lbl_swatch.setFixedSize(18, 18)
        self.lbl_swatch.setStyleSheet("border:1px solid #888;border-radius:3px;background:transparent;")
        self.lbl_swatch.setVisible(False)
        info_row.addWidget(self.lbl_swatch)
        self.lbl_xy = QLabel("尚未选择位置")
        self.lbl_xy.setStyleSheet("font-weight:600;")
        info_row.addWidget(self.lbl_xy, 1)
        v.addLayout(info_row)

        btns = QHBoxLayout()
        btns.addStretch(1)
        self.btn_cancel = QPushButton("取消")
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_ok = QPushButton("确定")
        self.btn_ok.setEnabled(False)
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(self.accept)
        btns.addWidget(self.btn_cancel)
        btns.addWidget(self.btn_ok)
        v.addLayout(btns)

        self._reload()

    def _current(self):
        i = self.cmb.currentIndex()
        if 0 <= i < len(self._cands):
            return self._cands[i]
        return None

    def _reload(self):
        c = self._current()
        self.result = None
        self.btn_ok.setEnabled(False)
        self.lbl_xy.setText("尚未选择位置")
        self.lbl_swatch.setVisible(False)
        self.img.clear_view()
        if not c:
            self.lbl_msg.setText("没有可用的窗口。")
            return
        img, dark = _capture_to_qimage(c["hwnd"])
        if img is None:
            self.lbl_msg.setText("抓图失败：窗口可能已关闭、最小化，或权限不足。"
                                 "请用管理员身份重新打开本程序。")
            return
        w, h = img.width(), img.height()
        pix = QPixmap.fromImage(img)
        scale = min(1.0, MAX_W / max(1, w), MAX_H / max(1, h))
        if scale < 1.0:
            pix = pix.scaled(int(w * scale), int(h * scale),
                             Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.img.set_view(pix, w, h, scale, qimg=img)
        if dark:
            self.lbl_msg.setText("提示：抓到的画面是全黑的（窗口最小化，或客户端根本没在渲染）。"
                                 "黑屏时点出来的坐标多半没用。")
        else:
            self.lbl_msg.setText("")

    def _on_picked(self, x: int, y: int, hex_color: str):
        c = self._current()
        if not c:
            return
        self.result = (x, y, c["kind"], c["hwnd"])
        self.picked_color = hex_color
        self.lbl_swatch.setStyleSheet(
            f"border:1px solid #888;border-radius:3px;background:{hex_color};")
        self.lbl_swatch.setVisible(True)
        self.lbl_xy.setText(f"已选择：{c['label']}  坐标 ({x}, {y})  颜色 {hex_color}")
        self.btn_ok.setEnabled(True)


class PickTemplateDialog(QDialog):
    """在目标窗口截图中鼠标拖拽框选模板区域。"""

    def __init__(self, candidates, title: str = "框选模板图片", parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self._cands = list(candidates or [])
        self._current_qimg: QImage | None = None
        self.cropped_image: QImage | None = None
        self.result_rect: tuple[int, int, int, int] | None = None
        self.result_kind = "game"
        self.result_hwnd = 0

        v = QVBoxLayout(self)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(8)

        tip = QLabel("在下面画面里按住鼠标左键拖拽，框选要识别的按钮或特征图标（建议框紧一点，不含大面积背景）。")
        tip.setWordWrap(True)
        v.addWidget(tip)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(QLabel("目标窗口"))
        self.cmb = QComboBox()
        for c in self._cands:
            self.cmb.addItem(c["label"])
        self.cmb.setMinimumWidth(360)
        self.cmb.currentIndexChanged.connect(self._reload)
        row.addWidget(self.cmb, 1)
        btn_reload = QPushButton("重新截图")
        btn_reload.clicked.connect(self._reload)
        row.addWidget(btn_reload)
        v.addLayout(row)

        self.img = _ImageLabel(mode="template")
        self.img.rect_picked.connect(self._on_rect_picked)
        v.addWidget(self.img, 0, Qt.AlignCenter)

        self.lbl_msg = QLabel("")
        self.lbl_msg.setWordWrap(True)
        self.lbl_msg.setStyleSheet("color:#C42B1C;")
        v.addWidget(self.lbl_msg)

        foot = QHBoxLayout()
        foot.setSpacing(10)
        self.lbl_preview = QLabel("预览")
        self.lbl_preview.setFixedSize(56, 56)
        self.lbl_preview.setAlignment(Qt.AlignCenter)
        self.lbl_preview.setStyleSheet("border:1px solid #888;border-radius:4px;background:#1A1A1A;color:#888;")
        foot.addWidget(self.lbl_preview)

        self.lbl_info = QLabel("尚未框选区域（至少 6×6 像素）")
        self.lbl_info.setStyleSheet("font-weight:600;")
        self.lbl_info.setWordWrap(True)
        foot.addWidget(self.lbl_info, 1)

        self.btn_cancel = QPushButton("取消")
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_ok = QPushButton("确定")
        self.btn_ok.setEnabled(False)
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(self.accept)
        foot.addWidget(self.btn_cancel)
        foot.addWidget(self.btn_ok)
        v.addLayout(foot)

        self._reload()

    def _current(self):
        i = self.cmb.currentIndex()
        if 0 <= i < len(self._cands):
            return self._cands[i]
        return None

    def _reload(self):
        c = self._current()
        self._current_qimg = None
        self.cropped_image = None
        self.result_rect = None
        self.btn_ok.setEnabled(False)
        self.lbl_preview.clear()
        self.lbl_preview.setText("预览")
        self.lbl_info.setText("尚未框选区域（按住左键拖拽）")
        self.img.clear_view()
        if not c:
            self.lbl_msg.setText("没有可用的窗口。")
            return
        img, dark = _capture_to_qimage(c["hwnd"])
        if img is None:
            self.lbl_msg.setText("抓图失败：窗口可能已关闭、最小化，或权限不足。")
            return
        self._current_qimg = img
        w, h = img.width(), img.height()
        pix = QPixmap.fromImage(img)
        scale = min(1.0, MAX_W / max(1, w), MAX_H / max(1, h))
        if scale < 1.0:
            pix = pix.scaled(int(w * scale), int(h * scale),
                             Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.img.set_view(pix, w, h, scale, qimg=img)
        if dark:
            self.lbl_msg.setText("提示：抓到的画面是全黑的（窗口最小化或未渲染）。")
        else:
            self.lbl_msg.setText("")

    def _on_rect_picked(self, rx: int, ry: int, rw: int, rh: int):
        c = self._current()
        if not c or self._current_qimg is None:
            return
        cropped = self._current_qimg.copy(rx, ry, rw, rh)
        if cropped.isNull():
            return
        self.cropped_image = cropped
        self.result_rect = (rx, ry, rw, rh)
        self.result_kind = c["kind"]
        self.result_hwnd = int(c["hwnd"])
        pm = QPixmap.fromImage(cropped).scaled(
            52, 52, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.lbl_preview.setText("")
        self.lbl_preview.setPixmap(pm)
        self.lbl_info.setText(f"已框选：{c['label']}  区域 ({rx}, {ry}) 尺寸 {rw}×{rh}")
        self.btn_ok.setEnabled(True)
