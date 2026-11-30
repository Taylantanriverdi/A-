"""Kalibrasyon: yuva, sensor ve degisim noktasi konumlarini kaydetme, #4000-#4006, G54."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QDoubleSpinBox, QGridLayout, QGroupBox,
                               QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton,
                               QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from ...config import AXES
from ..controller import MachineController
from .control import default_confirm

PARAMS = [
    (4000, "Alma Z (pens kapanır), makine Z"),
    (4001, "Yaklaşma Z (yuva üstü), makine Z"),
    (4002, "Sensör temasında iş Z değeri (G92)"),
    (4003, "Prob başlangıç Z (yavaş), makine Z"),
    (4004, "Prob alt sınır Z, makine Z"),
    (4005, "Boy değişimi sınırı (mm)"),
    (4006, "Bırakmadan sonra boş mil kontrolü (1=evet)"),
    (4033, "Manuel değişim noktası Z (0 = en üst)"),
]

VAR_NAMES = {4010: "Yuva X", 4017: "Yuva A", 4018: "Yuva B", 4020: "Sensör X", 4021: "Sensör Y",
             4031: "Değişim X", 4032: "Değişim Y", 4033: "Değişim Z"}
for _t in range(1, 7):
    VAR_NAMES[4010 + _t] = f"T{_t} yuva Y"


class CalibrationTab(QScrollArea):
    def __init__(self, ctl: MachineController, parent=None):
        super().__init__(parent)
        self.ctl = ctl
        self.confirm: Callable[[QWidget, str, str], bool] = default_confirm
        self.setWidgetResizable(True)
        body = QWidget()
        self.setWidget(body)
        v = QVBoxLayout(body)

        pos = QGroupBox("Konum kaydet (makineyi jog ile konuma getirin, sonra butona basın)")
        g = QGridLayout(pos)
        self.slot_btns = []
        for t in range(1, 7):
            b = QPushButton(f"Şu anki konum = Yuva T{t}")
            b.clicked.connect(lambda _=False, tt=t: self.save_slot(tt))
            g.addWidget(b, (t - 1) // 3, (t - 1) % 3)
            self.slot_btns.append(b)
        self.sensor_btn = QPushButton("Şu anki konum = Takım sensörü")
        self.manual_btn = QPushButton("Şu anki konum = Manuel değişim noktası")
        self.pickz_btn = QPushButton("Şu anki Z = Alma Z (#4000)")
        g.addWidget(self.sensor_btn, 2, 0)
        g.addWidget(self.manual_btn, 2, 1)
        g.addWidget(self.pickz_btn, 2, 2)
        v.addWidget(pos)

        self.values = QTableWidget(0, 3)
        self.values.setHorizontalHeaderLabels(["Değişken", "Açıklama", "Değer"])
        self.values.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.values.verticalHeader().setVisible(False)
        self.values.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.values.setMinimumHeight(260)
        box = QGroupBox("Kayıtlı konumlar (Eding makine koordinatı)")
        QVBoxLayout(box).addWidget(self.values)
        v.addWidget(box)

        pbox = QGroupBox("Ölçüm ve değişim parametreleri")
        pg = QGridLayout(pbox)
        self.param_spins = {}
        for i, (n, desc) in enumerate(PARAMS):
            sp = QDoubleSpinBox()
            sp.setRange(-1000, 1000)
            sp.setDecimals(3)
            sp.setValue(ctl.cfg.var(n))
            pg.addWidget(QLabel(f"#{n}"), i, 0)
            pg.addWidget(QLabel(desc), i, 1)
            pg.addWidget(sp, i, 2)
            self.param_spins[n] = sp
        self.save_params_btn = QPushButton("Parametreleri kaydet")
        self.save_params_btn.setProperty("role", "primary")
        pg.addWidget(self.save_params_btn, len(PARAMS), 2)
        v.addWidget(pbox)

        wbox = QGroupBox("İş sıfırı (G54)")
        wl = QGridLayout(wbox)
        self.g54_lbl = QLabel()
        self.g54_lbl.setProperty("role", "dro_small")
        wl.addWidget(self.g54_lbl, 0, 0, 1, 6)
        self.zero_btns = {}
        for i, a in enumerate(AXES):
            b = QPushButton(f"{a} = 0")
            b.clicked.connect(lambda _=False, ax=a: self.zero_axis(ax))
            wl.addWidget(b, 1, i)
            self.zero_btns[a] = b
        self.read_g54_btn = QPushButton("Karttan oku ($#)")
        self.write_g54_btn = QPushButton("Kayıtlı G54'u karta yaz")
        wl.addWidget(self.read_g54_btn, 2, 0, 1, 3)
        wl.addWidget(self.write_g54_btn, 2, 3, 1, 3)
        v.addWidget(wbox)
        v.addStretch(1)

        self.sensor_btn.clicked.connect(self.save_sensor)
        self.manual_btn.clicked.connect(self.save_manual)
        self.pickz_btn.clicked.connect(self.save_pick_z)
        self.save_params_btn.clicked.connect(self.save_params)
        self.read_g54_btn.clicked.connect(ctl.read_offsets)
        self.write_g54_btn.clicked.connect(self.write_g54)
        ctl.offsets_read.connect(self._on_offsets)
        self.need_pos = self.slot_btns + [self.sensor_btn, self.manual_btn, self.pickz_btn] + \
            list(self.zero_btns.values()) + [self.read_g54_btn, self.write_g54_btn]
        self.refresh()

    # ----------------------------------------------------------- yardimci
    def _mpos(self) -> dict | None:
        st = self.ctl.status
        if not self.ctl.is_connected or not st.mpos:
            QMessageBox.warning(self, "Konum", "Kart bağlı değil veya konum bilinmiyor.")
            return None
        return {a: self.ctl.cfg.eding(a, st.mpos[a]) for a in AXES}

    # ---------------------------------------------- yedek + tehlikeli onay
    def backup(self) -> str:
        """Ayar yazmadan once otomatik yedek: yedekler/ayar_YYYYmmdd_HHMMSS.json."""
        import json
        import time
        from pathlib import Path
        cfg = self.ctl.cfg
        base = Path(cfg.path).parent if cfg.path else Path.home()
        d = base / "yedekler"
        d.mkdir(parents=True, exist_ok=True)
        p = d / f"ayar_{time.strftime('%Y%m%d_%H%M%S')}.json"
        p.write_text(json.dumps({"vars": {str(k): v for k, v in sorted(cfg.vars.items())},
                                 "positions": cfg.positions, "machine_offset": cfg.machine_offset},
                                indent=2), encoding="utf-8")
        return str(p.relative_to(base))

    def confirm_danger(self, title: str, text: str, rows: list, backup: str) -> bool:
        from .primer_dialogs import DangerDialog
        return DangerDialog(title, text, rows, backup, self).exec() == DangerDialog.Accepted

    def _danger(self, title: str, text: str, rows: list) -> bool:
        try:
            bk = self.backup()
        except OSError as e:
            QMessageBox.critical(self, "Yedek alınamadı", f"Yedek alınamadığı için değer yazılmadı:\n{e}")
            return False
        return self.confirm_danger(title, text, rows, bk)

    def _store(self, values: dict, what: str) -> None:
        rows = [(f"#{n} {VAR_NAMES.get(n, '')}", f"{self.ctl.cfg.var(n):.3f}", f"{v:.3f}")
                for n, v in values.items()]
        if not self._danger(f"{what.upper()} YAZILACAK", f"{what} kalibrasyona yazılacak.", rows):
            return
        for n, val in values.items():
            self.ctl.cfg.set_var(n, round(val, 4))
        self.ctl.cfg.save()
        self.ctl.log.emit("info", f"{what} kaydedildi: " +
                          ", ".join(f"#{n}={v:.3f}" for n, v in values.items()))
        self.refresh()

    # ------------------------------------------------------------ eylemler
    def save_slot(self, t: int) -> None:
        m = self._mpos()
        if m:
            self._store({4010: m["X"], 4010 + t: m["Y"], 4017: m["A"], 4018: m["B"]},
                        f"Yuva T{t}")

    def save_sensor(self) -> None:
        m = self._mpos()
        if m:
            self._store({4020: m["X"], 4021: m["Y"]}, "Takım sensörü konumu")

    def save_manual(self) -> None:
        m = self._mpos()
        if m:
            self._store({4031: m["X"], 4032: m["Y"], 4033: m["Z"]}, "Manuel değişim noktası")

    def save_pick_z(self) -> None:
        m = self._mpos()
        if m:
            self._store({4000: m["Z"]}, "Alma Z")

    def save_params(self) -> None:
        import copy
        from ...translator import param_problems
        trial = copy.deepcopy(self.ctl.cfg)
        for n, sp in self.param_spins.items():
            trial.set_var(n, sp.value())
        problems = param_problems(trial)
        if problems:
            QMessageBox.critical(self, "Parametreler kaydedilmedi",
                                 "Bu değerlerle makine zarar görebilir:\n\n- " + "\n- ".join(problems))
            self.last_param_error = problems
            return
        self.last_param_error = []
        rows = [(f"#{n}", f"{self.ctl.cfg.var(n):.3f}", f"{sp.value():.3f}") for n, sp in self.param_spins.items()
                if abs(self.ctl.cfg.var(n) - sp.value()) > 1e-9]
        if not rows:
            return
        if not self._danger("ÖLÇÜM PARAMETRELERİ YAZILACAK", "Takım değiştirme/ölçüm parametreleri değişecek.", rows):
            return
        for n, sp in self.param_spins.items():
            self.ctl.cfg.set_var(n, sp.value())
        self.ctl.cfg.save()
        self.ctl.log.emit("info", "Ölçüm parametreleri kaydedildi")
        self.refresh()

    def zero_axis(self, axis: str) -> None:
        if not self.ctl.is_connected:
            return
        st = self.ctl.status
        cur = st.wpos.get(axis) if st.mpos else None
        rows = [(f"G54 {axis}", f"{self.ctl.cfg.positions['g54'][axis]:.3f}",
                 f"{self.ctl.cfg.eding(axis, st.mpos[axis]):.3f}" if st.mpos else "şu anki konum")]
        if not self._danger(f"G54 {axis} YAZILACAK", f"Şu anki konum {axis} ekseninde iş sıfırı olacak"
                            f"{f' (iş {axis} {cur:.3f} → 0)' if cur is not None else ''}.", rows):
            return
        self.ctl.command(f"G10 L20 P1 {axis}0", f"İş sıfırı {axis}")
        self.ctl.read_offsets()

    def write_g54(self) -> None:
        g54 = self.ctl.cfg.positions["g54"]
        words = " ".join(f"{a}{self.ctl.cfg.mach(a, g54[a]):.4f}" for a in AXES)
        rows = [(f"G54 {a}", "kart", f"{g54[a]:.3f}") for a in AXES]
        if self._danger("G54 KARTA YAZILACAK", f"Kayıtlı G54 karta yazılacak: G10 L2 P1 {words}", rows):
            self.ctl.command(f"G10 L2 P1 {words}", "G54 karta yaz")

    def _on_offsets(self, data: dict) -> None:
        g54 = data.get("G54")
        if not g54:
            return
        new = {a: round(self.ctl.cfg.eding(a, g54[a]), 4) for a in AXES if a in g54}
        if new != {a: self.ctl.cfg.positions["g54"].get(a) for a in new}:
            self.ctl.cfg.positions["g54"].update(new)
            self.ctl.cfg.save()
            self.ctl.log.emit("info", "G54 kaydedildi: " +
                              " ".join(f"{a}{v:.3f}" for a, v in new.items()))
        self.refresh()

    def refresh(self) -> None:
        cfg = self.ctl.cfg
        keys = [4010, 4011, 4012, 4013, 4014, 4015, 4016, 4017, 4018, 4020, 4021, 4031, 4032, 4033]
        self.values.setRowCount(len(keys))
        for r, n in enumerate(keys):
            for c, text in enumerate((f"#{n}", VAR_NAMES.get(n, ""), f"{cfg.var(n):.3f}")):
                it = QTableWidgetItem(text)
                if c == 2:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    if cfg.var(n) == 0:
                        it.setForeground(Qt.gray)
                self.values.setItem(r, c, it)
        for n, sp in self.param_spins.items():
            sp.blockSignals(True)
            sp.setValue(cfg.var(n))
            sp.blockSignals(False)
        g = cfg.positions["g54"]
        self.g54_lbl.setText("G54:  " + "   ".join(f"{a} {g[a]:.3f}" for a in AXES))

    def set_enabled_for(self, connected: bool, job: bool) -> None:
        for b in self.need_pos:
            b.setEnabled(connected and not job)
