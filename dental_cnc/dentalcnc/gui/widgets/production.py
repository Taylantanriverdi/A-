"""Üretim (ana ekran): İş, Takım, Simülasyon, Konum kartları ve büyük işlem düğmeleri."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import QSettings, Qt, QTimer, Signal
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QLabel, QMessageBox, QProgressBar,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from ...config import AXES
from ..theme import ERR, GOLD, MUTED, OK, RUN, TEXT, WARN
from .job_tab import JobTab, hms
from .primer_dialogs import BlokDialog, DevamDialog
from .shell import BigButton, Card


def _lab(text: str = "", size: float = 10.5, color: str = TEXT, bold: bool = False, mono: bool = False) -> QLabel:
    l = QLabel(text)
    fam = "font-family:Consolas,'DejaVu Sans Mono',monospace;" if mono else ""
    l.setStyleSheet(f"font-size:{size}pt; color:{color}; {'font-weight:800;' if bold else ''}{fam}")
    return l


class ProductionPage(QWidget):
    go_tools = Signal()
    release_estop = Signal()          # KİLİDİ KALDIR (ana pencere onay ister)

    def __init__(self, ctl, job: JobTab, settings: QSettings, parent=None):
        super().__init__(parent)
        self.ctl, self.job, self.settings = ctl, job, settings
        self.confirm: Callable[[QWidget, str, str], bool] = \
            lambda p, t, x: QMessageBox.question(p, t, x) == QMessageBox.Yes
        self.show_machine = str(settings.value("ui/koordinat", "is")) == "makine"
        g = QGridLayout(self)
        g.setContentsMargins(10, 8, 10, 6)
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(8)
        from .prod_ui import FitLabel, ToolSequence

        # ================= SOL: İŞ paneli (dosya, ilerleme, kalan süre, takım sırası)
        ic = Card("İş", "▣")
        self.line_head = _lab("", 10, MUTED, True)
        self.line_head.setMinimumWidth(96)
        self.line_head.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        ic.head.addWidget(self.line_head)
        ic.head.addSpacing(10)
        self.warm_stop = QPushButton("■  ISITMAYI DURDUR")
        self.warm_stop.setCursor(Qt.PointingHandCursor)
        self.warm_stop.setStyleSheet(f"QPushButton{{background:{ERR}; color:white; font-weight:800; border-radius:8px;"
                                     f"padding:4px 10px; min-height:22px;}}")
        self.warm_stop.setVisible(False)
        ic.head.addWidget(self.warm_stop)
        self.b_live = QPushButton("◉ CANLI 3B")
        self.b_file3d = QPushButton("▦ DOSYA 3B")
        ic.head.setSpacing(6)
        for b, fn in ((self.b_live, lambda: self.job.live_btn.click()), (self.b_file3d, lambda: self.job.open_simulation())):
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(f"QPushButton{{color:{TEXT}; font-weight:700; background:#1F242D; border:1px solid #323946;"
                            f"border-radius:8px; padding:4px 6px; min-height:22px;}}"
                            f"QPushButton:disabled{{color:#4b5260; border-color:#232833;}}")
            b.clicked.connect(fn)
            ic.head.addWidget(b)
        self.file = FitLabel("Makine hazır · bir iş seçin", TEXT, max_pt=20, min_pt=10, mono=False,
                             align=Qt.AlignLeft | Qt.AlignVCenter, min_h=30)
        ic.v.addWidget(self.file)
        # kalan süre (büyük) + yüzde
        hero = QHBoxLayout()
        hero.setSpacing(12)
        kl = QVBoxLayout()
        kl.setSpacing(0)
        kl.addWidget(_lab("KALAN", 9, MUTED, True))
        self.t_left = FitLabel("—", RUN, max_pt=72, min_pt=18, align=Qt.AlignLeft | Qt.AlignVCenter, min_h=44)
        kl.addWidget(self.t_left, 1)
        hero.addLayout(kl, 3)
        pl = QVBoxLayout()
        pl.setSpacing(0)
        pl.addWidget(_lab("İLERLEME", 9, MUTED, True), 0, Qt.AlignRight)
        self.pct = FitLabel("", TEXT, max_pt=52, min_pt=14, min_h=44)
        pl.addWidget(self.pct, 1)
        hero.addLayout(pl, 2)
        herow = QWidget()
        herow.setLayout(hero)
        hero.setContentsMargins(0, 0, 0, 0)
        herow.setMinimumHeight(58)
        herow.setMaximumHeight(150)
        ic.v.addWidget(herow, 2)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(14)
        ic.v.addWidget(self.bar)
        # geçen / bitiş / satır
        stats = QGridLayout()
        stats.setHorizontalSpacing(18)
        stats.setVerticalSpacing(0)
        self.t_el = FitLabel("—", TEXT, max_pt=17, min_pt=9, align=Qt.AlignLeft | Qt.AlignVCenter, min_h=26)
        self.t_end = FitLabel("—", TEXT, max_pt=17, min_pt=9, align=Qt.AlignLeft | Qt.AlignVCenter, min_h=26)
        self.t_line = FitLabel("—", TEXT, max_pt=15, min_pt=8, align=Qt.AlignRight | Qt.AlignVCenter, min_h=26)
        for c, (h, w) in enumerate((("GEÇEN", self.t_el), ("BİTİŞ", self.t_end), ("SATIR", self.t_line))):
            stats.addWidget(_lab(h, 9, MUTED, True), 0, c, Qt.AlignRight if c == 2 else Qt.AlignLeft)
            stats.addWidget(w, 1, c)
        stats.setColumnStretch(0, 2)
        stats.setColumnStretch(1, 2)
        stats.setColumnStretch(2, 3)
        ic.v.addLayout(stats)
        self.seq = ToolSequence()
        ic.v.addWidget(self.seq)
        self.status = _lab("", 10.5, MUTED)
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(20)
        ic.v.addWidget(self.status)
        # son olaylar: kalan alani doldurur (kucuk ekranda kucülür)
        self.ev_head = _lab("SON OLAYLAR", 9, MUTED, True)
        self.events = QLabel()
        self.events.setTextFormat(Qt.RichText)
        self.events.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.events.setWordWrap(True)
        self.events.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.events.setStyleSheet("background:#0F1217; border:1px solid #232833; border-radius:8px; padding:6px 10px;"
                                  "font-size:10pt;")
        ic.v.addSpacing(4)
        ic.v.addWidget(self.ev_head)
        ic.v.addWidget(self.events, 3)
        self._events = []
        ctl.log.connect(self._on_event)
        g.addWidget(ic, 0, 0, 2, 1)

        # arka plan işlemleri (analiz / parça / 3B) İŞ panelinin çubuğunda ve durum satırında görünür
        self.busy_job = None            # (başlık, yüzde, aşama, t0, son ilerleme zamanı)
        self.job.analyze_started.connect(lambda: self._on_busy("Analiz", 0, "dosya okunuyor"))
        self.job.analyze_progress.connect(lambda p, st: self._on_busy("Analiz", p, st))
        self.job.analyze_finished.connect(lambda ok: self._on_busy("Analiz", None, ""))
        self.job.stock_progress.connect(lambda p: self._on_busy("Parça hesaplanıyor", p, ""))
        self.job.sim_progress.connect(lambda p: self._on_busy("3B sayfa hazırlanıyor", p, ""))

        # ================= SAĞ ÜST: TAKIM
        tc = Card("Takım", "⫯")
        self.tool_mode = _lab("", 9, GOLD, True)
        tc.head.addWidget(self.tool_mode)
        trow = QHBoxLayout()
        trow.setSpacing(12)
        self.tool_big = FitLabel("—", TEXT, max_pt=40, min_pt=16, align=Qt.AlignCenter, min_h=50)
        self.tool_big.setFixedWidth(110)
        self.tool_big.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)   # Ignored ile duzen genislik vermiyor
        trow.addWidget(self.tool_big)
        tcol = QVBoxLayout()
        tcol.setSpacing(3)
        self.tool_name = _lab("", 11.5, TEXT, True)
        self.tool_info = _lab("", 9.5, MUTED)
        self.tool_life = QProgressBar()
        self.tool_life.setRange(0, 100)
        self.tool_life.setTextVisible(False)
        self.tool_life.setFixedHeight(6)
        tcol.addStretch(1)
        tcol.addWidget(self.tool_name)
        tcol.addWidget(self.tool_life)
        tcol.addWidget(self.tool_info)
        tcol.addStretch(1)
        trow.addLayout(tcol, 1)
        tc.v.addLayout(trow, 1)
        g.addWidget(tc, 0, 1)

        # ================= SAĞ ALT: KONUM listesi + ilerleme oranı
        kc = Card("Konum", "⌖")
        self.coord_is = QPushButton("İŞ")
        self.coord_mak = QPushButton("MAKİNE")
        for b in (self.coord_is, self.coord_mak):
            b.setCheckable(True)
            b.setMinimumHeight(28)
            b.setMinimumWidth(62)
            b.setStyleSheet("padding:2px 8px;")
        self.coord_is.clicked.connect(lambda: self._coord(False))
        self.coord_mak.clicked.connect(lambda: self._coord(True))
        kc.head.addWidget(self.coord_is)
        kc.head.addWidget(self.coord_mak)
        kg = QGridLayout()
        kg.setHorizontalSpacing(10)
        kg.setVerticalSpacing(2)
        self.ax = {}
        for i, a in enumerate(AXES):
            name = _lab(a, 15, GOLD, True)
            big = FitLabel("—", TEXT, max_pt=30, min_pt=11, min_h=30)
            small = _lab("", 9, MUTED, False, True)
            small.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            small.setMinimumWidth(96)
            kg.addWidget(name, i, 0)
            kg.addWidget(big, i, 1)
            kg.addWidget(small, i, 2)
            kg.setRowStretch(i, 1)
            self.ax[a] = (big, small)
        kg.setColumnStretch(1, 1)
        kc.v.addLayout(kg, 1)
        ov = QHBoxLayout()
        ov.addWidget(_lab("⌁ İlerleme oranı", 9.5, MUTED, True))
        ov.addStretch(1)
        self.ov_minus = QPushButton("−")
        self.ov_lbl = _lab("%100", 16, TEXT, True, True)
        self.ov_lbl.setAlignment(Qt.AlignCenter)
        self.ov_lbl.setMinimumWidth(70)
        self.ov_plus = QPushButton("+")
        for b in (self.ov_minus, self.ov_plus):
            b.setFixedSize(44, 34)
            b.setStyleSheet("font-size:16pt; font-weight:800; padding:0;")
        self.ov_minus.clicked.connect(lambda: self.override(-10))
        self.ov_plus.clicked.connect(lambda: self.override(10))
        self.ov_lbl.setCursor(Qt.PointingHandCursor)
        self.ov_lbl.setToolTip("Dokunun: %100")
        self.ov_lbl.mouseReleaseEvent = lambda _e: self.override(0)
        ov.addWidget(self.ov_minus)
        ov.addWidget(self.ov_lbl)
        ov.addWidget(self.ov_plus)
        kc.v.addLayout(ov)
        g.addWidget(kc, 1, 1)
        self._coord(self.show_machine)

        # ---------------- büyük işlem düğmeleri
        row = QHBoxLayout()
        row.setSpacing(10)
        self.b_sec = BigButton("İŞ SEÇ", "🗀")
        self.b_start = BigButton("BAŞLAT", "▶", "ok")
        self.b_pause = BigButton("DURAKLAT", "❚❚", "warn")
        self.b_stop = BigButton("DURDUR", "■", "danger")
        self.b_tool = BigButton("TAKIM", "⇄")
        self.b_clean = BigButton("TEMİZLİK", "✦")
        for b in (self.b_sec, self.b_start, self.b_pause, self.b_stop, self.b_tool, self.b_clean):
            b.setMinimumHeight(62)
            row.addWidget(b)
        g.addLayout(row, 2, 0, 1, 2)

        # ---------------- bakım şeridi (PrimerMill 2: HOME, PARK, RESET/KİLİDİ KALDIR, YENİ BLOK ...)
        from .shell import StripButton
        row2 = QHBoxLayout()
        self.s_home = StripButton("⌂  HOME")
        self.s_park = StripButton("⏏  PARK")
        self.s_alarm = StripButton("RESET")
        self.s_blok = StripButton("◎  YENİ BLOK")
        self.s_blok.setStyleSheet(f"QPushButton{{border:2px solid {GOLD}; color:{GOLD}; font-weight:800;}}"
                                  "QPushButton:disabled{border:1px solid #2a2f38; color:#5b6372;}")
        self.s_resume = StripButton("↻  KALDIĞI YERDEN…")
        self.s_report = StripButton("ANALİZ RAPORU")
        self.s_stl = StripButton("PARÇA STL")
        for b in (self.s_home, self.s_park, self.s_alarm, self.s_blok, self.s_resume, self.s_report, self.s_stl):
            b.setMinimumHeight(36)
            b.setMinimumWidth(60)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.setStyleSheet(b.styleSheet() or "font-weight:700;")
            row2.addWidget(b)
        self.blok_lbl = _lab("", 10, OK, True)
        self.blok_lbl.setMinimumWidth(10)
        row2.addWidget(self.blok_lbl)
        g.addLayout(row2, 3, 0, 1, 2)
        g.setRowStretch(0, 2)
        g.setRowStretch(1, 5)
        g.setColumnStretch(0, 11)
        g.setColumnStretch(1, 9)

        # ---------------- bağlantılar
        self.b_sec.clicked.connect(self.pick_job)
        self.b_start.clicked.connect(self.start_or_resume)
        self.b_pause.clicked.connect(lambda: (not self.job.paused) and self.job.toggle_pause())
        self.b_stop.clicked.connect(self.stop)
        self.b_tool.clicked.connect(self.pick_tool)
        self.b_clean.clicked.connect(self.clean)
        self.s_home.clicked.connect(self.home)
        self.s_park.clicked.connect(self.park)
        self.s_alarm.clicked.connect(self.reset)
        self.s_blok.clicked.connect(self.new_block)
        self.s_resume.clicked.connect(self.resume_from)
        self.s_report.clicked.connect(self.show_report)
        self.s_stl.clicked.connect(lambda: self.job.export_stl())
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(250)
        self.refresh()

    def set_warming(self, on: bool) -> None:
        """Isitma suruyor: ISITMAYI DURDUR gorunur, 3B dugmeleri gizlenir (ayni anda: baslik genislemesin)."""
        self.b_live.setVisible(not on)
        self.b_file3d.setVisible(not on)
        self.warm_stop.setVisible(on)

    EV_COL = {"error": ERR, "warn": WARN, "ok": OK, "info": "#C9CDD4"}

    def _on_event(self, level: str, text: str) -> None:
        import html
        self._events.insert(0, (time.strftime("%H:%M:%S"), level, text))
        del self._events[30:]
        rows = [f"<span style='color:#6B7280'>{t}</span>&nbsp;&nbsp;<span style='color:{self.EV_COL.get(l, TEXT)}'>"
                f"{html.escape(x)}</span>" for t, l, x in self._events[:14]]
        self.events.setText("<br>".join(rows))

    def _on_busy(self, title: str, pct, stage: str) -> None:
        """Arka plan işlemi ilerlemesi; pct None = bitti."""
        now = time.monotonic()
        b = self.busy_job
        if pct is None:
            if b and b[0] == title:
                self.busy_job = None
            return
        if b is None or b[0] != title:
            b = (title, 0, "", now, now)
        moved = pct != b[1] or (stage and stage != b[2])
        self.busy_job = (title, int(pct), stage or b[2], b[3], now if moved else b[4])

    SPIN = "◐◓◑◒"

    def _busy_text(self) -> str:
        """'Analiz %59 · satır … · 0:06 ◐' - dönen işaret arayüzün donmadığını gösterir."""
        title, pct, stage, t0, t_last = self.busy_job
        now = time.monotonic()
        el = int(now - t0)
        spin = self.SPIN[int(now * 4) % 4]
        parts = [f"<b style='color:{GOLD}'>{spin} {title} %{pct}</b>"]
        if stage:
            parts.append(stage)
        if "kalan" not in (stage or ""):
            parts.append(f"{el // 60}:{el % 60:02d}")
        if pct >= 3 and el > 2 and "kalan" not in (stage or ""):
            left = int(el * (100 - pct) / pct)
            parts.append(f"kalan ~{left // 60}:{left % 60:02d}")
        if now - t_last > 15:
            parts.append(f"<span style='color:{WARN}'>{int(now - t_last)} sn ilerleme yok, bekleyin</span>")
        return "  ·  ".join(parts)

    def _coord(self, machine: bool) -> None:
        self.show_machine = machine
        self.coord_is.setChecked(not machine)
        self.coord_mak.setChecked(machine)
        self.settings.setValue("ui/koordinat", "makine" if machine else "is")

    def override(self, step: int) -> None:
        """İlerleme oranı: −/+ %10 (PrimerMill: %30–%150), dokununca %100; %120 üstü bir kez onay."""
        if not self.ctl.is_connected:
            return
        cur = self.ctl.status.feed_ov or 100
        pend = getattr(self, "_ov_pend", None)          # hızlı art arda basış: rapor gelmeden önceki hedef
        if pend and time.monotonic() - pend[1] < 1.0:
            cur = pend[0]
        if step and not 30 <= cur + step <= 150:
            self.ctl.log.emit("warn", f"İlerleme oranı %30–%150 arasında olmalı (şu an %{cur})")
            return
        if step > 0 and cur + step > 120 and not getattr(self, "_ov_ok", False):
            if not self.confirm(self, "İlerleme oranı", f"İlerleme %{cur + step} olacak (%120 üstü). "
                                "Frez kırılabilir. Emin misiniz?"):
                return
            self._ov_ok = True
        if step <= 0 and cur + step <= 120:
            self._ov_ok = False
        self._ov_pend = (cur + step if step else 100, time.monotonic())
        self.ctl.feed_override(step)

    def home(self) -> None:
        if self.ctl.is_moving() or self.ctl.worker.busy:
            self.ctl.log.emit("warn", "HOME: makine hareket ediyor, önce DURDUR")
            return
        if self.confirm(self, "HOME", "Tüm eksenler referansa gidecek (önce Z, sonra X Y, sonra A B).\n"
                        "Çalışma alanı boş, kapak kapalı mı?"):
            self.ctl.home()

    def clean(self) -> None:
        if self.confirm(self, "TEMİZLİK", "Z en üste çıkacak, kol yatay konuma gelecek (disk temizliği).\n"
                        "Devam edilsin mi?"):
            self.ctl.clean()

    def park(self) -> None:
        if self.confirm(self, "PARK", "Z en üste çıkacak, makine park konumuna (G30) gidecek.\n"
                        "Devam edilsin mi?"):
            self.ctl.park()

    def reset(self) -> None:
        """RESET: süren iş/işlem kesilir, yüklü iş kaldırılır (İŞ paneli boş), kart sıfırlanır,
        ardından HOME yapılır. ACİL STOP basılıyken KİLİDİ KALDIR."""
        if self.ctl.estop:
            self.release_estop.emit()
            return
        if not self.confirm(self, "RESET", "Süren iş/işlem kesilecek, yüklü iş ekrandan kaldırılacak,\n"
                            "kart sıfırlanıp makine HOME konumuna gidecek.\n"
                            "Çalışma alanı boş, kapak kapalı mı?"):
            return
        self.job.unload()
        self.ctl.reset_machine()
        self.ctl.home()               # RESET bitene kadar kuyrukta bekler (worker.gate)

    def stop(self) -> None:
        """DURDUR: iş varsa onaylı durdurur (kaldığı yer kaydedilir); iş yoksa süren işlemi
        (HOME, takım değişimi, park ...) hemen keser."""
        if self.job.running:
            if self.confirm(self, "DURDUR", "İş durdurulacak. Kaldığı yer kaydedilir; KALDIĞI YERDEN ile "
                            "devam edebilirsiniz.\nDurdurulsun mu?"):
                self.job.stop()
            return
        self.ctl.stop_motion()

    def pick_tool(self) -> None:
        """TAKIM: T1–T6 / BOŞALT (T0) seçimi ve takım değişimi (PrimerMill 2 Diyalog.TakimSec)."""
        from .primer_dialogs import ToolPickDialog
        st, auto = self.ctl.state, not self.ctl.cfg.manual_tool_change
        names = {t: st.tool_info(t)["name"] for t in range(1, 7)}
        absent = {t for t in range(1, 7) if auto and not st.tool_info(t)["present"]}
        dlg = ToolPickDialog(st.tool, names, absent, self)
        r = dlg.exec()
        if r == 2:
            self.go_tools.emit()
            return
        if r != ToolPickDialog.Accepted or dlg.choice is None:
            return
        self.change_tool(dlg.choice)

    def change_tool(self, t: int) -> None:
        cur = self.ctl.state.tool
        if t == 0:
            if not self.confirm(self, "Frezi bırak", f"T{cur} yuvasına bırakılacak (T0 M6).\n"
                                "Yuvası boş mu, kompresör açık mı?"):
                return
            self.ctl.run_lines("Frezi bırak (T0)", ["T0 M6"])
        else:
            if not self.confirm(self, "Takım değiştir", f"T{cur} → T{t} takım değişimi yapılacak.\n"
                                "Kompresör açık mı?"):
                return
            self.ctl.run_lines(f"Takım değiştir T{cur} → T{t}", [f"T{t} M6"])

    def pick_job(self) -> None:
        """İŞ SEÇ: dokunmatik liste (iş klasörleri), GÖZAT… ile Windows dosya seçici."""
        from .primer_dialogs import JobPickDialog
        base = Path(self.ctl.cfg.path).parent if self.ctl.cfg.path else Path.home()
        folders = [base / "isler", self.settings.value("job/dir", "")]
        if self.job.path:
            folders.append(self.job.path.parent)
        dlg = JobPickDialog([Path(f) for f in folders if f], self, recent=self.job.recent_jobs())
        if dlg.exec() != JobPickDialog.Accepted:
            return
        if dlg.browse:
            self.job.choose_file()
        elif dlg.path:
            self.settings.setValue("job/dir", str(dlg.path.parent))
            self.job.load_file(dlg.path)

    def resume_from(self) -> None:
        """KALDIĞI YERDEN: bu işin yarım kaydı varsa BAŞLAT ile aynı Devam penceresi, yoksa satır seçimi."""
        d = self.ctl.state.devam
        if d and self.job.path and Path(d.get("file", "")) == Path(self.job.path) and int(d.get("line", 0)) > 1:
            self.start_or_resume()
        else:
            self.job.resume_dialog()

    def start_or_resume(self) -> None:
        job = self.job
        if job.running and job.paused:
            job.toggle_pause()
            return
        d = self.ctl.state.devam
        if d and job.path and Path(d.get("file", "")) == Path(job.path) and int(d.get("line", 0)) > 1:
            from ...resume import resume_points
            line = int(d["line"])
            with open(job.path, encoding="latin-1", newline=None) as fh:
                lines = fh.read().splitlines()
            pts = [p for p in resume_points(lines) if p[0] <= line]
            dlg = DevamDialog(job.path.name, line, pts[-1] if pts else None, d.get("time", ""), self)
            if dlg.exec() != DevamDialog.Accepted or dlg.choice is None:
                return
            job.start(confirm=True, start_line=dlg.choice)
            return
        job.start(confirm=True)

    def show_report(self) -> None:
        from PySide6.QtWidgets import QDialog, QTextEdit
        dlg = QDialog(self)
        dlg.setWindowTitle("Analiz raporu")
        dlg.resize(640, 560)
        v = QVBoxLayout(dlg)
        t = QTextEdit()
        t.setReadOnly(True)
        t.setHtml(self.job.report_view.toHtml())
        v.addWidget(t)
        dlg.exec()

    def new_block(self) -> None:
        from ... import blok
        base = Path(self.ctl.cfg.path).parent if self.ctl.cfg.path else Path.home()
        kayit = base / "bloklar.csv"
        dlg = BlokDialog(str(blok.sonraki_no(kayit)), self.job.path is not None,
                         str(self.settings.value("blok/taraf", "9")),
                         float(self.settings.value("blok/kalinlik", 18.0)), self)
        if dlg.exec() != BlokDialog.Accepted:
            return
        v = dlg.values()
        if not v["metin"]:
            QMessageBox.warning(self, "Yeni blok", "İsim boş (yalnız harf, rakam, - . / kullanılabilir).")
            return
        self.settings.setValue("blok/taraf", v["konum"])
        self.settings.setValue("blok/kalinlik", v["kalinlik"])
        kw = dict(takim=v["takim"], konum=v["konum"], derin=v["derin"])
        isler = base / "isler"
        isler.mkdir(parents=True, exist_ok=True)
        if dlg.action == "birlesik":
            hedef = blok.birlesik_uret(self.job.path, v["metin"], v["kalinlik"], isler, **kw)
        else:
            hedef = isler / f"PM_blok_{v['metin'].replace('/', '-')}.nc"
            hedef.write_text("\n".join(blok.sadece_isim_nc(v["metin"], v["kalinlik"], **kw)) + "\n",
                             encoding="latin-1")
        blok.kaydet(kayit, v["metin"], str(self.job.path or ""), v["kalinlik"])
        self.blok_lbl.setText(f"Blok {v['metin']} ✓ hazır")
        self.ctl.log.emit("info", f"Yeni blok {v['metin']}: {hedef.name}")
        self.job.autostart = True
        self.job.load_file(hedef)

    # ------------------------------------------------------------ yenile
    def refresh(self) -> None:
        job, ctl = self.job, self.ctl
        con = ctl.is_connected
        running = job.running
        paused = job.paused
        estop = ctl.estop
        busy = ctl.worker.busy
        # İş kartı
        if job.path:
            self.file.setText(job.path.name)
        else:
            self.file.setText("Makine hazır · bir iş seçin")
        done, total = job._time_fraction() if job.report else (0.0, 1.0)
        frac = min(1.0, done / total) if total else 0.0
        busy_bg = self.busy_job is not None and not running
        if busy_bg:
            self.bar.setValue(self.busy_job[1] * 10)
            self.pct.setText(f"%{self.busy_job[1]}")
        elif running or job.cur_line:
            self.bar.setValue(int(frac * 1000))
            self.pct.setText(f"%{frac * 100:.0f}")
        else:
            self.bar.setValue(0)
            self.pct.setText("")
        if getattr(self, "_bar_busy", None) != busy_bg:
            self._bar_busy = busy_bg
            self.bar.setStyleSheet(f"QProgressBar{{background:#0B0D11; border:none; border-radius:7px;}}"
                                   f"QProgressBar::chunk{{background:{GOLD if busy_bg else RUN}; border-radius:7px;}}")
        r = job.report
        if running:
            el = time.monotonic() - job.t_start
            self.t_el.setText(hms(el))
            if done > 1.0:
                left = (total - done) * job.active_elapsed() / done
                self.t_left.setText(hms(left))
                self.t_end.setText(time.strftime("%H:%M", time.localtime(time.time() + left)))
            else:
                self.t_left.setText(hms(total) if r else "—")
        elif r:
            self.t_el.setText("0:00:00")
            self.t_left.setText(hms(r.total_s))
            self.t_end.setText(time.strftime("%H:%M", time.localtime(time.time() + r.total_s)))
        else:
            for w in (self.t_el, self.t_left, self.t_end):
                w.setText("—")
        self.t_left.set_color(RUN if (running or r) else MUTED)
        self.t_line.setText(f"{job.cur_line:,} / {job.total_lines:,}".replace(",", " ") if job.total_lines else "—")
        self.line_head.setText(f"satır {job.cur_line:,}".replace(",", ".") if running else "")
        if r is not None:
            st = (f"<b style='color:{RUN}'>Kazınıyor</b>" if running and not paused else
                  f"<b style='color:{WARN}'>Duraklatıldı</b>" if paused else f"<b style='color:{OK}'>Hazır</b>")
            if ctl.state.devam and job.path and Path(ctl.state.devam.get("file", "")) == Path(job.path) and not running:
                st = f"<b style='color:{WARN}'>Yarım kalmış: devam için BAŞLAT</b>"
            msg = f"{st}  ·  Tahmini {hms(r.total_s)}  ·  {job.total_lines:,} satır".replace(",", ".")
            if not r.ok:
                n = len(r.errors) + len(r.limit_violations) + len(r.unsupported)
                msg += f"  ·  <span style='color:{ERR}'>Analizde {n} sorun (ANALİZ RAPORU)</span>"
            self.status.setText(msg)
        elif job.path and getattr(job, "analyze_error", None):
            import html
            self.status.setText(f"<b style='color:{ERR}'>Analiz yapılamadı:</b> "
                                f"<span style='color:{ERR}'>{html.escape(job.analyze_error[:220])}</span>")
        elif job.path and not busy_bg:
            self.status.setText("Analiz ediliyor…")
        else:
            self.status.setText("")
        if busy_bg:
            self.status.setText(self._busy_text())
        self.b_file3d.setEnabled(job.report is not None and job.sim_worker is None and not job.stock_busy)

        # takım sırası: biten / çalışan / sıradaki
        seq, cur = [], -1
        if r is not None:
            for ln, _a, b in r.tool_changes:
                if b and (not seq or seq[-1][1] != b):
                    seq.append((ln, b))
            if running or job.cur_line:
                for i, (ln, _b) in enumerate(seq):
                    if job.cur_line >= ln:
                        cur = i
        names = {b: ctl.state.tool_info(b)["name"] for _, b in seq}
        self.seq.set_state([b for _, b in seq], cur, names)
        # Takım kartı
        t = ctl.state.tool
        self.tool_big.setText(f"T{t}" if t else "—")
        info = ctl.state.tool_info(t) if t else None
        self.tool_name.setText((info["name"] or "frez adı girilmemiş (Takımlar)") if info else "İş mili boş")
        self.tool_mode.setText("MANUEL" if ctl.cfg.manual_tool_change else "OTOMATİK")
        snap = ctl.live.snapshot()
        parts = ["Pens AÇIK" if snap["clamp"] else "Pens kapalı"]
        life = 0
        if info:
            used = info["used_s"] / 60
            life = int(min(100, 100 * used / max(info["life_min"], 1e-6)))
            parts.append(f"ömür %{life} · {used:.0f}/{info['life_min']:.0f} dk")
        if snap["rpm"]:
            parts.insert(0, f"{snap['rpm']:,.0f} dev/dk".replace(",", "."))
        self.tool_info.setText("  ·  ".join(parts))
        self.tool_life.setVisible(bool(info))
        self.tool_life.setValue(life)
        lc = ERR if life >= 100 else WARN if life >= 85 else OK
        if getattr(self, "_life_c", None) != lc:
            self._life_c = lc
            self.tool_life.setStyleSheet(f"QProgressBar{{background:#0B0D11; border:none; border-radius:3px;}}"
                                         f"QProgressBar::chunk{{background:{lc}; border-radius:3px;}}")
        # Konum
        st = ctl.status
        if con and st.mpos:
            wp = st.wpos
            for a in AXES:
                big, small = self.ax[a]
                if self.show_machine:
                    big.setText(f"{st.mpos.get(a, 0):.3f}")
                    small.setText(f"İŞ  {wp.get(a, 0):.3f}")
                else:
                    big.setText(f"{wp.get(a, 0):.3f}")
                    small.setText(f"MAK  {st.mpos.get(a, 0):.3f}")
        else:
            for big, small in self.ax.values():
                big.setText("—")
                small.setText("")
        ovp = st.feed_ov or 100
        self.ov_lbl.setText(f"%{ovp}")
        self.ov_lbl.setStyleSheet(f"font-size:17pt; font-weight:800; font-family:Consolas,monospace; color:"
                                  f"{ERR if ovp > 120 else OK if ovp != 100 else TEXT};")
        # izinler (PrimerMill 2 izin tablosu: pasif düğmede neden yazar, dokununca alt şeritte)
        why_job = "iş sürerken kapalı"
        nocon = "kart bağlı değil"
        es = "ACİL STOP basılı"
        moving = ctl.is_moving()
        busy = busy or not ctl.worker.gate.is_set()      # RESET suruyor
        task = busy and not running
        alarm = ctl.status.state.startswith("Alarm") and con
        motion_ok = con and not running and not estop and not busy and not moving
        motion_why = (es if estop else nocon if not con else why_job if running else
                      "işlem sürüyor" if task else "makine hareket ediyor")
        # alarmda yalniz HOME ve RESET: diger hareketler kartca reddedilir (error:9)
        home_ok, home_why = motion_ok, motion_why
        if alarm and motion_ok:
            motion_ok, motion_why = False, "ALARM: önce RESET ya da HOME"
        self.b_sec.set_state(not running, why_job)
        if running and paused:
            self.b_start.set_text("DEVAM")
            self.b_start.set_state(not estop, es)
        else:
            self.b_start.set_text("BAŞLAT")
            ok = con and not running and job.report is not None and not estop and not busy and not alarm
            reason = (es if estop else nocon if not con else "çalışıyor" if running else
                      "ALARM: önce RESET ya da HOME" if alarm else
                      "önce iş seçin" if job.path is None else
                      "analiz hatası (ANALİZ RAPORU)" if getattr(job, "analyze_error", None) else
                      "analiz bekleniyor" if job.report is None else
                      "makine meşgul")
            self.b_start.set_state(ok, reason)
        self.b_pause.set_state(running and not paused, "duraklatılmış" if paused else "iş yok")
        # DURDUR: iş sürerken ya da HOME / takım değişimi / park gibi bir işlem sürerken
        stoppable = running or (con and (busy or moving) and not estop)
        self.b_stop.set_text("DURDUR" if running or not stoppable else "İŞLEMİ DURDUR")
        self.b_stop.set_state(stoppable, es if estop else "iş / işlem yok")
        self.b_tool.set_state(motion_ok, motion_why)
        self.b_clean.set_text("TEMİZLİK")
        self.b_clean.set_state(motion_ok, motion_why)
        self.s_home.set_state(home_ok, home_why)
        self.s_park.set_state(motion_ok, motion_why)
        self.s_blok.set_state(motion_ok, motion_why)
        need_home = con and not ctl.homed and not estop
        if getattr(self, "_home_gold", None) != need_home:
            self._home_gold = need_home
            self.s_home.setText("⌂  HOME GEREKLİ" if need_home else "⌂  HOME")
            self.s_home.setStyleSheet(f"QPushButton{{border:2px solid {GOLD}; color:{GOLD}; font-weight:800;}}"
                                      "QPushButton:disabled{border:1px solid #2a2f38; color:#5b6372;}"
                                      if need_home else "font-weight:700;")
        akey = "estop" if estop else "alarm" if alarm else "normal"
        if getattr(self, "_akey", None) != akey:
            self._akey = akey
            self.s_alarm.setText({"estop": "KİLİDİ KALDIR", "alarm": "RESET · ALARM", "normal": "RESET"}[akey])
            self.s_alarm.setStyleSheet(
                f"QPushButton{{background:{ERR}; color:white; font-weight:800;}}" if akey == "estop" else
                f"QPushButton{{border:2px solid {ERR}; color:{ERR}; font-weight:800;}}" if akey == "alarm" else
                "font-weight:700;")
        if ctl.hw_estop and not estop:
            self.s_alarm.set_state(False, "acil stop BUTONU basılı: önce butonu çevirip açın")
        else:
            self.s_alarm.set_state(estop or con, nocon)
        self.s_resume.set_state(job.can_start() and not alarm, "ALARM: önce RESET" if alarm else why_job if running else "yarım iş yok / kart bağlı değil")
        self.s_report.set_state(job.report is not None or bool(getattr(job, "analyze_error", None)), "önce iş seçin")
        self.s_stl.set_state(job.report is not None and not job.stock_busy and not running,
                             why_job if running else "hesaplanıyor" if job.stock_busy else "önce iş seçin")
        for b in (self.ov_minus, self.ov_plus):
            b.setEnabled(con)
