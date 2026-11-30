"""DentalMill ana penceresi."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QEvent, QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QKeyEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractSpinBox, QApplication, QComboBox, QHBoxLayout, QLabel,
                               QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit, QScrollArea,
                               QTabWidget, QTextEdit, QVBoxLayout, QWidget)

from .. import __version__
from ..config import MachineConfig
from ..grbl import Status
from ..grbl_codes import explain
from .controller import DEFAULT_STATE, MachineController
from .widgets.calibration_tab import CalibrationTab
from .widgets.connection import ConnectionBar
from .widgets.console import ConsoleTab
from .widgets.control import JogPanel, MachinePanel, SpindlePanel
from .widgets.dialogs import PauseDialog
from .widgets.dro import DroPanel
from .widgets.job_tab import JobTab
from .widgets.maintenance_tab import MaintenanceTab
from .widgets.settings_tab import SettingsTab
from .widgets.tools_tab import ToolsTab

TITLE = "DentalMill - Dental 5 Eksen CNC"


class MainWindow(QMainWindow):
    def __init__(self, cfg: Optional[MachineConfig] = None, state_path: Path | str = DEFAULT_STATE,
                 settings: Optional[QSettings] = None):
        super().__init__()
        self.setWindowTitle(TITLE)
        self.resize(1500, 920)
        self.cfg = cfg or MachineConfig.load()
        self.settings = settings or QSettings("DentalMill", "DentalMill")
        self.quiet = False  # testlerde mesaj kutularini bastirmak icin
        self.ctl = MachineController(self.cfg, state_path, self)

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)

        top = QHBoxLayout()
        self.conn = ConnectionBar(self.settings)
        brand = QLabel("DentalMill")
        brand.setStyleSheet("font-size:16pt; font-weight:900; color:#2f9bff;")
        top.addWidget(brand)
        top.addSpacing(16)
        top.addWidget(self.conn, 1)
        outer.addLayout(top)

        body = QHBoxLayout()
        outer.addLayout(body, 1)

        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        self.dro = DroPanel()
        self.machine = MachinePanel(self.ctl)
        self.jog = JogPanel(self.ctl)
        self.spindle = SpindlePanel(self.ctl)
        for w in (self.dro, self.machine, self.jog, self.spindle):
            lv.addWidget(w)
        lv.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidget(left)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(580)
        scroll.setMaximumWidth(640)
        body.addWidget(scroll)

        self.tabs = QTabWidget()
        self.job = JobTab(self.ctl, self.settings)
        self.tools = ToolsTab(self.ctl)
        self.calib = CalibrationTab(self.ctl)
        self.settings_tab = SettingsTab(self.ctl)
        self.console = ConsoleTab(self.ctl)
        self.tabs.addTab(self.job, "İş")
        self.tabs.addTab(self.tools, "Takımlar")
        self.tabs.addTab(self.calib, "Kalibrasyon")
        self.tabs.addTab(self.settings_tab, "Ayarlar")
        self.maint = MaintenanceTab(self.ctl)
        self.tabs.addTab(self.maint, "Bakım")
        self.tabs.addTab(self.console, "Konsol")
        body.addWidget(self.tabs, 1)

        self.status_conn = QLabel("Bağlı değil")
        self.status_task = QLabel("")
        self.statusBar().addWidget(self.status_conn)
        self.statusBar().addWidget(self.status_task, 1)
        self.statusBar().addPermanentWidget(QLabel(f"v{__version__}  ·  config: {self.cfg.path}"))

        # sinyaller
        self.ctl.set_demo_speed(self.conn.demo_speed())
        self.conn.demo_speed_changed.connect(self.ctl.set_demo_speed)
        self.conn.connect_requested.connect(self.ctl.connect_board)
        self.conn.disconnect_requested.connect(self._disconnect)
        self.ctl.connected_changed.connect(self._on_connected)
        self.ctl.status_changed.connect(self._on_status)
        self.ctl.busy_changed.connect(self._on_busy)
        self.ctl.task_failed.connect(self._on_task_failed)
        self.ctl.pause_requested.connect(self._on_pause)
        self.ctl.tool_changed.connect(self.dro.set_tool)
        self.ctl.log.connect(self._on_log)
        self.job.job_state_changed.connect(lambda _j: self.update_enabled())

        self._shortcuts()
        self.dro.set_tool(self.ctl.state.tool)
        self.update_enabled()

        # canli 3B simulasyon (DentalMill ile es zamanli)
        from .live import LiveSimServer
        self.live_server = LiveSimServer(self.ctl.live)
        self.job.live_btn.clicked.connect(self.open_live_sim)
        auto = str(self.settings.value("sim/live_auto_open", "true")).lower() == "true"
        self.job.live_auto.setChecked(auto)
        self.job.live_auto.toggled.connect(
            lambda on: self.settings.setValue("sim/live_auto_open", "true" if on else "false"))
        if auto:
            QTimer.singleShot(800, self.open_live_sim)

    def open_live_sim(self) -> None:
        if getattr(self, "live_server", None) and self.live_server.httpd:
            QDesktopServices.openUrl(QUrl(self.live_server.url))

    # -------------------------------------------------------- kisayollar
    def _shortcuts(self) -> None:
        keys = {"Ctrl+Right": ("X", 1), "Ctrl+Left": ("X", -1), "Ctrl+Up": ("Y", 1),
                "Ctrl+Down": ("Y", -1), "Ctrl+PgUp": ("Z", 1), "Ctrl+PgDown": ("Z", -1)}
        for seq, (axis, d) in keys.items():
            sc = QShortcut(QKeySequence(seq), self)
            sc.activated.connect(lambda a=axis, dd=d, q=seq: self._key_jog(a, dd, q))
        QShortcut(QKeySequence("Ctrl+O"), self).activated.connect(self.job.choose_file)
        QShortcut(QKeySequence("Escape"), self).activated.connect(self.ctl.feed_hold)

    def _key_jog(self, axis: str, d: int, seq: str = "") -> None:
        # Yazi alaninda (MDI, ayarlar) Ctrl+ok tuslari metinde gezinsin, makine oynamasin
        w = QApplication.focusWidget()
        if isinstance(w, (QLineEdit, QAbstractSpinBox, QPlainTextEdit, QTextEdit, QComboBox)):
            ks = QKeySequence(seq)[0]
            QApplication.sendEvent(w, QKeyEvent(QEvent.KeyPress, ks.key(), ks.keyboardModifiers()))
            return
        if self.ctl.is_connected and not self.ctl.job_active:
            self.jog.key_jog(axis, d)

    # --------------------------------------------------------- olaylar
    def update_enabled(self) -> None:
        connected = self.ctl.is_connected
        job = self.ctl.job_active or self.job.running
        self.machine.set_enabled_for(connected, job)
        self.jog.setEnabled(connected and not job)
        self.spindle.set_enabled_for(connected, job)
        self.tools.set_enabled_for(connected, job)
        self.calib.set_enabled_for(connected, job)
        self.settings_tab.set_enabled_for(connected, job)
        self.console.set_enabled_for(connected, job)
        self.maint.set_enabled_for(connected, job)
        self.job.update_buttons()

    def _disconnect(self) -> None:
        if self.ctl.job_active:
            if self.quiet or QMessageBox.question(
                    self, "Bağlantı", "İş çalışıyor! Bağlantı kesilirse iş durur. Devam?") != QMessageBox.Yes:
                return
            self.ctl.abort_job()
        self.ctl.disconnect_board()

    def _on_connected(self, ok: bool, desc: str) -> None:
        self.conn.set_connected(ok, desc)
        self.status_conn.setText(desc if ok else "Bağlı değil")
        if not ok:
            self.dro.set_disconnected()
        self.update_enabled()

    def _on_status(self, st: Status) -> None:
        g = self.ctl.grbl
        alarm = g.alarm if g is not None else None
        if st.state.startswith("Alarm") and not alarm:
            alarm = "ALARM"
        if alarm:
            alarm = explain(alarm)
            if "—" not in alarm:
                alarm += "  →  HOME yapın veya Kilit aç ($X)"
        self.dro.update_status(st, alarm)
        if st.mpos:
            self.job.preview.set_tool_position(st.wpos)

    def _on_busy(self, busy: bool, name: str) -> None:
        self.status_task.setText(f"Çalışıyor: {name}" if busy and name else "")
        self.update_enabled()

    def _on_task_failed(self, name: str, err: str) -> None:
        if name.startswith("İş:"):
            return  # is sekmesi kendi mesajini gosterir
        self.last_error = (name, err)
        if not self.quiet:
            QMessageBox.critical(self, name, explain(err.split("\n")[0]))

    def _on_log(self, level: str, text: str) -> None:
        if level in ("warn", "error"):
            self.statusBar().showMessage(text, 8000)

    def _on_pause(self, text: str, code: int) -> None:
        dlg = PauseDialog(text, code, self)
        self.ctl.answer_pause(dlg.exec() == PauseDialog.Accepted)

    def closeEvent(self, ev) -> None:
        if self.ctl.job_active and not self.quiet:
            if QMessageBox.question(self, "Çıkış", "İş çalışıyor! Çıkılırsa iş durdurulur. Çıkılsın mı?") \
                    != QMessageBox.Yes:
                ev.ignore()
                return
        self.ctl.shutdown()
        if getattr(self, "live_server", None):
            self.live_server.stop()
        super().closeEvent(ev)
