"""Baglanti cubugu: USB seri port, Ethernet IP veya sahte kart (demo)."""
from __future__ import annotations

from PySide6.QtCore import QSettings, Signal
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QWidget)

BAUDS = ["115200", "230400", "250000", "460800", "921600"]
# Sahte kartta hareket hizi: 0 = aninda (test), 1 = gercek zaman, n = n kat hizli
DEMO_SPEEDS = [("Anlık", 0.0), ("x1 gerçek zaman", 1.0), ("x2", 2.0), ("x5", 5.0),
               ("x10", 10.0), ("x25", 25.0), ("x100", 100.0)]


def list_serial_ports() -> list[tuple[str, str]]:
    try:
        from serial.tools import list_ports
    except ImportError:
        return []
    out = []
    for p in list_ports.comports():
        desc = p.description or ""
        out.append((p.device, f"{p.device}  {desc}".strip()))
    return out


class ConnectionBar(QWidget):
    connect_requested = Signal(str, str, int)   # tur, hedef, baud
    disconnect_requested = Signal()
    demo_speed_changed = Signal(float)

    def __init__(self, settings: QSettings, parent=None):
        super().__init__(parent)
        self.settings = settings
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)

        self.mode = QComboBox()
        self.mode.addItem("USB (seri)", "serial")
        self.mode.addItem("Ethernet (IP)", "tcp")
        self.mode.addItem("Sahte kart (demo)", "fake")
        self.port = QComboBox()
        self.port.setMinimumWidth(220)
        self.refresh_btn = QPushButton("Yenile")
        self.baud = QComboBox()
        self.baud.addItems(BAUDS)
        self.ip = QLineEdit()
        self.ip.setPlaceholderText("192.168.1.50 veya 192.168.1.50:23")
        self.ip.setMinimumWidth(220)
        self.btn = QPushButton("Bağlan")
        self.btn.setProperty("role", "primary")
        self.btn.setMinimumWidth(130)
        self.speed_lbl = QLabel("Demo hızı:")
        self.speed = QComboBox()
        for label, v in DEMO_SPEEDS:
            self.speed.addItem(label, v)
        self.speed.setToolTip("Sahte kartta işlerin hızı. x1 = gerçek makine süresi.")
        self.info = QLabel("Bağlı değil")
        self.info.setProperty("role", "muted")

        for w in (QLabel("Bağlantı:"), self.mode, self.port, self.refresh_btn, self.baud,
                  self.ip, self.btn, self.speed_lbl, self.speed, self.info):
            lay.addWidget(w)
        lay.addStretch(1)

        self.connected = False
        self.mode.currentIndexChanged.connect(self._mode_changed)
        self.refresh_btn.clicked.connect(self.refresh_ports)
        self.btn.clicked.connect(self._clicked)
        self.speed.currentIndexChanged.connect(self._speed_changed)

        self.refresh_ports()
        self._restore()
        self._mode_changed()

    def _restore(self) -> None:
        mode = self.settings.value("conn/mode", "fake")
        i = self.mode.findData(mode)
        self.mode.setCurrentIndex(max(i, 0))
        self.ip.setText(self.settings.value("conn/ip", ""))
        self.baud.setCurrentText(self.settings.value("conn/baud", "115200"))
        sp = float(self.settings.value("conn/demo_speed", 10.0))
        k = self.speed.findData(sp)
        self.speed.setCurrentIndex(k if k >= 0 else self.speed.findData(10.0))
        port = self.settings.value("conn/port", "")
        j = self.port.findData(port)
        if j >= 0:
            self.port.setCurrentIndex(j)

    def refresh_ports(self) -> None:
        cur = self.port.currentData()
        self.port.clear()
        ports = list_serial_ports()
        for dev, label in ports:
            self.port.addItem(label, dev)
        if not ports:
            self.port.addItem("(port bulunamadı)", "")
        j = self.port.findData(cur)
        if j >= 0:
            self.port.setCurrentIndex(j)

    def _mode_changed(self) -> None:
        m = self.mode.currentData()
        for w in (self.port, self.refresh_btn, self.baud):
            w.setVisible(m == "serial")
        self.ip.setVisible(m == "tcp")
        self.speed_lbl.setVisible(m == "fake")
        self.speed.setVisible(m == "fake")

    def demo_speed(self) -> float:
        return float(self.speed.currentData())

    def _speed_changed(self) -> None:
        self.settings.setValue("conn/demo_speed", self.demo_speed())
        self.demo_speed_changed.emit(self.demo_speed())

    def _clicked(self) -> None:
        if self.connected:
            self.disconnect_requested.emit()
            return
        m = self.mode.currentData()
        target = self.port.currentData() if m == "serial" else self.ip.text().strip()
        if m != "fake" and not target:
            self.info.setText("Port veya IP seçin")
            return
        self.settings.setValue("conn/mode", m)
        self.settings.setValue("conn/ip", self.ip.text().strip())
        self.settings.setValue("conn/baud", self.baud.currentText())
        self.settings.setValue("conn/port", self.port.currentData() or "")
        self.btn.setEnabled(False)
        self.btn.setText("Bağlanılıyor...")
        self.connect_requested.emit(m, target or "", int(self.baud.currentText()))

    def set_connected(self, ok: bool, desc: str) -> None:
        self.connected = ok
        self.btn.setEnabled(True)
        self.btn.setText("Bağlantıyı kes" if ok else "Bağlan")
        self.btn.setProperty("role", "warn" if ok else "primary")
        self.btn.style().unpolish(self.btn)
        self.btn.style().polish(self.btn)
        self.info.setText(desc if ok else "Bağlı değil")
        for w in (self.mode, self.port, self.baud, self.ip, self.refresh_btn):
            w.setEnabled(not ok)
