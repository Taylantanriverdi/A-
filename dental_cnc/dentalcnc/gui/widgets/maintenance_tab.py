"""Bakım: spindle ısıtma, çalışma saati, iş geçmişi, ayar yedekleme / geri yükleme."""
from __future__ import annotations

import csv
import json
import time
import zipfile
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QFileDialog, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView,
                               QLabel, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from ...ops import Gcode, Output
from ...translator import Translator
from ..controller import MachineController
from .control import default_confirm

# (ad, [(devir, saniye), ...]) - soguk milde rulmanlari kademeli isitir
WARMUPS = {
    "short": ("Kısa ısıtma (3 dk)", [(10000, 60), (20000, 60), (30000, 60)]),
    "full": ("Tam ısıtma (8 dk)", [(8000, 90), (15000, 90), (22000, 90), (30000, 90), (38000, 120)]),
}


def warmup_ops(ctl: MachineController, key: str, move_z: bool = True):
    """move_z=False: acilista HOME oncesi - eksenler hareket etmez, yalniz spindle kademeli doner."""
    cfg = ctl.cfg
    tr = Translator(cfg, start_tool=ctl.state.tool)
    rpm_max = float(cfg.spindle.get("rpm_max", 42000))
    if move_z:
        yield tr.g53(Z=cfg.safe_z)
    yield Output(port=cfg.io["out_clamp_open"], on=False, name="out_clamp_open")  # pens kapali
    for rpm, sec in WARMUPS[key][1]:
        yield Gcode(text=f"S{int(min(rpm, rpm_max))} M3")
        yield Gcode(text=f"G4 P{sec}")
    yield Gcode(text="M5")


