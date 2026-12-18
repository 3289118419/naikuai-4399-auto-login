# -*- coding: utf-8 -*-
"""新手图文教程弹窗与问号（？）按钮组件。"""
from __future__ import annotations

import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from . import engine as eng
from . import winapi

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HELP_ASSET_DIR = os.path.join(BASE_DIR, "app", "assets", "help")

DISCLAIMER_ITEMS = [
    ("1. 免费技术分享，严禁倒卖",
     "本工具（「奶块后台上号器」）由作者【白银与学渣12】免费制作并公开分享，"
     "仅供个人技术学习与交流使用，严禁任何个人或组织用于商业用途、收费授权或倒卖牟利。"
     "如果您是通过付费渠道购买获得本脚本，说明您已被倒卖欺骗，请立即申请退款并维权。"),
    ("2. 纯本地运行与账号安全说明",
     "本程序仅在本地完成 4399 登录态写入、后台窗口消息传递及模板识图点击，"
     "不修改游戏本体文件、不读写游戏内存，也不会向任何第三方服务器上传您的账号、密码或缓存。"
     "账号库 TXT 及 data\\cookies 目录内含敏感凭证，请妥善保管切勿外发。"),
    ("3. 合规使用与风险自担",
     "使用本工具时请自觉遵守相关法律法规及游戏运营方、平台方的用户协议。"
     "因使用、修改或传播本工具所引发的任何账号风控、封禁、数据异常或其它损失，"
     "均由使用者本人自行承担，作者不承担任何直接或连带法律责任。"),
    ("4. Bug 反馈与同意使用",
     f"如遇到脚本 Bug 或适配问题，可通过 QQ：{eng.AUTHOR_QQ} 联系作者【{eng.AUTHOR}】反馈。"
     "本声明在首次启动时弹出确认，继续使用即表示您已充分阅读并接受上述全部条款；"
     "若不同意其中任何内容，请点击「不同意并退出」并立即删除本程序。"),
]

