"""Takımlar › Takım değişimi: yuva kartları ve yuva işlemleri (PrimerMill 2 düzeni)."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QButtonGroup, QGridLayout, QHBoxLayout, QLabel, QMessageBox,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from ...ops import Gcode, Output, SetTool
from ...translator import Translator
from ..theme import ERR, GOLD, MUTED, OFF, OK, RUN, WARN
from .shell import BigButton

SLOTS = ["1", "2", "3", "4", "5", "6", "sensor", "manuel"]
STATE = {"ready": ("✓", "HAZIR", OK), "spindle": ("⫯", "İŞ MİLİNDE", RUN), "unset": ("⚠", "AYARSIZ", WARN),
         "empty": ("–", "BOŞ", OFF)}


class SlotsPage(QWidget):
    def __init__(self, ctl, parent=None):
        super().__init__(parent)
        self.ctl = ctl
        self.confirm: Callable[[QWidget, str, str], bool] = \
            lambda p, t, x: QMessageBox.question(p, t, x) == QMessageBox.Yes
        v = QVBoxLayout(self)
        v.setSpacing(10)
        self.head = QLabel()
        self.head.setStyleSheet("background:#171A21; border:1px solid #2A2F39; border-radius:10px; padding:10px 14px;")
        v.addWidget(self.head)
        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.group = QButtonGroup(self)
        self.cards = {}
        for i, s in enumerate(SLOTS):
            b = QPushButton()
            b.setObjectName("SlotCard")
            b.setCheckable(True)
            b.setMinimumWidth(80)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
            self.group.addButton(b, i)
            cards.addWidget(b)
            self.cards[s] = b
        self.cards["1"].setChecked(True)
        self.group.idClicked.connect(lambda _i: self.refresh())
        v.addLayout(cards)
        self.sel_lbl = QLabel()
        self.sel_lbl.setStyleSheet("font-family:Consolas,monospace; font-size:11pt;")
        v.addWidget(self.sel_lbl)
        g = QGridLayout()
        g.setSpacing(10)
        self.b_take = BigButton("AL", "⇄", "gold")
        self.b_drop = BigButton("FREZİ BIRAK", "∨", "")
        self.b_measure = BigButton("TAKIM BOYUNU ÖLÇ", "↕")
        self.b_wear = BigButton("AŞINMA KONTROLÜ", "⌖")
        self.b_empty = BigButton("İŞ MİLİ BOŞ MU?", "⊥")
        self.b_go = BigButton("YUVAYA GİT", "⚲")
        self.b_approach = BigButton("YAKLAŞ", "∨")
        self.b_up = BigButton("YUKARI", "∧")
        self.b_open = BigButton("PENS AÇ", "⋔", "danger")
        self.b_close = BigButton("PENS KAPAT", "⋔")
        for i, b in enumerate((self.b_take, self.b_drop, self.b_measure, self.b_wear, self.b_empty,
                               self.b_go, self.b_approach, self.b_up, self.b_open, self.b_close)):
            b.setMinimumHeight(92)
            g.addWidget(b, i // 5, i % 5)
        v.addLayout(g)
        v.addStretch(1)
        self.b_take.clicked.connect(self.take)
        self.b_drop.clicked.connect(self.drop)
        self.b_measure.clicked.connect(self.measure)
        self.b_wear.clicked.connect(self.wear)
        self.b_empty.clicked.connect(self.check_empty)
        self.b_go.clicked.connect(self.go)
        self.b_approach.clicked.connect(self.approach)
        self.b_up.clicked.connect(self.up)
        self.b_open.clicked.connect(self.open_clamp)
        self.b_close.clicked.connect(lambda: ctl.commands(
            ["G4 P0", f"M65 P{ctl.cfg.io['out_clamp_open']}"], "Pens kapat"))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(400)
        self.refresh()

    def selected(self) -> str:
        return SLOTS[self.group.checkedId()]

    # ------------------------------------------------------------ eylemler
    def take(self) -> None:
        s = self.selected()
        if s.isdigit() and self.confirm(self, "Takım al", f"T{self.ctl.state.tool} → T{s} takım değişimi yapılacak.\n"
                                        "Kompresör açık mı?"):
            self.ctl.run_lines(f"Takım değiştir T{self.ctl.state.tool} → T{s}", [f"T{s} M6"])

    def wear(self) -> None:
        if self.confirm(self, "Aşınma kontrolü", f"T{self.ctl.state.tool} sensörde ölçülüp referansla "
                        "karşılaştırılacak (M100). Devam edilsin mi?"):
            self.ctl.run_lines("Aşınma kontrolü (M100)", ["M100"])

    def go(self) -> None:
        s = self.selected()
        if self.confirm(self, "Yuvaya git", f"Makine {s.upper()} yuvasının üstüne gidecek (önce Z en üst).\n"
                        "Çalışma alanı boş mu?"):
            self.ctl.go_slot(s)

    def up(self) -> None:
        if self.confirm(self, "Yukarı", "Z ekseni en üste çıkacak. Devam edilsin mi?"):
            self.ctl.spindle_up()

    def drop(self) -> None:
        if self.confirm(self, "Frezi bırak", f"T{self.ctl.state.tool} yuvasına bırakılacak (M6 T0).\n"
                        "Yuvası boş mu, kompresör açık mı?"):
            self.ctl.run_lines("Frezi bırak (T0)", ["T0 M6"])

    def measure(self) -> None:
        if self.ctl.state.tool == 0:
            QMessageBox.warning(self, "Ölçüm", "Milde takım yok (T0).")
            return
        cfg, ctl = self.ctl.cfg, self.ctl
        if not self.confirm(self, "Takım boyu", f"T{ctl.state.tool} sensöre gidip ölçülecek. Devam edilsin mi?"):
            return
        ctl.run_ops("Takım boyu ölçümü", lambda: Translator(cfg, start_tool=ctl.state.tool).sub_user_1())

    def check_empty(self) -> None:
        cfg, ctl = self.ctl.cfg, self.ctl
        if not self.confirm(self, "İş mili boş mu?", "Mil sensöre inip temas olup olmadığına bakılacak.\n"
                            "Devam edilsin mi?"):
            return
        ctl.run_ops("İş mili boş mu?", lambda: Translator(cfg, start_tool=ctl.state.tool).is_empty_tool())

    def approach(self) -> None:
        s = self.selected()
        if not self.confirm(self, "Yaklaş", f"Mil T{s} yuvasındaki frezenin alma yüksekliğine inecek (#4001).\n"
                            "Mil boş ve yuva doğru mu?"):
            return
        why = self.ctl.approach_slot(s)
        if why:
            QMessageBox.information(self, "Yaklaş", why)

    def open_clamp(self) -> None:
        if self.ctl.live.snapshot()["rpm"] > 0:
            QMessageBox.warning(self, "Pens", "Spindle dönerken pens açılamaz. Önce spindle'ı durdurun.")
            return
        if not self.confirm(self, "Pens aç", "Pens açılacak ve mildeki takım T0 (yok) olarak kaydedilecek.\n"
                            "Frezi tuttuğunuzdan emin misiniz?"):
            return
        port = self.ctl.cfg.io["out_clamp_open"]
        self.ctl.run_ops("Pens aç / T0", lambda: [Gcode(text="M5"), Output(port=port, on=True, name="out_clamp_open"),
                                                  SetTool(tool=0)])

    # ------------------------------------------------------------ yenile
    def slot_state(self, s: str) -> str:
        if s.isdigit() and int(s) == self.ctl.state.tool:
            return "spindle"
        if self.ctl.slot_target(s) is None:
            return "unset"
        if s.isdigit() and not self.ctl.cfg.manual_tool_change and not self.ctl.state.tool_info(int(s))["present"]:
            return "empty"
        return "ready"

    def refresh(self) -> None:
        ctl = self.ctl
        st = ctl.state
        t = st.tool
        snap = ctl.live.snapshot()
        mode = "MANUEL" if ctl.cfg.manual_tool_change else "OTOMATİK"
        name = st.tool_info(t)["name"] if t else ""
        self.head.setText(f"<b>⫯ İş milinde: {'T' + str(t) if t else 'boş'}</b>"
                          f"{(' · ' + name) if name else ''}&nbsp;&nbsp;&nbsp;&nbsp;"
                          f"<span style='color:{GOLD}; font-weight:800'>Frez modu: {mode}</span>"
                          f"&nbsp;&nbsp;&nbsp;&nbsp;<span style='color:{MUTED}'>Pens: "
                          f"{'AÇIK' if snap['clamp'] else 'KAPALI'}</span>")
        for s, b in self.cards.items():
            ic, txt, color = STATE[self.slot_state(s)]
            title = f"T{s}" if s.isdigit() else s.upper().replace("SENSOR", "SENSÖR")
            if s.isdigit():
                info = st.tool_info(int(s))
                used = info["used_s"] / 60
                foot = (info["name"] or "") + (f"\n%{100 * used / max(info['life_min'], 1e-6):.0f} ömür" if used else "")
            else:
                foot = "takım boyu" if s == "sensor" else "değişim\nnoktası"
            b.setText(f"{title}\n\n{ic}\n{txt}\n\n{foot}")
            b.setStyleSheet(f"QPushButton#SlotCard{{font-size:11pt; font-weight:800; color:{color if txt != 'HAZIR' else '#E7E8EA'};}}")
        s = self.selected()
        tgt = ctl.slot_target(s)
        if tgt:
            v = ctl.cfg.var
            z = f"   Z(al) {v(4000):.3f}" if s.isdigit() else ""
            self.sel_lbl.setText(f"Seçili: {s.upper()}    X {tgt['X']:.3f}   Y {tgt['Y']:.3f}{z}   "
                                 f"A {tgt['A']:.3f}   B {tgt['B']:.3f}")
        else:
            self.sel_lbl.setText(f"Seçili: {s.upper()}  ·  ayarlı değil (Kalibrasyon sekmesinden kaydedin)")
        con = ctl.is_connected
        busy = ctl.worker.busy or ctl.job_active
        alarm = con and ctl.status.state.startswith("Alarm")
        base = con and not busy and not ctl.estop and not alarm
        why = ("ACİL STOP basılı" if ctl.estop else "kart bağlı değil" if not con else "makine meşgul" if busy
               else "ALARM: önce RESET ya da HOME" if alarm else "")
        ek = {"1": "İ", "2": "Yİ", "3": "Ü", "4": "Ü", "5": "İ", "6": "YI"}   # T1'i, T2'yi, T3'ü ...
        self.b_take.set_text(f"T{s}'{ek[s]} AL" if s.isdigit() else "AL")
        self.b_take.set_state(base and s.isdigit() and int(s) != t,
                              why or ("zaten milde" if s.isdigit() else "takım yuvası seçin"))
        self.b_drop.set_state(base and t != 0, why or "milde frez yok")
        self.b_measure.set_state(base and t != 0, why or "milde frez yok")
        self.b_wear.set_state(base and t != 0, why or "milde frez yok")
        self.b_empty.set_state(base, why)
        self.b_go.set_state(base and tgt is not None, why or "yuva ayarlı değil")
        if t != 0:
            ap_why = f"İş milinde frez var (T{t})"
        elif not s.isdigit():
            ap_why = "yalnız takım yuvalarında"
        elif ctl.last_slot != s:
            ap_why = "önce YUVAYA GİT"
        else:
            ap_why = ""
        self.b_approach.set_state(base and not ap_why, why or ap_why)
        self.b_up.set_state(base, why)
        self.b_open.set_state(base, why or "")
        self.b_close.set_state(con and not ctl.job_active and not ctl.estop, why)
