# -*- coding: utf-8 -*-
"""Win11 风格主题：颜色令牌 + QSS 生成（沿用奶块群控脚本的 Fluent 配色）"""
from __future__ import annotations

import os

from PySide6.QtGui import QColor

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets").replace("\\", "/")

LIGHT = {
    "bg": "#F3F3F3",
    "surface": "#FFFFFF",
    "surface2": "#FAFAFA",
    "border": "#E5E5E5",
    "border_strong": "#D4D4D4",
    "text": "#1A1A1A",
    "sub": "#5C5C5C",
    "muted": "#8A8A8A",
    "hover": "#F2F2F2",
    "pressed": "#E8E8E8",
    "accent_fg": "#FFFFFF",
    "danger": "#C42B1C",
    "success": "#0E7A0E",
    "warning": "#9D5D00",
    "shadow": (0, 0, 0, 40),
    "log_bg": "#FAFAFA",
    "table_alt": "#FAFAFA",
    "selection": "#E8F2FB",
}

DARK = {
    "bg": "#1F1F1F",
    "surface": "#2A2A2A",
    "surface2": "#323232",
    "border": "#3A3A3A",
    "border_strong": "#4A4A4A",
    "text": "#FFFFFF",
    "sub": "#C9C9C9",
    "muted": "#9A9A9A",
    "hover": "#333333",
    "pressed": "#3D3D3D",
    "accent_fg": "#10222E",
    "danger": "#FF99A4",
    "success": "#6CCB5F",
    "warning": "#FCE100",
    "shadow": (0, 0, 0, 90),
    "log_bg": "#232323",
    "table_alt": "#2E2E2E",
    "selection": "#16354A",
}


def tokens(theme: str, accent: str) -> dict:
    t = dict(DARK if theme == "dark" else LIGHT)
    t["accent"] = accent
    t["accent_hover"] = _mix(accent, "#FFFFFF", 0.12 if theme != "dark" else 0.18)
    t["accent_pressed"] = _mix(accent, "#000000", 0.14)
    t["accent_soft"] = _mix(accent, t["surface"], 0.82)
    t["theme"] = theme
    return t


def _mix(c1: str, c2: str, ratio: float) -> str:
    a = QColor(c1)
    b = QColor(c2)
    r = round(a.red() * (1 - ratio) + b.red() * ratio)
    g = round(a.green() * (1 - ratio) + b.green() * ratio)
    bl = round(a.blue() * (1 - ratio) + b.blue() * ratio)
    return QColor(r, g, bl).name()


