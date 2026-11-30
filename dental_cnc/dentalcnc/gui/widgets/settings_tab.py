"""Ayarlar: eksen tablosu, I/O esleme, grblHAL $ ayarlarini yukleme/okuma."""
from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import (QDoubleSpinBox, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
                               QMessageBox, QPlainTextEdit, QPushButton, QSpinBox,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ...config import AXES
from ...grbl_settings import grbl_settings
from ..controller import MachineController
from .control import default_confirm

COLS = [("steps_per_unit", "Adım/birim"), ("min", "Min"), ("max", "Max"),
        ("max_rate", "Maks. hız (/dk)"), ("accel", "İvme (/s²)"), ("home_dir", "Home yönü")]
IO_LABELS = {"out_clamp_open": "Pens aç çıkışı (M64/M65 P)",
             "out_blow": "Hava üfleme çıkışı (M64/M65 P)",
             "in_air_pressure": "Hava basıncı girişi (M66 P)"}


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

        obox = QGroupBox("Koordinat ofseti: grblHAL makine = Eding makine + ofset (devreye almada ölçülür)")
        ol = QGridLayout(obox)
        self.off_spins = {}
        for i, a in enumerate(AXES):
            sp = QDoubleSpinBox()
            sp.setRange(-5000, 5000)
            sp.setDecimals(3)
            sp.setPrefix(f"{a}  ")
            ol.addWidget(sp, 0, i)
            self.off_spins[a] = sp
        hint = QLabel("Eding'de konumu bilinen bir noktaya (ör. takım sensörü) gidin; aynı noktada "
                      "DentalMill'in gösterdiği makine konumundan Eding değerini çıkarıp buraya girin. "
                      "Kalibrasyondaki tüm Eding koordinatları bu ofsetle karta çevrilir.")
        hint.setWordWrap(True)
        hint.setProperty("role", "muted")
        ol.addWidget(hint, 1, 0, 1, len(AXES))
        v.addWidget(obox)

        iobox = QGroupBox("I/O eşleme (grblHAL aux port numaraları)")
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
        self.save_btn = QPushButton("Ayarları kaydet")
        self.save_btn.setProperty("role", "primary")
        self.upload_btn = QPushButton("grblHAL ayarlarını karta yükle")
        self.upload_btn.setProperty("role", "warn")
        self.read_btn = QPushButton("Karttan oku ($$)")
        for b in (self.save_btn, self.upload_btn, self.read_btn):
            row.addWidget(b)
        row.addStretch(1)
        v.addLayout(row)

        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setPlaceholderText("Karttan okunan $$ ayarları burada görünür")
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
        for a, sp in self.off_spins.items():
            sp.setValue(float(cfg.machine_offset.get(a, 0.0)))

    def save(self) -> bool:
        cfg = self.ctl.cfg
        try:
            for r, a in enumerate(AXES):
                for c, (key, _) in enumerate(COLS):
                    text = self.table.item(r, c).text().strip()
                    if key == "home_dir":
                        if text not in ("+", "-"):
                            raise ValueError(f"{a} home yönü '+' veya '-' olmalı")
                        cfg.axes[a][key] = text
                    else:
                        cfg.axes[a][key] = float(text.replace(",", "."))
        except ValueError as e:
            QMessageBox.critical(self, "Ayarlar", f"Geçersiz değer: {e}")
            return False
        for key, sp in self.io_spins.items():
            cfg.io[key] = sp.value()
        for a, sp in self.off_spins.items():
            cfg.machine_offset[a] = round(sp.value(), 4)
        cfg.save()
        self.ctl.log.emit("info", "Ayarlar machine.json dosyasına kaydedildi")
        return True

    def upload(self) -> None:
        if not self.save():
            return
        cmds = settings_commands(self.ctl.cfg)
        if self.confirm(self, "grblHAL ayarları",
                        f"{len(cmds)} ayar karta yazılacak:\n\n" + "\n".join(cmds)):
            self.ctl.commands(cmds, "grblHAL ayarları yükleniyor")

    def set_enabled_for(self, connected: bool, job: bool) -> None:
        self.upload_btn.setEnabled(connected and not job)
        self.read_btn.setEnabled(connected and not job)
