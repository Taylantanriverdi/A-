"""Takimlar: takim degistirme, boy olcme, boy kontrolu, pens ac / T0."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QDoubleSpinBox,
                               QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QMessageBox, QPushButton, QRadioButton, QSpinBox,
                               QTableWidget, QVBoxLayout, QWidget)

from ...ops import Gcode, Output, SetTool
from ...translator import Translator
from ..controller import MachineController
from .control import default_confirm


class ToolsTab(QWidget):
    def __init__(self, ctl: MachineController, parent=None):
        super().__init__(parent)
        self.ctl = ctl
        self.confirm: Callable[[QWidget, str, str], bool] = default_confirm
        v = QVBoxLayout(self)

        cur = QGroupBox("Mildeki takım")
        cl = QHBoxLayout(cur)
        self.cur_lbl = QLabel()
        self.cur_lbl.setStyleSheet("font-size:36pt; font-weight:900; color:#2f9bff;")
        self.ref_lbl = QLabel()
        self.ref_lbl.setProperty("role", "muted")
        self.ref_lbl.setWordWrap(True)
        cl.addWidget(self.cur_lbl)
        cl.addWidget(self.ref_lbl, 1)
        v.addWidget(cur)

        mode = QGroupBox("Takım değiştirme modu (#4030)")
        ml = QHBoxLayout(mode)
        self.manual = QRadioButton("Manuel (operatör elle takar)")
        self.auto = QRadioButton("Otomatik (6 yuvalı magazin)")
        grp = QButtonGroup(self)
        grp.addButton(self.manual)
        grp.addButton(self.auto)
        ml.addWidget(self.manual)
        ml.addWidget(self.auto)
        ml.addStretch(1)
        v.addWidget(mode)

        act = QGroupBox("İşlemler")
        g = QGridLayout(act)
        self.tool_spin = QSpinBox()
        self.tool_spin.setRange(0, 99)
        self.tool_spin.setValue(1)
        self.tool_spin.setPrefix("T")
        self.change_btn = QPushButton("Takım değiştir")
        self.change_btn.setProperty("role", "primary")
        self.measure_btn = QPushButton("Takım boyu ölç")
        self.check_btn = QPushButton("Boy kontrolü (M100)")
        self.t0_btn = QPushButton("Pens aç / T0 yap")
        self.t0_btn.setProperty("role", "warn")
        self.set_spin = QSpinBox()
        self.set_spin.setRange(0, 99)
        self.set_spin.setPrefix("T")
        self.set_btn = QPushButton("Mildeki takımı elle ayarla")
        g.addWidget(QLabel("Yeni takım:"), 0, 0)
        g.addWidget(self.tool_spin, 0, 1)
        g.addWidget(self.change_btn, 0, 2)
        g.addWidget(self.measure_btn, 1, 0, 1, 2)
        g.addWidget(self.check_btn, 1, 2)
        g.addWidget(self.t0_btn, 2, 0, 1, 3)
        g.addWidget(QLabel("Kayıt düzelt:"), 3, 0)
        g.addWidget(self.set_spin, 3, 1)
        g.addWidget(self.set_btn, 3, 2)
        v.addWidget(act)

        mag = QGroupBox("Magazin ve frez ömrü")
        mv = QVBoxLayout(mag)
        self.mag = QTableWidget(6, 6)
        self.mag.setHorizontalHeaderLabels(["Magazinde", "Frez (ad / çap)", "Ömür (dk)",
                                            "Kullanılan (dk)", "Kalan", ""])
        self.mag.setVerticalHeaderLabels([f"T{n}" for n in range(1, 7)])
        hh = self.mag.horizontalHeader()
        for c in (0, 2, 3, 4, 5):
            hh.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        self.mag.verticalHeader().setDefaultSectionSize(36)
        self.mag.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.mag.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.mag.setSelectionMode(QAbstractItemView.NoSelection)
        self.mag.setMinimumHeight(6 * 36 + 36)
        self.mag_widgets = {}
        for r in range(6):
            n = r + 1
            present = QCheckBox("var")
            name = QLineEdit()
            name.setPlaceholderText("ör. Ø2.5 küresel")
            life = QDoubleSpinBox()
            life.setRange(1, 10000)
            life.setDecimals(0)
            life.setSuffix(" dk")
            used = QLabel()
            left = QLabel()
            for w in (used, left):
                w.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            reset = QPushButton("Yeni frez")
            reset.setStyleSheet("padding: 2px 10px; min-height: 20px;")
            reset.setToolTip("Kullanılan süreyi sıfırlar (frezi yenisiyle değiştirdiyseniz)")
            for c, w in enumerate((present, name, life, used, left, reset)):
                self.mag.setCellWidget(r, c, w)
            present.toggled.connect(lambda on, nn=n: self._set_tool(nn, present=on))
            name.editingFinished.connect(lambda nn=n, w=name: self._set_tool(nn, name=w.text().strip()))
            life.valueChanged.connect(lambda val, nn=n: self._set_tool(nn, life_min=val))
            reset.clicked.connect(lambda _=False, nn=n: self._reset_tool(nn))
            self.mag_widgets[n] = (present, name, life, used, left)
        mv.addWidget(self.mag)
        self.spindle_lbl = QLabel()
        self.spindle_lbl.setProperty("role", "muted")
        mv.addWidget(self.spindle_lbl)
        v.addWidget(mag)

        help_lbl = QLabel(
            "Takım değiştir: Manuel modda makine değişim noktasına gider, her adımda onay ister, "
            "sonra frezi sensörde ölçer. Otomatik modda eski frezi yuvasına bırakır, yenisini alır ve ölçer.\n"
            "Boy kontrolü: frez sensörde tekrar ölçülür. Kayıtlı boydan farkı "
            "#4005 sınırını aşarsa hata verir (kırık veya aşınmış frez).")
        help_lbl.setWordWrap(True)
        help_lbl.setProperty("role", "muted")
        v.addWidget(help_lbl)
        v.addStretch(1)

        self.manual.toggled.connect(self._mode_changed)
        self.change_btn.clicked.connect(self.change_tool)
        self.measure_btn.clicked.connect(self.measure)
        self.check_btn.clicked.connect(lambda: ctl.run_lines("Boy kontrolü", ["M100"]))
        self.t0_btn.clicked.connect(self.clamp_t0)
        self.set_btn.clicked.connect(self.set_tool)
        ctl.tool_changed.connect(lambda _t: self.refresh())
        self.buttons = [self.change_btn, self.measure_btn, self.check_btn, self.t0_btn]
        self.life_timer = QTimer(self)
        self.life_timer.setInterval(5000)
        self.life_timer.timeout.connect(self.refresh_life)
        self.life_timer.start()
        self.refresh()

    # ------------------------------------------------------ magazin / omur
    def _set_tool(self, n: int, **kw) -> None:
        if getattr(self, "_loading", False):
            return
        self.ctl.state.tool_info(n).update(kw)
        self.ctl.state.save()
        self.refresh_life()

    def _reset_tool(self, n: int) -> None:
        if not self.confirm(self, "Yeni frez", f"T{n} kullanılan süresi sıfırlansın mı?\n"
                            "(Frezi yenisiyle değiştirdiyseniz)"):
            return
        self.ctl.state.tool_info(n)["used_s"] = 0.0
        self.ctl.state.save()
        self.ctl.log.emit("info", f"T{n}: yeni frez, ömür sayacı sıfırlandı")
        self.refresh_life()

    def refresh_life(self) -> None:
        st = self.ctl.state
        self._loading = True
        for n, (present, name, life, used, left) in self.mag_widgets.items():
            t = st.tool_info(n)
            if not present.hasFocus():
                present.setChecked(bool(t["present"]))
            if not name.hasFocus():
                name.setText(t["name"])
            if not life.hasFocus():
                life.setValue(float(t["life_min"]))
            u = t["used_s"] / 60.0
            used.setText(f"{u:.1f}")
            pct = max(0.0, 1 - u / max(t["life_min"], 1e-6))
            color = "#2ecc71" if pct > 0.25 else "#f5a623" if pct > 0.0 else "#ff4d4f"
            left.setText(f"<span style='color:{color}; font-weight:700'>%{pct * 100:.0f}</span>")
        self._loading = False
        self.spindle_lbl.setText(f"Toplam spindle çalışma süresi: {st.spindle_s / 3600:.1f} saat")

    def refresh(self) -> None:
        if hasattr(self, "mag_widgets"):
            self.refresh_life()
        st = self.ctl.state
        self.cur_lbl.setText(f"T{st.tool}")
        refs = ", ".join(f"T{k}: Z {v:.3f}" for k, v in sorted(st.ref_touch.items()) if v is not None)
        self.ref_lbl.setText(f"Kayıtlı ölçümler (sensör temas Z, makine): {refs or 'yok'}")
        manual = self.ctl.cfg.manual_tool_change
        self.manual.blockSignals(True)
        self.manual.setChecked(manual)
        self.auto.setChecked(not manual)
        self.manual.blockSignals(False)
        self.tool_spin.setMaximum(99 if manual else 6)

    def _mode_changed(self) -> None:
        self.ctl.cfg.set_var(4030, 1.0 if self.manual.isChecked() else 0.0)
        self.ctl.cfg.save()
        self.tool_spin.setMaximum(99 if self.manual.isChecked() else 6)
        self.ctl.log.emit("info", "Takım değiştirme modu: " +
                          ("manuel" if self.manual.isChecked() else "otomatik"))

    def change_tool(self) -> None:
        n = self.tool_spin.value()
        self.ctl.run_lines(f"Takım değiştir T{self.ctl.state.tool} -> T{n}", [f"T{n} M6"])

    def measure(self) -> None:
        if self.ctl.state.tool == 0:
            QMessageBox.warning(self, "Ölçüm", "Milde takım yok (T0). Önce takım takın.")
            return
        cfg, ctl = self.ctl.cfg, self.ctl
        ctl.run_ops("Takım boyu ölçümü",
                    lambda: Translator(cfg, start_tool=ctl.state.tool).sub_user_1())

    def clamp_t0(self) -> None:
        if not self.confirm(self, "Pens aç", "Pens açılacak ve mildeki takım T0 (yok) olarak "
                            "kaydedilecek.\nFrezi tuttuğunuzdan emin misiniz?"):
            return
        port = self.ctl.cfg.io["out_clamp_open"]
        self.ctl.run_ops("Pens aç / T0", lambda: [Gcode(text="M5"),
                                                   Output(port=port, on=True, name="out_clamp_open"),
                                                   SetTool(tool=0)])

    def set_tool(self) -> None:
        n = self.set_spin.value()
        self.ctl.set_tool_state(n)
        if self.ctl.is_connected:
            self.ctl.command(f"M61 Q{n}", "Takım kaydı")

    def set_enabled_for(self, connected: bool, job: bool) -> None:
        for b in self.buttons:
            b.setEnabled(connected and not job)
        self.set_btn.setEnabled(not job)