HELP_TOPICS: list[dict] = [
    {
        "key": "quickstart",
        "tab": "新手总览",
        "title": "新用户怎么从零开始设置？（4 步上手）",
        "image": "help_quickstart.png",
        "summary": "拿到脚本后，只需要按下面 4 步配一次，以后选账号直接点启动就行：",
        "steps": [
            "1. 打开右上角「设置」→「游戏客户端」，选你电脑里奶块目录的 bin\\netcraft.exe。",
            "2. 如果要同时开多个号更快，在「多开实例」选装有多份奶块目录的文件夹（只有 1 份客户端也能连续登很多号，留空即可）。",
            "3. 本脚本已内置【1920×1080 分辨率】默认点击坐标与延迟（登入区服 2.0s → 登入游戏 4.0s），1080P 屏幕可直接开箱使用；其他分辨率可到「设置 → 点击步骤」重新拾取或改识图模式。",
            "4. 回到主界面：用「粘贴导入」或「导入TXT」加账号（格式：账号|密码|区服），勾上「隐藏登录窗口」，点「启动选中」即可。",
        ],
        "tip": "如果游戏刚大更新过，先用官方启动器（updater.exe）把游戏更新到最新版，再跑本脚本。",
    },
    {
        "key": "client",
        "tab": "游戏客户端",
        "title": "游戏客户端路径选哪个文件？",
        "image": "help_client.png",
        "summary": "奶块更新后新增了启动器窗口，推荐直接选游戏本体 netcraft.exe，脚本会自动跳过启动器弹窗：",
        "steps": [
            "1. 点「浏览…」，进到你的奶块安装文件夹里的 bin 文件夹。",
            "2. 优先选择里面的 netcraft.exe（例如 C:\\Program Files (x86)\\netcraft_m4399\\bin\\netcraft.exe）。",
            "3. 脚本启动它时会自动带上 updater=1 参数，直接进入游戏画面，不会卡在新版启动窗口。",
        ],
        "tip": "只有当游戏官方更新版本时，才需要临时点一次 updater.exe 或打开「通过启动器启动」开关完成更新。",
    },
    {
        "key": "instances",
        "tab": "多开实例",
        "title": "多开实例是什么？1 个客户端能多开吗？",
        "image": "help_instances.png",
        "summary": "1 个游戏目录也能连续登无数个号！多准备几份目录只是为了让多个号能同时一起登、速度更快：",
        "steps": [
            "1. 实例目录只用来在「正在登录」那几十秒里独占写入 cookies.dat（防止串号）。",
            "2. 只要一个号上号完成（状态变成「已上号」），脚本就会把目录腾出来给下一个号用，刚才登好的游戏窗口会保留不关闭。",
            "3. 想同时上 3 个号加速：把奶块整个文件夹复制 3 份放到一个总目录里（如 D:\\奶块多开\\奶块1、奶块2、奶块3），或直接点「复制实例…」一键复制，再点「扫描」。",
        ],
        "tip": "不建议把多份副本直接放在 C:\\Program Files (x86) 目录下，容易受系统权限限制，放在 D 盘或 E 盘更稳。",
    },
    {
        "key": "run",
        "tab": "运行选项",
        "title": "并发数、隐藏登录窗口、启动器开关怎么设？",
        "image": "help_run.png",
        "summary": "这几个开关控制上号速度和打扰程度，绝大多数场景保持默认开启即可：",
        "steps": [
            "1. 并发数：同一时间最多有几个号「正在上号」（不是限制总共能开多少个游戏窗口）。实际并发上限受可用实例数限制。",
            "2. 隐藏登录窗口（默认开启）：把弹出的 4399 登录网页变全透明并置底，不抢键盘鼠标、不占任务栏，后台照样自动点击。",
            "3. 通过启动器 updater.exe 启动（默认关闭）：平时保持关闭以跳过启动器；需要更新游戏本体时可临时打开。",
        ],
        "tip": "「隐藏登录窗口」与「登录窗口置顶」互斥。只有当你怀疑登录窗卡住、想亲眼看或框选登录按钮时，才取消勾选隐藏。",
    },
    {
        "key": "steps",
        "tab": "点击步骤",
        "title": "点击步骤（6 步）怎么配置与测试？",
        "image": "help_steps.png",
        "summary": "这里定义进入游戏后要按顺序点的按钮（常见为 第1步「登入区服」→ 第2步「登入游戏」）：",
        "steps": [
            "1. 本工具已内置 1920×1080 默认坐标（登入区服 1183,463 延迟2.0s → 登入游戏 903,865 延迟4.0s），也可在设置里一键「套用 1920×1080 默认」。",
            "2. 坐标模式：若非 1080P 屏幕，先开游戏到选区界面，点行尾「拾取」，在弹出的截图里点目标按钮。",
            "3. 识图模式：在「方式」列改成「识图」，点「框选」拖拽框住目标按钮；以后只要画面出现该按钮就会自动点击，不挑分辨率。",
            "4. 多区服行高：如果账号库里填了不同区服号，填「行高」（相邻两个区服按钮的上下像素差），脚本会自动按区服下移；所有号进同一个服填 0 即可。",
            "5. 配置后建议点下方「测试点击」验证反应；若后台消息没反应，把「点击方式」改成「前台模拟」。",
        ],
        "tip": "如果游戏刚进欢迎页需要点一下才弹出 4399 登录框，也可以正常开启步骤；登录弹窗关闭后脚本会自动重新从第 1 步再点一遍进区服。",
    },
    {
        "key": "login_dot",
        "tab": "登录按钮",
        "title": "「4399 登录按钮」要拾取 / 框选哪个窗口？",
        "image": "help_login_dot.png",
        "summary": "4399 登录确认是一个独立弹出的小网页窗口（约 400×460），里面是一个绿色的登录按钮，不是游戏大窗口！",
        "steps": [
            "1. 1920×1080 屏幕已内置默认取色参数 (357, 418 / #ffffff)，通常无需修改（旧称「白点」是因为该取色坐标刚好落在绿色按钮的白色文字上，页面上并没有单独的小白点）。",
            "2. 如需改用「识图点击」或重新拾取：先在主界面取消勾选「隐藏登录窗口」，启动一个账号，等游戏提示「正在登录游戏…」且屏幕上出现 4399 登录小窗口。",
            "3. 趁 4399 登录小窗口还在时，打开「设置 → 高级 → 登录按钮」：",
            "   • 选「识图点击」：点「框选模板」，在弹窗里框住 4399 小窗口里的绿色登录按钮。",
            "   • 或选「坐标取色」：点「拾取吸色」，点中绿色登录按钮上的文字或色块。",
            "4. 配好保存后，记得把主界面「隐藏登录窗口」重新勾上即可。",
        ],
        "tip": "千万不要在「正在登录游戏…」的游戏大窗口上拾取登录按钮！本窗口已锁定只扫描 4399 登录窗口，找不到时先取消隐藏再试。",
    },
    {
        "key": "notice",
        "tab": "公告检测",
        "title": "「公告检测」怎么配置？（登录/进服前弹窗）",
        "image": "help_notice.png",
        "summary": "打开奶块客户端后、登录/进入游戏之前会弹出活动公告弹窗，可自动点击右上角「×」关闭：",
        "steps": [
            "1. 1920×1080 屏幕已内置默认坐标 (1513, 203)，通常开箱即可直接关掉公告。",
            "2. 如需切换「识图点击」（不挑分辨率）：先启动游戏，让登录前的公告弹窗显示在画面上。",
            "3. 打开「设置 → 高级 → 公告检测」，选「识图点击」→ 点「框选模板」，紧贴框住公告右上角的关闭「×」按钮并保存。",
            "4. 点「测试识别」或「测试点击」确认能精准点中关闭。",
        ],
        "tip": "如果你进服前没有公告弹窗，也可以把模式改成「关闭」跳过这一步。",
    },
    {
        "key": "done",
        "tab": "完成判定",
        "title": "「完成判定」选哪种最稳？",
        "image": "help_done.png",
        "summary": "完成判定决定什么时候认为这个号已经彻底登进游戏，推荐直接使用默认的「组合」模式：",
        "steps": [
            "1. 组合：游戏服连接 + 公告已关（推荐）：直接检测游戏进程是否连上奶块游戏服端口（默认 4001），并结合公告处理状态，就绪后即标为「✅ 已上号」。完全不挑分辨率、不畏窗口遮挡。",
            "2. 仅游戏服 TCP 连接：只要连上 4001 端口立刻完成。",
            "3. 识图判定：进入游戏世界后，框选一个主界面边缘固定不变的图标（如背包/设置/小地图角标），找到才算完成。",
            "4. 坐标取色：用「拾取吸色」取进入游戏世界后主界面固定点颜色（1080P 默认 522, 648 / #e3cc0c）。",
        ],
        "tip": "拿不准时就用默认的「组合：4001 连接 + 公告已关」；测试时保持一个已进游戏世界的窗口，点「测试连接」显示 TCP:4001 即代表有效。",
    },
]