def build_qss(t: dict) -> str:
    arrow = f"{ASSETS}/chevron_dark.png" if t.get("theme") == "dark" else f"{ASSETS}/chevron.png"
    check = f"{ASSETS}/check.png"
    return f"""
* {{
    font-family: "Microsoft YaHei UI", "Segoe UI Variable Text", "Segoe UI", "Microsoft YaHei";
    font-size: 13px;
    color: {t['text']};
    outline: none;
}}
QWidget {{ background: transparent; }}
QDialog, QMessageBox {{ background: {t['bg']}; }}
QToolTip {{
    background: {t['surface']};
    color: {t['text']};
    border: 1px solid {t['border_strong']};
    border-radius: 6px;
    padding: 6px 8px;
}}

/* ---------- 外壳 ---------- */
QWidget#shell {{
    background: {t['bg']};
    border-radius: 12px;
}}
QWidget#shell[max="1"] {{
    border-radius: 0px;
}}
QFrame#titlebar {{ background: transparent; }}
QLabel#appTitle {{ font-size: 13px; font-weight: 600; color: {t['text']}; }}
QLabel#appSub {{ font-size: 11px; color: {t['muted']}; }}

/* ---------- 卡片 ---------- */
QFrame#card {{
    background: {t['surface']};
    border: 1px solid {t['border']};
    border-radius: 10px;
}}
QFrame#statChip {{
    background: {t['surface']};
    border: 1px solid {t['border']};
    border-radius: 10px;
}}
QFrame#banner {{
    background: rgba(157, 93, 0, 0.10);
    border: 1px solid rgba(157, 93, 0, 0.35);
    border-radius: 8px;
}}
QLabel#bannerText {{ color: {t['warning']}; font-size: 12px; }}
QLabel#cardTitle {{ font-size: 14px; font-weight: 600; color: {t['text']}; }}
QLabel#cardHint {{ font-size: 12px; color: {t['muted']}; }}

/* ---------- 文本 ---------- */
QLabel#h1 {{ font-size: 24px; font-weight: 600; color: {t['text']}; }}
QLabel#sub {{ font-size: 12px; color: {t['sub']}; }}
QLabel#muted {{ font-size: 12px; color: {t['muted']}; }}
QLabel#value {{ font-size: 20px; font-weight: 600; color: {t['text']}; }}
QLabel#statValue {{ font-size: 18px; font-weight: 600; color: {t['text']}; }}
QLabel#statLabel {{ font-size: 11px; color: {t['muted']}; }}
QLabel#sectionLabel {{ font-size: 12px; font-weight: 600; color: {t['sub']}; }}

/* ---------- 按钮 ---------- */
QPushButton {{
    border: 1px solid {t['border_strong']};
    border-radius: 6px;
    padding: 6px 14px;
    background: {t['surface']};
    color: {t['text']};
    font-size: 13px;
}}
QPushButton:hover {{ background: {t['hover']}; }}
QPushButton:pressed {{ background: {t['pressed']}; }}
QPushButton:disabled {{ color: {t['muted']}; border-color: {t['border']}; background: {t['surface2']}; }}
QPushButton#primary {{
    background: {t['accent']};
    border: 1px solid {t['accent']};
    color: {t['accent_fg']};
    font-weight: 600;
}}
QPushButton#primary:hover {{ background: {t['accent_hover']}; border-color: {t['accent_hover']}; }}
QPushButton#primary:pressed {{ background: {t['accent_pressed']}; }}
QPushButton#primary:disabled {{
    background: {t['surface2']};
    border-color: {t['border']};
    color: {t['muted']};
}}
QPushButton#danger {{
    background: {t['danger']};
    border: 1px solid {t['danger']};
    color: #FFFFFF;
    font-weight: 600;
}}
QPushButton#danger:hover {{ background: {_mix(t['danger'], '#FFFFFF', 0.10)}; }}
QPushButton#danger:disabled {{
    background: {t['surface2']};
    border-color: {t['border']};
    color: {t['muted']};
}}
QPushButton#subtle {{
    background: transparent;
    border: 1px solid transparent;
    color: {t['sub']};
    padding: 6px 10px;
}}
QPushButton#subtle:hover {{ background: {t['hover']}; color: {t['text']}; }}
QPushButton#subtle:pressed {{ background: {t['pressed']}; }}
QPushButton#subtle:disabled {{ color: {t['muted']}; background: transparent; }}
QPushButton#small {{
    padding: 3px 9px;
    font-size: 12px;
    border-radius: 5px;
}}

/* ---------- 输入 ---------- */
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {t['surface']};
    border: 1px solid {t['border_strong']};
    border-radius: 6px;
    padding: 5px 8px;
    min-height: 20px;
    color: {t['text']};
    selection-background-color: {t['accent']};
    selection-color: {t['accent_fg']};
}}
QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {{ border-color: {t['muted']}; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border: 1px solid {t['accent']}; }}
QLineEdit:read-only {{ background: {t['surface2']}; color: {t['sub']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox::down-arrow {{
    image: url("{arrow}");
    width: 10px;
    height: 6px;
    margin-right: 8px;
}}
QComboBox QAbstractItemView {{
    background: {t['surface']};
    border: 1px solid {t['border_strong']};
    border-radius: 8px;
    padding: 4px;
    selection-background-color: {t['accent_soft']};
    selection-color: {t['text']};
    outline: none;
}}
QSpinBox::up-button, QDoubleSpinBox::up-button,
QSpinBox::down-button, QDoubleSpinBox::down-button {{ width: 16px; border: none; background: transparent; }}

/* ---------- 表格 ---------- */
QTableWidget {{
    background: {t['surface']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    gridline-color: transparent;
    alternate-background-color: {t['table_alt']};
    selection-background-color: {t['selection']};
    selection-color: {t['text']};
}}
QTableWidget::item {{ padding: 6px 8px; border: none; }}
QTableWidget::item:selected {{ background: {t['selection']}; color: {t['text']}; }}
QHeaderView::section {{
    background: {t['surface2']};
    color: {t['sub']};
    border: none;
    border-bottom: 1px solid {t['border']};
    padding: 8px;
    font-size: 12px;
    font-weight: 600;
}}
QHeaderView::section:first {{ border-top-left-radius: 8px; }}
QHeaderView::section:last {{ border-top-right-radius: 8px; }}
QTableCornerButton::section {{ background: {t['surface2']}; border: none; }}

/* ---------- 日志 ---------- */
QPlainTextEdit#log {{
    background: {t['log_bg']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    padding: 8px;
    color: {t['sub']};
    font-family: "Cascadia Mono", "Consolas", "Microsoft YaHei UI", monospace;
    font-size: 12px;
}}
QPlainTextEdit {{
    background: {t['surface']};
    border: 1px solid {t['border_strong']};
    border-radius: 6px;
    padding: 6px;
    color: {t['text']};
    selection-background-color: {t['accent']};
    selection-color: {t['accent_fg']};
}}

/* ---------- 滚动条 ---------- */
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t['border_strong']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {t['muted']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {t['border_strong']}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}

/* ---------- 复选框 ---------- */
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{
    width: 18px; height: 18px;
    border-radius: 4px;
    border: 1px solid {t['border_strong']};
    background: {t['surface']};
}}
QCheckBox::indicator:hover {{ border-color: {t['accent']}; }}
QCheckBox::indicator:checked {{
    background: {t['accent']};
    border-color: {t['accent']};
    image: url("{check}");
}}

/* ---------- 分割线 ---------- */
QFrame#hline {{ background: {t['border']}; max-height: 1px; border: none; }}
QFrame#vline {{ background: {t['border']}; max-width: 1px; border: none; }}

QSplitter::handle {{ background: transparent; }}
QMenu {{
    background: {t['surface']};
    border: 1px solid {t['border_strong']};
    border-radius: 8px;
    padding: 4px;
}}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {t['accent_soft']}; }}
QMenu::separator {{ height: 1px; background: {t['border']}; margin: 4px 10px; }}
"""
