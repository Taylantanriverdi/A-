"""Kalibrasyon: yuva, sensor ve degisim noktasi konumlarini kaydetme, #4000-#4006, G54."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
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

KB_STEPS = (0.01, 0.1, 1.0, 5.0, 10.0)
KB_FEED = {"X": 600.0, "Y": 600.0, "Z": 400.0, "A": 1200.0, "B": 1800.0}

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

        # ================= KLAVYE JOG (açılınca ok tuşlarıyla XYZAB)
        kbox = QGroupBox("Klavye ile hareket")
        kl = QVBoxLayout(kbox)
        krow = QHBoxLayout()
        self.kb_btn = QPushButton("⌨  KLAVYE JOG: KAPALI")
        self.kb_btn.setCheckable(True)
        self.kb_btn.setMinimumHeight(44)
        self.kb_btn.toggled.connect(self._kb_toggle)
        krow.addWidget(self.kb_btn)
        krow.addWidget(QLabel("Adım:"))
        self.kb_steps = []
        from PySide6.QtWidgets import QButtonGroup
        self.kb_group = QButtonGroup(self)
        for i, st in enumerate(KB_STEPS):
            b = QPushButton(f"{i + 1}: {st:g}")
            b.setCheckable(True)
            b.setMinimumHeight(36)
            self.kb_group.addButton(b, i)
            krow.addWidget(b)
            self.kb_steps.append(b)
        self.kb_steps[2].setChecked(True)
        kl.addLayout(krow)
        self.kb_help = QLabel("← → X    ↑ ↓ Y    PgUp/PgDn Z    Home/End A    Insert/Delete B    "
                              "1–5 adım (mm / derece)    Esc = ACİL STOP")
        self.kb_help.setStyleSheet("color:#9AA0AA;")
        kl.addWidget(self.kb_help)
        self.kb_pos = QLabel("")
        self.kb_pos.setStyleSheet("font-family:Consolas,monospace; font-size:12pt;")
        kl.addWidget(self.kb_pos)
        v.addWidget(kbox)
        self._kb_shortcuts = []
        for key, axis, sgn in (("Left", "X", -1), ("Right", "X", 1), ("Down", "Y", -1), ("Up", "Y", 1),
                               ("PgDown", "Z", -1), ("PgUp", "Z", 1), ("End", "A", -1), ("Home", "A", 1),
                               ("Delete", "B", -1), ("Insert", "B", 1)):
            sc = QShortcut(QKeySequence(key), self)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.setAutoRepeat(True)
            sc.setEnabled(False)
            sc.activated.connect(lambda a=axis, s=sgn: self._kb_jog(a, s))
            self._kb_shortcuts.append(sc)
        for i in range(len(KB_STEPS)):
            sc = QShortcut(QKeySequence(str(i + 1)), self)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.setEnabled(False)
            sc.activated.connect(lambda n=i: self.kb_steps[n].setChecked(True))
            self._kb_shortcuts.append(sc)

        # ================= OTO KALİBRASYON (dokunmatik pin)
        abox = QGroupBox("Oto kalibrasyon · dokunmatik pin (merkez + saat 3-6-9-12)")
        ag = QGridLayout(abox)
        ag.addWidget(QLabel("Blok kalınlığı:"), 0, 0)
        from PySide6.QtWidgets import QComboBox
        self.cal_t = QComboBox()
        for t in (10.0, 12.0, 18.0):
            self.cal_t.addItem(f"{t:g} mm", t)
        self.cal_t.setCurrentIndex(2)
        ag.addWidget(self.cal_t, 0, 1)
        ag.addWidget(QLabel("Ölçüm yarıçapı:"), 0, 2)
        self.cal_r = QDoubleSpinBox()
        self.cal_r.setRange(5.0, ctl.CAL_R_MAX)
        self.cal_r.setDecimals(1)
        self.cal_r.setValue(35.0)
        self.cal_r.setSuffix(f" mm (en çok {ctl.CAL_R_MAX:g})")
        ag.addWidget(self.cal_r, 0, 3)
        self.cal_probe = QLabel("PROB: —")
        self.cal_probe.setAlignment(Qt.AlignCenter)
        self.cal_probe.setMinimumHeight(36)
        ag.addWidget(self.cal_probe, 0, 4)
        self.cal_measure = QPushButton("1  PİN BOYUNU ÖLÇ (sensör)")
        self.cal_center = QPushButton("2  MERKEZ = ŞU ANKİ KONUM")
        self.cal_run = QPushButton("3  ÖLÇÜMÜ BAŞLAT")
        self.cal_apply = QPushButton("4  UYGULA (yedekli)")
        self.cal_undo = QPushButton("GERİ AL")
        for i, b in enumerate((self.cal_measure, self.cal_center, self.cal_run, self.cal_apply, self.cal_undo)):
            b.setMinimumHeight(42)
            ag.addWidget(b, 1, i)
        self.cal_run.setProperty("role", "primary")
        self.cal_info = QLabel("Pini takın, PİN BOYUNU ÖLÇ'e basın. Sonra klavye jog ile pini bloğun ortasına, "
                               "yüzeyin 1–5 mm üstüne getirip MERKEZ'e basın.")
        self.cal_info.setWordWrap(True)
        ag.addWidget(self.cal_info, 2, 0, 1, 5)
        self.cal_table = QTableWidget(5, 2)
        self.cal_table.setHorizontalHeaderLabels(["Nokta", "Üst yüz Z (iş)"])
        self.cal_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.cal_table.verticalHeader().setVisible(False)
        self.cal_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.cal_table.setMaximumHeight(190)
        ag.addWidget(self.cal_table, 3, 0, 1, 2)
        self.cal_result = QLabel("")
        self.cal_result.setWordWrap(True)
        self.cal_result.setTextFormat(Qt.RichText)
        self.cal_result.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        ag.addWidget(self.cal_result, 3, 2, 1, 3)
        v.addWidget(abox)
        self.cal_center_pos = None      # (x, y, z) is koordinati
        self.cal_last = None            # son hesap
        self.cal_prev = None            # GERİ AL icin onceki degerler
        self.cal_measure.clicked.connect(self.cal_measure_pin)
        self.cal_center.clicked.connect(self.cal_set_center)
        self.cal_run.clicked.connect(self.cal_start)
        self.cal_apply.clicked.connect(self.cal_apply_values)
        self.cal_undo.clicked.connect(self.cal_undo_values)
        self.cal_apply.setEnabled(False)
        self.cal_undo.setEnabled(False)
        ctl.calib_points.connect(self._cal_done)
        from PySide6.QtCore import QTimer
        self._cal_timer = QTimer(self)
        self._cal_timer.timeout.connect(self._cal_tick)
        self._cal_timer.start(200)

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
            list(self.zero_btns.values()) + [self.read_g54_btn, self.write_g54_btn] + \
            [self.cal_measure, self.cal_center, self.cal_run, self.kb_btn]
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

    # ----------------------------------------------------------- klavye jog
    def _kb_toggle(self, on: bool) -> None:
        for sc in self._kb_shortcuts:
            sc.setEnabled(on)
        self.kb_btn.setText("⌨  KLAVYE JOG: AÇIK (ok tuşları makineyi hareket ettirir)" if on else
                            "⌨  KLAVYE JOG: KAPALI")
        self.kb_btn.setStyleSheet("QPushButton{background:#B45309; color:white; font-weight:800;}" if on else "")
        if on:
            self.setFocus()

    def hideEvent(self, ev) -> None:  # noqa: N802 - sayfadan cikinca klavye jog kapanir (guvenlik)
        self.kb_btn.setChecked(False)
        super().hideEvent(ev)

    def kb_step(self) -> float:
        return KB_STEPS[max(0, self.kb_group.checkedId())]

    def _kb_jog(self, axis: str, sign: int) -> None:
        if not self.kb_btn.isChecked():
            return
        self.ctl.jog(axis, sign * self.kb_step(), KB_FEED[axis])

    # ----------------------------------------------------------- oto kalibrasyon
    def _cal_tick(self) -> None:
        st = self.ctl.status
        if self.ctl.is_connected and st.mpos:
            w = st.wpos
            self.kb_pos.setText("İŞ   " + "   ".join(f"{a} {w.get(a, 0):8.3f}" for a in AXES))
        snap = self.ctl.live.snapshot()
        touch = bool(snap.get("pin_probe"))
        self.cal_probe.setText("PROB: TEMAS VAR" if touch else "PROB: temas yok")
        self.cal_probe.setStyleSheet(f"font-weight:800; border-radius:8px; padding:4px;"
                                     f"background:{'#166534' if touch else '#1F242D'}; color:white;")

    def cal_measure_pin(self) -> None:
        from ...translator import Translator
        if not self.confirm(self, "Pin boyu", "Pin sensöre gidip ölçülecek (iş Z'si #4002 olur). Devam?"):
            return
        cfg, ctl = self.ctl.cfg, self.ctl
        ctl.run_ops("Pin boyu ölçümü", lambda: Translator(cfg, start_tool=ctl.state.tool).sub_user_1())
        self.cal_pin_measured = True

    def cal_set_center(self) -> None:
        st = self.ctl.status
        if not self.ctl.is_connected or not st.mpos:
            QMessageBox.warning(self, "Merkez", "Kart bağlı değil veya konum bilinmiyor.")
            return
        w = st.wpos
        self.cal_center_pos = (w["X"], w["Y"], w["Z"])
        t = self.cal_t.currentData()
        above = w["Z"] - t / 2
        self.cal_info.setText(f"Merkez: X {w['X']:.3f}  Y {w['Y']:.3f}  ·  başlangıç Z {w['Z']:.3f} "
                              f"(beklenen üst yüzün ~{above:.1f} mm üstü). ÖLÇÜMÜ BAŞLAT'a basın.")
        if not (0.3 <= above <= self.ctl.CAL_DEPTH_MAX - 1):
            self.cal_info.setText(self.cal_info.text() + f"  ⚠ Pin yüzeyin 1–5 mm üstünde olmalı "
                                  f"(şu an ~{above:.1f} mm): pin boyu ölçüldü mü, kalınlık doğru mu?")

    def cal_start(self) -> None:
        if self.cal_center_pos is None:
            QMessageBox.warning(self, "Oto kalibrasyon", "Önce MERKEZ = ŞU ANKİ KONUM.")
            return
        cx, cy, z0 = self.cal_center_pos
        r = self.cal_r.value()
        why = self.ctl.calib_check(cx, cy, r, z0)
        if why:
            QMessageBox.warning(self, "Oto kalibrasyon", why)
            return
        if not self.confirm(self, "Oto kalibrasyon", f"Pin merkezde ve {r:g} mm yarıçapta saat 3-6-9-12'de "
                            f"yavaşça bloğa dokunacak (en fazla {self.ctl.CAL_DEPTH_MAX:g} mm iner).\n"
                            "Spindle kapalı, A/B düz. Blok iletken ve pin kablosu bağlı mı?"):
            return
        self.cal_table.clearContents()
        self.cal_result.setText("Ölçülüyor…")
        self.ctl.calibrate_probe(cx, cy, r, z0)

    def _cal_done(self, data: dict) -> None:
        from ...autocal import NAMES, compute
        pts = data["points"]
        for i, n in enumerate(NAMES):
            self.cal_table.setItem(i, 0, QTableWidgetItem(n))
            self.cal_table.setItem(i, 1, QTableWidgetItem(f"{pts[n]:.3f}" if n in pts else "—"))
        try:
            res = compute(pts, data["r"], self.cal_t.currentData())
        except ValueError as e:
            self.cal_result.setText(f"<b style='color:#ff4d4f'>{e}</b>")
            return
        self.cal_last = res
        warn = "".join(f"<br><span style='color:#f5a623'>⚠ {w}</span>" for w in res["warn"])
        self.cal_result.setText(
            f"<b>Eğim</b> X {res['sx'] * 1000:+.3f} mm/m · Y {res['sy'] * 1000:+.3f} mm/m<br>"
            f"<b>A düzeltmesi</b> {res['dA']:+.4f}°   <b>B düzeltmesi</b> {res['dB']:+.4f}°<br>"
            f"<b>Üst yüz</b> beklenenden {res['h']:+.3f} mm  →  #4002 {self.ctl.cfg.var(4002):.3f} → "
            f"{self.ctl.cfg.var(4002) - res['h']:.3f}<br>"
            f"<b>Düzlük</b> merkez/kenar farkı {res['bow']:+.3f} mm · kenarlar arası {res['spread']:.3f} mm{warn}")
        self.cal_apply.setEnabled(True)
        self.ctl.log.emit("ok", f"Oto kalibrasyon: dA {res['dA']:+.4f}°, dB {res['dB']:+.4f}°, Z {res['h']:+.3f} mm")

    def cal_apply_values(self, invert: bool = False) -> None:
        res = self.cal_last
        if not res:
            return
        if res["warn"] and not self.confirm(self, "Uyarı var", "Ölçümde uyarı var:\n\n- " + "\n- ".join(res["warn"]) +
                                           "\n\nYine de uygulansın mı? (Önerilen: nedeni giderip tekrar ölçün)"):
            return
        cfg = self.ctl.cfg
        g54 = cfg.positions["g54"]
        k = -1.0 if invert else 1.0
        new = {"A": g54["A"] + k * res["dA"], "B": g54["B"] + k * res["dB"], 4002: cfg.var(4002) - res["h"]}
        rows = [("G54 A", f"{g54['A']:.4f}", f"{new['A']:.4f}"), ("G54 B", f"{g54['B']:.4f}", f"{new['B']:.4f}"),
                ("#4002 sensör iş Z", f"{cfg.var(4002):.3f}", f"{new[4002]:.3f}")]
        if not self._danger("OTO KALİBRASYON UYGULANACAK", "G54 A/B ve #4002 değişecek; G54 karta yazılacak. "
                            "Uygulamadan sonra ÖLÇÜMÜ tekrar başlatın: eğim küçülmeli.", rows):
            return
        self.cal_prev = {"A": g54["A"], "B": g54["B"], 4002: cfg.var(4002)}
        g54["A"], g54["B"] = round(new["A"], 4), round(new["B"], 4)
        cfg.set_var(4002, round(new[4002], 4))
        cfg.save()
        words = " ".join(f"{a}{cfg.mach(a, g54[a]):.4f}" for a in ("A", "B"))
        self.ctl.command(f"G10 L2 P1 {words}", "G54 A/B karta yaz")
        self.ctl.log.emit("ok", f"Oto kalibrasyon uygulandı: G54 A {g54['A']:.4f}  B {g54['B']:.4f}  "
                                f"#4002 {cfg.var(4002):.3f} · pin boyunu yeniden ölçüp tekrar ölçün")
        self.cal_apply.setEnabled(False)
        self.cal_undo.setEnabled(True)
        self.refresh()

    def cal_undo_values(self) -> None:
        prev = self.cal_prev
        if not prev:
            return
        cfg = self.ctl.cfg
        g54 = cfg.positions["g54"]
        rows = [("G54 A", f"{g54['A']:.4f}", f"{prev['A']:.4f}"), ("G54 B", f"{g54['B']:.4f}", f"{prev['B']:.4f}"),
                ("#4002", f"{cfg.var(4002):.3f}", f"{prev[4002]:.3f}")]
        if not self._danger("GERİ AL", "Son oto kalibrasyondan önceki değerlere dönülecek.", rows):
            return
        g54["A"], g54["B"] = prev["A"], prev["B"]
        cfg.set_var(4002, prev[4002])
        cfg.save()
        words = " ".join(f"{a}{cfg.mach(a, g54[a]):.4f}" for a in ("A", "B"))
        self.ctl.command(f"G10 L2 P1 {words}", "G54 A/B karta yaz")
        self.cal_undo.setEnabled(False)
        self.cal_prev = None
        self.refresh()
