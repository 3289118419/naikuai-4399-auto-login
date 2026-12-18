# -*- coding: utf-8 -*-
"""奶块后台上号器 · Win11 Fluent 界面"""
from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import time
from copy import deepcopy
from ctypes import wintypes

from PySide6.QtCore import QEvent, QThread, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QAbstractSpinBox, QApplication, QCheckBox, QComboBox,
                               QDialog, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QInputDialog,
                               QHeaderView, QLabel, QLineEdit, QMenu, QMessageBox,
                               QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSizeGrip,
                               QSpinBox, QStackedWidget, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from . import engine as eng
from . import help_ui
from . import naikuai_login
from . import picker
from . import theme
from . import vision
from . import winapi
from .widgets import Card, StatChip, TitleBar, Toast, hline, shadow, vline

COLUMNS = ["账号", "区服", "窗口", "状态", "当前动作", "实例", "PID", "缓存"]
COL_WIDTHS = [150, 50, 64, 96, 0, 158, 76, 72]


# ======================= 共用小控件 =======================
def _title_label(text: str, size: int = 20) -> QLabel:
    lab = QLabel(text)
    lab.setStyleSheet(f"font-size:{size}px;font-weight:600;")
    return lab


def _apply_dialog_theme(widget: QWidget):
    try:
        app = QApplication.instance()
        dark = bool(app.property("dark")) if app else False
        winapi.set_dark_titlebar(int(widget.winId()), dark)
    except Exception:
        pass


def _field(label: str, widget: QWidget, desc: str = "") -> QWidget:
    box = QWidget()
    v = QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(4)
    lab = QLabel(label)
    lab.setObjectName("sectionLabel")
    v.addWidget(lab)
    v.addWidget(widget)
    if desc:
        d = QLabel(desc)
        d.setObjectName("muted")
        d.setWordWrap(True)
        v.addWidget(d)
    return box


def _path_field(label: str, edit: QLineEdit, buttons: list[QPushButton]) -> QWidget:
    box = QWidget()
    v = QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(4)
    lab = QLabel(label)
    lab.setObjectName("sectionLabel")
    v.addWidget(lab)
    row = QHBoxLayout()
    row.setSpacing(8)
    row.addWidget(edit, 1)
    for b in buttons:
        row.addWidget(b)
    v.addLayout(row)
    return box


def _toggle_row(title: str, desc: str, switch: QWidget) -> QWidget:
    box = QWidget()
    h = QHBoxLayout(box)
    h.setContentsMargins(0, 2, 0, 2)
    h.setSpacing(14)
    left = QVBoxLayout()
    left.setSpacing(1)
    t = QLabel(title)
    t.setStyleSheet("font-size:13px;")
    left.addWidget(t)
    if desc:
        d = QLabel(desc)
        d.setObjectName("muted")
        d.setWordWrap(True)
        left.addWidget(d)
    h.addLayout(left, 1)
    h.addWidget(switch, 0, Qt.AlignVCenter)
    return box


# ======================= 添加 / 编辑账号 =======================
class AccountDialog(QDialog):
    def __init__(self, parent=None, account: eng.Account | None = None,
                 existing: set[str] | None = None):
        super().__init__(parent)
        self._existing = {x.lower() for x in (existing or set())}
        self._editing = account is not None
        if account:
            self._existing.discard(account.account.lower())
        self.setWindowTitle("编辑账号" if self._editing else "添加账号")
        self.setModal(True)
        self.setFixedWidth(460)

        v = QVBoxLayout(self)
        v.setContentsMargins(24, 22, 24, 18)
        v.setSpacing(14)

        v.addWidget(_title_label("编辑账号" if self._editing else "添加账号"))
        sub = QLabel("账号只保存在本机的「账号列表.txt」中，不会上传。")
        sub.setObjectName("sub")
        sub.setWordWrap(True)
        v.addWidget(sub)

        self.ed_account = QLineEdit()
        self.ed_account.setPlaceholderText("4399 账号 / 邮箱")
        v.addWidget(_field("账号", self.ed_account))

        self.ed_password = QLineEdit()
        self.ed_password.setPlaceholderText("4399 密码")
        self.ed_password.setEchoMode(QLineEdit.Password)
        pw_row = QWidget()
        ph = QHBoxLayout(pw_row)
        ph.setContentsMargins(0, 0, 0, 0)
        ph.setSpacing(8)
        ph.addWidget(self.ed_password, 1)
        self.chk_show = QCheckBox("显示")
        self.chk_show.toggled.connect(
            lambda on: self.ed_password.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password))
        ph.addWidget(self.chk_show)
        v.addWidget(_field("密码", pw_row))

        self.sp_server = QSpinBox()
        self.sp_server.setRange(1, 99)
        self.sp_server.setValue(1)
        self.sp_server.setSuffix(" 区")
        self.sp_server.setFixedWidth(120)
        v.addWidget(_field("区服", self.sp_server,
                           "用于「登入区服」步骤按行高选服；行高为 0 时只做标记。"))

        self.err = QLabel("")
        self.err.setStyleSheet("color:#C42B1C;font-size:12px;")
        self.err.setWordWrap(True)
        self.err.hide()
        v.addWidget(self.err)

        v.addStretch(1)
        btns = QHBoxLayout()
        btns.addStretch(1)
        b_cancel = QPushButton("取消")
        b_cancel.clicked.connect(self.reject)
        b_ok = QPushButton("保存")
        b_ok.setObjectName("primary")
        b_ok.clicked.connect(self._on_ok)
        btns.addWidget(b_cancel)
        btns.addWidget(b_ok)
        v.addLayout(btns)

        if account:
            self.ed_account.setText(account.account)
            self.ed_password.setText(account.password)
            try:
                self.sp_server.setValue(int(account.server))
            except Exception:
                pass
        self.ed_account.setFocus()

    def showEvent(self, e):
        super().showEvent(e)
        _apply_dialog_theme(self)

    def _on_ok(self):
        account = self.ed_account.text().strip()
        password = self.ed_password.text()
        if not account:
            return self._error("请输入 4399 账号")
        if not password:
            return self._error("请输入密码")
        if account.lower() in self._existing:
            return self._error("这个账号已经在列表里了")
        self.accept()

    def _error(self, msg: str):
        self.err.setText(msg)
        self.err.show()
        return False

    def values(self):
        return (self.ed_account.text().strip(), self.ed_password.text(),
                str(self.sp_server.value()))


# ======================= 批量导入 =======================
class ImportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("批量导入账号")
        self.setModal(True)
        self.resize(580, 500)
        self.rows: list[tuple[str, str, str]] = []

        v = QVBoxLayout(self)
        v.setContentsMargins(24, 22, 24, 18)
        v.setSpacing(12)

        v.addWidget(_title_label("批量导入账号"))
        hint = QLabel("每行一个账号，用 | 分隔：账号|密码|区服（区服省略默认 1）。\n"
                      "也支持空格、制表符或逗号分隔；重复账号会自动跳过。")
        hint.setObjectName("sub")
        hint.setWordWrap(True)
        v.addWidget(hint)

        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText("4399账号|密码|1\n另一个账号|密码|2")
        self.edit.textChanged.connect(self._update_count)
        v.addWidget(self.edit, 1)

        self.lbl_count = QLabel("将导入 0 个账号")
        self.lbl_count.setObjectName("muted")
        v.addWidget(self.lbl_count)

        btns = QHBoxLayout()
        btns.addStretch(1)
        b_cancel = QPushButton("取消")
        b_cancel.clicked.connect(self.reject)
        self.b_ok = QPushButton("导入")
        self.b_ok.setObjectName("primary")
        self.b_ok.setEnabled(False)
        self.b_ok.clicked.connect(self._on_ok)
        btns.addWidget(b_cancel)
        btns.addWidget(self.b_ok)
        v.addLayout(btns)

    def showEvent(self, e):
        super().showEvent(e)
        _apply_dialog_theme(self)

    def _update_count(self):
        self.rows = eng.parse_accounts_text(self.edit.toPlainText())
        self.lbl_count.setText(f"将导入 {len(self.rows)} 个账号")
        self.b_ok.setEnabled(bool(self.rows))

    def _on_ok(self):
        self._update_count()
        if self.rows:
            self.accept()

    def _error(self, _msg):
        return False


# ======================= 复制实例 =======================
class CopyWorker(QThread):
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, src: str, dst: str, parent=None):
        super().__init__(parent)
        self.src = src
        self.dst = dst

    def run(self):
        try:
            os.makedirs(os.path.dirname(self.dst), exist_ok=True)
            if os.path.exists(self.dst):
                self.failed.emit("目标目录已存在")
                return
            # robocopy 处理大目录/长路径更稳；0-7 都算成功
            cmd = [
                "robocopy", self.src, self.dst, "/E", "/COPY:DAT",
                "/R:1", "/W:1", "/NFL", "/NDL", "/NJH", "/NJS",
                "/XD", "cache", "logs", "temp", "tmp", "GPUCache",
                "Crashpad", "crashReports",
            ]
            r = subprocess.run(
                cmd, creationflags=0x08000000,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3600)
            if r.returncode >= 8:
                self.failed.emit(f"robocopy 返回错误码 {r.returncode}")
                return
            if not eng.find_client_exe(self.dst):
                self.failed.emit("复制完成，但目标目录里找不到 bin\\netcraft.exe")
                return
            self.done.emit(self.dst)
        except Exception as e:
            self.failed.emit(str(e))


class CopyInstanceDialog(QDialog):
    def __init__(self, parent, instances: list[str], default_parent: str = ""):
        super().__init__(parent)
        self.setWindowTitle("复制游戏实例")
        self.setModal(True)
        self.resize(600, 430)
        self.result_path = ""
        self.worker: CopyWorker | None = None
        self._instances = list(dict.fromkeys([p for p in instances if p]))

        v = QVBoxLayout(self)
        v.setContentsMargins(24, 20, 24, 16)
        v.setSpacing(12)
        v.addWidget(_title_label("复制游戏实例"))
        hint = QLabel("把一份完整游戏目录复制到指定路径；复制完成后会自动加入多开实例。"
                      "\n大目录可能需要几分钟，复制期间请不要关闭窗口。")
        hint.setObjectName("sub")
        hint.setWordWrap(True)
        v.addWidget(hint)

        self.cmb_src = QComboBox()
        for p in self._instances:
            self.cmb_src.addItem(os.path.basename(p), p)
            self.cmb_src.setItemData(self.cmb_src.count() - 1, p, Qt.ToolTipRole)
        b_src = QPushButton("浏览…")
        b_src.clicked.connect(self._browse_src)
        v.addWidget(_path_field("源实例目录", self.cmb_src, [b_src]))

        self.ed_parent = QLineEdit(default_parent)
        self.ed_parent.setPlaceholderText("复制到哪个文件夹（其下会新建实例目录）")
        b_parent = QPushButton("选择…")
        b_parent.clicked.connect(self._browse_parent)
        v.addWidget(_path_field("目标父目录", self.ed_parent, [b_parent]))

        self.ed_name = QLineEdit()
        self.ed_name.setPlaceholderText("新实例目录名，例如 JJ11")
        v.addWidget(_field("新目录名", self.ed_name))

        self.lbl_target = QLabel("")
        self.lbl_target.setObjectName("muted")
        self.lbl_target.setWordWrap(True)
        v.addWidget(self.lbl_target)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.hide()
        v.addWidget(self.progress)
        self.lbl_status = QLabel("")
        self.lbl_status.setObjectName("muted")
        self.lbl_status.setWordWrap(True)
        v.addWidget(self.lbl_status)

        v.addStretch(1)
        btns = QHBoxLayout()
        btns.addStretch(1)
        self.btn_close = QPushButton("关闭")
        self.btn_close.clicked.connect(self.reject)
        self.btn_start = QPushButton("开始复制")
        self.btn_start.setObjectName("primary")
        self.btn_start.clicked.connect(self._start)
        btns.addWidget(self.btn_close)
        btns.addWidget(self.btn_start)
        v.addLayout(btns)

        self.cmb_src.currentIndexChanged.connect(self._on_src_changed)
        self.ed_parent.textChanged.connect(self._refresh_preview)
        self.ed_name.textChanged.connect(self._refresh_preview)
        if self._instances:
            self.cmb_src.setCurrentIndex(0)
        if not default_parent and self._instances:
            self.ed_parent.setText(os.path.dirname(self._instances[0]))
        self._on_src_changed()

    def showEvent(self, e):
        super().showEvent(e)
        _apply_dialog_theme(self)

    def _current_src(self) -> str:
        p = self.cmb_src.currentData()
        return str(p) if p else ""

    def _browse_src(self):
        p = QFileDialog.getExistingDirectory(self, "选择源实例目录（含 bin\\netcraft.exe）")
        if not p:
            return
        if not eng.find_client_exe(p):
            QMessageBox.warning(self, "目录不对",
                                "这个目录里没有 bin\\netcraft.exe，不像游戏实例。")
            return
        if not self.ed_parent.text().strip():
            self.ed_parent.setText(os.path.dirname(os.path.abspath(p)))
        idx = self.cmb_src.findData(p)
        if idx < 0:
            self.cmb_src.addItem(os.path.basename(p), p)
            idx = self.cmb_src.count() - 1
        self.cmb_src.setCurrentIndex(idx)

    def _browse_parent(self):
        p = QFileDialog.getExistingDirectory(self, "选择目标父目录", self.ed_parent.text())
        if p:
            self.ed_parent.setText(os.path.normpath(p))

    def _on_src_changed(self, *_):
        src = self._current_src()
        if src:
            base = f"{os.path.basename(src)}_副本"
            parent = self.ed_parent.text().strip() or os.path.dirname(src)
            name = base
            n = 2
            while name and os.path.exists(os.path.join(parent, name)):
                name = f"{base}{n}"
                n += 1
            self.ed_name.setText(name)
        self._refresh_preview()

    def _refresh_preview(self, *_):
        parent = self.ed_parent.text().strip()
        name = self.ed_name.text().strip()
        target = os.path.join(parent, name) if parent and name else ""
        self.lbl_target.setText(f"将复制到：{target}" if target else "请选择源目录、目标父目录和新目录名")
        self.btn_start.setEnabled(bool(target) and self.worker is None)

    def _start(self):
        src = self._current_src()
        if not src or not os.path.isdir(src) or not eng.find_client_exe(src):
            QMessageBox.warning(self, "源目录不对", "请选择一个包含 bin\\netcraft.exe 的游戏实例。")
            return
        parent = self.ed_parent.text().strip()
        if not parent or not os.path.isdir(parent):
            QMessageBox.warning(self, "目标目录不对", "请选择已存在的目标父目录。")
            return
        name = os.path.basename(self.ed_name.text().strip())
        if not name:
            QMessageBox.warning(self, "目录名", "请输入新实例目录名。")
            return
        dst = os.path.abspath(os.path.join(parent, name))
        if os.path.exists(dst):
            QMessageBox.warning(self, "已存在", f"目标目录已存在：\n{dst}")
            return
        try:
            src_abs = os.path.abspath(src)
            if os.path.commonpath([src_abs, dst]) == src_abs:
                QMessageBox.warning(self, "路径不对", "不能把实例复制到源目录里面。")
                return
        except Exception:
            pass

        self.cmb_src.setEnabled(False)
        self.ed_parent.setEnabled(False)
        self.ed_name.setEnabled(False)
        self.btn_start.setEnabled(False)
        self.btn_close.setEnabled(False)
        self.progress.show()
        self.lbl_status.setText("正在复制…（大目录可能需要几分钟，请耐心等待）")
        self.worker = CopyWorker(src_abs, dst, self)
        self.worker.done.connect(self._on_done)
        self.worker.failed.connect(self._on_failed)
        self.worker.start()

    def _on_done(self, path: str):
        self.progress.hide()
        self.lbl_status.setText(f"复制完成：{path}")
        self.result_path = path
        self.worker = None
        QMessageBox.information(self, "复制完成", f"实例已复制到：\n{path}\n\n保存设置后加入多开实例。")
        self.accept()

    def _on_failed(self, msg: str):
        self.progress.hide()
        self.lbl_status.setText(f"复制失败：{msg}")
        self.cmb_src.setEnabled(True)
        self.ed_parent.setEnabled(True)
        self.ed_name.setEnabled(True)
        self.btn_start.setEnabled(True)
        self.btn_close.setEnabled(True)
        self.worker = None
        QMessageBox.warning(self, "复制失败", msg)

    def reject(self):
        if self.worker is not None and self.worker.isRunning():
            QMessageBox.information(self, "正在复制", "复制还没有完成，请稍等。")
            return
        super().reject()

    def closeEvent(self, e):
        if self.worker is not None and self.worker.isRunning():
            e.ignore()
            return
        super().closeEvent(e)


