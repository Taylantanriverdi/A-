"""Is sekmesi: dosya acma, analiz raporu, 3D onizleme, baslat/duraklat/durdur."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QSettings, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
                               QMessageBox, QProgressBar, QPushButton, QSplitter,
                               QTextEdit, QVBoxLayout, QWidget)

from ...config import AXES
from ...simulator import SimReport
from ..controller import MachineController
from ..workers import AnalyzeWorker, Sim3DWorker, StlExportWorker, StockWorker, Toolpath
from .preflight import BLOCK, WARN, preflight_items
from .preview import ToolpathView


def hms(s: float) -> str:
    s = max(0, int(round(s)))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def report_html(name: str, r: SimReport, lines: int, secs: float) -> str:
    ok = r.ok
    color = "#2ecc71" if ok else "#ff4d4f"
    tools = " → ".join([f"T{a}" for _, a, _ in r.tool_changes[:1]] +
                       [f"T{b}" for _, _, b in r.tool_changes]) or "—"
    rows = [
        ("Sonuç", f"<b style='color:{color}'>{'UYGUN' if ok else 'SORUN VAR'}</b>"),
        ("Dosya", f"{name} ({lines:,} satır, analiz {secs:.1f} sn)".replace(",", ".")),
        ("Hareket", f"G0 {r.g0_moves:,} · G1 {r.g1_moves:,} · 5 eksen eş zamanlı "
                    f"{r.five_axis_moves:,}".replace(",", ".")),
        ("Takımlar", tools),
        ("Tahmini süre", f"{hms(r.total_s)} <span style='color:#8a93a3'>(ivmesiz alt sınır)</span>"),
        ("Spindle", ", ".join(str(s) for s in sorted(r.spindle_speeds)) + " rpm"),
        ("Operatör onayı", f"{len(r.pauses)} kez (manuel takım değişimi)"),
        ("Makine aralığı", "<br>".join(
            f"{a}: {r.mrange[a][0]:.2f} … {r.mrange[a][1]:.2f}" for a in AXES if a in r.mrange)),
    ]
    html = "<table cellspacing=4>" + "".join(
        f"<tr><td style='color:#8a93a3;padding-right:10px'>{k}</td><td>{v}</td></tr>" for k, v in rows)
    html += "</table>"
    for title, lst in (("LİMİT AŞIMI", r.limit_violations), ("DESTEKLENMEYEN", r.unsupported),
                       ("HATA", r.errors)):
        for item in lst:
            html += f"<div style='color:#ff4d4f'>{title}: {item}</div>"
    return html


class JobTab(QWidget):
    job_state_changed = Signal(bool)
    stock_changed = Signal(object)      # StockResult | None (isin sonunda olusacak parca)
    stock_progress = Signal(object)     # parca hesabi yuzdesi (int) | None (bitti/iptal)
    analyze_started = Signal()
    analyze_progress = Signal(int, str)  # yuzde, asama
    analyze_finished = Signal(bool)      # basarili mi
    sim_progress = Signal(object)        # 3B dosya simulasyonu yuzdesi | None (bitti)

    def __init__(self, ctl: MachineController, settings: QSettings, parent=None):
        super().__init__(parent)
        self.ctl = ctl
        self.settings = settings
        self.path: Optional[Path] = None
        self.report: Optional[SimReport] = None
        self.total_lines = 0
        self.worker: Optional[AnalyzeWorker] = None
        self.t_start = 0.0
        self.cur_line = 0
        self.paused = False

        root = QHBoxLayout(self)
        split = QSplitter()
        root.addWidget(split)

        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        views = QHBoxLayout()
        self.preview = ToolpathView()
        for name, label in (("iso", "3D"), ("ust", "Üst"), ("on", "Ön"), ("yan", "Yan")):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, n=name: self.preview.set_view(n))
            views.addWidget(b)
        views.addStretch(1)
        self.stl_btn = QPushButton("STL olarak kaydet")
        self.stl_btn.setToolTip("3B görünümü (takım ucunun geçtiği yol) STL dosyasına çevirir.")
        self.stl_btn.setEnabled(False)
        self.stl_btn.clicked.connect(self.export_stl)
        self.stl_worker: Optional[StlExportWorker] = None
        self.toolpath: Optional[Toolpath] = None
        self.last_stl: Optional[dict] = None
        views.addWidget(self.stl_btn)
        lv.addLayout(views)
        lv.addWidget(self.preview, 1)
        split.addWidget(left)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        fbox = QGroupBox("Dosya")
        fl = QVBoxLayout(fbox)
        self.open_btn = QPushButton("hyperDENT dosyası aç (.nc)")
        self.open_btn.setProperty("role", "primary")
        self.file_lbl = QLabel("Dosya seçilmedi")
        self.file_lbl.setWordWrap(True)
        self.analyze_bar = QProgressBar()
        self.analyze_bar.setVisible(False)
        self.analyze_lbl = QLabel("")
        self.analyze_lbl.setProperty("role", "muted")
        self.sim_btn = QPushButton("3B simülasyonu aç (gerçek zamanlı)")
        self.sim_btn.setToolTip("İşin makinede nasıl çalışacağını 3B izleyin: eksenler, spindle,\n"
                                "takım değişimi, prob. Hız: x1 (gerçek zaman), x5, x10 ...")
        self.sim_worker: Optional[Sim3DWorker] = None
        self.last_sim_page: Optional[str] = None
        self.live_btn = QPushButton("Canlı 3B simülasyon (makineyle eş zamanlı)")
        self.live_btn.setToolTip("Makinenin (demo veya gerçek kart) anlık hareketlerini 3B gösterir.")
        self.live_auto = QCheckBox("TMOT açılınca canlı 3B simülasyonu da aç")
        self.open_btn.setMinimumHeight(40)
        fl.addWidget(self.open_btn)
        fl.addWidget(self.file_lbl)
        fl.addWidget(self.analyze_bar)
        fl.addWidget(self.analyze_lbl)
        sims = QHBoxLayout()
        self.sim_btn.setText("Dosya simülasyonu")
        self.live_btn.setText("Canlı 3B (eş zamanlı)")
        sims.addWidget(self.sim_btn)
        sims.addWidget(self.live_btn)
        fl.addLayout(sims)
        fl.addWidget(self.live_auto)
        rv.addWidget(fbox)

        rbox = QGroupBox("Analiz raporu")
        rl = QVBoxLayout(rbox)
        self.report_view = QTextEdit()
        self.report_view.setReadOnly(True)
        self.report_view.setMinimumHeight(200)
        rl.addWidget(self.report_view)
        rv.addWidget(rbox, 1)

        jbox = QGroupBox("Çalıştır")
        jg = QGridLayout(jbox)
        self.start_btn = QPushButton("BAŞLAT")
        self.start_btn.setProperty("role", "ok")
        self.pause_btn = QPushButton("DURAKLAT")
        self.pause_btn.setProperty("role", "warn")
        self.stop_btn = QPushButton("DURDUR")
        self.stop_btn.setProperty("role", "danger")
        for b in (self.start_btn, self.pause_btn, self.stop_btn):
            b.setMinimumHeight(48)
        self.progress = QProgressBar()
        self.line_lbl = QLabel("Satır: —")
        self.time_lbl = QLabel("Geçen: 0:00:00   Kalan: —")
        self.resume_btn = QPushButton("Kaldığı yerden devam…")
        self.resume_btn.setToolTip("Durdurulan / kesilen işi seçilen satırdan sürdürür: gerekli takımı "
                                   "takar ve ölçer, spindle'ı açar, konuma güvenli yaklaşır.")
        self.resume_btn.clicked.connect(self.resume_dialog)
        self.resume_line = 0
        jg.addWidget(self.resume_btn, 4, 0, 1, 3)
        jg.addWidget(self.start_btn, 0, 0)
        jg.addWidget(self.pause_btn, 0, 1)
        jg.addWidget(self.stop_btn, 0, 2)
        jg.addWidget(self.progress, 1, 0, 1, 3)
        jg.addWidget(self.line_lbl, 2, 0, 1, 3)
        jg.addWidget(self.time_lbl, 3, 0, 1, 3)
        rv.addWidget(jbox)
        split.addWidget(right)
        split.setSizes([700, 420])

        self.open_btn.clicked.connect(self.choose_file)
        self.sim_btn.clicked.connect(self.open_simulation)
        self.start_btn.clicked.connect(self.start)
        self.pause_btn.clicked.connect(self.toggle_pause)
        self.stop_btn.clicked.connect(self.stop)
        ctl.job_progress.connect(self._on_progress)
        ctl.job_finished.connect(self._on_finished)
        self.clock = QTimer(self)
        self.clock.setInterval(1000)
        self.clock.timeout.connect(self._tick)
        self.running = False
        self.update_buttons()

    # ------------------------------------------------------------ dosya
    def choose_file(self) -> None:
        start = self.settings.value("job/dir", str(Path.home()))
        fn, _ = QFileDialog.getOpenFileName(self, "hyperDENT dosyası", start,
                                            "NC dosyaları (*.nc *.cnc *.tap *.gcode *.ngc);;Tümü (*)")
        if fn:
            self.settings.setValue("job/dir", str(Path(fn).parent))
            self.load_file(Path(fn))

    def unload(self) -> None:
        """Yuklu isi kaldirir (RESET): IS paneli bos kalir. Is suruyorsa bitince kaldirilir.
        Yarim is kaydi (devam) silinmez: ayni dosya yeniden secilirse BASLAT devam teklif eder."""
        if self.running:
            self._unload_pending = True
            return
        self._unload_pending = False
        old = getattr(self, "worker", None)
        if old is not None and old.isRunning():
            for sig in (old.progress, old.preview_ready, old.finished_ok, old.failed):
                try:
                    sig.disconnect()
                except (RuntimeError, TypeError):
                    pass
            self._old_workers = [w for w in getattr(self, "_old_workers", []) if w.isRunning()] + [old]
            self.analyze_finished.emit(False)
        self.path = None
        self.report = None
        self.analyze_error = None
        self.stock = None
        self._drop_stock_worker()
        self._stock_then = None
        self.ctl.job_stock = None
        self.stock_changed.emit(None)
        self.total_lines = 0
        self.cur_line = 0
        self.resume_line = 0
        self.file_lbl.setText("Dosya seçilmedi")
        self.report_view.setHtml("")
        self.preview.set_toolpath(None)
        self.toolpath = None
        self.stl_btn.setEnabled(False)
        self.analyze_bar.setVisible(False)
        self.progress.setValue(0)
        self.ctl.live.set_job("", 0)
        self.update_buttons()

    def recent_jobs(self) -> list:
        """Son acilan isler [{path, time}], en son acilan basta."""
        import json
        try:
            v = json.loads(str(self.settings.value("job/recent", "[]")))
            return v if isinstance(v, list) else []
        except ValueError:
            return []

    def _remember(self, path: Path) -> None:
        import json
        p = str(Path(path).resolve())
        rec = [r for r in self.recent_jobs() if isinstance(r, dict) and r.get("path") != p]
        rec.insert(0, {"path": p, "time": time.strftime("%d.%m %H:%M")})
        self.settings.setValue("job/recent", json.dumps(rec[:30], ensure_ascii=False))

    def load_file(self, path: Path) -> None:
        if self.running:
            return
        self.path = Path(path)
        self._remember(self.path)
        self.report = None
        self.analyze_error = None
        self.stock = None
        self._drop_stock_worker()
        self._stock_then = None
        self.ctl.job_stock = None
        self.stock_changed.emit(None)
        self.file_lbl.setText(str(self.path))
        self.report_view.setHtml("<i>Analiz ediliyor...</i>")
        self.preview.message = "Önizleme hazırlanıyor..."
        self.preview.set_toolpath(None)
        self.toolpath = None
        self.stl_btn.setEnabled(False)
        self.analyze_bar.setVisible(True)
        self.analyze_bar.setValue(0)
        old = getattr(self, "worker", None)
        if old is not None and old.isRunning():       # onceki dosyanin analizi sonucunu yazmasin
            for sig in (old.progress, old.preview_ready, old.finished_ok, old.failed):
                try:
                    sig.disconnect()
                except (RuntimeError, TypeError):
                    pass
            self._old_workers = [w for w in getattr(self, "_old_workers", []) if w.isRunning()] + [old]
        # analiz her zaman bos milden (program boylesine yazilir); mildeki takim is baslarken ele alinir
        self.worker = AnalyzeWorker(self.path, self.ctl.cfg, 0, self)
        self.worker.progress.connect(self._on_analyze_progress)
        self.worker.preview_ready.connect(self._on_preview)
        self.worker.finished_ok.connect(self._on_analyzed)
        self.worker.failed.connect(self._on_analyze_failed)
        self.worker.start()
        self.analyze_started.emit()
        self.update_buttons()

    def _on_analyze_progress(self, pct: int, stage: str) -> None:
        self.analyze_bar.setValue(pct)
        self.analyze_lbl.setText(stage)
        self.analyze_progress.emit(pct, stage)

    def _on_preview(self, tp: Toolpath) -> None:
        self.preview.set_toolpath(tp)
        self.toolpath = tp
        self.stl_btn.setEnabled(tp is not None and not tp.empty and self.stl_worker is None)

    def _on_analyzed(self, report: SimReport, lines: int, secs: float) -> None:
        self.report = report
        self.total_lines = lines
        self.analyze_bar.setVisible(False)
        self.analyze_lbl.setText("")
        self.report_view.setHtml(report_html(self.path.name, report, lines, secs))
        self._analyze_secs = secs
        self.analyze_finished.emit(True)
        # parca gorseli agir oldugu icin otomatik hesaplanmaz: PARCA STL / DOSYA 3B istendiginde
        self.progress.setRange(0, 1000)
        self.progress.setValue(0)
        self.progress.setFormat("%0")
        if getattr(self, "autostart", False):
            self.autostart = False
            QTimer.singleShot(0, lambda: self.start(confirm=not getattr(self, "quiet", False)))
        self.update_buttons()

    def _on_analyze_failed(self, msg: str) -> None:
        self.analyze_bar.setVisible(False)
        self.report = None
        self.analyze_error = msg
        self.report_view.setHtml(f"<b style='color:#ff4d4f'>Analiz yapılamadı</b><br>{msg}")
        self.ctl.log.emit("error", f"Analiz yapılamadı ({self.path.name if self.path else ''}): {msg}")
        self.analyze_finished.emit(False)
        self.update_buttons()

    # ------------------------------------------------- parca (malzeme kaldirma)
    def disc_thickness(self) -> float:
        return float(self.settings.value("blok/kalinlik", 18.0))

    def start_stock(self, then: Optional[str] = None) -> None:
        """Parca hesabi; then: bitince yapilacak is ('stl' / 'sim')."""
        self._stock_then = then
        if self.path is None:
            return
        names = {int(k): v.get("name", "") for k, v in self.ctl.state.tools.items() if str(k).isdigit()}
        w = StockWorker(self.path, self.ctl.cfg, 0, self.disc_thickness(), names, self)
        self._drop_stock_worker()
        w.done.connect(self._on_stock)
        w.failed.connect(self._on_stock_failed)
        w.progress.connect(self.stock_progress.emit)
        self.stock_worker = w
        self.stock_progress.emit(0)
        w.start()

    def _drop_stock_worker(self) -> None:
        old = getattr(self, "stock_worker", None)
        if old is not None:                       # eski hesap sonucu yenisini ezmesin
            for sig in (old.done, old.failed, old.progress):
                try:
                    sig.disconnect()
                except (RuntimeError, TypeError):
                    pass
            self.stock_worker = None
            self.stock_progress.emit(None)

    def _on_stock_failed(self, m: str) -> None:
        self.stock_worker = None
        self.stock_progress.emit(None)
        self._stock_then = None
        self.ctl.log.emit("warn", f"Parça simülasyonu yapılamadı: {m}")

    def _on_stock(self, sr) -> None:
        self.stock = sr
        self.ctl.job_stock = sr
        self.stock_worker = None
        self.stock_progress.emit(None)
        if sr.crash_lines and self.report is not None:
            ex = ", ".join(str(x) for x in sr.crash_lines[:8])
            self.report_view.append(f"<div style='color:#ff4d4f'><b>ÇARPIŞMA RİSKİ:</b> hızlı hareket (G0) ile "
                                    f"diskte kalan malzemeye dalış, satır {ex}</div>")
        if sr.align and self.report is not None:
            names = {"iso": "A→X, B→Y (ISO)", "legacy": "A→Y, B→X"}
            pct = int(100 * sr.align.get(sr.kin, 0))
            color = "#2ecc71" if pct >= 50 else "#f5a623"
            self.report_view.append(f"<div style='color:{color}'><b>Alt/üst yüz:</b> eksen düzeni {names[sr.kin]}, "
                                    f"örtüşme %{pct}</div>")
            if pct < 50:
                self.ctl.log.emit("warn", "Parça simülasyonu: alt ve üst yüz zayıf örtüşüyor "
                                          "(Ayarlar › Disk çevirme eksen düzeni)")
        self.stock_changed.emit(sr)
        then, self._stock_then = getattr(self, "_stock_then", None), None
        if then == "stl":
            self.export_part_stl(getattr(self, "_stl_out", None))
        elif then == "sim":
            self.open_simulation()

    @property
    def stock_busy(self) -> bool:
        return getattr(self, "stock_worker", None) is not None

    # ------------------------------------------------------------- STL
    def export_stl(self, out: Optional[Path] = None) -> None:
        if getattr(self, "stock", None) is not None and self.stl_worker is None:
            return self.export_part_stl(out)
        if self.report is not None and not self.stock_busy:      # once parca hesaplanir
            self._stl_out = out
            return self.start_stock(then="stl")
        if self.toolpath is None or self.toolpath.empty or self.stl_worker is not None:
            return
        if out is None:
            start = str(self.path.with_suffix(".stl")) if self.path else str(Path.home() / "takim_yolu.stl")
            fn, _ = QFileDialog.getSaveFileName(self, "STL olarak kaydet", start, "STL (*.stl)")
            if not fn:
                return
            out = Path(fn)
        self.stl_btn.setEnabled(False)
        self.stl_btn.setText("STL hazırlanıyor...")
        w = StlExportWorker(self.toolpath, out, self)
        w.progress.connect(lambda p, s: self.stl_btn.setText(f"STL %{p}"))
        w.done.connect(self._on_stl_done)
        w.failed.connect(self._on_stl_failed)
        self.stl_worker = w
        w.start()

    def export_part_stl(self, out: Optional[Path] = None) -> None:
        """Isin sonunda olusacak parcanin STL'i (malzeme kaldirma simulasyonundan)."""
        from ...stock import write_stl
        if out is None:
            start = str(self.path.with_name(self.path.stem + "_parca.stl"))
            fn, _ = QFileDialog.getSaveFileName(self, "Parça STL olarak kaydet", start, "STL (*.stl)")
            if not fn:
                return
            out = Path(fn)
        try:
            r = write_stl(self.stock, out)
        except Exception as e:
            self._on_stl_failed(f"{type(e).__name__}: {e}")
            return
        self.last_stl = r
        if not getattr(self, "quiet", False):
            sx, sy, sz = r["size"]
            QMessageBox.information(self, "Parça STL kaydedildi",
                                    f"{r['path']}\n\n{r['triangles']:,} üçgen, {r['bytes'] / 1e6:.1f} MB\n"
                                    f"Disk: {sx:.1f} x {sy:.1f} x {sz:.1f} mm\n\n"
                                    "Frezenin kaldırdığı malzeme simülasyonundan üretildi (küresel uç, "
                                    "takım ekseni disk normaline paralel kabul edilir).".replace(",", "."))

    def _stl_finished(self) -> None:
        self.stl_worker = None
        self.stl_btn.setText("STL olarak kaydet")
        self.stl_btn.setEnabled(self.toolpath is not None and not self.toolpath.empty)

    def _on_stl_done(self, r: dict) -> None:
        self._stl_finished()
        self.last_stl = r
        if not getattr(self, "quiet", False):
            sx, sy, sz = r["size"]
            QMessageBox.information(
                self, "STL kaydedildi",
                f"{r['path']}\n\n{r['triangles']:,} üçgen, {r['bytes'] / 1e6:.1f} MB\n"
                f"Boyut: {sx:.1f} x {sy:.1f} x {sz:.1f} mm\n\n"
                "Not: Bu, 3B görünümdeki takım ucu yolunun (zarfının) modelidir; "
                "frezelenmiş parçanın birebir modeli değildir.".replace(",", "."))

    def _on_stl_failed(self, msg: str) -> None:
        self._stl_finished()
        self.last_stl = {"error": msg}
        if not getattr(self, "quiet", False):
            QMessageBox.critical(self, "STL", msg)

    # ------------------------------------------------------ 3B simulasyon
    def sim_dir(self) -> Path:
        base = Path(self.ctl.cfg.path).parent if self.ctl.cfg.path else Path.home()
        return base / "simulasyon"

    def open_simulation(self) -> None:
        if self.path is None or self.report is None or self.sim_worker is not None:
            return
        if getattr(self, "stock", None) is None:
            if not self.stock_busy:
                self.start_stock(then="sim")
            return
        self.sim_btn.setText("3B simülasyon hazırlanıyor...")
        w = Sim3DWorker(self.path, self.ctl.cfg, 0, self.sim_dir(),
                        self.total_lines, self, stock=getattr(self, "stock", None),
                        thickness=self.disc_thickness())
        w.progress.connect(lambda p: self.sim_btn.setText(f"3B simülasyon hazırlanıyor... %{p}"))
        w.progress.connect(self.sim_progress.emit)
        self.sim_progress.emit(0)
        w.done.connect(self._on_sim_ready)
        w.failed.connect(self._on_sim_failed)
        self.sim_worker = w
        self.update_buttons()
        w.start()

    def _sim_finished(self) -> None:
        self.sim_worker = None
        self.sim_progress.emit(None)
        self.sim_btn.setText("Dosya simülasyonu")
        self.update_buttons()

    def _on_sim_ready(self, page: str) -> None:
        self._sim_finished()
        self.last_sim_page = page
        if not getattr(self, "quiet", False):
            QDesktopServices.openUrl(QUrl.fromLocalFile(page))

    def _on_sim_failed(self, msg: str) -> None:
        self._sim_finished()
        if not getattr(self, "quiet", False):
            QMessageBox.critical(self, "3B simülasyon", msg)

    # ---------------------------------------------------------- calistir
    def can_start(self) -> bool:
        return (self.report is not None and self.ctl.is_connected and not self.running
                and not self.ctl.worker.busy and not self.ctl.estop
                and not self.ctl.status.state.startswith("Alarm"))

    def update_buttons(self) -> None:
        self.start_btn.setEnabled(self.can_start())
        self.pause_btn.setEnabled(self.running)
        self.stop_btn.setEnabled(self.running)
        self.open_btn.setEnabled(not self.running)
        self.resume_btn.setEnabled(self.can_start())
        self.sim_btn.setEnabled(self.report is not None and self.sim_worker is None)

    def start(self, confirm: bool = True, start_line: int = 1) -> None:
        if not self.can_start():
            return
        st = self.ctl.state
        if confirm and start_line <= 1 and (st.tool != 0 or st.tc_pending) and not self.ctl.estop:
            self._tool_left(start_line)          # milde frez: once birak / pensi ac, sonra is baslar
            return
        items = preflight_items(self.ctl, self.report, start_line)
        self.last_preflight = items
        # is oncesi kontrol penceresi yok: engelleyici durum varsa is baslamaz ve nedeni gosterilir,
        # uyarilar son olaylara yazilir
        blocks = [t for level, t in items if level == BLOCK]
        if blocks:
            for t in blocks:
                self.ctl.log.emit("error", f"İş başlatılamadı: {t}")
            if confirm and not getattr(self, "quiet", False):
                QMessageBox.warning(self, "İş başlatılamadı", "\n\n".join(blocks))
            return
        for level, t in items:
            if level == WARN:
                self.ctl.log.emit("warn", t)
        self.start_line = start_line
        self.running = True
        self.paused = False
        self.t_start = time.monotonic()
        self.paused_total = 0.0
        self._pause_since = None
        self.ctl.op_wait_total = 0.0
        self.cur_line = 0
        self.progress.setValue(0)
        self.preview.set_progress(0)
        self.clock.start()
        self.ctl.start_job(self.path, self.total_lines, start_line)
        self.job_state_changed.emit(True)
        self.update_buttons()

    def _tool_left(self, start_line: int) -> None:
        """Milde frez kaldi: operatore bırak / pens ac secenegi; islem bitince is kendiliginden baslar."""
        from .primer_dialogs import ToolLeftDialog
        from ...ops import Gcode, Output, SetTool
        st, ctl = self.ctl.state, self.ctl
        uncertain = bool(st.tc_pending)
        dlg = ToolLeftDialog(st.tool, uncertain, ctl.cfg.manual_tool_change, self)
        if dlg.exec() != ToolLeftDialog.Accepted or dlg.choice is None:
            return
        port = ctl.cfg.io["out_clamp_open"]
        if dlg.choice == "drop":
            name = f"Frezi yerine bırak (T{st.tool} → yuva)"
            ctl.run_lines(name, ["T0 M6"])
        else:
            if QMessageBox.question(self, "Pens açılacak", "Frezi elinizle tutun. Pens açılacak ve frez "
                                    "serbest kalacak.\nHazır mısınız?") != QMessageBox.Yes:
                return
            name = "Pens aç (frezi operatör alır)"
            ctl.run_ops(name, lambda: [Gcode(text="M5"), Output(port=port, on=True, name="out_clamp_open"),
                                       SetTool(tool=0)])
        self._after_task(name, lambda: self._tool_left_done(dlg.choice, start_line))

    def _after_task(self, name: str, fn) -> None:
        """Kuyruktaki 'name' gorevi basariyla bitince fn'i bir kez cagir."""
        def handler(n, ok, err):
            if n != name:
                return
            try:
                self.ctl.task_done.disconnect(handler)
            except (RuntimeError, TypeError):
                pass
            if ok:
                fn()
            else:
                self.ctl.log.emit("error", f"{name} başarısız: iş başlatılmadı")
        self.ctl.task_done.connect(handler)

    def _tool_left_done(self, choice: str, start_line: int) -> None:
        st, ctl = self.ctl.state, self.ctl
        if choice == "open":
            st.tc_pending = None
            st.save()
            if not getattr(self, "quiet", False):
                QMessageBox.information(self, "Frezi alın", "Frezi aldıktan sonra TAMAM'a basın:\n"
                                        "pens kapanacak ve iş başlayacak.")
            port = ctl.cfg.io["out_clamp_open"]
            name = "Pens kapat"
            ctl.commands(["G4 P0", f"M65 P{port}"], name)
            self._after_task(name, lambda: self.start(confirm=True, start_line=start_line))
        else:
            self.start(confirm=True, start_line=start_line)

    def resume_dialog(self) -> None:
        from PySide6.QtWidgets import QInputDialog
        from ...resume import resume_points, resume_summary
        if not self.can_start():
            return
        with open(self.path, encoding="latin-1", newline=None) as fh:
            lines = fh.read().splitlines()
        choices, values = [], []
        if self.resume_line > 1:
            choices.append(f"Son durduğu yer: satır {self.resume_line:,}".replace(",", "."))
            values.append(self.resume_line)
        for n, t in resume_points(lines):
            choices.append(f"T{t} başlangıcı: satır {n:,}  (takım değişiminden hemen sonra, en güvenli)"
                           .replace(",", "."))
            values.append(n)
        choices.append("Satır numarasını elle gir…")
        values.append(None)
        item, ok = QInputDialog.getItem(self, "Kaldığı yerden devam",
                                        "Nereden devam edilsin?\n(Takım değişimi noktaları en güvenlisidir; "
                                        "ortadan devamda takım son konuma üstten iner.)",
                                        choices, 0, False)
        if not ok:
            return
        line = values[choices.index(item)]
        if line is None:
            line, ok = QInputDialog.getInt(self, "Kaldığı yerden devam", "Satır numarası:",
                                           max(2, self.resume_line), 2, len(lines))
            if not ok:
                return
        info = resume_summary(self.ctl.cfg, lines, line)
        if QMessageBox.question(self, "Kaldığı yerden devam",
                                f"Devam satırı: {line}\n{info}") != QMessageBox.Yes:
            return
        self.start(confirm=True, start_line=line)

    def toggle_pause(self) -> None:
        if not self.running:
            return
        if self.paused:
            self.ctl.resume()
            self.pause_btn.setText("DURAKLAT")
            if self._pause_since is not None:
                self.paused_total += time.monotonic() - self._pause_since
                self._pause_since = None
        else:
            self.ctl.feed_hold()
            self.pause_btn.setText("DEVAM ET")
            self._pause_since = time.monotonic()
        self.paused = not self.paused

    def active_elapsed(self) -> float:
        """Kesimde gecen sure: duraklatma ve operator onayi beklemeleri dusulur (kalan sure tahmini)."""
        el = time.monotonic() - self.t_start
        el -= getattr(self, "paused_total", 0.0) + getattr(self.ctl, "op_wait_total", 0.0)
        if getattr(self, "_pause_since", None) is not None:
            el -= time.monotonic() - self._pause_since
        w0 = getattr(self.ctl, "op_wait_since", None)
        if w0 is not None:
            el -= time.monotonic() - w0
        return max(el, 0.0)

    def stop(self) -> None:
        if self.running:
            self.ctl.abort_job()

    def _on_progress(self, line: int) -> None:
        self.cur_line = line
        self._show_progress()
        self.line_lbl.setText(f"Satır: {line:,} / {self.total_lines:,}".replace(",", "."))
        self.preview.set_progress(line)

    def _time_fraction(self) -> tuple[float, float]:
        """(gecen tahmini sure, toplam tahmini sure) - simulasyon zaman cizelgesinden."""
        r = self.report
        if r is None or not r.line_no or r.total_s <= 0:
            return float(self.cur_line), float(max(self.total_lines, 1))
        return r.time_at_line(self.cur_line), r.total_s

    def _show_progress(self) -> None:
        done, total = self._time_fraction()
        self.progress.setRange(0, 1000)
        self.progress.setValue(int(1000 * min(1.0, done / total)))
        self.progress.setFormat(f"%{100 * min(1.0, done / total):.0f}")

    def _tick(self) -> None:
        el = time.monotonic() - self.t_start
        act = self.active_elapsed()
        done, total = self._time_fraction()
        eta = "—"
        if done > 1.0 and self.report is not None and self.report.line_no:
            # gercek hiz / tahmin orani (ivme) kalan sureye yansitilir; beklemeler haric
            rate = act / done
            left = (total - done) * rate
            finish = time.strftime("%H:%M", time.localtime(time.time() + left))
            eta = f"{hms(left)}  (bitiş ~{finish})"
        elif done > 0:
            eta = hms(act * (total - done) / done)
        self.time_lbl.setText(f"Geçen: {hms(el)}   Kalan: {eta}")

    def _on_finished(self, ok: bool, msg: str) -> None:
        self.resume_line = 0 if ok else self.ctl.last_job_line
        self.running = False
        self.paused = False
        self._pause_since = None
        self.pause_btn.setText("DURAKLAT")
        self.clock.stop()
        self._tick()
        if ok:
            self.progress.setValue(self.progress.maximum())
            self.progress.setFormat("%100")
        self.job_state_changed.emit(False)
        self.update_buttons()
        self.finished_message = (ok, msg)
        if getattr(self, "_unload_pending", False):      # RESET: is bilerek kesildi, pencere acma
            self.unload()
            return
        if not getattr(self, "quiet", False):
            if ok:
                QMessageBox.information(self, "İş bitti", msg)
            else:
                QMessageBox.critical(self, "İş durdu", msg)
