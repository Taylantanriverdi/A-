"""Ayarlar: eksen tablosu, I/O esleme, grblHAL $ ayarlarini yukleme/okuma."""
from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import (QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
                               QMessageBox, QPlainTextEdit, QPushButton, QSpinBox,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ...config import AXES
from ...grbl_settings import grbl_settings
from ..controller import MachineController
from .control import default_confirm

COLS = [("steps_per_unit", "Adim/birim"), ("min", "Min"), ("max", "Max"),
        ("max_rate", "Maks. hiz (/dk)"), ("accel", "Ivme (/s²)"), ("home_dir", "Home yonu")]
IO_LABELS = {"out_clamp_open": "Pens ac cikisi (M64/M65 P)",
             "out_blow": "Hava ufleme cikisi (M64/M65 P)",
             "in_air_pressure": "Hava basinci girisi (M66 P)"}


def settings_commands(cfg) -> list[str]:
    """grbl_settings ciktisindan karta gonderilecek '$n=deger' satirlari."""
    out = []
    for line in grbl_settings(cfg):
        cmd = line.split(";", 1)[0].strip()
        if cmd.startswith("$") and "=" in cmd:
            out.append(cmd)
    return out


class SettingsTab(QWidget):
    def __init__(self, ctl: MachineController, parent=None):
        super().__init__(parent)
        self.ctl = ctl
        self.confirm: Callable[[QWidget, str, str], bool] = default_confirm
        v = QVBoxLayout(self)

        abox = QGroupBox("Eksenler (machine.json)")
        al = QVBoxLayout(abox)
        self.table = QTableWidget(len(AXES), len(COLS))
        self.table.setHorizontalHeaderLabels([c for _, c in COLS])
        self.table.setVerticalHeaderLabels(list(AXES))
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setMinimumHeight(190)
        al.addWidget(self.table)
        v.addWidget(abox)

        iobox = QGroupBox("I/O esleme (grblHAL aux port numaralari)")
        ig = QGridLayout(iobox)
        self.io_spins = {}
        for i, (key, label) in enumerate(IO_LABELS.items()):
            sp = QSpinBox()
            sp.setRange(0, 15)
            ig.addWidget(QLabel(label), i, 0)
            ig.addWidget(sp, i, 1)
            self.io_spins[key] = sp
        v.addWidget(iobox)

        row = QHBoxLayout()
        self.save_btn = QPushButton("Ayarlari kaydet")
        self.save_btn.setProperty("role", "primary")
        self.upload_btn = QPushButton("grblHAL ayarlarini karta yukle")
        self.upload_btn.setProperty("role", "warn")
        self.read_btn = QPushButton("Karttan oku ($$)")
        for b in (self.save_btn, self.upload_btn, self.read_btn):
            row.addWidget(b)
        row.addStretch(1)
        v.addLayout(row)

        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setPlaceholderText("Karttan okunan $$ ayarlari burada gorunur")
        v.addWidget(self.out, 1)

        self.save_btn.clicked.connect(self.save)
        self.upload_btn.clicked.connect(self.upload)
        self.read_btn.clicked.connect(ctl.read_settings)
        ctl.settings_read.connect(lambda lines: self.out.setPlainText("\n".join(lines)))
        self.refresh()

    def refresh(self) -> None:
        cfg = self.ctl.cfg
        for r, a in enumerate(AXES):
            for c, (key, _) in enumerate(COLS):
                val = cfg.axes[a][key]
                self.table.setItem(r, c, QTableWidgetItem(
                    str(val) if isinstance(val, str) else f"{val:g}"))
        for key, sp in self.io_spins.items():
            sp.setValue(int(cfg.io.get(key, 0)))

    def save(self) -> bool:
        cfg = self.ctl.cfg
        try:
            for r, a in enumerate(AXES):
                for c, (key, _) in enumerate(COLS):
                    text = self.table.item(r, c).text().strip()
                    if key == "home_dir":
                        if text not in ("+", "-"):
                            raise ValueError(f"{a} home yonu '+' veya '-' olmali")
                        cfg.axes[a][key] = text
                    else:
                        cfg.axes[a][key] = float(text.replace(",", "."))
        except ValueError as e:
            QMessageBox.critical(self, "Ayarlar", f"Gecersiz deger: {e}")
            return False
        for key, sp in self.io_spins.items():
            cfg.io[key] = sp.value()
        cfg.save()
        self.ctl.log.emit("info", "Ayarlar machine.json dosyasina kaydedildi")
        return True

    def upload(self) -> None:
        if not self.save():
            return
        cmds = settings_commands(self.ctl.cfg)
        if self.confirm(self, "grblHAL ayarlari",
                        f"{len(cmds)} ayar karta yazilacak:\n\n" + "\n".join(cmds)):
            self.ctl.commands(cmds, "grblHAL ayarlari yukleniyor")

    def set_enabled_for(self, connected: bool, job: bool) -> None:
        self.upload_btn.setEnabled(connected and not job)
        self.read_btn.setEnabled(connected and not job)