# ======================= 设置 =======================
class SettingsDialog(QDialog):
    def __init__(self, config: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("设置")
        self.setModal(True)
        self.resize(780, 840)
        try:
            avail = QApplication.primaryScreen().availableGeometry()
            self.resize(min(820, avail.width() - 80), min(860, max(580, avail.height() - 80)))
        except Exception:
            pass
        self._cfg = deepcopy(config)
        self.result_cfg: dict | None = None
        self._extra_instances = [p for p in (self._cfg.get("extra_instances") or []) if p]
        self._found_instances: list[str] = []
        self._icon_path = str(self._cfg.get("icon_path", "") or "")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        head = QWidget()
        hv = QVBoxLayout(head)
        hv.setContentsMargins(24, 20, 24, 8)
        hv.setSpacing(2)
        hv.addWidget(_title_label("设置"))
        sub = QLabel("配置游戏客户端、多开实例、后台运行策略、点击步骤与高级判定。")
        sub.setObjectName("sub")
        hv.addWidget(sub)
        root.addWidget(head)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.viewport().setAutoFillBackground(False)
        scroll.setStyleSheet(
            "QScrollArea{background:transparent;border:none;}"
            "QScrollArea > QWidget > QWidget{background:transparent;}")
        inner = QWidget()
        inner.setAutoFillBackground(False)
        scroll.setWidget(inner)
        v = QVBoxLayout(inner)
        v.setContentsMargins(24, 8, 24, 16)
        v.setSpacing(12)
        root.addWidget(scroll, 1)

        # ---- 客户端 ----
        card = Card("游戏客户端")
        card.add_header_widget(help_ui.HelpButton("client", "查看游戏客户端路径选择示例"))
        self.ed_game = QLineEdit(self._cfg.get("game_exe", ""))
        self.ed_game.setPlaceholderText("例如 C:\\Program Files (x86)\\netcraft_m4399\\bin\\netcraft.exe")
        self.ed_game.editingFinished.connect(self._update_scan_label)
        b_browse = QPushButton("浏览…")
        b_browse.clicked.connect(self._browse_game)
        card.add(_path_field("netcraft.exe / updater.exe", self.ed_game, [b_browse]))
        card.add(self._hint("选择奶块 bin 目录下的客户端程序；默认直启 netcraft.exe (updater=1) 跳过新版启动窗口。"))
        v.addWidget(card)

        # ---- 多开实例 ----
        card = Card("多开实例")
        card.add_header_widget(help_ui.HelpButton("instances", "查看多开实例目录示例与续登说明"))
        self.ed_root = QLineEdit(self._cfg.get("instance_root", ""))
        self.ed_root.setPlaceholderText("包含多份奶块游戏目录的文件夹（可留空）")
        self.ed_root.editingFinished.connect(self._update_scan_label)
        b_pick = QPushButton("选择…")
        b_pick.clicked.connect(self._browse_root)
        b_scan = QPushButton("扫描")
        b_scan.clicked.connect(self._update_scan_label)
        b_copy = QPushButton("复制实例…")
        b_copy.clicked.connect(self._copy_instance)
        card.add(_path_field("实例根目录", self.ed_root, [b_pick, b_scan, b_copy]))
        self.lbl_scan = QLabel("")
        self.lbl_scan.setObjectName("sub")
        self.lbl_scan.setWordWrap(True)
        card.add(self.lbl_scan)
        card.add(self._hint("每个账号独占使用一个游戏目录，避免 cookies.dat 串号。"
                            "实例可反复登录：完成上号后释放实例给下一个账号，已打开的游戏窗口保留不关闭。"
                            "留空时只使用客户端所在目录。"))
        v.addWidget(card)

        # ---- 运行 ----
        card = Card("运行")
        card.add_header_widget(help_ui.HelpButton("run", "查看并发数、隐藏登录窗口与启动器开关说明"))
        self.sp_concurrent = QSpinBox()
        self.sp_concurrent.setRange(1, 50)
        self.sp_concurrent.setValue(max(1, min(50, int(self._cfg.get("concurrent", 5)))))
        self.sp_concurrent.setFixedWidth(96)
        row = QWidget()
        rh = QHBoxLayout(row)
        rh.setContentsMargins(0, 0, 0, 0)
        rh.addLayout(self._label_block(
            "并发数（同时上号数量）",
            "同一时间最多有几个号正在上号（不是已打开窗口数）；"
            "修改后立即生效，排队中的账号按新数量继续。"))
        rh.addStretch(1)
        rh.addWidget(self.sp_concurrent)
        card.add(row)

        self.tg_reuse = self._toggle("reuse_cookie", "复用登录缓存",
                                     "有缓存时跳过 4399 登录，速度更快；失效可在右键菜单清除。")
        self.tg_hide_login = self._toggle("hide_login_window", "隐藏登录窗口",
                                          "无痕隐藏每次上号弹出的 4399 登录窗口（不占任务栏、不抢焦点，不影响后台识图与点击）。")
        self.tg_use_updater = self._toggle("use_updater", "通过启动器 updater.exe 启动",
                                           "默认关闭（直接启动 netcraft.exe 跳过新版启动窗口）；需要更新游戏时可临时开启。")
        self.tg_login_click = self._toggle("auto_login_click", "自动处理登录窗口",
                                           "后台识图或取色点击 4399 登录小窗的绿色登录按钮，不抢焦点。")
        self.tg_notice = self._toggle("auto_notice", "自动关闭公告弹窗",
                                      "按下方高级设定识别并关闭登录/进服前的公告弹窗。")
        self.tg_topmost = self._toggle("login_topmost", "登录窗口置顶",
                                       "上号时把 4399 登录窗口放在最前（与「隐藏登录窗口」互斥）。")
        self.tg_quiet = self._toggle("quiet_launch", "安静启动",
                                     "启动客户端时尽量不抢当前焦点。")
        self.tg_rename = self._toggle("rename_windows", "游戏窗口改名",
                                      "绑定后自动改成 窗口一 / 窗口二…，方便群控时区分。")

        self._switch_of(self.tg_hide_login).toggled.connect(self._on_hide_login_switch)
        self._switch_of(self.tg_topmost).toggled.connect(self._on_topmost_switch)

        for tg in (self.tg_reuse, self.tg_hide_login, self.tg_use_updater,
                   self.tg_login_click, self.tg_notice, self.tg_topmost,
                   self.tg_quiet, self.tg_rename):
            card.add(tg)
        v.addWidget(card)

        # ---- 外观 ----
        card = Card("外观", "自定义脚本图标（标题栏 / 任务栏）")
        row = QHBoxLayout()
        row.setSpacing(12)
        self.lbl_icon = QLabel()
        self.lbl_icon.setFixedSize(44, 44)
        self.lbl_icon.setAlignment(Qt.AlignCenter)
        self.lbl_icon.setStyleSheet(
            "border:1px solid #D4D4D4;border-radius:8px;background:transparent;")
        row.addWidget(self.lbl_icon)
        icon_box = QVBoxLayout()
        icon_box.setSpacing(4)
        self.lbl_icon_path = QLabel("")
        self.lbl_icon_path.setObjectName("muted")
        icon_box.addWidget(self.lbl_icon_path)
        btns = QHBoxLayout()
        btns.setSpacing(8)
        b_choose = QPushButton("选择图标…")
        b_choose.clicked.connect(self._choose_icon)
        b_reset = QPushButton("恢复默认")
        b_reset.setObjectName("subtle")
        b_reset.clicked.connect(self._reset_icon)
        btns.addWidget(b_choose)
        btns.addWidget(b_reset)
        btns.addStretch(1)
        icon_box.addLayout(btns)
        row.addLayout(icon_box, 1)
        card.add_layout(row)
        card.add(self._hint("支持 .png / .ico；选择后会复制到 data 目录，保存设置后生效。"))
        v.addWidget(card)
        self._update_icon_preview()

        # ---- 点击步骤（6 个可配置位置，支持坐标 / 识图） ----
        card = Card("点击步骤", "默认 1920×1080 标定（1080P 可直接用，其他分辨率请重新拾取或改识图）")
        card.add_header_widget(help_ui.HelpButton("steps", "查看选区服 / 进入游戏点击步骤示例图"))
        self.step_table = QTableWidget(6, 8)
        self.step_table.setHorizontalHeaderLabels(
            ["启用", "名称", "方式", "坐标 / 模板配置", "目标", "行高", "延迟", "操作"])
        self.step_table.verticalHeader().setVisible(False)
        self.step_table.verticalHeader().setDefaultSectionSize(42)
        self.step_table.setShowGrid(False)
        self.step_table.setAlternatingRowColors(False)
        self.step_table.setSelectionMode(QAbstractItemView.NoSelection)
        self.step_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.step_table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.step_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        hh = self.step_table.horizontalHeader()
        hh.setHighlightSections(False)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        for i, w in ((0, 36), (2, 72), (3, 214), (4, 68), (5, 50), (6, 56), (7, 102)):
            self.step_table.setColumnWidth(i, w)
        self.step_table.setFixedHeight(6 * 42 + 40)
        self.step_rows = []
        self._load_step_rows(eng.normalize_click_steps(self._cfg.get("click_steps")))
        card.add(self.step_table)
        rr = QHBoxLayout()
        rr.setSpacing(8)
        lab = QLabel("未进入时重试")
        lab.setObjectName("sectionLabel")
        rr.addWidget(lab)
        self.sp_step_retries = QSpinBox()
        self.sp_step_retries.setRange(0, 3)
        self.sp_step_retries.setSuffix(" 次")
        self.sp_step_retries.setFixedWidth(82)
        try:
            self.sp_step_retries.setValue(int(self._cfg.get("step_retries", 0)))
        except Exception:
            self.sp_step_retries.setValue(0)
        rr.addWidget(self.sp_step_retries)
        rr.addStretch(1)
        card.add_layout(rr)
        rr2 = QHBoxLayout()
        rr2.setSpacing(8)
        lab2 = QLabel("点击方式")
        lab2.setObjectName("sectionLabel")
        rr2.addWidget(lab2)
        self.cmb_click_mode = QComboBox()
        for _text, _data in (("后台消息（默认）", "post"),
                             ("自动（被拦就转前台）", "auto"),
                             ("同步消息", "send"),
                             ("前台模拟", "input")):
            self.cmb_click_mode.addItem(_text, _data)
        _idx = self.cmb_click_mode.findData(str(self._cfg.get("click_mode", "auto") or "auto"))
        self.cmb_click_mode.setCurrentIndex(max(0, _idx))
        self.cmb_click_mode.setFixedWidth(178)
        self.cmb_click_mode.setToolTip(
            "后台消息：不抢焦点；游戏不认消息时改成「前台模拟」")
        rr2.addWidget(self.cmb_click_mode)
        btn_test = QPushButton("测试点击")
        btn_test.setToolTip("测试第一个已启用且已配置坐标或模板图的步骤")
        btn_test.clicked.connect(self._test_step_click)
        rr2.addWidget(btn_test)
        btn_1080_steps = QPushButton("套用 1920×1080 默认")
        btn_1080_steps.setToolTip("一键将 6 步点击步骤和延迟恢复为 1920×1080 标定默认值")
        btn_1080_steps.clicked.connect(self._apply_steps_1080p_defaults)
        rr2.addWidget(btn_1080_steps)
        rr2.addStretch(1)
        card.add_layout(rr2)
        self.lbl_pick_result = QLabel("")
        self.lbl_pick_result.setObjectName("muted")
        self.lbl_pick_result.setWordWrap(True)
        card.add(self.lbl_pick_result)
        card.add(self._hint("坐标模式点「拾取」取点；识图模式点「框选」从窗口截图里框选按钮（或「导入」本地图片），"
                            "支持调整相似度。「行高」按账号区服号自动下移，不需要填 0。"))
        v.addWidget(card)

        # ---- 高级（全部用户可自定义：登录按钮 / 公告检测 / 完成判定 / 窗口匹配） ----
        card = Card("高级", "默认 1920×1080 标定；登录按钮 / 公告检测 / 完成判定均可自定义")
        btn_1080_adv = QPushButton("套用 1920×1080 默认")
        btn_1080_adv.setObjectName("small")
        btn_1080_adv.setToolTip("一键将登录按钮、公告检测、完成判定恢复为 1920×1080 默认值")
        btn_1080_adv.clicked.connect(self._apply_adv_1080p_defaults)
        card.add_header_widget(btn_1080_adv)
        self._build_advanced_card(card)
        v.addWidget(card)
        v.addStretch(1)

        foot = QWidget()
        fv = QVBoxLayout(foot)
        fv.setContentsMargins(24, 10, 24, 16)
        fv.setSpacing(10)
        fv.addWidget(hline())
        row = QHBoxLayout()
        b_reset = QPushButton("恢复默认")
        b_reset.setObjectName("subtle")
        b_reset.clicked.connect(self._restore_defaults)
        row.addWidget(b_reset)
        row.addStretch(1)
        b_cancel = QPushButton("取消")
        b_cancel.clicked.connect(self.reject)
        b_ok = QPushButton("保存")
        b_ok.setObjectName("primary")
        b_ok.clicked.connect(self._on_ok)
        row.addWidget(b_cancel)
        row.addWidget(b_ok)
        fv.addLayout(row)
        root.addWidget(foot)

        self._update_scan_label()

    def showEvent(self, e):
        super().showEvent(e)
        _apply_dialog_theme(self)

    # ---- 组件小工厂 ----
    @staticmethod
    def _hint(text: str) -> QLabel:
        lab = QLabel(text)
        lab.setObjectName("cardHint")
        lab.setWordWrap(True)
        return lab

    @staticmethod
    def _xy_label(text: str) -> QLabel:
        lab = QLabel(text)
        lab.setObjectName("muted")
        return lab

    @staticmethod
    def _spin(value) -> QSpinBox:
        sp = QSpinBox()
        sp.setRange(0, 9999)
        try:
            sp.setValue(int(value))
        except Exception:
            sp.setValue(0)
        sp.setFixedWidth(74)
        return sp

    @staticmethod
    def _color_edit(value) -> QLineEdit:
        ed = QLineEdit(str(value))
        ed.setFixedWidth(88)
        ed.setMaxLength(7)
        return ed

    @staticmethod
    def _label_block(title: str, desc: str) -> QVBoxLayout:
        box = QVBoxLayout()
        box.setSpacing(1)
        t = QLabel(title)
        t.setStyleSheet("font-size:13px;")
        d = QLabel(desc)
        d.setObjectName("muted")
        d.setWordWrap(True)
        box.addWidget(t)
        box.addWidget(d)
        return box

    def _toggle(self, key: str, title: str, desc: str) -> QWidget:
        from .widgets import ToggleSwitch
        sw = ToggleSwitch(bool(self._cfg.get(key, True)))
        row = _toggle_row(title, desc, sw)
        row.setProperty("cfg_key", key)
        return row

    # ---- 图标 ----
    def _icon_abs(self) -> str:
        p = self._icon_path
        if p and not os.path.isabs(p):
            p = os.path.join(eng.BASE_DIR, p)
        if p and os.path.isfile(p):
            return p
        return os.path.join(eng.BASE_DIR, "app", "assets", "icon.png")

    def _update_icon_preview(self):
        pm = QPixmap(self._icon_abs())
        if pm.isNull():
            self.lbl_icon.clear()
        else:
            self.lbl_icon.setPixmap(pm.scaled(
                32, 32, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.lbl_icon_path.setText(
            f"当前：{os.path.basename(self._icon_path)}" if self._icon_path else "当前：默认图标")

    def _choose_icon(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择脚本图标", "", "图标 (*.png *.ico *.jpg *.jpeg *.bmp)")
        if not path:
            return
        ext = os.path.splitext(path)[1].lower()
        if ext not in (".png", ".ico", ".jpg", ".jpeg", ".bmp"):
            ext = ".png"
        dest = os.path.join(eng.DATA_DIR, "custom_icon" + ext)
        try:
            os.makedirs(eng.DATA_DIR, exist_ok=True)
            shutil.copy2(path, dest)
        except Exception as e:
            QMessageBox.warning(self, "图标", f"复制图标失败：{e}")
            return
        self._icon_path = os.path.relpath(dest, eng.BASE_DIR)
        self._update_icon_preview()

    def _reset_icon(self):
        self._icon_path = ""
        self._update_icon_preview()

    def _on_hide_login_switch(self, on: bool):
        if on:
            self._switch_of(self.tg_topmost).setChecked(False, emit=False)

    def _on_topmost_switch(self, on: bool):
        if on:
            self._switch_of(self.tg_hide_login).setChecked(False, emit=False)

    # ---- 6 个点击步骤（支持坐标 / 识图双模式） ----
    def _create_step_row(self, i: int, s: dict):
        item = QTableWidgetItem("")
        item.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
        item.setCheckState(Qt.Checked if s.get("enabled") else Qt.Unchecked)
        self.step_table.setItem(i, 0, item)

        name = QLineEdit(str(s.get("name") or f"步骤{i + 1}"))
        name.setMaxLength(20)
        self.step_table.setCellWidget(i, 1, name)

        mode_cmb = QComboBox()
        mode_cmb.addItem("坐标", "coord")
        mode_cmb.addItem("识图", "image")
        mode_val = "image" if str(s.get("mode", "coord")) == "image" else "coord"
        mode_cmb.setCurrentIndex(1 if mode_val == "image" else 0)
        self.step_table.setCellWidget(i, 2, mode_cmb)

        def point_spin(v):
            sp = QSpinBox()
            sp.setRange(-1, 9999)
            sp.setSpecialValueText("—")
            sp.setButtonSymbols(QAbstractSpinBox.NoButtons)
            sp.setFixedWidth(62)
            try:
                sp.setValue(int(v))
            except Exception:
                sp.setValue(-1)
            return sp

        # 配置列堆栈：页 0=坐标 (X,Y)，页 1=识图 (缩略图 + 文件名 + 相似度)
        cfg_stack = QStackedWidget()
        coord_w = QWidget()
        ch = QHBoxLayout(coord_w)
        ch.setContentsMargins(2, 2, 2, 2)
        ch.setSpacing(4)
        pt = s.get("point", [-1, -1])
        x = point_spin(pt[0] if len(pt) > 0 else -1)
        y = point_spin(pt[1] if len(pt) > 1 else -1)
        x.setToolTip("X（相对窗口客户区）")
        y.setToolTip("Y（相对窗口客户区）")
        ch.addWidget(QLabel("X"))
        ch.addWidget(x)
        ch.addWidget(QLabel("Y"))
        ch.addWidget(y)
        ch.addStretch(1)
        cfg_stack.addWidget(coord_w)

        img_w = QWidget()
        ih = QHBoxLayout(img_w)
        ih.setContentsMargins(2, 2, 2, 2)
        ih.setSpacing(4)
        thumb = QLabel()
        thumb.setFixedSize(26, 26)
        thumb.setAlignment(Qt.AlignCenter)
        thumb.setStyleSheet("border:1px solid #888;border-radius:3px;background:#1A1A1A;")
        tpl_lbl = QLabel("未选图")
        tpl_lbl.setObjectName("muted")
        tpl_lbl.setMinimumWidth(72)
        thr = QDoubleSpinBox()
        thr.setRange(0.50, 0.99)
        thr.setDecimals(2)
        thr.setSingleStep(0.05)
        thr.setButtonSymbols(QAbstractSpinBox.NoButtons)
        thr.setFixedWidth(48)
        thr.setToolTip("识图相似度阈值 (0.50~0.99)")
        try:
            thr.setValue(float(s.get("threshold", 0.85)))
        except Exception:
            thr.setValue(0.85)
        ih.addWidget(thumb)
        ih.addWidget(tpl_lbl, 1)
        ih.addWidget(thr)
        cfg_stack.addWidget(img_w)
        self.step_table.setCellWidget(i, 3, cfg_stack)

        target = QComboBox()
        target.addItem("游戏", "game")
        target.addItem("登录", "login")
        idx = target.findData("login" if s.get("target") == "login" else "game")
        target.setCurrentIndex(max(0, idx))
        self.step_table.setCellWidget(i, 4, target)

        rowh = QSpinBox()
        rowh.setRange(0, 300)
        rowh.setButtonSymbols(QAbstractSpinBox.NoButtons)
        rowh.setToolTip("按账号区服号向下偏移的行高（像素），0 = 不偏移")
        try:
            rowh.setValue(int(s.get("row_height", 0)))
        except Exception:
            rowh.setValue(0)
        self.step_table.setCellWidget(i, 5, rowh)

        delay = QDoubleSpinBox()
        delay.setRange(0.0, 30.0)
        delay.setDecimals(1)
        delay.setSingleStep(0.5)
        delay.setButtonSymbols(QAbstractSpinBox.NoButtons)
        delay.setToolTip("点击前等待秒数")
        try:
            delay.setValue(float(s.get("delay", 1.5)))
        except Exception:
            delay.setValue(1.5)
        self.step_table.setCellWidget(i, 6, delay)

        # 操作列堆栈：页 0=拾取，页 1=框选+导入
        op_stack = QStackedWidget()
        btn_pick = QPushButton("拾取")
        btn_pick.setStyleSheet("padding:2px 6px;font-size:12px;")
        btn_pick.clicked.connect(lambda _=False, idx2=i: self._pick_step(idx2))
        op_stack.addWidget(btn_pick)

        op_img_w = QWidget()
        oh = QHBoxLayout(op_img_w)
        oh.setContentsMargins(0, 0, 0, 0)
        oh.setSpacing(3)
        btn_crop = QPushButton("框选")
        btn_crop.setStyleSheet("padding:2px 6px;font-size:12px;")
        btn_crop.clicked.connect(lambda _=False, idx2=i: self._crop_step_tpl(idx2))
        btn_imp = QPushButton("导入")
        btn_imp.setStyleSheet("padding:2px 6px;font-size:12px;")
        btn_imp.clicked.connect(lambda _=False, idx2=i: self._import_step_tpl(idx2))
        oh.addWidget(btn_crop)
        oh.addWidget(btn_imp)
        op_stack.addWidget(op_img_w)
        self.step_table.setCellWidget(i, 7, op_stack)

        row_data = {
            "enable": item, "name": name, "mode": mode_cmb,
            "cfg_stack": cfg_stack, "op_stack": op_stack,
            "x": x, "y": y, "thumb": thumb, "tpl_lbl": tpl_lbl,
            "template": str(s.get("template", "") or ""),
            "threshold": thr, "offset": list(s.get("offset", [0, 0]) or [0, 0]),
            "target": target, "row": rowh, "delay": delay,
        }
        self.step_rows.append(row_data)
        self._refresh_step_tpl_ui(i)
        mode_cmb.currentIndexChanged.connect(lambda _idx, idx2=i: self._sync_step_mode_ui(idx2))
        self._sync_step_mode_ui(i)

    def _sync_step_mode_ui(self, i: int):
        row = self.step_rows[i]
        is_img = row["mode"].currentData() == "image"
        row["cfg_stack"].setCurrentIndex(1 if is_img else 0)
        row["op_stack"].setCurrentIndex(1 if is_img else 0)

    def _refresh_step_tpl_ui(self, i: int):
        row = self.step_rows[i]
        tpl = str(row.get("template", "") or "").strip()
        self._set_thumb_preview(row["thumb"], row["tpl_lbl"], tpl)

    def _load_step_rows(self, steps):
        steps = eng.normalize_click_steps(steps)
        if not self.step_rows:
            for i, s in enumerate(steps[:6]):
                self._create_step_row(i, s)
            return
        for i, s in enumerate(steps[:6]):
            row = self.step_rows[i]
            row["enable"].setCheckState(Qt.Checked if s.get("enabled") else Qt.Unchecked)
            row["name"].setText(str(s.get("name") or f"步骤{i + 1}"))
            m_idx = row["mode"].findData("image" if s.get("mode") == "image" else "coord")
            row["mode"].setCurrentIndex(max(0, m_idx))
            pt = s.get("point", [-1, -1])
            try:
                row["x"].setValue(int(pt[0]))
                row["y"].setValue(int(pt[1]))
            except Exception:
                row["x"].setValue(-1)
                row["y"].setValue(-1)
            row["template"] = str(s.get("template", "") or "")
            row["threshold"].setValue(float(s.get("threshold", 0.85) or 0.85))
            row["offset"] = list(s.get("offset", [0, 0]) or [0, 0])
            idx = row["target"].findData("login" if s.get("target") == "login" else "game")
            row["target"].setCurrentIndex(max(0, idx))
            row["row"].setValue(int(s.get("row_height", 0) or 0))
            row["delay"].setValue(float(s.get("delay", 1.5) or 0))
            self._refresh_step_tpl_ui(i)
            self._sync_step_mode_ui(i)

    def _collect_steps(self) -> list[dict]:
        out = []
        for i, row in enumerate(self.step_rows):
            out.append({
                "name": row["name"].text().strip() or f"步骤{i + 1}",
                "enabled": row["enable"].checkState() == Qt.Checked,
                "mode": row["mode"].currentData() or "coord",
                "point": [row["x"].value(), row["y"].value()],
                "template": str(row.get("template", "") or ""),
                "threshold": float(row["threshold"].value()),
                "offset": list(row.get("offset", [0, 0]) or [0, 0]),
                "target": row["target"].currentData() or "game",
                "row_height": int(row["row"].value()),
                "delay": float(row["delay"].value()),
            })
        return out

    def _window_candidates(self, prefer: str = "game") -> list[dict]:
        game_class = self.ed_class.text().strip()
        games = []
        logins = []
        try:
            for w in winapi.find_game_windows(game_class):
                games.append({
                    "hwnd": int(w["hwnd"]), "kind": "game",
                    "label": (f"游戏 · {w['title'] or w['cls']} · "
                              f"{w['width']}×{w['height']} · hwnd 0x{w['hwnd']:X}"),
                })
            for w in winapi.find_wke_windows():
                cw, ch = winapi.client_size(w["child"])
                logins.append({
                    "hwnd": int(w["child"]), "kind": "login",
                    "label": f"4399 登录窗口 · {cw}×{ch} · hwnd 0x{w['child']:X}",
                })
        except Exception:
            pass
        if prefer == "login":
            return logins + games
        if prefer == "login_only":
            return logins
        if prefer == "game_only":
            return games
        return games + logins

    def _pick_step(self, i: int):
        cands = self._window_candidates("game")
        if not cands:
            self._pick_msg("没有找到游戏/登录窗口：请先启动奶块客户端，再点「拾取」。", False)
            return
        dlg = picker.PickPointDialog(cands, self)
        try:
            accepted = dlg.exec() == QDialog.Accepted and bool(dlg.result)
        finally:
            dlg.deleteLater()
        if not accepted:
            return
        x, y, kind, hwnd = dlg.result
        if not (0 <= i < len(self.step_rows)):
            return
        row = self.step_rows[i]
        row["x"].setValue(int(x))
        row["y"].setValue(int(y))
        idx = row["target"].findData(kind)
        if idx >= 0:
            row["target"].setCurrentIndex(idx)
        row["enable"].setCheckState(Qt.Checked)
        where = "登录窗口" if kind == "login" else "游戏窗口"
        self._pick_msg(f"步骤 {i + 1} 已拾取：{where} 客户区坐标 ({x}, {y})  "
                       f"hwnd=0x{int(hwnd):X}", True)

    def _crop_step_tpl(self, i: int):
        if not (0 <= i < len(self.step_rows)):
            return
        row = self.step_rows[i]
        prefer = "login" if row["target"].currentData() == "login" else "game"
        cands = self._window_candidates(prefer)
        if not cands:
            self._pick_msg("没有找到游戏/登录窗口：请先启动客户端再框选模板。", False)
            return
        dlg = picker.PickTemplateDialog(cands, f"框选步骤 {i + 1} 模板图", self)
        try:
            ok = dlg.exec() == QDialog.Accepted and dlg.cropped_image is not None
            img = dlg.cropped_image if ok else None
            kind = dlg.result_kind
            rect = dlg.result_rect
        finally:
            dlg.deleteLater()
        if not ok or img is None:
            return
        try:
            rel = vision.save_template_qimage(img, f"step{i + 1}")
        except Exception as e:
            self._pick_msg(f"保存模板失败：{e}", False)
            return
        row["template"] = rel
        idx = row["target"].findData(kind)
        if idx >= 0:
            row["target"].setCurrentIndex(idx)
        row["enable"].setCheckState(Qt.Checked)
        self._refresh_step_tpl_ui(i)
        self._pick_msg(f"步骤 {i + 1} 模板已保存：{os.path.basename(rel)}（区域 {rect}）", True)

    def _import_step_tpl(self, i: int):
        if not (0 <= i < len(self.step_rows)):
            return
        path, _ = QFileDialog.getOpenFileName(
            self, f"导入步骤 {i + 1} 模板图片", "", "图片 (*.png *.jpg *.jpeg *.bmp)")
        if not path:
            return
        try:
            rel = vision.import_template_file(path, f"step{i + 1}")
        except Exception as e:
            self._pick_msg(f"导入模板失败：{e}", False)
            return
        row = self.step_rows[i]
        row["template"] = rel
        row["enable"].setCheckState(Qt.Checked)
        self._refresh_step_tpl_ui(i)
        self._pick_msg(f"步骤 {i + 1} 已导入模板：{os.path.basename(rel)}", True)

    def _pick_msg(self, msg: str, ok: bool):
        try:
            self.lbl_pick_result.setText(msg)
            self.lbl_pick_result.setStyleSheet(
                "color:#0E7A0E;font-size:12px;" if ok else "color:#C42B1C;font-size:12px;")
        except Exception:
            pass

    def _test_step_click(self):
        """用当前设置测试第一个已启用且配置有效的步骤（支持坐标和识图）。"""
        step = None
        for s in self._collect_steps():
            if not s.get("enabled"):
                continue
            if s.get("mode") == "image":
                if vision.template_exists(s.get("template", "")):
                    step = s
                    break
            else:
                pt = s.get("point") or [-1, -1]
                if pt[0] >= 0 and pt[1] >= 0:
                    step = s
                    break
        if step is None:
            self._pick_msg("请先为已启用的步骤配置坐标或模板图片，再测试点击。", False)
            return
        try:
            if step.get("target") == "login":
                ws = winapi.find_wke_windows()
                hwnd = int(ws[0]["child"]) if ws else 0
            else:
                ws = winapi.find_game_windows(self.ed_class.text().strip())
                hwnd = int(ws[0]["hwnd"]) if ws else 0
        except Exception:
            hwnd = 0
        if not hwnd:
            self._pick_msg("没找到要点击的窗口：游戏/登录窗口没打开。", False)
            return

        if step.get("mode") == "image":
            res = vision.match_window_template(
                hwnd, step["template"], threshold=step["threshold"], offset=step.get("offset", [0, 0]))
            if not res["ok"]:
                self._pick_msg(f"测试识图失败：{res['error']}", False)
                return
            if not res["matched"]:
                self._pick_msg(
                    f"【{step['name']}】未命中：最高相似度 {res['score']:.2f} < 阈值 {step['threshold']:.2f}",
                    False)
                return
            x, y = int(res["x"]), int(res["y"])
            extra = f"（识图 {res['score']:.2f}）"
        else:
            x, y = int(step["point"][0]), int(step["point"][1])
            extra = ""

        mode = self.cmb_click_mode.currentData() or "auto"
        try:
            ok, err, used = winapi.click(hwnd, x, y, mode)
        except Exception as e:
            self._pick_msg(f"测试点击异常：{e}", False)
            return
        if ok:
            self._pick_msg(f"已发送测试点击【{step['name']}】({x},{y}){extra} 方式={used}。"
                           f"看画面有没有反应；没反应就把「点击方式」改成「前台模拟」再试。", True)
        else:
            tip = "（权限不足：请用管理员身份运行本程序）" if err == 5 else ""
            self._pick_msg(f"测试点击失败：({x},{y}) 方式={used} err={err}{tip}", False)

    # ---- 高级区共用组件 ----
    @staticmethod
    def _set_thumb_preview(thumb: QLabel, name_lbl: QLabel, tpl_path: str):
        ap = vision.resolve_template_path(tpl_path)
        if ap and os.path.isfile(ap):
            pm = QPixmap(ap)
            if not pm.isNull():
                w, h = thumb.width() - 2, thumb.height() - 2
                thumb.setPixmap(pm.scaled(max(16, w), max(16, h), Qt.KeepAspectRatio, Qt.SmoothTransformation))
                thumb.setText("")
                name_lbl.setText(os.path.basename(ap))
                name_lbl.setToolTip(ap)
                return
        thumb.clear()
        thumb.setText("空")
        name_lbl.setText("未选图（可回退旧坐标）")
        name_lbl.setToolTip("")

    @staticmethod
    def _update_color_swatch(swatch: QLabel, color_text: str):
        rgb = winapi.hex_to_rgb(color_text)
        if rgb is None:
            swatch.setStyleSheet("border:1px solid #888;border-radius:3px;background:transparent;")
        else:
            c = f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"
            swatch.setStyleSheet(f"border:1px solid #888;border-radius:3px;background:{c};")

    def _adv_msg(self, msg: str, ok: bool):
        try:
            self.lbl_adv_result.setText(msg)
            self.lbl_adv_result.setStyleSheet(
                "color:#0E7A0E;font-size:12px;" if ok else "color:#C42B1C;font-size:12px;")
        except Exception:
            pass

    def _build_tpl_block(self, key: str, title: str, prefer_win: str,
                         tpl_val: str, thr_val: float,
                         offset_val: list | None = None,
                         with_offset: bool = True,
                         test_click: bool = False) -> dict:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 2, 0, 2)
        h.setSpacing(6)
        thumb = QLabel()
        thumb.setFixedSize(40, 40)
        thumb.setAlignment(Qt.AlignCenter)
        thumb.setStyleSheet("border:1px solid #888;border-radius:4px;background:#1A1A1A;color:#888;")
        lbl_name = QLabel()
        lbl_name.setObjectName("muted")
        lbl_name.setMinimumWidth(110)

        b_crop = QPushButton("框选模板")
        b_crop.setObjectName("small")
        b_imp = QPushButton("导入")
        b_imp.setObjectName("small")
        b_clr = QPushButton("清除")
        b_clr.setObjectName("subtle")

        sp_thr = QDoubleSpinBox()
        sp_thr.setRange(0.50, 0.99)
        sp_thr.setDecimals(2)
        sp_thr.setSingleStep(0.05)
        sp_thr.setFixedWidth(68)
        sp_thr.setToolTip("相似度阈值 (0.50~0.99)")
        try:
            sp_thr.setValue(float(thr_val))
        except Exception:
            sp_thr.setValue(0.85)

        h.addWidget(thumb)
        h.addWidget(lbl_name, 1)
        h.addWidget(b_crop)
        h.addWidget(b_imp)
        h.addWidget(b_clr)
        h.addWidget(self._xy_label("阈值"))
        h.addWidget(sp_thr)

        sp_ox = sp_oy = None
        if with_offset:
            ox = int(offset_val[0]) if offset_val and len(offset_val) > 0 else 0
            oy = int(offset_val[1]) if offset_val and len(offset_val) > 1 else 0
            sp_ox = QSpinBox()
            sp_ox.setRange(-500, 500)
            sp_ox.setFixedWidth(56)
            sp_ox.setValue(ox)
            sp_ox.setToolTip("点击 X 偏移")
            sp_oy = QSpinBox()
            sp_oy.setRange(-500, 500)
            sp_oy.setFixedWidth(56)
            sp_oy.setValue(oy)
            sp_oy.setToolTip("点击 Y 偏移")
            h.addWidget(self._xy_label("偏移X"))
            h.addWidget(sp_ox)
            h.addWidget(self._xy_label("Y"))
            h.addWidget(sp_oy)

        b_test = QPushButton("测试识别")
        b_test.setObjectName("small")
        h.addWidget(b_test)

        state = {
            "widget": w, "thumb": thumb, "lbl": lbl_name,
            "path": str(tpl_val or ""), "thr": sp_thr,
            "ox": sp_ox, "oy": sp_oy, "prefer": prefer_win, "title": title,
        }
        self._set_thumb_preview(thumb, lbl_name, state["path"])

        def do_crop():
            cands = self._window_candidates(prefer_win)
            if not cands:
                if prefer_win in ("login", "login_only"):
                    self._adv_msg("未找到 4399 登录窗口：请先启动账号等待登录窗口出现后再框选（找不到可先取消勾选「隐藏登录窗口」）", False)
                else:
                    self._adv_msg("未找到运行中的游戏窗口：请先启动奶块客户端", False)
                return
            dlg = picker.PickTemplateDialog(cands, f"框选{title}模板图", self)
            try:
                ok = dlg.exec() == QDialog.Accepted and dlg.cropped_image is not None
                img = dlg.cropped_image if ok else None
                rect = dlg.result_rect
            finally:
                dlg.deleteLater()
            if not ok or img is None:
                return
            try:
                rel = vision.save_template_qimage(img, key)
            except Exception as e:
                self._adv_msg(f"保存{title}模板失败：{e}", False)
                return
            state["path"] = rel
            self._set_thumb_preview(thumb, lbl_name, rel)
            self._adv_msg(f"{title}模板已框选保存：{os.path.basename(rel)}（区域 {rect}）", True)

        def do_import():
            path, _ = QFileDialog.getOpenFileName(
                self, f"导入{title}模板图片", "", "图片 (*.png *.jpg *.jpeg *.bmp)")
            if not path:
                return
            try:
                rel = vision.import_template_file(path, key)
            except Exception as e:
                self._adv_msg(f"导入{title}模板失败：{e}", False)
                return
            state["path"] = rel
            self._set_thumb_preview(thumb, lbl_name, rel)
            self._adv_msg(f"{title}已导入模板：{os.path.basename(rel)}", True)

        def do_clear():
            state["path"] = ""
            self._set_thumb_preview(thumb, lbl_name, "")
            self._adv_msg(f"已清除{title}模板图", True)

        def do_test():
            if not vision.template_exists(state["path"]):
                self._adv_msg(f"{title}尚未配置有效模板图", False)
                return
            is_login = prefer_win in ("login", "login_only")
            cands = self._window_candidates("login_only" if is_login else "game_only")
            if not cands:
                self._adv_msg(f"未找到用于测试的{'4399 登录' if is_login else '游戏'}窗口", False)
                return
            hwnd = cands[0]["hwnd"]
            off = [sp_ox.value(), sp_oy.value()] if (sp_ox and sp_oy) else [0, 0]
            res = vision.match_window_template(hwnd, state["path"], threshold=sp_thr.value(), offset=off)
            if not res["ok"]:
                self._adv_msg(f"{title}识图失败：{res['error']}", False)
                return
            if res["matched"]:
                extra = ""
                if test_click:
                    cm = self.cmb_click_mode.currentData() or "auto"
                    ok_c, err_c, used_c = winapi.click(hwnd, res["x"], res["y"], cm)
                    extra = f" · 测试点击{'成功' if ok_c else f'失败(err={err_c})'}[{used_c}]"
                self._adv_msg(
                    f"{title}识别成功！相似度 {res['score']:.2f}（阈值 {sp_thr.value():.2f}）"
                    f"→ ({res['x']}, {res['y']}){extra}", True)
            else:
                self._adv_msg(
                    f"{title}未命中：最高相似度 {res['score']:.2f} < 阈值 {sp_thr.value():.2f}", False)

        b_crop.clicked.connect(do_crop)
        b_imp.clicked.connect(do_import)
        b_clr.clicked.connect(do_clear)
        b_test.clicked.connect(do_test)
        return state

    def _build_coord_block(self, title: str, prefer_win: str,
                           point_val: list, color_val: str | None = None) -> dict:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 2, 0, 2)
        h.setSpacing(6)
        px = int(point_val[0]) if point_val and len(point_val) > 0 else 0
        py = int(point_val[1]) if point_val and len(point_val) > 1 else 0
        sp_x = self._spin(px)
        sp_y = self._spin(py)
        h.addWidget(self._xy_label("X"))
        h.addWidget(sp_x)
        h.addWidget(self._xy_label("Y"))
        h.addWidget(sp_y)

        ed_color = None
        swatch = None
        if color_val is not None:
            ed_color = self._color_edit(color_val)
            swatch = QLabel()
            swatch.setFixedSize(18, 18)
            self._update_color_swatch(swatch, color_val)
            ed_color.textChanged.connect(lambda t: self._update_color_swatch(swatch, t))
            h.addWidget(self._xy_label("颜色"))
            h.addWidget(ed_color)
            h.addWidget(swatch)

        b_pick = QPushButton("拾取吸色" if color_val is not None else "拾取坐标")
        b_pick.setObjectName("small")
        b_test = QPushButton("测试识别" if color_val is not None else "测试点击")
        b_test.setObjectName("small")
        h.addWidget(b_pick)
        h.addWidget(b_test)
        h.addStretch(1)

        def do_pick():
            cands = self._window_candidates(prefer_win)
            if not cands:
                if prefer_win in ("login", "login_only"):
                    self._adv_msg("未找到 4399 登录窗口：请先启动账号等待登录窗口出现后再拾取（找不到可先取消勾选「隐藏登录窗口」）", False)
                else:
                    self._adv_msg("未找到运行中的游戏窗口：请先启动奶块客户端", False)
                return
            dlg = picker.PickPointDialog(cands, self)
            try:
                ok = dlg.exec() == QDialog.Accepted and bool(dlg.result)
                res = dlg.result
                pcol = dlg.picked_color
            finally:
                dlg.deleteLater()
            if not ok or not res:
                return
            sp_x.setValue(int(res[0]))
            sp_y.setValue(int(res[1]))
            if ed_color is not None and pcol:
                ed_color.setText(pcol)
                self._adv_msg(f"{title}已拾取 ({res[0]}, {res[1]})，颜色 {pcol}", True)
            else:
                self._adv_msg(f"{title}已拾取坐标 ({res[0]}, {res[1]})", True)

        def do_test():
            is_login = prefer_win in ("login", "login_only")
            cands = self._window_candidates("login_only" if is_login else "game_only")
            if not cands:
                self._adv_msg(f"未找到{'4399 登录' if is_login else '游戏'}窗口", False)
                return
            hwnd = cands[0]["hwnd"]
            x, y = sp_x.value(), sp_y.value()
            if ed_color is not None:
                col_txt = ed_color.text().strip()
                if winapi.hex_to_rgb(col_txt) is None:
                    self._adv_msg(f"{title}颜色格式无效：{col_txt}", False)
                    return
                px_rgb = winapi.get_pixel_robust(hwnd, x, y, col_txt)
                matched = winapi.color_matches(hwnd, x, y, col_txt, 0.92)
                px_hex = f"#{px_rgb[0]:02x}{px_rgb[1]:02x}{px_rgb[2]:02x}" if px_rgb else "无"
                self._adv_msg(
                    f"{title}取色 {'命中' if matched else '不匹配'}：实际 {px_hex}，期望 {col_txt}",
                    matched)
            else:
                cm = self.cmb_click_mode.currentData() or "auto"
                ok_c, err_c, used_c = winapi.click(hwnd, x, y, cm)
                self._adv_msg(
                    f"{title}测试点击 ({x},{y}) [{used_c}] {'成功' if ok_c else f'失败 err={err_c}'}",
                    ok_c)

        b_pick.clicked.connect(do_pick)
        b_test.clicked.connect(do_test)
        return {"widget": w, "x": sp_x, "y": sp_y, "color": ed_color, "swatch": swatch}

    def _build_advanced_card(self, card: Card):
        # 1. 登录按钮（4399 小窗绿色按钮，旧称白点）
        ld = self._cfg.get("login_detect") or {}
        row1 = QHBoxLayout()
        row1.setSpacing(8)
        lab1 = QLabel("登录按钮")
        lab1.setObjectName("sectionLabel")
        lab1.setFixedWidth(70)
        self.cmb_login_mode = QComboBox()
        self.cmb_login_mode.addItem("识图点击（未设模板回退取色）", "image")
        self.cmb_login_mode.addItem("坐标取色点击", "color")
        self.cmb_login_mode.addItem("关闭", "off")
        self.cmb_login_mode.setCurrentIndex(
            max(0, self.cmb_login_mode.findData(str(ld.get("mode", "image")))))
        row1.addWidget(lab1)
        row1.addWidget(self.cmb_login_mode)
        row1.addWidget(help_ui.HelpButton("login_dot", "查看 4399 绿色登录按钮位置示意图（别错选游戏大窗口）"))
        row1.addStretch(1)
        card.add_layout(row1)

        self.login_tpl_ui = self._build_tpl_block(
            "login_dot", "登录按钮", "login_only",
            ld.get("template", ""), ld.get("threshold", 0.85),
            ld.get("offset", [0, 0]), with_offset=True, test_click=False)
        self.login_coord_ui = self._build_coord_block(
            "登录按钮", "login_only",
            ld.get("point", self._cfg.get("login_point", [357, 418])),
            ld.get("color", self._cfg.get("login_color", "#ffffff")))
        card.add(self.login_tpl_ui["widget"])
        card.add(self.login_coord_ui["widget"])
        self.cmb_login_mode.currentIndexChanged.connect(self._sync_advanced_visibility)
        card.add(hline())

        # 2. 公告检测
        nd = self._cfg.get("notice_detect") or {}
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        lab2 = QLabel("公告检测")
        lab2.setObjectName("sectionLabel")
        lab2.setFixedWidth(70)
        self.cmb_notice_mode = QComboBox()
        self.cmb_notice_mode.addItem("识图点击（未设模板回退坐标）", "image")
        self.cmb_notice_mode.addItem("固定坐标点击", "coord")
        self.cmb_notice_mode.addItem("关闭", "off")
        self.cmb_notice_mode.setCurrentIndex(
            max(0, self.cmb_notice_mode.findData(str(nd.get("mode", "image")))))
        row2.addWidget(lab2)
        row2.addWidget(self.cmb_notice_mode)
        row2.addWidget(help_ui.HelpButton("notice", "查看公告关闭按钮位置示意图"))
        row2.addStretch(1)
        card.add_layout(row2)

        self.notice_tpl_ui = self._build_tpl_block(
            "notice_close", "公告关闭", "game_only",
            nd.get("template", ""), nd.get("threshold", 0.85),
            nd.get("offset", [0, 0]), with_offset=True, test_click=True)
        self.notice_coord_ui = self._build_coord_block(
            "公告点击", "game_only",
            nd.get("point", self._cfg.get("notice_point", [1480, 188])), None)
        card.add(self.notice_tpl_ui["widget"])
        card.add(self.notice_coord_ui["widget"])
        self.cmb_notice_mode.currentIndexChanged.connect(self._sync_advanced_visibility)
        card.add(hline())

        # 3. 完成判定
        dd = self._cfg.get("done_detect") or {}
        row3 = QHBoxLayout()
        row3.setSpacing(8)
        lab3 = QLabel("完成判定")
        lab3.setObjectName("sectionLabel")
        lab3.setFixedWidth(70)
        self.cmb_done_mode = QComboBox()
        self.cmb_done_mode.addItem("组合：游戏服连接 + 公告已关（推荐）", "combo")
        self.cmb_done_mode.addItem("仅游戏服 TCP 连接判定", "tcp")
        self.cmb_done_mode.addItem("识图判定（主界面特征图）", "image")
        self.cmb_done_mode.addItem("坐标取色判定", "color")
        self.cmb_done_mode.addItem("仅超时兜底", "timeout")
        self.cmb_done_mode.setCurrentIndex(
            max(0, self.cmb_done_mode.findData(str(dd.get("mode", "combo")))))
        row3.addWidget(lab3)
        row3.addWidget(self.cmb_done_mode)
        row3.addWidget(help_ui.HelpButton("done", "查看完成判定方式对比与 4001 端口说明"))
        row3.addStretch(1)
        card.add_layout(row3)

        self.done_tcp_w = QWidget()
        th = QHBoxLayout(self.done_tcp_w)
        th.setContentsMargins(0, 2, 0, 2)
        th.setSpacing(8)
        self.sp_done_port = QSpinBox()
        self.sp_done_port.setRange(1, 65535)
        self.sp_done_port.setFixedWidth(84)
        try:
            self.sp_done_port.setValue(int(dd.get("port", 4001) or 4001))
        except Exception:
            self.sp_done_port.setValue(4001)
        b_test_tcp = QPushButton("测试连接")
        b_test_tcp.setObjectName("small")
        b_test_tcp.clicked.connect(self._test_done_tcp)
        th.addWidget(self._xy_label("游戏服端口"))
        th.addWidget(self.sp_done_port)
        th.addWidget(b_test_tcp)
        th.addWidget(self._hint("检测到进程建立此端口 TCP 连接即说明已进世界（不依赖分辨率与窗口遮挡）。"))
        card.add(self.done_tcp_w)

        self.done_tpl_ui = self._build_tpl_block(
            "done_mark", "完成判定", "game_only",
            dd.get("template", ""), dd.get("threshold", 0.85),
            [0, 0], with_offset=False, test_click=False)
        self.done_coord_ui = self._build_coord_block(
            "完成检测", "game_only",
            dd.get("point", self._cfg.get("done_point", [522, 648])),
            dd.get("color", self._cfg.get("done_color", "#e3cc0c")))
        card.add(self.done_tpl_ui["widget"])
        card.add(self.done_coord_ui["widget"])
        self.cmb_done_mode.currentIndexChanged.connect(self._sync_advanced_visibility)
        card.add(hline())

        # 4. 窗口匹配
        self.ed_class = QLineEdit(str(self._cfg.get("window_class", "CIrrDeviceWin32")))
        self.ed_title = QLineEdit(str(self._cfg.get("window_title", "奶块")))
        cr = QHBoxLayout()
        cr.setSpacing(10)
        cr.addWidget(_field("窗口类名", self.ed_class), 1)
        cr.addWidget(_field("标题关键字", self.ed_title), 1)
        card.add_layout(cr)

        self.lbl_adv_result = QLabel("")
        self.lbl_adv_result.setObjectName("muted")
        self.lbl_adv_result.setWordWrap(True)
        card.add(self.lbl_adv_result)
        card.add(self._hint("提示：识图模式未选模板图时，会自动回退到对应坐标/颜色；"
                            "游戏更新后若无法绑定窗口，请核对类名与标题。"))
        self._sync_advanced_visibility()

    def _sync_advanced_visibility(self):
        lm = self.cmb_login_mode.currentData()
        self.login_tpl_ui["widget"].setVisible(lm == "image")
        self.login_coord_ui["widget"].setVisible(lm == "color")

        nm = self.cmb_notice_mode.currentData()
        self.notice_tpl_ui["widget"].setVisible(nm == "image")
        self.notice_coord_ui["widget"].setVisible(nm == "coord")

        dm = self.cmb_done_mode.currentData()
        self.done_tcp_w.setVisible(dm in ("combo", "tcp"))
        self.done_tpl_ui["widget"].setVisible(dm == "image")
        self.done_coord_ui["widget"].setVisible(dm == "color")

    def _test_done_tcp(self):
        port = int(self.sp_done_port.value())
        ws = winapi.find_game_windows(self.ed_class.text().strip())
        if not ws:
            self._adv_msg("未找到运行中的游戏窗口（请先登录进入游戏后再测连接）", False)
            return
        pids = {int(w["pid"]) for w in ws if w.get("pid")}
        ports = sorted(winapi.list_tcp_ports(pids))
        hit = port in ports
        ports_txt = ", ".join(str(p) for p in ports) if ports else "无"
        if hit:
            self._adv_msg(f"检测通过！游戏进程 {sorted(pids)} 已连接 TCP:{port}（当前端口：{ports_txt}）", True)
        else:
            self._adv_msg(f"未检测到 TCP:{port} 连接（可能还在选区/加载中；当前已连接端口：{ports_txt}）", False)

    # ---- 浏览 / 扫描 ----
    def _browse_game(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择奶块客户端", self.ed_game.text(),
                                              "可执行文件 (*.exe);;所有文件 (*.*)")
        if path:
            self.ed_game.setText(os.path.normpath(path))
            self._update_scan_label()

    def _browse_root(self):
        path = QFileDialog.getExistingDirectory(self, "选择多开实例根目录", self.ed_root.text())
        if path:
            self.ed_root.setText(os.path.normpath(path))
            self._update_scan_label()

    def _update_scan_label(self):
        root = self.ed_root.text().strip()
        found = eng.scan_instances(root) if root and os.path.isdir(root) else []
        extras = [p for p in self._extra_instances
                  if p and os.path.isdir(p) and eng.find_client_exe(p)]
        all_instances = []
        seen = set()
        for p in found + extras:
            key = os.path.normcase(os.path.abspath(p))
            if key not in seen:
                seen.add(key)
                all_instances.append(os.path.abspath(p))
        self._found_instances = all_instances
        if root and not os.path.isdir(root):
            self.lbl_scan.setText("实例根目录不存在" +
                                  (f"；已使用 {len(extras)} 个附加实例" if extras else ""))
            return
        if all_instances:
            names = "、".join(os.path.basename(p) for p in all_instances[:6])
            more = " …" if len(all_instances) > 6 else ""
            extra_txt = f"（含 {len(extras)} 个附加路径）" if extras else ""
            self.lbl_scan.setText(f"已发现 {len(all_instances)} 个游戏实例{extra_txt}：{names}{more}")
            return
        if root:
            self.lbl_scan.setText("该目录下没有找到游戏实例（需包含 bin\\netcraft.exe）")
            return
        exe = self.ed_game.text().strip()
        if exe and os.path.isfile(exe):
            self.lbl_scan.setText("未设置实例根目录：将只使用客户端所在目录（单实例）")
        else:
            self.lbl_scan.setText("请选择客户端，或选择一个包含多份游戏目录的实例根目录")

    def _copy_instance(self):
        self._update_scan_label()
        instances = list(self._found_instances)
        if not instances:
            src_root = eng.client_root_from_exe(self.ed_game.text().strip())
            if src_root and eng.find_client_exe(src_root):
                instances = [src_root]
        parent = self.ed_root.text().strip()
        if not parent and instances:
            parent = os.path.dirname(instances[0])
        dlg = CopyInstanceDialog(self, instances, parent)
        if dlg.exec() == QDialog.Accepted and dlg.result_path:
            path = dlg.result_path
            root = self.ed_root.text().strip()
            under_root = False
            try:
                under_root = bool(root) and (
                    os.path.commonpath([os.path.abspath(path), os.path.abspath(root)])
                    == os.path.abspath(root))
            except Exception:
                under_root = False
            if not under_root and path not in self._extra_instances:
                self._extra_instances.append(path)
            self._update_scan_label()

    def _apply_steps_1080p_defaults(self):
        d = eng.DEFAULT_CONFIG
        self._load_step_rows(eng.normalize_click_steps(d.get("click_steps")))
        self.sp_step_retries.setValue(int(d.get("step_retries", 0)))
        self._pick_msg(
            "已套用 1920×1080 默认点击步骤与延迟（登入区服 1183,463 延迟2.0s → 登入游戏 903,865 延迟4.0s），点「保存」生效。",
            True)

    def _apply_adv_1080p_defaults(self):
        d = eng.DEFAULT_CONFIG
        ld = d["login_detect"]
        self.cmb_login_mode.setCurrentIndex(max(0, self.cmb_login_mode.findData(ld["mode"])))
        self.login_tpl_ui["path"] = ld["template"]
        self._set_thumb_preview(self.login_tpl_ui["thumb"], self.login_tpl_ui["lbl"], ld["template"])
        self.login_tpl_ui["thr"].setValue(ld["threshold"])
        self.login_tpl_ui["ox"].setValue(ld["offset"][0])
        self.login_tpl_ui["oy"].setValue(ld["offset"][1])
        self.login_coord_ui["x"].setValue(ld["point"][0])
        self.login_coord_ui["y"].setValue(ld["point"][1])
        self.login_coord_ui["color"].setText(ld["color"])

        nd = d["notice_detect"]
        self.cmb_notice_mode.setCurrentIndex(max(0, self.cmb_notice_mode.findData(nd["mode"])))
        self.notice_tpl_ui["path"] = nd["template"]
        self._set_thumb_preview(self.notice_tpl_ui["thumb"], self.notice_tpl_ui["lbl"], nd["template"])
        self.notice_tpl_ui["thr"].setValue(nd["threshold"])
        self.notice_tpl_ui["ox"].setValue(nd["offset"][0])
        self.notice_tpl_ui["oy"].setValue(nd["offset"][1])
        self.notice_coord_ui["x"].setValue(nd["point"][0])
        self.notice_coord_ui["y"].setValue(nd["point"][1])

        dd = d["done_detect"]
        self.cmb_done_mode.setCurrentIndex(max(0, self.cmb_done_mode.findData(dd["mode"])))
        self.sp_done_port.setValue(int(dd["port"]))
        self.done_tpl_ui["path"] = dd["template"]
        self._set_thumb_preview(self.done_tpl_ui["thumb"], self.done_tpl_ui["lbl"], dd["template"])
        self.done_tpl_ui["thr"].setValue(dd["threshold"])
        self.done_coord_ui["x"].setValue(dd["point"][0])
        self.done_coord_ui["y"].setValue(dd["point"][1])
        self.done_coord_ui["color"].setText(dd["color"])

        self.ed_class.setText(d["window_class"])
        self.ed_title.setText(d["window_title"])
        self._sync_advanced_visibility()
        self._adv_msg(
            "已套用 1920×1080 高级默认预设（登录按钮 357,418 #ffffff / 公告 1513,203 / 4001组合判定），点「保存」生效。",
            True)

    def _restore_defaults(self):
        d = eng.DEFAULT_CONFIG
        self.sp_concurrent.setValue(int(d["concurrent"]))
        for tg in (self.tg_reuse, self.tg_hide_login, self.tg_use_updater,
                   self.tg_login_click, self.tg_notice, self.tg_topmost,
                   self.tg_quiet, self.tg_rename):
            key = tg.property("cfg_key")
            switch = self._switch_of(tg)
            if hasattr(switch, "setChecked"):
                switch.setChecked(bool(d.get(key, True)), emit=False)

        self._apply_adv_1080p_defaults()
        self._apply_steps_1080p_defaults()
        _mi = self.cmb_click_mode.findData(str(d.get("click_mode", "auto") or "auto"))
        self.cmb_click_mode.setCurrentIndex(max(0, _mi))
        self.lbl_pick_result.setText("")
        self.lbl_adv_result.setText("")
        self._icon_path = ""
        self._update_icon_preview()

    # ---- 保存 ----
    def _switch_of(self, row: QWidget):
        return row.layout().itemAt(1).widget()

    def _on_ok(self):
        game = self.ed_game.text().strip()
        root = self.ed_root.text().strip()
        if game and not os.path.isfile(game):
            return self._error("客户端路径不存在，请重新选择。")
        if root and not os.path.isdir(root):
            return self._error("实例根目录不存在，请重新选择。")
        for ed, name in (
            (self.login_coord_ui["color"], "登录按钮取色"),
            (self.done_coord_ui["color"], "完成检测颜色"),
        ):
            if winapi.hex_to_rgb(ed.text()) is None:
                return self._error(f"{name}格式不正确，请填 6 位十六进制，例如 e3cc0c。")
        if not self.ed_class.text().strip() and not self.ed_title.text().strip():
            return self._error("窗口类名和标题关键字至少填一个。")

        cfg = deepcopy(self._cfg)
        cfg["game_exe"] = os.path.normpath(game) if game else ""
        cfg["instance_root"] = os.path.normpath(root) if root else ""
        cfg["concurrent"] = int(self.sp_concurrent.value())
        for row in (self.tg_reuse, self.tg_hide_login, self.tg_use_updater,
                    self.tg_login_click, self.tg_notice, self.tg_topmost,
                    self.tg_quiet, self.tg_rename):
            key = row.property("cfg_key")
            cfg[key] = bool(self._switch_of(row).isChecked())
        if cfg["hide_login_window"]:
            cfg["login_topmost"] = False
        cfg["click_steps"] = self._collect_steps()
        cfg["step_retries"] = int(self.sp_step_retries.value())
        cfg["click_mode"] = self.cmb_click_mode.currentData() or "auto"
        cfg["icon_path"] = self._icon_path
        extra = []
        for p in self._extra_instances:
            if p and os.path.isdir(p) and eng.find_client_exe(p) and p not in extra:
                extra.append(os.path.abspath(p))
        cfg["extra_instances"] = extra

        l_col = "#" + self.login_coord_ui["color"].text().strip().lstrip("#").lower()
        d_col = "#" + self.done_coord_ui["color"].text().strip().lstrip("#").lower()
        cfg["login_detect"] = {
            "mode": self.cmb_login_mode.currentData() or "image",
            "template": str(self.login_tpl_ui.get("path", "") or ""),
            "threshold": float(self.login_tpl_ui["thr"].value()),
            "offset": [self.login_tpl_ui["ox"].value(), self.login_tpl_ui["oy"].value()],
            "point": [self.login_coord_ui["x"].value(), self.login_coord_ui["y"].value()],
            "color": l_col,
        }
        cfg["notice_detect"] = {
            "mode": self.cmb_notice_mode.currentData() or "image",
            "template": str(self.notice_tpl_ui.get("path", "") or ""),
            "threshold": float(self.notice_tpl_ui["thr"].value()),
            "offset": [self.notice_tpl_ui["ox"].value(), self.notice_tpl_ui["oy"].value()],
            "point": [self.notice_coord_ui["x"].value(), self.notice_coord_ui["y"].value()],
        }
        cfg["done_detect"] = {
            "mode": self.cmb_done_mode.currentData() or "combo",
            "port": int(self.sp_done_port.value()),
            "template": str(self.done_tpl_ui.get("path", "") or ""),
            "threshold": float(self.done_tpl_ui["thr"].value()),
            "point": [self.done_coord_ui["x"].value(), self.done_coord_ui["y"].value()],
            "color": d_col,
        }
        cfg["login_point"] = list(cfg["login_detect"]["point"])
        cfg["login_color"] = l_col
        cfg["notice_point"] = list(cfg["notice_detect"]["point"])
        cfg["done_point"] = list(cfg["done_detect"]["point"])
        cfg["done_color"] = d_col
        cfg["window_class"] = self.ed_class.text().strip()
        cfg["window_title"] = self.ed_title.text().strip()
        self.result_cfg = cfg
        self.accept()

    def _error(self, msg: str):
        QMessageBox.warning(self, "设置有误", msg)
        return False


# ======================= 账号库管理 =======================
class LibraryDialog(QDialog):
    def __init__(self, win: "MainWindow"):
        super().__init__(win)
        self.win = win
        self._names: list[str] = []
        self.setWindowTitle("账号库管理")
        self.setModal(True)
        self.resize(660, 480)

        v = QVBoxLayout(self)
        v.setContentsMargins(24, 20, 24, 16)
        v.setSpacing(12)
        v.addWidget(_title_label("账号库管理"))
        hint = QLabel("每个 TXT 是一个独立账号库。双击某一项即可切换；"
                      "切换后原来账号库正在运行/排队的账号会在后台继续，不影响当前账号库上号。")
        hint.setObjectName("sub")
        hint.setWordWrap(True)
        v.addWidget(hint)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["账号库", "账号数", "修改时间", "状态"])
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setWordWrap(False)
        hh = self.table.horizontalHeader()
        hh.setHighlightSections(False)
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeaderItem(0).setTextAlignment(
            Qt.AlignLeft | Qt.AlignVCenter)
        for i, w in ((1, 70), (2, 150), (3, 76)):
            self.table.setColumnWidth(i, w)
        self.table.doubleClicked.connect(self._on_double_click)
        v.addWidget(self.table, 1)

        row = QHBoxLayout()
        row.setSpacing(8)
        for text, slot in (("新建", self._new_library),
                           ("导入TXT", self._import_library),
                           ("重命名", self._rename_library),
                           ("删除", self._delete_library),
                           ("打开文件夹", self._open_folder)):
            b = QPushButton(text)
            b.setObjectName("subtle" if text == "打开文件夹" else "")
            b.clicked.connect(slot)
            row.addWidget(b)
        row.addStretch(1)
        b_close = QPushButton("关闭")
        b_close.clicked.connect(self.reject)
        row.addWidget(b_close)
        v.addLayout(row)
        self._refresh()

    def showEvent(self, e):
        super().showEvent(e)
        _apply_dialog_theme(self)

    def _refresh(self):
        self._names = self.win.engine.list_libraries()
        active = self.win.engine.library_name()
        self.table.setUpdatesEnabled(False)
        self.table.setRowCount(len(self._names))
        for i, name in enumerate(self._names):
            path = eng.library_path(name)
            try:
                mtime = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(path)))
            except Exception:
                mtime = "—"
            vals = [name, str(self.win.engine.count_library(name)), mtime,
                    "使用中" if name == active else ""]
            for col, text in enumerate(vals):
                item = QTableWidgetItem(text)
                if col in (1, 2, 3):
                    item.setTextAlignment(Qt.AlignCenter)
                if name == active:
                    f = item.font()
                    f.setBold(True)
                    item.setFont(f)
                self.table.setItem(i, col, item)
        self.table.setUpdatesEnabled(True)

    def _selected_name(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        i = rows[0].row()
        return self._names[i] if 0 <= i < len(self._names) else None

    def _on_double_click(self, index):
        i = index.row()
        if 0 <= i < len(self._names):
            self._activate(self._names[i])

    def _activate(self, name: str):
        if name == self.win.engine.library_name():
            return
        ok, msg = self.win.engine.switch_library(name)
        if not ok:
            QMessageBox.warning(self, "切换失败", msg)
            return
        self._refresh()

    def _new_library(self):
        name, ok = QInputDialog.getText(self, "新建账号库", "文件名（可省略 .txt）：")
        if not ok or not str(name).strip():
            return
        new_name, msg = self.win.engine.create_library(name)
        if not new_name:
            QMessageBox.warning(self, "新建失败", msg)
            return
        self.win._refresh_library_combo()
        self._refresh()

    def _import_library(self):
        path, _ = QFileDialog.getOpenFileName(self, "导入 TXT 账号库", "",
                                              "文本文件 (*.txt);;所有文件 (*.*)")
        if not path:
            return
        name, msg = self.win.engine.import_library(path)
        if not name:
            QMessageBox.warning(self, "导入失败", msg)
            return
        self.win._refresh_library_combo()
        self._refresh()

    def _rename_library(self):
        name = self._selected_name()
        if not name:
            return
        new, ok = QInputDialog.getText(self, "重命名账号库", "新的文件名：", text=name)
        if not ok or not str(new).strip() or new == name:
            return
        ok2, msg = self.win.engine.rename_library(name, new)
        if not ok2:
            QMessageBox.warning(self, "重命名失败", msg)
            return
        self.win._refresh_library_combo()
        self._refresh()

    def _delete_library(self):
        name = self._selected_name()
        if not name:
            return
        box = QMessageBox(self)
        box.setWindowTitle("删除账号库")
        box.setIcon(QMessageBox.Question)
        box.setText(f"确定删除账号库「{name}」吗？\n文件会从「账号库」目录中删除。")
        yes = box.addButton("删除", QMessageBox.AcceptRole)
        box.addButton("取消", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is not yes:
            return
        ok, msg = self.win.engine.delete_library(name)
        if not ok:
            QMessageBox.warning(self, "删除失败", msg)
            return
        self.win._refresh_library_combo()
        self._refresh()

    def _open_folder(self):
        try:
            os.startfile(eng.LIBRARY_DIR)
        except Exception as e:
            QMessageBox.warning(self, "打开失败", str(e))


# ======================= 主窗口 =======================
class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"奶块后台上号器 · 作者：{eng.AUTHOR}")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMinimumSize(980, 700)
        self._max = False
        self._row_index: dict[str, int] = {}
        self._building = False
        self._lib_switching = False

        self.engine = eng.Engine(self)
        w = int(self.engine.config.get("window", {}).get("w", 1160))
        h = int(self.engine.config.get("window", {}).get("h", 820))
        try:
            avail = QApplication.primaryScreen().availableGeometry()
            w = min(w, avail.width() - 60)
            h = min(h, avail.height() - 80)
        except Exception:
            pass
        self.resize(max(980, w), max(700, h))

        self._build()
        self.apply_theme()

        self.engine.row_changed.connect(self._on_row_changed)
        self.engine.log_line.connect(self._append_log)
        self.engine.running_changed.connect(
            lambda _n: (self._update_stats(), self._update_instance_label()))
        self.engine.library_changed.connect(self._on_library_engine_changed)

        self._refresh_library_combo()
        self._rebuild_table()
        self._update_stats()
        self._update_instance_label()
        self.toast_w = Toast(self.shell)
        self._welcome()
        self._first_checked = False

    def ensure_disclaimer(self) -> bool:
        """首次启动必须确认免责声明，同意后写入配置。"""
        if self.engine.config.get("disclaimer_accepted", False):
            return True
        dlg = help_ui.DisclaimerDialog(self if self.isVisible() else None, readonly=False)
        dlg.setWindowIcon(self.windowIcon())
        try:
            ok = dlg.exec() == QDialog.Accepted
        finally:
            dlg.deleteLater()
        if not ok:
            return False
        self.engine.config["disclaimer_accepted"] = True
        self.engine.save_config()
        return True

    # ---------------- 构建 ----------------
    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        outer.setSpacing(0)
        self.shell = QWidget()
        self.shell.setObjectName("shell")
        outer.addWidget(self.shell)
        self._shadow_eff = shadow(self.shell, 48, 60, 8)

        v = QVBoxLayout(self.shell)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        self.title_bar = TitleBar("奶块后台上号器", f"自动登录 · 后台拉起 · 多开托管 · 作者：{eng.AUTHOR} · Bug反馈 QQ：{eng.AUTHOR_QQ}")
        self.title_bar.minimize_clicked.connect(self.showMinimized)
        self.title_bar.maximize_clicked.connect(self.toggle_max)
        self.title_bar.close_clicked.connect(self.close)
        self.title_bar.theme_clicked.connect(self.toggle_theme)
        v.addWidget(self.title_bar)

        content = QWidget()
        v.addWidget(content, 1)
        cv = QVBoxLayout(content)
        cv.setContentsMargins(26, 18, 26, 18)
        cv.setSpacing(14)

        # 标题 + 统计
        head = QHBoxLayout()
        head.setSpacing(18)
        left = QVBoxLayout()
        left.setSpacing(3)
        h1 = QLabel("后台上号")
        h1.setObjectName("h1")
        sub = QLabel("自动登录 4399 → 写入登录态 → 后台拉起奶块，全程不抢焦点")
        sub.setObjectName("sub")
        left.addWidget(h1)
        left.addWidget(sub)
        head.addLayout(left, 1)

        self.chip_total = StatChip("账号")
        self.chip_running = StatChip("运行中")
        self.chip_done = StatChip("已上号")
        self.chip_failed = StatChip("失败")
        for c in (self.chip_total, self.chip_running, self.chip_done, self.chip_failed):
            head.addWidget(c)
        cv.addLayout(head)

        # 账号库 + 运行参数
        libbar = QHBoxLayout()
        libbar.setSpacing(8)
        lab_lib = QLabel("账号库")
        lab_lib.setObjectName("muted")
        libbar.addWidget(lab_lib)
        self.cb_library = QComboBox()
        self.cb_library.setMinimumWidth(170)
        self.cb_library.setMaximumWidth(260)
        self.cb_library.setToolTip("选择一个 TXT 账号库；切换不会中断其他账号库正在运行/排队的账号")
        self.cb_library.currentTextChanged.connect(self._on_library_combo_changed)
        libbar.addWidget(self.cb_library)
        self.btn_import_txt = QPushButton("导入TXT")
        self.btn_import_txt.setToolTip("把外部 TXT 复制到「账号库」并切换过去")
        self.btn_import_txt.clicked.connect(self._import_txt_library)
        self.btn_lib_manage = QPushButton("管理")
        self.btn_lib_manage.setObjectName("subtle")
        self.btn_lib_manage.setToolTip("新建 / 重命名 / 删除账号库")
        self.btn_lib_manage.clicked.connect(self._manage_libraries)
        libbar.addWidget(self.btn_import_txt)
        libbar.addWidget(self.btn_lib_manage)
        libbar.addStretch(1)

        lab = QLabel("并发")
        lab.setObjectName("muted")
        libbar.addWidget(lab)
        self.sp_concurrent = QSpinBox()
        self.sp_concurrent.setRange(1, 50)
        self.sp_concurrent.setValue(max(1, min(50, int(self.engine.config.get("concurrent", 5)))))
        self.sp_concurrent.setFixedWidth(62)
        self.sp_concurrent.setToolTip("同时上号数量（同一时间正在上号的账号数上限）；修改后立即生效")
        self.sp_concurrent.valueChanged.connect(self._on_concurrent_changed)
        libbar.addWidget(self.sp_concurrent)
        self.lbl_instances = QLabel("实例 —")
        self.lbl_instances.setObjectName("muted")
        libbar.addWidget(self.lbl_instances)
        self.chk_hide_login = QCheckBox("隐藏登录窗口")
        self.chk_hide_login.setChecked(bool(self.engine.config.get("hide_login_window", True)))
        self.chk_hide_login.setToolTip("自动无痕隐藏每次上号弹出的 4399 登录窗口（不抢焦点、不占任务栏，运行中切换即时生效）")
        self.chk_hide_login.toggled.connect(self._on_hide_login_toggled)
        libbar.addWidget(self.chk_hide_login)
        self.btn_settings = QPushButton("设置")
        self.btn_settings.clicked.connect(self._open_settings)
        libbar.addWidget(self.btn_settings)
        self.btn_help = QPushButton("？新手指南")
        self.btn_help.setObjectName("subtle")
        self.btn_help.setToolTip("查看新用户图文配置指南与各设置项示意图")
        self.btn_help.clicked.connect(lambda: help_ui.show_help("quickstart", self))
        libbar.addWidget(self.btn_help)
        cv.addLayout(libbar)

        # 账号操作
        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.btn_add = QPushButton("＋ 添加账号")
        self.btn_add.setToolTip("添加单个账号（Enter 保存）")
        self.btn_add.clicked.connect(self._add_account)
        self.btn_import = QPushButton("粘贴导入")
        self.btn_import.setObjectName("subtle")
        self.btn_import.setToolTip("粘贴文本导入到当前账号库，每行 账号|密码|区服")
        self.btn_import.clicked.connect(self._import_accounts)
        self.btn_delete = QPushButton("删除")
        self.btn_delete.setObjectName("subtle")
        self.btn_delete.clicked.connect(self._delete_accounts)
        bar.addWidget(self.btn_add)
        bar.addWidget(self.btn_import)
        bar.addWidget(self.btn_delete)
        bar.addWidget(vline())
        self.btn_start_sel = QPushButton("启动选中")
        self.btn_start_sel.clicked.connect(self._start_selected)
        self.btn_start_all = QPushButton("全部启动")
        self.btn_start_all.setObjectName("primary")
        self.btn_start_all.clicked.connect(self._start_all)
        self.btn_stop_sel = QPushButton("停止选中")
        self.btn_stop_sel.setObjectName("subtle")
        self.btn_stop_sel.clicked.connect(self._stop_selected)
        self.btn_stop_all = QPushButton("停止全部")
        self.btn_stop_all.setObjectName("subtle")
        self.btn_stop_all.clicked.connect(self._stop_all)
        for b in (self.btn_start_sel, self.btn_start_all, self.btn_stop_sel, self.btn_stop_all):
            bar.addWidget(b)
        bar.addStretch(1)
        cv.addLayout(bar)

        # 账号表 / 空状态
        self.stack = QStackedWidget()
        cv.addWidget(self.stack, 1)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(40)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._table_menu)
        self.table.doubleClicked.connect(self._table_double_click)
        hh = self.table.horizontalHeader()
        hh.setHighlightSections(False)
        hh.setSectionResizeMode(QHeaderView.Interactive)
        hh.setSectionResizeMode(4, QHeaderView.Stretch)
        hh.setStretchLastSection(False)
        for i, w in enumerate(COL_WIDTHS):
            if w:
                self.table.setColumnWidth(i, w)
        self.stack.addWidget(self.table)

        empty = QWidget()
        ev = QVBoxLayout(empty)
        ev.setContentsMargins(0, 0, 0, 0)
        ev.addStretch(1)
        card = QFrame()
        card.setObjectName("card")
        card.setMaximumWidth(520)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(40, 32, 40, 32)
        cl.setSpacing(10)
        icon = QLabel("＋")
        icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet(f"font-size:42px;font-weight:300;color:{self.engine.config.get('accent', eng.ACCENT)};")
        t = QLabel("还没有账号")
        t.setAlignment(Qt.AlignCenter)
        t.setStyleSheet("font-size:17px;font-weight:600;")
        d = QLabel("点击「添加账号」录入一个，或从文本批量导入。\n格式：账号|密码|区服")
        d.setAlignment(Qt.AlignCenter)
        d.setObjectName("muted")
        btns = QHBoxLayout()
        btns.addStretch(1)
        b1 = QPushButton("添加账号")
        b1.setObjectName("primary")
        b1.clicked.connect(self._add_account)
        b2 = QPushButton("批量导入")
        b2.clicked.connect(self._import_accounts)
        btns.addWidget(b1)
        btns.addWidget(b2)
        btns.addStretch(1)
        cl.addWidget(icon)
        cl.addWidget(t)
        cl.addWidget(d)
        cl.addLayout(btns)
        ev.addWidget(card, 0, Qt.AlignHCenter)
        ev.addStretch(1)
        self.empty_page = empty
        self.stack.addWidget(empty)

        # 日志
        log_card = QFrame()
        log_card.setObjectName("card")
        log_card.setFixedHeight(176)
        lv = QVBoxLayout(log_card)
        lv.setContentsMargins(16, 10, 16, 12)
        lv.setSpacing(6)
        lh = QHBoxLayout()
        lt = QLabel("运行日志")
        lt.setObjectName("cardTitle")
        lh.addWidget(lt)
        lh.addStretch(1)
        b_clear = QPushButton("清空")
        b_clear.setObjectName("subtle")
        b_clear.setProperty("small", True)
        b_clear.setStyleSheet("padding:2px 8px;font-size:12px;")
        b_clear.clicked.connect(lambda: self.log_edit.clear())
        b_open = QPushButton("打开目录")
        b_open.setObjectName("subtle")
        b_open.setStyleSheet("padding:2px 8px;font-size:12px;")
        b_open.clicked.connect(self._open_log_dir)
        lh.addWidget(b_clear)
        lh.addWidget(b_open)
        lv.addLayout(lh)
        self.log_edit = QPlainTextEdit()
        self.log_edit.setObjectName("log")
        self.log_edit.setReadOnly(True)
        self.log_edit.setMaximumBlockCount(1500)
        self.log_edit.setFrameShape(QFrame.NoFrame)
        lv.addWidget(self.log_edit, 1)
        cv.addWidget(log_card)

        self.grip = QSizeGrip(self.shell)
        self.grip.setFixedSize(16, 16)

    # ---------------- 主题 ----------------
    def apply_theme(self):
        self.tokens = theme.tokens(self.engine.config.get("theme", "light"),
                                   self.engine.config.get("accent", eng.ACCENT))
        app = QApplication.instance()
        if app:
            app.setStyleSheet(theme.build_qss(self.tokens))
            app.setProperty("dark", self.engine.config.get("theme", "light") == "dark")
        if hasattr(self, "title_bar"):
            self.title_bar.set_dark(self.engine.config.get("theme", "light") == "dark")
        self.apply_brand_icon()
        self._refresh_row_colors()

    def apply_brand_icon(self):
        path = str(self.engine.config.get("icon_path", "") or "").strip()
        if path:
            if not os.path.isabs(path):
                path = os.path.join(eng.BASE_DIR, path)
        else:
            path = ""
        default = os.path.join(eng.BASE_DIR, "app", "assets", "icon.png")
        icon_file = path if path and os.path.isfile(path) else default
        try:
            app = QApplication.instance()
            if app:
                app.setWindowIcon(QIcon(icon_file))
            self.setWindowIcon(QIcon(icon_file))
            if hasattr(self, "title_bar"):
                # 没自定义图标时保留自绘的 N，避免默认 PNG 和标题栏风格不一致
                self.title_bar.set_icon(path if path and os.path.isfile(path) else "")
        except Exception:
            pass

    def toggle_theme(self):
        self.engine.config["theme"] = "dark" if self.engine.config.get("theme", "light") == "light" else "light"
        self.engine.save_config()
        self.apply_theme()

    def _refresh_row_colors(self):
        if not hasattr(self, "table"):
            return
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 3)
            if item:
                status = item.text().replace("● ", "").strip()
                item.setForeground(self._status_color(status))
            cache = self.table.item(row, 7)
            if cache:
                cached = cache.text() == "已缓存"
                cache.setForeground(QColor(self.tokens["accent"] if cached else self.tokens["muted"]))

    def _status_color(self, status: str) -> QColor:
        t = self.tokens
        if status == eng.ST_RUNNING:
            return QColor(t["success"])
        if status == eng.ST_FAILED:
            return QColor(t["danger"])
        if status == eng.ST_EXITED:
            return QColor(t["warning"])
        if status in (eng.ST_QUEUED, eng.ST_LOGIN, eng.ST_STARTING,
                      eng.ST_WAIT, eng.ST_POPUP, eng.ST_STEP,
                      eng.ST_STOPPING):
            return QColor(t["accent"])
        return QColor(t["muted"])

    # ---------------- 启动提示 ----------------
    def _welcome(self):
        self._append_log(f"[上号器] 账号库：{self.engine.library_name()}"
                         f"（{len(self.engine.accounts)} 个账号）")
        self._append_log(f"[上号器] 客户端：{self.engine.config.get('game_exe') or '未设置'}")
        inst = self.engine.instances()
        self._append_log(f"[上号器] 多开实例：{len(inst)} 个（实例可反复登录）")
        self._append_log("[上号器] 上号完成后：释放实例和并发位继续队列，已打开的游戏窗口保留不关闭。")
        self._append_log("[上号器] 双击账号行可启动/停止；关闭本程序不会关闭正在上号的游戏窗口。")
        try:
            missing = []
            for i, s in enumerate(self.engine.config.get("click_steps", [])[:6]):
                if not isinstance(s, dict) or not s.get("enabled"):
                    continue
                if s.get("mode") == "image":
                    if not vision.template_exists(s.get("template", "")):
                        missing.append(str(s.get("name") or f"步骤{i + 1}"))
                else:
                    pt = s.get("point", [-1, -1])
                    try:
                        if int(pt[0]) < 0 or int(pt[1]) < 0:
                            missing.append(str(s.get("name") or f"步骤{i + 1}"))
                    except Exception:
                        missing.append(str(s.get("name") or f"步骤{i + 1}"))
            if missing:
                self._append_log(f"[上号器] 提示：点击步骤 {'/'.join(missing)} 未配置坐标或模板图，"
                                 f"请到「设置 → 点击步骤」配置。")
        except Exception:
            pass
        if not naikuai_login.ocr_available():
            self._append_log("[上号器] ⚠️ 未安装 ddddocr：需要验证码的账号无法自动登录。")

    def _first_check(self):
        if not self.engine.config.get("game_exe"):
            self.toast("尚未配置游戏客户端，点「设置」选择 netcraft.exe")
        elif not os.path.isfile(self.engine.config.get("game_exe", "")):
            self.toast("游戏客户端路径不存在，请检查设置")
        elif not self.engine.instances():
            self.toast("没有找到游戏实例，请检查客户端/实例目录设置")
        else:
            try:
                missing = []
                for i, s in enumerate(self.engine.config.get("click_steps", [])[:6]):
                    if not isinstance(s, dict) or not s.get("enabled"):
                        continue
                    if s.get("mode") == "image":
                        if not vision.template_exists(s.get("template", "")):
                            missing.append(str(s.get("name") or f"步骤{i + 1}"))
                    else:
                        pt = s.get("point", [-1, -1])
                        try:
                            if int(pt[0]) < 0 or int(pt[1]) < 0:
                                missing.append(str(s.get("name") or f"步骤{i + 1}"))
                        except Exception:
                            missing.append(str(s.get("name") or f"步骤{i + 1}"))
                if missing:
                    self.toast("点击步骤未配置：请到「设置 → 点击步骤」拾取或框选")
            except Exception:
                pass

    # ---------------- 日志 ----------------
    def _append_log(self, line: str):
        self.log_edit.appendPlainText(line)
        sb = self.log_edit.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _open_log_dir(self):
        try:
            os.startfile(eng.LOG_DIR)
        except Exception as e:
            self.toast(f"打开目录失败：{e}")

    # ---------------- 账号表 ----------------
    def _rebuild_table(self):
        self._building = True
        self.table.setUpdatesEnabled(False)
        self.table.clearContents()
        self.table.setRowCount(len(self.engine.accounts))
        for i, a in enumerate(self.engine.accounts):
            self._fill_row(i, a.snapshot())
        self.table.setUpdatesEnabled(True)
        self._building = False
        self._row_index = {a.account: i for i, a in enumerate(self.engine.accounts)}
        self.stack.setCurrentIndex(0 if self.engine.accounts else 1)
        self._update_stats()

    def _fill_row(self, row: int, snap: dict):
        account = snap["account"]
        values = [account, snap["server"], snap.get("window_name") or "—",
                  "● " + snap["status"], snap["action"],
                  os.path.basename(snap["instance"]) if snap["instance"] else "—",
                  str(snap["pid"]) if snap["pid"] else "—",
                  "已缓存" if snap["cached"] else "—"]
        for col, text in enumerate(values):
            item = self.table.item(row, col)
            if item is None:
                item = QTableWidgetItem()
                self.table.setItem(row, col, item)
            item.setText(text)
            if col == 0:
                item.setToolTip(account)
            elif col == 2:
                item.setToolTip(snap.get("window_name") or "绑定窗口后自动改名为 窗口一/窗口二…")
            elif col == 4:
                item.setToolTip(snap["action"])
            elif col == 5:
                item.setToolTip(snap["instance"] or "尚未分配实例")
            elif col == 7:
                item.setToolTip("已有登录缓存，启动时可直接复用" if snap["cached"] else "无缓存，启动时需要登录 4399")

        for col in (1, 2, 6, 7):
            self.table.item(row, col).setTextAlignment(Qt.AlignCenter)
        self.table.item(row, 3).setForeground(self._status_color(snap["status"]))
        self.table.item(row, 7).setForeground(
            QColor(self.tokens["accent"] if snap["cached"] else self.tokens["muted"]))

    def _on_row_changed(self, snap: dict):
        if snap.get("library") and snap.get("library") != self.engine.library_name():
            # 其他账号库（切换前启动）的账号在后台继续，当前表格不显示它的行
            self._update_stats()
            return
        row = self._row_index.get(snap["account"])
        if row is None or row >= self.table.rowCount():
            self._update_stats()
            return
        self._fill_row(row, snap)
        self._update_stats()

    def _selected_accounts(self) -> list[eng.Account]:
        try:
            rows = sorted({i.row() for i in self.table.selectionModel().selectedRows()})
        except Exception:
            rows = []
        return [self.engine.accounts[r] for r in rows if 0 <= r < len(self.engine.accounts)]

    def _current_row_account(self, row: int):
        if 0 <= row < len(self.engine.accounts):
            return self.engine.accounts[row]
        return None

    def _table_double_click(self, index):
        a = self._current_row_account(index.row())
        if not a:
            return
        if a.running:
            self.engine.stop([a])
        else:
            self.engine.start([a])

    def _table_menu(self, pos):
        index = self.table.indexAt(pos)
        if index.isValid() and index.row() not in {i.row() for i in self.table.selectionModel().selectedRows()}:
            self.table.clearSelection()
            self.table.selectRow(index.row())
        rows = self._selected_accounts()
        if not rows:
            return
        running = [a for a in rows if a.running]
        m = QMenu(self)
        if running:
            act = m.addAction("停止")
            act.triggered.connect(self._stop_selected)
        else:
            act = m.addAction("启动")
            act.triggered.connect(self._start_selected)
        m.addSeparator()
        if len(rows) == 1:
            act_edit = m.addAction("编辑账号…")
            act_edit.triggered.connect(lambda: self._edit_account(rows[0]))
        act_cache = m.addAction("清除登录缓存")
        act_cache.triggered.connect(self._clear_cache)
        act_dir = m.addAction("打开客户端目录")
        act_dir.setEnabled(bool(rows[0].instance))
        act_dir.triggered.connect(lambda: self._open_instance(rows[0]))
        act_copy = m.addAction("复制账号")
        act_copy.triggered.connect(lambda: self._copy_account(rows[0]))
        m.addSeparator()
        act_del = m.addAction("删除")
        act_del.triggered.connect(self._delete_accounts)
        m.exec(self.table.viewport().mapToGlobal(pos))

    # ---------------- 账号库 ----------------
    def _refresh_library_combo(self):
        self._lib_switching = True
        try:
            names = self.engine.list_libraries()
            self.cb_library.clear()
            self.cb_library.addItems(names)
            idx = self.cb_library.findText(self.engine.library_name())
            if idx >= 0:
                self.cb_library.setCurrentIndex(idx)
        finally:
            self._lib_switching = False

    def _on_library_combo_changed(self, name: str):
        if self._lib_switching or not name:
            return
        if name == self.engine.library_name():
            return
        ok, msg = self.engine.switch_library(name)
        if not ok:
            self.toast(msg)
            self._refresh_library_combo()

    def _on_library_engine_changed(self, info: dict):
        self._refresh_library_combo()
        self._rebuild_table()
        self._update_stats()
        self._update_instance_label()
        self.toast(f"账号库：{info.get('name')}（{info.get('count')} 个账号）")

    def _import_txt_library(self):
        path, _ = QFileDialog.getOpenFileName(self, "导入 TXT 账号库", "",
                                              "文本文件 (*.txt);;所有文件 (*.*)")
        if not path:
            return
        name, msg = self.engine.import_library(path)
        if not name:
            self.toast(msg)
            return
        self._refresh_library_combo()
        ok, msg = self.engine.switch_library(name)
        if not ok:
            self.toast(msg)
            return
        self.toast(f"已导入并切换：{name}")

    def _manage_libraries(self):
        dlg = LibraryDialog(self)
        dlg.exec()
        self._refresh_library_combo()
        self._rebuild_table()
        self._update_stats()

    # ---------------- 账号操作 ----------------
    def _add_account(self):
        existing = {a.account for a in self.engine.accounts}
        dlg = AccountDialog(self, existing=existing)
        if dlg.exec() == QDialog.Accepted:
            account, password, server = dlg.values()
            added, _skipped = self.engine.add_accounts([(account, password, server)])
            self._rebuild_table()
            if added:
                for row, a in enumerate(self.engine.accounts):
                    if a.account == account:
                        self.table.selectRow(row)
                        self.table.scrollToItem(self.table.item(row, 0))
                        break
                self.toast("已添加账号")
                self.engine.log(f"已添加账号 {account}")

    def _edit_account(self, a: eng.Account):
        if a.running:
            self.toast("请先停止该账号再编辑")
            return
        existing = {x.account for x in self.engine.accounts if x is not a}
        dlg = AccountDialog(self, account=a, existing=existing)
        if dlg.exec() == QDialog.Accepted:
            account, password, server = dlg.values()
            old = a.account
            self.engine.update_account(a, account, password, server)
            self._rebuild_table()
            self.engine.log(f"已更新账号 {old}" + (f" → {account}" if account != old else ""))
            self.toast("已保存")

    def _import_accounts(self):
        dlg = ImportDialog(self)
        if dlg.exec() == QDialog.Accepted:
            added, skipped = self.engine.add_accounts(dlg.rows)
            self._rebuild_table()
            msg = f"导入 {added} 个账号"
            if skipped:
                msg += f"，跳过 {skipped} 个（重复/格式不对）"
            self.toast(msg)
            self.engine.log(msg)

    def _delete_accounts(self):
        rows = self._selected_accounts()
        if not rows:
            self.toast("请先选择要删除的账号")
            return
        if not self._confirm("删除账号", f"确定删除选中的 {len(rows)} 个账号吗？\n登录缓存会一起删除。"):
            return
        self.engine.clear_account_cache(rows)
        names = [a.account for a in rows]
        self.engine.remove_accounts(rows)
        self._rebuild_table()
        self.engine.log(f"已删除 {len(names)} 个账号")
        self.toast("已删除")

    def _clear_cache(self):
        rows = self._selected_accounts()
        if not rows:
            self.toast("请先选择账号")
            return
        n = self.engine.clear_account_cache(rows)
        self._rebuild_table()
        self.engine.log(f"已清除 {len(rows)} 个账号的登录缓存（实际删除 {n} 个文件）")
        self.toast("登录缓存已清除")

    def _copy_account(self, a: eng.Account):
        try:
            QApplication.clipboard().setText(a.account)
            self.toast("账号已复制")
        except Exception:
            pass

    def _open_instance(self, a: eng.Account):
        target = a.instance or (eng.client_root_from_exe(self.engine.config.get("game_exe", "")))
        if target and os.path.isdir(target):
            try:
                os.startfile(target)
            except Exception as e:
                self.toast(f"打开目录失败：{e}")
        else:
            self.toast("该账号还没有分配实例目录")

    # ---------------- 启动 / 停止 ----------------
    def _start_selected(self):
        rows = self._selected_accounts()
        if not rows:
            self.toast("请先选择账号（可按住 Ctrl 多选）")
            return
        self.engine.start(rows)

    def _start_all(self):
        if not self.engine.accounts:
            self.toast("还没有账号，先添加或导入")
            return
        self.engine.start([a for a in self.engine.accounts if not a.running])

    def _stop_selected(self):
        rows = self._selected_accounts()
        if rows:
            self.engine.stop(rows)

    def _stop_all(self):
        running = self.engine.running_accounts()
        if not running:
            self.toast("当前没有运行中的账号")
            return
        if not self._confirm("停止全部",
                             f"停止 {len(running)} 个运行中的账号（含其他账号库）并关闭对应客户端？"):
            return
        self.engine.stop_all()

    def _confirm(self, title: str, text: str) -> bool:
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setIcon(QMessageBox.Information)
        box.setText(text)
        yes = box.addButton("确定", QMessageBox.AcceptRole)
        box.addButton("取消", QMessageBox.RejectRole)
        box.exec()
        return box.clickedButton() is yes

    # ---------------- 设置 ----------------
    def _open_settings(self):
        dlg = SettingsDialog(self.engine.config, self)
        if dlg.exec() == QDialog.Accepted and dlg.result_cfg:
            old_theme = self.engine.config.get("theme")
            self.engine.update_config(dlg.result_cfg)
            self.sp_concurrent.blockSignals(True)
            self.sp_concurrent.setValue(int(self.engine.config.get("concurrent", 5)))
            self.sp_concurrent.blockSignals(False)
            self.chk_hide_login.blockSignals(True)
            self.chk_hide_login.setChecked(bool(self.engine.config.get("hide_login_window", True)))
            self.chk_hide_login.blockSignals(False)
            self._update_instance_label()
            self._rebuild_table()
            if self.engine.config.get("theme") != old_theme:
                self.apply_theme()
            else:
                self.apply_brand_icon()
            self.toast("设置已保存")
            self.engine.log("设置已更新")

    def _on_hide_login_toggled(self, checked: bool):
        on = bool(checked)
        self.engine.config["hide_login_window"] = on
        if on:
            self.engine.config["login_topmost"] = False
        self.engine.save_config()
        self.engine.log(f"{'已开启' if on else '已关闭'}隐藏 4399 登录窗口（实时生效）")

    def _on_concurrent_changed(self, value: int):
        self.engine.config["concurrent"] = int(value)
        self.engine.save_config()
        self.engine.notify_concurrency_changed()
        if self.engine.running_accounts():
            self.engine.log(f"并发数已修改为 {int(value)}，排队中的账号立即按新数量继续")

    def _update_instance_label(self):
        inst = self.engine.refresh_instances()
        others = [a for a in self.engine.running_accounts()
                  if a.library != self.engine.library_name()]
        text = f"实例 {len(inst)}"
        if others:
            text += f" · 其他库运行 {len(others)}"
        self.lbl_instances.setText(text)
        tip = "\n".join(inst) if inst else "未找到游戏实例"
        if others:
            tip += "\n\n其他账号库运行中：" + "、".join(
                f"{a.account}（{a.library or '?'}）" for a in others[:10])
        self.lbl_instances.setToolTip(tip)

    def _update_stats(self):
        s = self.engine.stats()
        self.chip_total.set_value(s["total"])
        self.chip_running.set_value(s["running"])
        self.chip_done.set_value(s["done"])
        self.chip_failed.set_value(s["failed"])

    # ---------------- Toast ----------------
    def toast(self, msg: str):
        if hasattr(self, "toast_w"):
            self.toast_w.show_message(msg, 2400)

    # ---------------- 窗口行为 ----------------
    def toggle_max(self):
        self._max = not self._max
        if self._max:
            self.showMaximized()
        else:
            self.showNormal()
        self.title_bar.set_maximized(self._max)
        self._update_margins()
        QTimer.singleShot(0, self._after_window_state)
        QTimer.singleShot(140, self._after_window_state)

    def changeEvent(self, e):
        if e.type() == QEvent.WindowStateChange and hasattr(self, "title_bar"):
            is_max = self.isMaximized() or self.isFullScreen()
            if is_max != self._max:
                self._max = is_max
                self.title_bar.set_maximized(is_max)
                self._update_margins()
                QTimer.singleShot(0, self._after_window_state)
                QTimer.singleShot(140, self._after_window_state)
        super().changeEvent(e)

    def showEvent(self, e):
        super().showEvent(e)
        if not getattr(self, "_first_checked", False):
            self._first_checked = True
            QTimer.singleShot(250, self._first_check)
        if not getattr(self, "_screen_hooked", False):
            try:
                wh = self.windowHandle()
                if wh is not None:
                    wh.screenChanged.connect(lambda *_: QTimer.singleShot(0, self._after_window_state))
                    self._screen_hooked = True
            except Exception:
                pass

    def _update_margins(self):
        lay = self.layout()
        if self._max:
            lay.setContentsMargins(0, 0, 0, 0)
            self.shell.setProperty("max", "1")
        else:
            lay.setContentsMargins(14, 14, 14, 14)
            self.shell.setProperty("max", "0")
        try:
            lay.activate()
        except Exception:
            pass
        if hasattr(self, "_shadow_eff"):
            self._shadow_eff.setEnabled(not self._max)
            self._shadow_eff.setOffset(0, 0 if self._max else 8)
            self._shadow_eff.setBlurRadius(0 if self._max else 48)
        self.shell.style().unpolish(self.shell)
        self.shell.style().polish(self.shell)
        self.shell.updateGeometry()
        self.shell.update()
        if hasattr(self, "grip"):
            self.grip.setVisible(not self._max)
        if hasattr(self, "title_bar"):
            self.title_bar.update()

    def _after_window_state(self):
        try:
            self.layout().activate()
            self.title_bar.layout().activate()
            self.shell.updateGeometry()
            self.shell.update()
            self.shell.repaint()
            self.title_bar.update()
            for b in (self.title_bar.btn_theme, self.title_bar.btn_min,
                      self.title_bar.btn_max, self.title_bar.btn_close):
                b.update()
                b.repaint()
            self.update()
        except Exception:
            pass

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "grip"):
            self.grip.move(self.shell.width() - 18, self.shell.height() - 18)
        if hasattr(self, "title_bar"):
            self.title_bar.update()

    def closeEvent(self, e):
        running = self.engine.running_accounts()
        if running:
            box = QMessageBox(self)
            box.setWindowTitle("退出上号器")
            box.setIcon(QMessageBox.Question)
            box.setText(f"仍有 {len(running)} 个账号在上号或已上号。\n\n"
                        "退出后已启动的游戏窗口会保留在后台，未完成的登录会中断。")
            yes = box.addButton("退出", QMessageBox.AcceptRole)
            box.addButton("取消", QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is not yes:
                e.ignore()
                return
        try:
            self.engine.config["window"] = {"w": self.width(), "h": self.height()}
            self.engine.save_config()
        except Exception:
            pass
        self.engine.shutdown(join_timeout=4.0)
        super().closeEvent(e)

    def nativeEvent(self, eventType, message):
        """无边框窗口：四边/四角可拖动缩放。"""
        try:
            if eventType == b"windows_generic_MSG" and not self._max:
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == 0x0084:  # WM_NCHITTEST
                    lp = ctypes.c_uint32(msg.lParam).value
                    x = ctypes.c_short(lp & 0xFFFF).value
                    y = ctypes.c_short((lp >> 16) & 0xFFFF).value
                    r = self.frameGeometry()
                    b = 7
                    left = x <= r.left() + b
                    right = x >= r.right() - b
                    top = y <= r.top() + b
                    bottom = y >= r.bottom() - b
                    code = 0
                    if top and left:
                        code = 13
                    elif top and right:
                        code = 14
                    elif bottom and left:
                        code = 16
                    elif bottom and right:
                        code = 17
                    elif left:
                        code = 10
                    elif right:
                        code = 11
                    elif top:
                        code = 12
                    elif bottom:
                        code = 15
                    if code:
                        return True, code
        except Exception:
            pass
        return super().nativeEvent(eventType, message)
