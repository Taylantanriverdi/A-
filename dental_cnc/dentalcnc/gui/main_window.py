"""DentalMill ana penceresi."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QEvent, QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QKeyEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractSpinBox, QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QGridLayout,
                               QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
                               QPlainTextEdit, QScrollArea, QSpinBox, QStackedWidget, QTabWidget,
                               QTextEdit, QVBoxLayout, QWidget)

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
from .widgets.primer_dialogs import CountdownDialog
from .widgets.production import ProductionPage
from .widgets.shell import BottomBar, NavBar, TopBar
from .widgets.slots import SlotsPage
from .widgets.settings_tab import SettingsTab
from .widgets.tools_tab import ToolsTab

TITLE = "TMOT · 5 Eksen Dental Freze"


class MainWindow(QMainWindow):
    def __init__(self, cfg: Optional[MachineConfig] = None, state_path: Path | str = DEFAULT_STATE,
                 settings: Optional[QSettings] = None):
        super().__init__()
        self.setWindowTitle(TITLE)
        self.resize(1440, 900)
        self.cfg = cfg or MachineConfig.load()
        self.settings = settings or QSettings("DentalMill", "DentalMill")
        self.quiet = False  # testlerde mesaj kutularini bastirmak icin
        self.ctl = MachineController(self.cfg, state_path, self)

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ---- PrimerMill 2 kabugu: ust serit, sol menu, sayfalar, alt serit
        self.top = TopBar()
        outer.addWidget(self.top)
        mid = QHBoxLayout()
        mid.setContentsMargins(0, 0, 0, 0)
        mid.setSpacing(0)
        self.nav = NavBar()
        mid.addWidget(self.nav)
        self.tabs = QStackedWidget()          # sayfalar (eski adiyla 'tabs')
        mid.addWidget(self.tabs, 1)
        outer.addLayout(mid, 1)
        self.bottom = BottomBar()
        outer.addWidget(self.bottom)

        # ---- bilesenler
        self.conn = ConnectionBar(self.settings)
        self.dro = DroPanel()
        self.machine = MachinePanel(self.ctl)
        self.jog = JogPanel(self.ctl)
        self.spindle = SpindlePanel(self.ctl)
        self.job = JobTab(self.ctl, self.settings)     # is mantigi + rapor (Uretim kullanir)
        self.job.setParent(root)
        self.job.hide()
        self.tools = ToolsTab(self.ctl)
        self.calib = CalibrationTab(self.ctl)
        self.settings_tab = SettingsTab(self.ctl)
        self.console = ConsoleTab(self.ctl)
        self.maint = MaintenanceTab(self.ctl)
        self.production = ProductionPage(self.ctl, self.job, self.settings)
        self.slots = SlotsPage(self.ctl)

        # 0 Uretim
        self.tabs.addWidget(self.production)
        # 1 Takimlar: takim degisimi | magazin ve omur | hareket | is mili ve hava
        tools_page = QTabWidget()
        tools_page.addTab(self.slots, "Takım değişimi")
        tools_page.addTab(self.tools, "Magazin ve frez ömrü")
        move = QWidget()                      # konum + jog ustte, makine komutlari altta
        mg = QGridLayout(move)
        mg.addWidget(self.dro, 0, 0)
        mg.addWidget(self.jog, 1, 0)
        mg.addWidget(self.machine, 2, 0)
        mg.setRowStretch(3, 1)
        tools_page.addTab(move, "Hareket (jog)")
        sp = QWidget()
        spl = QVBoxLayout(sp)
        spl.addWidget(self.spindle)
        spl.addStretch(1)
        tools_page.addTab(sp, "İş mili ve hava")
        self.tools_page = tools_page
        self.tabs.addWidget(self._scroll(tools_page))
        # 2 Kalibrasyon
        self.tabs.addWidget(self.calib)
        # 3 Ayarlar: baglanti + acilis/is akisi + makine ayarlari
        st_page = QScrollArea()
        st_page.setWidgetResizable(True)
        st_body = QWidget()
        sv = QVBoxLayout(st_body)
        cbox = QGroupBox("Bağlantı")
        QVBoxLayout(cbox).addWidget(self.conn)
        sv.addWidget(cbox)
        sv.addWidget(self._startup_box())
        sv.addWidget(self.settings_tab)
        st_page.setWidget(st_body)
        self.tabs.addWidget(st_page)
        # 4 Bakim, 5 Kayitlar
        self.tabs.addWidget(self._scroll(self.maint))
        self.tabs.addWidget(self.console)
        self.nav.page_selected.connect(self.tabs.setCurrentIndex)
        self.nav.power_clicked.connect(self.power_menu)
        self.tabs.currentChanged.connect(self.nav.select)
        self.tabs.setCurrentWidget = self._set_current  # sayfa nesnesi kaydirma icinde de bulunsun
        self.production.go_tools.connect(lambda: self.tabs.setCurrentIndex(1))
        self.production.release_estop.connect(self.release_estop)
        from .widgets.shell import DENIED
        DENIED.denied.connect(lambda why: self.bottom.show_message("warn", why))
        self.bottom.logs_clicked.connect(lambda: self.tabs.setCurrentWidget(self.console))
        self.bottom.release_clicked.connect(self.release_estop)
        self.top.estop_clicked.connect(self.emergency_stop)
        self.top.conn_clicked.connect(self._conn_chip)
        self.status_conn = QLabel("Bağlı değil")       # eski durum cubugu alanlari (uyumluluk)
        self.status_task = QLabel("")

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
        self.job.stock_changed.connect(self.ctl.live.set_stock)

        self._shortcuts()
        self.dro.set_tool(self.ctl.state.tool)
        self.update_enabled()
        self.pill_timer = QTimer(self)
        self.pill_timer.timeout.connect(self._update_pill)
        self.pill_timer.timeout.connect(self._update_power)
        self.pill_timer.start(250)

        # ACIL STOP kalicidir: panel basiliyken kapandiysa kilit surer
        if str(self.settings.value("estop", "false")).lower() == "true":
            self.ctl.estop = True
            self.bottom.release.setVisible(True)
            self.bottom.show_message("error", "ACİL STOP basılıyken kapatılmış: kilit sürüyor")
        elif self.ctl.state.devam:
            # acilis RESET ile baslar: is yuklenmez; yarim is kaydi korunur, dosya secilince devam teklif edilir
            d = self.ctl.state.devam
            self.bottom.show_message("warn", f"Yarım iş kaydı: {Path(d.get('file', '')).name} "
                                             f"(satır {d.get('line')}) · İŞ SEÇ ile açınca devam edebilirsiniz")
        else:
            self.bottom.show_message("info", "TMOT hazır")
        for note in getattr(self.ctl.cfg, "migrations", []):
            self.bottom.show_message("warn", note)
            QTimer.singleShot(1500, lambda n=note: self.ctl.log.emit("warn", n))
        # Esc = ACIL STOP her pencerede. Uygulama geneli Python olay filtresi KULLANILMAZ: her olayda
        # (cizim, zamanlayici) Python'a girmek, arka planda analiz/gonderim calisirken arayuzu
        # saniyelerce kilitliyordu. Qt kisayolu C++ tarafinda eslesir.
        self._esc = QShortcut(QKeySequence(Qt.Key_Escape), self)
        self._esc.setContext(Qt.ApplicationShortcut)
        self._esc.setAutoRepeat(False)
        self._esc.activated.connect(self._esc_pressed)
        self._modal_timer = QTimer(self)          # modal diyalog acikken Esc filtresi (bkz. _arm_modal_esc)
        self._modal_timer.timeout.connect(self._arm_modal_esc)
        self._modal_timer.start(250)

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
        # BASLAT: 3B sayfa açık değilse (veya başka programı izliyorsa) açılır
        self.job.job_state_changed.connect(self._live_on_job)
        if self._flag("conn/auto", True):
            QTimer.singleShot(300, lambda: (not self.ctl.is_connected) and self.conn._clicked())

    def _set_current(self, w: QWidget) -> None:
        for i in range(self.tabs.count()):
            pg = self.tabs.widget(i)
            if pg is w or (isinstance(pg, QScrollArea) and pg.widget() is w):
                self.tabs.setCurrentIndex(i)
                return

    @staticmethod
    def _scroll(w: QWidget) -> QScrollArea:
        """Kucuk ekranda (1024x768) sayfa pencereyi buyutmesin: gerekirse kaydirilir."""
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setWidget(w)
        sa.setFrameShape(QScrollArea.NoFrame)
        return sa

    # --------------------------------------------------- acilis ayarlari
    def _flag(self, key: str, default: bool) -> bool:
        return str(self.settings.value(key, "true" if default else "false")).lower() == "true"

    def _startup_box(self) -> QGroupBox:
        box = QGroupBox("Açılış ve iş akışı")
        g = QGridLayout(box)
        self.opt_auto = QCheckBox("Açılışta karta otomatik bağlan (son bağlantı ayarıyla)")
        self.opt_home = QCheckBox("Her açılışta RESET + HOME yap (geri sayımlı)")
        self.opt_warm = QCheckBox("Açılışta önce tam spindle ısıtma (8 dk), bitince RESET + HOME")
        self.opt_warm.setChecked(self._flag("start/warmup", True))
        self.opt_warm.toggled.connect(lambda on: self.settings.setValue("start/warmup", "true" if on else "false"))
        self.opt_sec = QSpinBox()
        self.opt_sec.setRange(0, 60)
        self.opt_sec.setSuffix(" sn geri sayım (0 = sormadan)")
        self.opt_auto.setChecked(self._flag("conn/auto", True))
        self.opt_home.setChecked(self._flag("start/home", True))
        self.opt_sec.setValue(int(self.settings.value("start/home_sec", 5)))
        self.opt_auto.toggled.connect(lambda on: self.settings.setValue("conn/auto", "true" if on else "false"))
        self.opt_home.toggled.connect(lambda on: self.settings.setValue("start/home", "true" if on else "false"))
        self.opt_sec.valueChanged.connect(lambda v: self.settings.setValue("start/home_sec", v))
        g.addWidget(self.opt_auto, 0, 0, 1, 2)
        g.addWidget(self.opt_home, 1, 0)
        g.addWidget(self.opt_sec, 1, 1)
        g.addWidget(self.job.live_auto, 2, 0, 1, 2)
        self.opt_thick = QDoubleSpinBox()
        self.opt_thick.setRange(8, 30)
        self.opt_thick.setDecimals(1)
        self.opt_thick.setSuffix(" mm")
        self.opt_thick.setValue(float(self.settings.value("blok/kalinlik", 18.0)))
        self.opt_thick.valueChanged.connect(self._thickness_changed)
        g.addWidget(QLabel("Disk kalınlığı (parça simülasyonu, yeni blok):"), 4, 0)
        g.addWidget(self.opt_thick, 4, 1)
        self.opt_kin = QComboBox()
        for key, text in (("auto", "Otomatik (üst/alt yüz örtüşmesine göre)"),
                          ("iso", "A → X, B → Y etrafında (ISO)"), ("legacy", "A → Y, B → X etrafında")):
            self.opt_kin.addItem(text, key)
        self.opt_kin.setCurrentIndex(max(0, self.opt_kin.findData(self.ctl.cfg.kinematics_mode)))
        self.opt_kin.setToolTip("Disk tutucunun eksen düzeni: B=180'de alt yüzün hangi yönde aynalandığı.\n"
                                "Parça simülasyonunda alt ve üst yüz denk gelmiyorsa değiştirin.")
        self.opt_kin.currentIndexChanged.connect(self._kin_changed)
        g.addWidget(QLabel("Disk çevirme (A/B) eksen düzeni:"), 5, 0)
        g.addWidget(self.opt_kin, 5, 1)
        g.addWidget(self.opt_warm, 6, 0, 1, 2)
        esc = QLabel("Klavye: <b>Esc = ACİL STOP</b> (her pencerede) · Ctrl+O iş seç · Ctrl+ok tuşları jog")
        esc.setProperty("role", "muted")
        g.addWidget(esc, 3, 0, 1, 2)
        return box

    def _kin_changed(self, _i: int) -> None:
        self.ctl.cfg.simulation["kinematics"] = self.opt_kin.currentData()
        try:
            self.ctl.cfg.save()
        except OSError as e:
            self.bottom.show_message("error", f"machine.json yazılamadı: {e}")
        if getattr(self.job, "stock", None) is not None and not self.job.running:
            self.job.start_stock()

    def _thickness_changed(self, v: float) -> None:
        self.settings.setValue("blok/kalinlik", v)
        if getattr(self.job, "stock", None) is not None and not self.job.running:
            self.job.start_stock()          # hesaplanmis parca yeni kalinlikla yenilenir

    def _conn_chip(self) -> None:
        if self.ctl.is_connected:
            self.tabs.setCurrentIndex(3)
        else:
            self.conn._clicked()

    def _auto_home(self) -> None:
        """Acilis (programin her ilk acilisi): tam spindle isitma -> dokunulmadan biterse RESET + HOME.
        Isitma kapaliysa dogrudan RESET + HOME. Isitma HOME oncesi oldugu icin eksenler hareket etmez."""
        ctl = self.ctl
        if getattr(self, "_startup_reset_done", False):
            return
        if not ctl.is_connected or ctl.estop or ctl.hw_estop or ctl.job_active or not self._flag("start/home", True):
            return
        self._startup_reset_done = True
        warm = self._flag("start/warmup", True)
        sec = int(self.settings.value("start/home_sec", 5))
        text = ("Açılış: tam spindle ısıtma (8 dk, eksenler hareket etmez), bitince RESET + HOME" if warm
                else "Açılış: RESET + HOME (tüm eksenler)")
        if sec > 0 and not self.quiet:
            if CountdownDialog(sec, text, self).exec() != CountdownDialog.Accepted:
                self.bottom.show_message("warn", "Açılış hazırlığı iptal edildi: işten önce RESET ya da HOME yapın")
                return
        self.job.unload()
        ctl.reset_machine()               # kilit acilir (HOME oncesi alarm kilidi), yuklu is bos
        if warm:
            self.start_warmup()
        else:
            ctl.home()                    # RESET bitene kadar kuyrukta bekler
            self.bottom.show_message("info", "Açılış: RESET + HOME")

    # ------------------------------------------------------------- acilis isitmasi
    WARM_NAME = "Açılış ısıtması (tam)"

    def start_warmup(self) -> None:
        from .widgets.maintenance_tab import WARMUPS, warmup_ops
        steps = WARMUPS["full"][1]
        self._warm = {"steps": steps, "total": sum(sec for _, sec in steps), "t0": None, "stopped": False}
        self.ctl.run_ops(self.WARM_NAME, lambda: warmup_ops(self.ctl, "full", move_z=False))
        self.production.set_warming(True)
        if not hasattr(self, "_warm_timer"):
            self._warm_timer = QTimer(self)
            self._warm_timer.timeout.connect(self._warm_tick)
            self.ctl.worker.task_started.connect(self._warm_started)
            self.ctl.task_done.connect(self._warm_done)
            self.production.warm_stop.clicked.connect(self.stop_warmup)
        self._warm_timer.start(500)
        self.bottom.show_message("info", "Açılış: tam spindle ısıtma başladı (ekrandan durdurabilirsiniz)")

    def _warm_started(self, name: str) -> None:
        if name == self.WARM_NAME and getattr(self, "_warm", None):
            import time as _t
            self._warm["t0"] = _t.monotonic()

    def _warm_tick(self) -> None:
        import time as _t
        w = getattr(self, "_warm", None)
        if not w:
            return
        if w["t0"] is None:
            self.production._on_busy("Spindle ısıtma", 0, "başlıyor")
            return
        el = _t.monotonic() - w["t0"]
        acc, stage, rpm = 0.0, len(w["steps"]), w["steps"][-1][0]
        for i, (r, sec) in enumerate(w["steps"]):
            if el < acc + sec:
                stage, rpm = i + 1, r
                break
            acc += sec
        left = max(0, int(w["total"] - el))
        pct = int(min(99, 100 * el / w["total"]))
        self.production._on_busy("Spindle ısıtma", pct,
                                 f"aşama {stage}/{len(w['steps'])} · {rpm:,} dev/dk · kalan {left // 60}:{left % 60:02d}"
                                 .replace(",", "."))

    def stop_warmup(self) -> None:
        w = getattr(self, "_warm", None)
        if not w:
            return
        w["stopped"] = True
        self.ctl.stop_motion()            # spindle durur (yavaslayip reset)
        self.ctl.log.emit("warn", "Spindle ısıtma operatör tarafından durduruldu")

    def _warm_done(self, name: str, ok: bool, err: str) -> None:
        w = getattr(self, "_warm", None)
        if name != self.WARM_NAME or not w:
            return
        self._warm = None
        self._warm_timer.stop()
        self.production.set_warming(False)
        self.production._on_busy("Spindle ısıtma", None, "")
        if ok and not w["stopped"]:
            self.ctl.log.emit("ok", "Spindle ısıtma tamamlandı: RESET + HOME, sonra beklemede")
            self.job.unload()
            self.ctl.reset_machine()
            self.ctl.home()               # RESET bitene kadar kuyrukta bekler
        elif not w["stopped"]:
            self.ctl.log.emit("warn", f"Spindle ısıtma tamamlanmadı ({err[:80]}): işten önce HOME yapın")

    # --------------------------------------------------------- ACIL STOP
    def emergency_stop(self) -> None:
        self.ctl.emergency_stop()
        self.settings.setValue("estop", "true")
        self.bottom.release.setVisible(True)
        if self.job.running:
            self.job.stop()

    def release_estop(self) -> None:
        if not self.quiet and QMessageBox.question(
                self, "ACİL STOP", "ACİL STOP kilidi kaldırılsın mı?\n"
                "Makine kendiliğinden hareket etmez. Konum kaybolduysa HOME yapın.") != QMessageBox.Yes:
            return
        self.ctl.release_estop()
        self.settings.setValue("estop", "false")
        self.bottom.release.setVisible(False)

    def _esc_pressed(self) -> None:
        # Esc her pencerede (diyaloglar dahil) ACIL STOP'tur (PrimerMill 2 ile ayni)
        import time as _t
        now = _t.monotonic()
        if self.isVisible() and now - getattr(self, "_esc_t", 0.0) > 0.3:   # iki kisayol ayni tusa
            self._esc_t = now
            QTimer.singleShot(0, self.emergency_stop)

    def _arm_modal_esc(self) -> None:
        """Modal diyalog acikken (yalniz o sure) uygulama geneli Esc filtresi takilir; diyalog kapaninca
        kaldirilir. Boylece diyaloglarda da Esc = ACIL STOP olur, normal calismada filtre yuku olmaz."""
        app = QApplication.instance()
        want = QApplication.activeModalWidget() is not None
        if want and not getattr(self, "_esc_filter_on", False):
            app.installEventFilter(self)
            self._esc_filter_on = True
        elif not want and getattr(self, "_esc_filter_on", False):
            app.removeEventFilter(self)
            self._esc_filter_on = False

    def eventFilter(self, obj, ev) -> bool:  # noqa: N802 - Qt adlandirmasi
        if ev.type() == QEvent.KeyPress and ev.key() == Qt.Key_Escape and not ev.isAutoRepeat():
            self._esc_pressed()
        return False

    def _update_pill(self) -> None:
        ctl = self.ctl
        st = ctl.status.state
        if ctl.estop:
            key, det = "estop", ""
        elif ctl.hw_estop:
            key, det = "estop", "BUTON"
        elif not ctl.is_connected:
            key, det = "off", ""
        elif st.startswith("Alarm"):
            key, det = "alarm", st.partition(":")[2]
        elif st.startswith("Hold") or self.job.paused:
            key, det = "hold", ""
        elif st.startswith("Door"):
            key, det = "door", ""
        elif st.startswith("Home"):
            key, det = "home", ""
        elif st.startswith(("Run", "Jog")) or self.job.running or ctl.worker.busy:
            key, det = "run", ""
        elif ctl.homed:
            key, det = "ready", ""
        else:
            key, det = "prep", ""
        if getattr(self.top, "state_key", None) != key:
            self.top.set_state(key, det)

    def _live_on_job(self, running: bool) -> None:
        if running and self.job.live_auto.isChecked() and getattr(self, "live_server", None) \
                and self.live_server.httpd and not self.live_server.has_viewer():
            self.open_live_sim()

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
        self.top.set_connection(desc if ok else "")
        if not ok:
            self.dro.set_disconnected()
        else:
            self.bottom.show_message("ok", f"Bağlandı: {desc}")
            QTimer.singleShot(1200, self._auto_home)
        self.update_enabled()

    def _on_status(self, st: Status) -> None:
        g = self.ctl.grbl
        alarm = g.alarm if g is not None else None
        if st.state.startswith("Alarm") and not alarm:
            alarm = "ALARM"
        if alarm:
            alarm = explain(alarm)
            if "—" not in alarm:
                alarm += "  →  Üretim › RESET, gerekirse HOME"
        self.dro.update_status(st, alarm)
        if st.mpos:
            self.job.preview.set_tool_position(st.wpos)

    def _on_busy(self, busy: bool, name: str) -> None:
        self.status_task.setText(f"Çalışıyor: {name}" if busy and name else "")
        if busy and name:
            self.bottom.show_message("info", f"Çalışıyor: {name}")
        self.update_enabled()

    def _on_task_failed(self, name: str, err: str) -> None:
        if name.startswith("İş:"):
            return  # is sekmesi kendi mesajini gosterir
        self.last_error = (name, err)
        if not self.quiet:
            QMessageBox.critical(self, name, explain(err.split("\n")[0]))

    def _on_log(self, level: str, text: str) -> None:
        self.bottom.show_message(level, text)

    def _on_pause(self, text: str, code: int) -> None:
        dlg = PauseDialog(text, code, self)
        self.ctl.answer_pause(dlg.exec() == PauseDialog.Accepted)

    def power_menu(self) -> None:
        """Sol menü › Kapat (PrimerMill 2 sistem.kapat): programı / bilgisayarı kapat, yeniden başlat."""
        if self.ctl.job_active or self.ctl.worker.busy or self.ctl.is_moving():
            self.bottom.show_message("warn", "Kapat: iş / işlem sürerken kapatılamaz")
            return
        box = QMessageBox(self)
        box.setWindowTitle("Kapat")
        box.setText("Ne yapılsın?")
        b_app = box.addButton("PROGRAMI KAPAT", QMessageBox.AcceptRole)
        b_pc = box.addButton("BİLGİSAYARI KAPAT", QMessageBox.DestructiveRole)
        b_re = box.addButton("YENİDEN BAŞLAT", QMessageBox.DestructiveRole)
        cancel = box.addButton("VAZGEÇ", QMessageBox.RejectRole)
        box.setDefaultButton(cancel)
        box.exec()
        c = box.clickedButton()
        if c in (None, cancel):
            return
        demo = self.ctl.is_connected and "demo" in (self.ctl.live.snapshot().get("conn") or "").lower()
        if c in (b_pc, b_re) and sys.platform == "win32" and not demo:
            import subprocess
            subprocess.Popen(["shutdown", "/s" if c is b_pc else "/r", "/t", "5"])
        elif c in (b_pc, b_re):
            self.bottom.show_message("info", "Bilgisayar kapatılmadı (demo / Windows değil); program kapanıyor")
        self.close()

    def _update_power(self) -> None:
        busy = self.ctl.job_active or self.ctl.worker.busy or self.ctl.is_moving()
        self.nav.power.set_state(not busy, "iş / işlem sürüyor")

    def closeEvent(self, ev) -> None:
        if self.ctl.job_active and not self.quiet:
            if QMessageBox.question(self, "Çıkış", "İş çalışıyor! Çıkılırsa iş durdurulur. Çıkılsın mı?") \
                    != QMessageBox.Yes:
                ev.ignore()
                return
        if getattr(self, "_esc_filter_on", False):
            QApplication.instance().removeEventFilter(self)
            self._esc_filter_on = False
        self.ctl.shutdown()
        if getattr(self, "live_server", None):
            self.live_server.stop()
        super().closeEvent(ev)
