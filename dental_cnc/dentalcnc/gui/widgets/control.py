"""Makine kontrolu: homing, reset, hold, guvenli hareketler, jog, spindle ve cikislar."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
                               QMessageBox, QPushButton, QSlider, QSpinBox, QVBoxLayout,
                               QWidget)

from ...translator import Translator
from ..controller import MachineController

STEPS = [("0.01", 0.01), ("0.1", 0.1), ("1", 1.0), ("10", 10.0), ("Sürekli", 0.0)]


def _btn(text: str, role: str | None = None, tip: str = "") -> QPushButton:
    b = QPushButton(text)
    if role:
        b.setProperty("role", role)
    if tip:
        b.setToolTip(tip)
    return b


def default_confirm(parent: QWidget, title: str, text: str) -> bool:
    return QMessageBox.question(parent, title, text) == QMessageBox.Yes


class MachinePanel(QGroupBox):
    """Ust duzey makine komutlari."""

    def __init__(self, ctl: MachineController, parent=None):
        super().__init__("Makine", parent)
        self.ctl = ctl
        self.confirm: Callable[[QWidget, str, str], bool] = default_confirm
        g = QGridLayout(self)
        self.home = _btn("HOME (tüm eksenler)", "primary", "Proximity switch ile Z, X, Y, A, B sıfırlama ($H)")
        self.unlock = _btn("Kilit aç ($X)")
        self.reset = _btn("RESET", "", "Yavaşlayarak durur, kartı sıfırlar, alarmı açar (konum korunur)")
        self.hold = _btn("Duraklat (Hold)", "warn")
        self.resume = _btn("Devam", "ok")
        self.stop = _btn("STOP", "danger", "Süren iş/işlemi yavaşlayarak durdurur (konum korunur)")
        self.stop.setMinimumHeight(48)
        self.zsafe = _btn("Z güvenli")
        self.sensor = _btn("Sensöre git")
        self.manual = _btn("Değişim noktası")
        self.park = _btn("Park (G30)")
        g.addWidget(self.home, 0, 0, 1, 2)
        g.addWidget(self.unlock, 0, 2)
        g.addWidget(self.reset, 0, 3)
        g.addWidget(self.hold, 1, 0)
        g.addWidget(self.resume, 1, 1)
        g.addWidget(self.stop, 1, 2, 1, 2)
        g.addWidget(self.zsafe, 2, 0)
        g.addWidget(self.sensor, 2, 1)
        g.addWidget(self.manual, 2, 2)
        g.addWidget(self.park, 2, 3)

        self.home.clicked.connect(self._home)
        self.unlock.clicked.connect(ctl.unlock)
        self.reset.clicked.connect(ctl.reset_machine)
        self.hold.clicked.connect(ctl.feed_hold)
        self.resume.clicked.connect(ctl.resume)
        self.stop.clicked.connect(self._stop)
        self.zsafe.clicked.connect(lambda: ctl.run_lines("Z güvenli", ["GOSUB Z_SAFE"]))
        self.sensor.clicked.connect(self._go_sensor)
        self.manual.clicked.connect(self._go_manual)
        self.park.clicked.connect(lambda: ctl.run_lines("Park (G30)", ["G30"]))
        self.motion_buttons = [self.home, self.unlock, self.zsafe, self.sensor, self.manual, self.park]

    def _home(self) -> None:
        if self.confirm(self, "Homing", "Tüm eksenler sıfırlanacak (Z, X, Y, A, B).\n"
                        "Çalışma alanının boş olduğundan emin misiniz?"):
            self.ctl.home()

    def _stop(self) -> None:
        self.ctl.stop_motion()          # is varsa abort_job, yoksa yavaslayip reset

    def _go_sensor(self) -> None:
        cfg, ctl = self.ctl.cfg, self.ctl

        def ops():
            tr = Translator(cfg, start_tool=ctl.state.tool)
            tr.sensor_check()
            yield tr.g53(Z=cfg.safe_z)
            yield tr.g53(X=cfg.var(4020), Y=cfg.var(4021))
        ctl.run_ops("Sensöre git", ops)

    def _go_manual(self) -> None:
        cfg, ctl = self.ctl.cfg, self.ctl

        def ops():
            tr = Translator(cfg, start_tool=ctl.state.tool)
            g54 = cfg.positions["g54"]
            yield tr.g53(Z=cfg.safe_z)
            yield tr.g53(A=g54["A"], B=g54["B"])
            yield tr.g53(X=cfg.var(4031), Y=cfg.var(4032))
        ctl.run_ops("Manuel değişim noktasına git", ops)

    def set_enabled_for(self, connected: bool, job: bool) -> None:
        for b in self.motion_buttons:
            b.setEnabled(connected and not job)
        for b in (self.reset, self.stop):
            b.setEnabled(connected)
        for b in (self.hold, self.resume):        # is sirasinda DURAKLAT/DEVAM Uretim ekranindan (senkron)
            b.setEnabled(connected and not job)


class JogPanel(QGroupBox):
    def __init__(self, ctl: MachineController, parent=None):
        super().__init__("Jog (elle hareket)", parent)
        self.ctl = ctl
        v = QVBoxLayout(self)

        steps = QHBoxLayout()
        steps.addWidget(QLabel("Adım:"))
        self.step_group = QButtonGroup(self)
        for i, (label, val) in enumerate(STEPS):
            b = QPushButton(label)
            b.setCheckable(True)
            b.setProperty("step", val)
            self.step_group.addButton(b, i)
            steps.addWidget(b)
        self.step_group.button(2).setChecked(True)
        v.addLayout(steps)

        grid = QGridLayout()
        self.buttons = {}
        layout = {("Y", 1): (0, 1), ("X", -1): (1, 0), ("X", 1): (1, 2), ("Y", -1): (2, 1),
                  ("Z", 1): (0, 4), ("Z", -1): (2, 4),
                  ("A", 1): (0, 6), ("A", -1): (2, 6), ("B", 1): (0, 7), ("B", -1): (2, 7)}
        for (axis, d), (r, c) in layout.items():
            b = _btn(f"{axis}{'+' if d > 0 else '−'}", "jog")
            b.setAutoRepeat(False)
            b.pressed.connect(lambda a=axis, dd=d: self._press(a, dd))
            b.released.connect(self._release)
            grid.addWidget(b, r, c)
            self.buttons[(axis, d)] = b
        center = QLabel("XY")
        center.setAlignment(Qt.AlignCenter)
        center.setProperty("role", "muted")
        grid.addWidget(center, 1, 1)
        grid.setColumnMinimumWidth(3, 18)
        grid.setColumnMinimumWidth(5, 18)
        v.addLayout(grid)

        feed = QHBoxLayout()
        feed.addWidget(QLabel("Jog hızı:"))
        self.feed = QSlider(Qt.Horizontal)
        self.feed.setRange(10, 3600)
        self.feed.setValue(1000)
        self.feed_lbl = QLabel("1000 mm/dk")
        self.feed_lbl.setMinimumWidth(90)
        self.feed.valueChanged.connect(lambda val: self.feed_lbl.setText(f"{val} mm/dk"))
        feed.addWidget(self.feed, 1)
        feed.addWidget(self.feed_lbl)
        v.addLayout(feed)
        self._continuous = False

    @property
    def step(self) -> float:
        b = self.step_group.checkedButton()
        return float(b.property("step")) if b else 1.0

    def _press(self, axis: str, d: int) -> None:
        if self.step == 0:
            self._continuous = True
            self.ctl.jog_continuous(axis, d, self.feed.value())
        else:
            self._continuous = False
            self.ctl.jog(axis, d * self.step, self.feed.value())

    def _release(self) -> None:
        if self._continuous:
            self.ctl.jog_cancel()
            self._continuous = False

    def key_jog(self, axis: str, d: int) -> None:
        step = self.step or 1.0
        self.ctl.jog(axis, d * step, self.feed.value())

    def setEnabled(self, on: bool) -> None:  # noqa: N802 - Qt adlandirmasi
        for b in self.buttons.values():
            b.setEnabled(on)


class SpindlePanel(QGroupBox):
    def __init__(self, ctl: MachineController, parent=None):
        super().__init__("Spindle ve çıkışlar", parent)
        self.ctl = ctl
        self.confirm: Callable[[QWidget, str, str], bool] = default_confirm
        g = QGridLayout(self)
        self.rpm = QSpinBox()
        self.rpm.setRange(int(ctl.cfg.spindle["rpm_min"]), int(ctl.cfg.spindle["rpm_max"]))
        self.rpm.setSingleStep(1000)
        self.rpm.setValue(22000)
        self.rpm.setSuffix(" rpm")
        self.on = _btn("Spindle AÇ (M3)", "ok")
        self.off = _btn("Spindle KAPAT (M5)", "danger")
        self.clamp_open = _btn("Pens AÇ", "warn")
        self.clamp_close = _btn("Pens KAPAT")
        self.blow = _btn("Hava üfle")
        self.mist_on = _btn("Soğutma AÇ (M7)")
        self.mist_off = _btn("Soğutma KAPAT (M9)")
        g.addWidget(QLabel("Devir:"), 0, 0)
        g.addWidget(self.rpm, 0, 1)
        g.addWidget(self.on, 0, 2)
        g.addWidget(self.off, 0, 3)
        g.addWidget(self.clamp_open, 1, 0, 1, 2)
        g.addWidget(self.clamp_close, 1, 2)
        g.addWidget(self.blow, 1, 3)
        g.addWidget(self.mist_on, 2, 0, 1, 2)
        g.addWidget(self.mist_off, 2, 2, 1, 2)

        io = ctl.cfg.io
        self.on.clicked.connect(lambda: ctl.command(f"M3 S{self.rpm.value()}", "Spindle AÇ"))
        self.off.clicked.connect(lambda: ctl.command("M5", "Spindle KAPAT"))
        self.clamp_open.clicked.connect(self._open_clamp)
        self.clamp_close.clicked.connect(
            lambda: ctl.commands(["G4 P0", f"M65 P{io['out_clamp_open']}"], "Pens KAPAT"))
        self.blow.clicked.connect(lambda: ctl.commands(
            ["G4 P0", f"M64 P{io['out_blow']}", "G4 P0.5", f"M65 P{io['out_blow']}"], "Hava üfle"))
        self.mist_on.clicked.connect(lambda: ctl.command("M7", "Soğutma AÇ"))
        self.mist_off.clicked.connect(lambda: ctl.command("M9", "Soğutma KAPAT"))
        self.all = [self.on, self.off, self.clamp_open, self.clamp_close, self.blow,
                    self.mist_on, self.mist_off]

    def _open_clamp(self) -> None:
        # Spindle durumu: kartin |A: raporu + kartin isledigi M3/M5 (programlanan
        # devir degil; o deger spindle dururken de dolu olabilir)
        if self.ctl.live.snapshot()["rpm"] > 0:
            QMessageBox.warning(self, "Pens", "Spindle dönerken pens açılamaz. Önce spindle'i durdurun.")
            return
        if not self.confirm(self, "Pens aç", "Pens açılacak, mildeki frez düşebilir.\n"
                            "Frezi tuttuğunuzdan emin misiniz?"):
            return
        port = self.ctl.cfg.io["out_clamp_open"]
        self.ctl.commands(["M5", "G4 P0", f"M64 P{port}"], "Pens AÇ")

    def set_enabled_for(self, connected: bool, job: bool) -> None:
        for b in self.all:
            b.setEnabled(connected and not job)
