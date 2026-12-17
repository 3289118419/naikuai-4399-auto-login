# -*- coding: utf-8 -*-
"""通用 Win11 风格控件（Fluent：圆角、自绘标题栏、开关、Toast）"""
from __future__ import annotations

from PySide6.QtCore import (Property, QEasingCurve, QPoint, QPointF, QPropertyAnimation,
                            QRectF, Qt, QTimer, Signal)
from PySide6.QtGui import (QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap)
from PySide6.QtWidgets import (QFrame, QGraphicsDropShadowEffect, QGraphicsOpacityEffect,
                               QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout,
                               QWidget)


class WinButton(QPushButton):
    """自绘窗口按钮：最小化 / 最大化 / 关闭 / 主题（高 DPI 下线条清晰）"""

    def __init__(self, kind: str, tip: str = "", parent=None):
        super().__init__(parent)
        self.kind = kind
        self.setToolTip(tip)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(46 if kind == "close" else 36, 32)
        self.setFlat(True)
        self._hover = False
        self.is_dark = False
        self.setStyleSheet("background:transparent;border:none;")

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        dark = self.is_dark
        if self._hover:
            if self.kind == "close":
                p.fillRect(self.rect(), QColor("#C42B1C"))
            else:
                p.fillRect(self.rect(), QColor(255, 255, 255, 18) if dark
                           else QColor(0, 0, 0, 14))
        col = QColor("#FFFFFF") if (self.kind == "close" and self._hover) else \
            (QColor("#E8E8E8") if dark else QColor("#3A3A3A"))
        pen = QPen(col)
        pen.setWidthF(1.1)
        p.setPen(pen)
        cx = self.width() / 2
        cy = self.height() / 2
        if self.kind == "min":
            p.drawLine(QPoint(int(cx - 5), int(cy)), QPoint(int(cx + 5), int(cy)))
        elif self.kind in ("max", "restore"):
            if self.kind == "max":
                p.drawRect(QRectF(cx - 5, cy - 5, 10, 10))
            else:
                p.drawRect(QRectF(cx - 4, cy - 5, 8, 8))
                p.drawRect(QRectF(cx - 5, cy - 3, 8, 8))
        elif self.kind == "close":
            p.drawLine(QPoint(int(cx - 5), int(cy - 5)), QPoint(int(cx + 5), int(cy + 5)))
            p.drawLine(QPoint(int(cx + 5), int(cy - 5)), QPoint(int(cx - 5), int(cy + 5)))
        elif self.kind == "theme":
            if getattr(self, "is_dark", False):
                p.drawEllipse(QRectF(cx - 4, cy - 4, 8, 8))
                for dx, dy in ((0, -9), (0, 9), (-9, 0), (9, 0),
                               (-6.4, -6.4), (6.4, -6.4), (-6.4, 6.4), (6.4, 6.4)):
                    p.drawLine(QPointF(cx + dx * 0.62, cy + dy * 0.62),
                               QPointF(cx + dx, cy + dy))
            else:
                path = QPainterPath()
                path.addEllipse(QRectF(cx - 6, cy - 6, 12, 12))
                cut = QPainterPath()
                cut.addEllipse(QRectF(cx - 2.5, cy - 7.5, 12, 12))
                p.fillPath(path.subtracted(cut), col)