class MaintenanceTab(QWidget):
    def __init__(self, ctl: MachineController, parent=None):
        super().__init__(parent)
        self.ctl = ctl
        self.confirm: Callable[[QWidget, str, str], bool] = default_confirm
        v = QVBoxLayout(self)

        sbox = QGroupBox("Spindle ısıtma")
        sg = QGridLayout(sbox)
        info = QLabel("Uzun süre çalışmamış (soğuk) milde rulmanları korumak için devri kademeli "
                      "artırır. Günün ilk işinden önce önerilir. STOP ile istediğiniz an durdurulur.")
        info.setWordWrap(True)
        info.setProperty("role", "muted")
        sg.addWidget(info, 0, 0, 1, 3)
        self.warm_btns = {}
        for i, (key, (label, steps)) in enumerate(WARMUPS.items()):
            b = QPushButton(label)
            b.setToolTip(" → ".join(f"{r // 1000}k rpm {s} sn" for r, s in steps))
            b.clicked.connect(lambda _=False, k=key: self.warmup(k))
            sg.addWidget(b, 1, i)
            self.warm_btns[key] = b
        self.hours = QLabel()
        sg.addWidget(self.hours, 1, 2)
        v.addWidget(sbox)

        hbox = QGroupBox("İş geçmişi")
        hl = QVBoxLayout(hbox)
        self.hist = QTableWidget(0, 8)
        self.hist.setHorizontalHeaderLabels(["Başlangıç", "Bitiş", "Süre (dk)", "Dosya", "Satır",
                                             "Sonuç", "Takımlar", "Mesaj"])
        self.hist.horizontalHeader().setSectionResizeMode(7, QHeaderView.Stretch)
        self.hist.verticalHeader().setVisible(False)
        self.hist.setEditTriggers(QTableWidget.NoEditTriggers)
        hl.addWidget(self.hist)
        hrow = QHBoxLayout()
        self.hist_lbl = QLabel()
        self.hist_lbl.setProperty("role", "muted")
        refresh = QPushButton("Yenile")
        refresh.clicked.connect(self.load_history)
        folder = QPushButton("Klasörü aç")
        folder.clicked.connect(lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(self.ctl.history_path().parent))))
        hrow.addWidget(self.hist_lbl, 1)
        hrow.addWidget(refresh)
        hrow.addWidget(folder)
        hl.addLayout(hrow)
        v.addWidget(hbox, 1)

        bbox = QGroupBox("Yedekleme")
        bl = QHBoxLayout(bbox)
        self.backup_btn = QPushButton("Ayarları yedekle (.zip)")
        self.restore_btn = QPushButton("Yedekten geri yükle")
        self.restore_btn.setProperty("role", "warn")
        blabel = QLabel("machine.json (kalibrasyon), takım/ömür durumu ve iş geçmişi")
        blabel.setProperty("role", "muted")
        bl.addWidget(self.backup_btn)
        bl.addWidget(self.restore_btn)
        bl.addWidget(blabel, 1)
        v.addWidget(bbox)
        self.backup_btn.clicked.connect(lambda: self.backup())
        self.restore_btn.clicked.connect(lambda: self.restore())

        ctl.job_finished.connect(lambda *_: self.load_history())
        self.load_history()

    # ------------------------------------------------------------ isitma
    def warmup(self, key: str) -> None:
        label = WARMUPS[key][0]
        if self.ctl.state.tool == 0 and not self.confirm(
                self, label, "Milde takım yok. Pens kapalı olduğundan emin olun; boş pens yüksek devirde "
                             "dönecek. Devam edilsin mi?"):
            return
        self.ctl.run_ops(label, lambda: warmup_ops(self.ctl, key))

    # ------------------------------------------------------------ gecmis
    def load_history(self) -> None:
        hp = self.ctl.history_path()
        rows = []
        if hp.exists():
            with open(hp, encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.reader(fh, delimiter=";"))[1:]
        rows = rows[-300:][::-1]
        self.hist.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, val in enumerate(row[:8]):
                it = QTableWidgetItem(val)
                if c == 5:
                    it.setForeground(Qt_color("#2ecc71" if val == "TAMAM" else "#ff4d4f"))
                self.hist.setItem(r, c, it)
        self.hist.resizeColumnsToContents()
        total = sum(float(r[2]) for r in rows if len(r) > 2 and r[2].replace(".", "", 1).isdigit())
        done = sum(1 for r in rows if len(r) > 5 and r[5] == "TAMAM")
        self.hist_lbl.setText(f"{len(rows)} iş, {done} tamamlandı, toplam {total / 60:.1f} saat")
        self.hours.setText(f"Spindle çalışma: {self.ctl.state.spindle_s / 3600:.1f} saat")

    # ------------------------------------------------------------ yedek
    def _files(self) -> dict:
        out = {}
        if self.ctl.cfg.path:
            out["machine.json"] = Path(self.ctl.cfg.path)
        if self.ctl.state.path:
            out["state.json"] = Path(self.ctl.state.path)
        out["is_gecmisi.csv"] = self.ctl.history_path()
        out["bloklar.csv"] = self.ctl.history_path().with_name("bloklar.csv")   # blok numaralari
        return {k: p for k, p in out.items() if p.exists()}

    def backup(self, out: Path | None = None) -> Path | None:
        if out is None:
            name = f"TMOT_yedek_{time.strftime('%Y%m%d_%H%M')}.zip"
            fn, _ = QFileDialog.getSaveFileName(self, "Yedekle", str(Path.home() / name), "Zip (*.zip)")
            if not fn:
                return None
            out = Path(fn)
        self.ctl.state.save()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for arc, p in self._files().items():
                z.write(p, arc)
        self.ctl.log.emit("info", f"Yedek alındı: {out}")
        return out

    def restore(self, src: Path | None = None) -> bool:
        if src is None:
            fn, _ = QFileDialog.getOpenFileName(self, "Yedekten geri yükle", str(Path.home()), "Zip (*.zip)")
            if not fn:
                return False
            src = Path(fn)
        from ...config import MachineConfig
        try:
            with zipfile.ZipFile(src) as z:
                names = set(z.namelist())
                if "machine.json" not in names:
                    raise ValueError("yedekte machine.json yok")
                data = {n: z.read(n) for n in ("machine.json", "state.json", "is_gecmisi.csv", "bloklar.csv")
                        if n in names}
            tmp = Path(str(self.ctl.cfg.path) + ".geriyukle")
            tmp.write_bytes(data["machine.json"])
            MachineConfig.load(tmp)           # gecerli mi?
            tmp.unlink()
            if "state.json" in data:
                json.loads(data["state.json"])
        except Exception as e:
            QMessageBox.critical(self, "Geri yükleme", f"Yedek okunamadı: {e}")
            return False
        if not self.confirm(self, "Geri yükleme", "Mevcut kalibrasyon ve takım durumu yedektekiyle "
                            "değiştirilecek (mevcutlar .onceki olarak saklanır). Devam?"):
            return False
        targets = {"machine.json": Path(self.ctl.cfg.path), "state.json": Path(self.ctl.state.path),
                   "is_gecmisi.csv": self.ctl.history_path(),
                   "bloklar.csv": self.ctl.history_path().with_name("bloklar.csv")}
        for name, raw in data.items():
            t = targets[name]
            if t.exists():
                t.replace(t.with_name(t.name + ".onceki"))
            t.write_bytes(raw)
        self.ctl.log.emit("info", f"Yedekten geri yüklendi: {src}")
        if not getattr(self, "quiet", False):
            QMessageBox.information(self, "Geri yükleme", "Geri yüklendi. Değişikliklerin geçerli olması için "
                                    "TMOT'u kapatıp yeniden açın.")
        return True

    def set_enabled_for(self, connected: bool, job: bool) -> None:
        for b in self.warm_btns.values():
            b.setEnabled(connected and not job)
        self.restore_btn.setEnabled(not job)


def Qt_color(c: str):
    from PySide6.QtGui import QColor
    return QColor(c)