_TOPIC_MAP = {t["key"]: t for t in HELP_TOPICS}


class HelpButton(QPushButton):
    """紧凑圆形问号按钮，点击打开对应图文引导。"""

    def __init__(self, topic_key: str, tip: str = "点击查看图文配置示例", parent=None):
        super().__init__("?", parent)
        self._topic_key = topic_key
        self.setFixedSize(22, 22)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tip)
        self.setStyleSheet(
            "QPushButton{border-radius:11px;padding:0px;font-size:12px;font-weight:700;"
            "border:1px solid #0067C0;color:#0067C0;background:rgba(0,103,192,0.08);}"
            "QPushButton:hover{background:#0067C0;color:#FFFFFF;}"
            "QPushButton:pressed{background:#005299;color:#FFFFFF;}"
        )
        self.clicked.connect(lambda: show_help(self._topic_key, self.window()))


class HelpDialog(QDialog):
    """新手图文指引弹窗：支持切换查看全部设置项的示例图与步骤。"""

    def __init__(self, topic_key: str = "quickstart", parent=None):
        super().__init__(parent)
        self.setWindowTitle("新手图文使用指引")
        self.setModal(True)
        self.resize(840, 740)
        try:
            avail = QApplication.primaryScreen().availableGeometry()
            self.resize(min(860, avail.width() - 60), min(760, max(540, avail.height() - 60)))
        except Exception:
            pass

        self._idx = 0
        for i, t in enumerate(HELP_TOPICS):
            if t["key"] == topic_key:
                self._idx = i
                break

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(10)

        # 顶部主题导航栏
        nav = QHBoxLayout()
        nav.setSpacing(6)
        self._nav_btns: list[QPushButton] = []
        for i, t in enumerate(HELP_TOPICS):
            b = QPushButton(t["tab"])
            b.setObjectName("small")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, idx=i: self._select(idx))
            nav.addWidget(b)
            self._nav_btns.append(b)
        nav.addStretch(1)
        root.addLayout(nav)

        # 滚动主体
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        scroll.setWidget(inner)
        v = QVBoxLayout(inner)
        v.setContentsMargins(4, 4, 4, 4)
        v.setSpacing(10)
        root.addWidget(scroll, 1)

        self.lbl_title = QLabel()
        self.lbl_title.setStyleSheet("font-size:18px;font-weight:600;")
        self.lbl_title.setWordWrap(True)
        v.addWidget(self.lbl_title)

        self.lbl_summary = QLabel()
        self.lbl_summary.setObjectName("sub")
        self.lbl_summary.setWordWrap(True)
        v.addWidget(self.lbl_summary)

        self.lbl_img = QLabel()
        self.lbl_img.setAlignment(Qt.AlignCenter)
        self.lbl_img.setMinimumHeight(240)
        self.lbl_img.setStyleSheet("border:1px solid #D4D4D4;border-radius:8px;background:#F6F8FB;padding:4px;")
        v.addWidget(self.lbl_img)

        self.steps_box = QFrame()
        self.steps_box.setObjectName("card")
        sv = QVBoxLayout(self.steps_box)
        sv.setContentsMargins(14, 12, 14, 12)
        sv.setSpacing(6)
        st_head = QLabel("具体怎么操作")
        st_head.setObjectName("sectionLabel")
        sv.addWidget(st_head)
        self.lbl_steps = QLabel()
        self.lbl_steps.setWordWrap(True)
        self.lbl_steps.setStyleSheet("line-height:1.55;")
        sv.addWidget(self.lbl_steps)
        v.addWidget(self.steps_box)

        self.tip_box = QFrame()
        self.tip_box.setObjectName("banner")
        tv = QVBoxLayout(self.tip_box)
        tv.setContentsMargins(12, 9, 12, 9)
        self.lbl_tip = QLabel()
        self.lbl_tip.setObjectName("bannerText")
        self.lbl_tip.setWordWrap(True)
        tv.addWidget(self.lbl_tip)
        v.addWidget(self.tip_box)
        v.addStretch(1)

        # 底部翻页与关闭
        foot = QHBoxLayout()
        foot.setSpacing(8)
        self.btn_prev = QPushButton("← 上一项")
        self.btn_prev.clicked.connect(lambda: self._select(max(0, self._idx - 1)))
        self.btn_next = QPushButton("下一项 →")
        self.btn_next.clicked.connect(lambda: self._select(min(len(HELP_TOPICS) - 1, self._idx + 1)))
        btn_disc = QPushButton("免责声明")
        btn_disc.setObjectName("subtle")
        btn_disc.clicked.connect(lambda: DisclaimerDialog(self, readonly=True).exec())
        lbl_author = QLabel(f"作者：{eng.AUTHOR} · Bug反馈 QQ：{eng.AUTHOR_QQ}")
        lbl_author.setObjectName("muted")
        btn_copy_qq = QPushButton("复制反馈QQ")
        btn_copy_qq.setObjectName("subtle")

        def _copy_qq():
            try:
                QApplication.clipboard().setText(eng.AUTHOR_QQ)
                btn_copy_qq.setText("已复制 QQ")
            except Exception:
                pass

        btn_copy_qq.clicked.connect(_copy_qq)
        foot.addWidget(self.btn_prev)
        foot.addWidget(self.btn_next)
        foot.addWidget(btn_disc)
        foot.addStretch(1)
        foot.addWidget(lbl_author)
        foot.addWidget(btn_copy_qq)
        btn_ok = QPushButton("我知道了")
        btn_ok.setObjectName("primary")
        btn_ok.clicked.connect(self.accept)
        foot.addWidget(btn_ok)
        root.addLayout(foot)

        self._select(self._idx)

    def showEvent(self, e):
        super().showEvent(e)
        try:
            app = QApplication.instance()
            dark = bool(app.property("dark")) if app else False
            winapi.set_dark_titlebar(int(self.winId()), dark)
        except Exception:
            pass

    def _select(self, idx: int):
        self._idx = max(0, min(len(HELP_TOPICS) - 1, int(idx)))
        t = HELP_TOPICS[self._idx]
        for i, b in enumerate(self._nav_btns):
            active = (i == self._idx)
            b.setChecked(active)
            b.setObjectName("primary" if active else "small")
            b.style().unpolish(b)
            b.style().polish(b)

        self.lbl_title.setText(t["title"])
        self.lbl_summary.setText(t["summary"])
        self.lbl_steps.setText("\n".join(t["steps"]))
        self.lbl_tip.setText("避坑提示：" + t["tip"])

        img_path = os.path.join(HELP_ASSET_DIR, t["image"])
        pm = QPixmap(img_path) if os.path.isfile(img_path) else QPixmap()
        if pm.isNull():
            self.lbl_img.clear()
            self.lbl_img.setText(f"示例图片未找到：{t['image']}")
        else:
            scaled = pm.scaled(760, 400, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.lbl_img.setPixmap(scaled)

        self.btn_prev.setEnabled(self._idx > 0)
        self.btn_next.setEnabled(self._idx < len(HELP_TOPICS) - 1)


def show_help(topic_key: str = "quickstart", parent=None):
    dlg = HelpDialog(topic_key, parent)
    try:
        dlg.exec()
    finally:
        dlg.deleteLater()


class DisclaimerDialog(QDialog):
    """首次启动免责声明弹窗（亦支持只读模式随时查阅）。"""

    def __init__(self, parent=None, readonly: bool = False):
        super().__init__(parent)
        self._readonly = bool(readonly)
        self.setWindowTitle("免责声明与使用须知")
        self.setModal(True)
        self.resize(620, 560)
        try:
            avail = QApplication.primaryScreen().availableGeometry()
            self.resize(min(640, avail.width() - 60), min(580, max(440, avail.height() - 80)))
        except Exception:
            pass

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(12)

        title = QLabel("免责声明与使用须知")
        title.setStyleSheet("font-size:20px;font-weight:600;")
        root.addWidget(title)

        banner = QFrame()
        banner.setObjectName("banner")
        bv = QVBoxLayout(banner)
        bv.setContentsMargins(14, 10, 14, 10)
        b_txt = QLabel(f"作者：{eng.AUTHOR}  ·  Bug 反馈 QQ：{eng.AUTHOR_QQ}  ·  免费技术分享，严禁商业倒卖")
        b_txt.setObjectName("bannerText")
        b_txt.setStyleSheet("font-weight:600;")
        b_txt.setWordWrap(True)
        bv.addWidget(b_txt)
        root.addWidget(banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        scroll.setWidget(inner)
        v = QVBoxLayout(inner)
        v.setContentsMargins(2, 2, 6, 2)
        v.setSpacing(10)
        for heading, body in DISCLAIMER_ITEMS:
            card = QFrame()
            card.setObjectName("card")
            cv = QVBoxLayout(card)
            cv.setContentsMargins(14, 12, 14, 12)
            cv.setSpacing(4)
            hl = QLabel(heading)
            hl.setObjectName("sectionLabel")
            bl = QLabel(body)
            bl.setWordWrap(True)
            bl.setStyleSheet("line-height:1.5;")
            cv.addWidget(hl)
            cv.addWidget(bl)
            v.addWidget(card)
        v.addStretch(1)
        root.addWidget(scroll, 1)

        if not self._readonly:
            self.chk_agree = QCheckBox("我已完整阅读并理解上述免责声明，确认本工具仅作个人学习交流且自愿承担一切使用风险")
            self.chk_agree.toggled.connect(self._on_checked)
            root.addWidget(self.chk_agree)

        foot = QHBoxLayout()
        foot.setSpacing(10)
        foot.addStretch(1)
        if self._readonly:
            self.btn_ok = QPushButton("我知道了")
            self.btn_ok.setObjectName("primary")
            self.btn_ok.clicked.connect(self.accept)
            foot.addWidget(self.btn_ok)
        else:
            self.btn_reject = QPushButton("不同意并退出")
            self.btn_reject.clicked.connect(self.reject)
            self.btn_ok = QPushButton("同意并继续使用")
            self.btn_ok.setObjectName("primary")
            self.btn_ok.setEnabled(False)
            self.btn_ok.clicked.connect(self.accept)
            foot.addWidget(self.btn_reject)
            foot.addWidget(self.btn_ok)
        root.addLayout(foot)

    def showEvent(self, e):
        super().showEvent(e)
        try:
            app = QApplication.instance()
            dark = bool(app.property("dark")) if app else False
            winapi.set_dark_titlebar(int(self.winId()), dark)
        except Exception:
            pass
        QTimer.singleShot(0, self._ensure_visible)

    def _ensure_visible(self):
        try:
            hwnd = int(self.winId())
            if hwnd and not winapi.window_visible(hwnd):
                winapi.user32.ShowWindow(hwnd, 5)  # SW_SHOW
            self.raise_()
            self.activateWindow()
        except Exception:
            pass

    def _on_checked(self, checked: bool):
        if not self._readonly:
            self.btn_ok.setEnabled(bool(checked))