class AppLogo(QWidget):
    """圆角图标：有自定义图标就显示图片，否则显示渐变 N。"""

    def __init__(self, size: int = 22, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._size = size
        self._pixmap = QPixmap()

    def set_icon(self, path: str):
        pm = QPixmap(path) if path else QPixmap()
        self._pixmap = pm if not pm.isNull() else QPixmap()
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0, 0, self._size, self._size)
        path = QPainterPath()
        path.addRoundedRect(r, 6, 6)
        if not self._pixmap.isNull():
            p.save()
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.setClipPath(path)
            scaled = self._pixmap.scaled(
                self._size, self._size, Qt.KeepAspectRatioByExpanding,
                Qt.SmoothTransformation)
            sx = max(0, (scaled.width() - self._size) // 2)
            sy = max(0, (scaled.height() - self._size) // 2)
            p.drawPixmap(r, scaled, QRectF(sx, sy, self._size, self._size))
            p.restore()
            return
        g = QLinearGradient(0, 0, self._size, self._size)
        g.setColorAt(0, QColor("#4CC2FF"))
        g.setColorAt(1, QColor("#0067C0"))
        p.fillPath(path, g)
        p.setPen(QPen(Qt.white))
        f = QFont("Segoe UI", int(self._size * 0.52), QFont.Bold)
        p.setFont(f)
        p.drawText(r, Qt.AlignCenter, "N")


class TitleBar(QFrame):
    minimize_clicked = Signal()
    maximize_clicked = Signal()
    close_clicked = Signal()
    theme_clicked = Signal()

    def __init__(self, title: str, subtitle: str, parent=None):
        super().__init__(parent)
        self.setObjectName("titlebar")
        self.setFixedHeight(46)
        self._drag_pos = None

        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 0, 8, 0)
        lay.setSpacing(10)
        self.logo = AppLogo(22)
        lay.addWidget(self.logo)
        box = QVBoxLayout()
        box.setSpacing(0)
        t = QLabel(title)
        t.setObjectName("appTitle")
        s = QLabel(subtitle)
        s.setObjectName("appSub")
        box.addWidget(t)
        box.addWidget(s)
        lay.addLayout(box)
        lay.addStretch(1)

        self.btn_theme = WinButton("theme", "切换主题")
        self.btn_theme.clicked.connect(self.theme_clicked)
        lay.addWidget(self.btn_theme)

        self.btn_min = WinButton("min", "最小化")
        self.btn_min.clicked.connect(self.minimize_clicked)
        lay.addWidget(self.btn_min)

        self.btn_max = WinButton("max", "最大化")
        self.btn_max.clicked.connect(self.maximize_clicked)
        lay.addWidget(self.btn_max)

        self.btn_close = WinButton("close", "关闭")
        self.btn_close.clicked.connect(self.close_clicked)
        lay.addWidget(self.btn_close)

    def set_dark(self, dark: bool):
        for b in (self.btn_theme, self.btn_min, self.btn_max, self.btn_close):
            b.is_dark = dark
            b.update()

    def set_icon(self, path: str):
        self.logo.set_icon(path)

    def set_maximized(self, on: bool):
        self.btn_max.kind = "restore" if on else "max"
        self.btn_max.setToolTip("还原" if on else "最大化")
        self.btn_max.update()

    # ---- 拖动 ----
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() - self.window().frameGeometry().topLeft()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and e.buttons() & Qt.LeftButton:
            win = self.window()
            if not win.isMaximized():
                win.move(e.globalPosition().toPoint() - self._drag_pos)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag_pos = None
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        self.maximize_clicked.emit()
        super().mouseDoubleClickEvent(e)


class Card(QFrame):
    def __init__(self, title: str = "", hint: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(18, 16, 18, 16)
        self._lay.setSpacing(12)
        self._head = None
        if title:
            head = QHBoxLayout()
            head.setSpacing(8)
            t = QLabel(title)
            t.setObjectName("cardTitle")
            head.addWidget(t)
            if hint:
                h = QLabel(hint)
                h.setObjectName("cardHint")
                h.setWordWrap(True)
                head.addWidget(h, 1)
            else:
                head.addStretch(1)
            self._head = head
            self._lay.addLayout(head)

    def add_header_widget(self, w):
        if self._head is not None:
            self._head.addWidget(w, 0, Qt.AlignVCenter)
        return w

    def add(self, w, stretch: int = 0):
        self._lay.addWidget(w, stretch)
        return w

    def add_layout(self, l):
        self._lay.addLayout(l)
        return l


class StatChip(QFrame):
    """顶部统计胶囊：大数字 + 小标题"""

    def __init__(self, label: str, value: str = "0", parent=None):
        super().__init__(parent)
        self.setObjectName("statChip")
        self.setFixedHeight(56)
        self.setMinimumWidth(88)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 8, 14, 8)
        lay.setSpacing(0)
        self.lbl_value = QLabel(value)
        self.lbl_value.setObjectName("statValue")
        self.lbl_label = QLabel(label)
        self.lbl_label.setObjectName("statLabel")
        lay.addWidget(self.lbl_value)
        lay.addWidget(self.lbl_label)

    def set_value(self, v):
        self.lbl_value.setText(str(v))


class ToggleSwitch(QWidget):
    toggled = Signal(bool)

    def __init__(self, checked: bool = False, parent=None):
        super().__init__(parent)
        self.setFixedSize(44, 24)
        self.setCursor(Qt.PointingHandCursor)
        self._checked = checked
        self._offset = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"offset", self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, v: bool, emit: bool = True):
        v = bool(v)
        if v == self._checked:
            return
        self._checked = v
        self._anim.stop()
        self._anim.setStartValue(self._offset)
        self._anim.setEndValue(1.0 if v else 0.0)
        self._anim.start()
        if emit:
            self.toggled.emit(v)

    def _get_offset(self):
        return self._offset

    def _set_offset(self, v):
        self._offset = v
        self.update()

    offset = Property(float, _get_offset, _set_offset)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        track = QColor("#0067C0") if self._checked else QColor("#B5B5B5")
        if not self.isEnabled():
            track = QColor("#D0D0D0")
        p.setPen(Qt.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(QRectF(0, 2, 44, 20), 10, 10)
        x = 3 + self._offset * 20
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(x, 4, 16, 16))

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.isEnabled():
            self.setChecked(not self._checked)
        super().mouseReleaseEvent(e)


class Toast(QLabel):
    """窗口内浮层提示"""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("toast")
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet(
            "QLabel#toast{background:rgba(32,32,32,0.92);color:#FFFFFF;border-radius:8px;"
            "padding:8px 18px;font-size:12px;}")
        self.setGraphicsEffect(QGraphicsOpacityEffect(self))
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade_out)
        self._anim = QPropertyAnimation(self.graphicsEffect(), b"opacity", self)
        self._anim.setDuration(220)
        self.hide()

    def show_message(self, text: str, ms: int = 2200):
        self.setText(text)
        self.adjustSize()
        par = self.parentWidget()
        x = (par.width() - self.width()) // 2
        y = par.height() - self.height() - 28
        self.move(max(12, x), max(12, y))
        self.graphicsEffect().setOpacity(1.0)
        self.show()
        self.raise_()
        self._timer.start(ms)

    def _fade_out(self):
        self._anim.stop()
        self._anim.setStartValue(1.0)
        self._anim.setEndValue(0.0)
        self._anim.start()


def hline() -> QFrame:
    f = QFrame()
    f.setObjectName("hline")
    f.setFixedHeight(1)
    f.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    return f


def vline() -> QFrame:
    f = QFrame()
    f.setObjectName("vline")
    f.setFixedWidth(1)
    f.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
    return f


def shadow(widget: QWidget, blur: int = 40, alpha: int = 40, dy: int = 6):
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(blur)
    eff.setColor(QColor(0, 0, 0, alpha))
    eff.setOffset(0, dy)
    widget.setGraphicsEffect(eff)
    return eff
