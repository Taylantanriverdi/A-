"""Konum gostergesi (DRO): is ve makine koordinatlari, durum, takim."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QGroupBox, QHBoxLayout, QLabel, QVBoxLayout

from ...config import AXES
from ...grbl import Status
from ..theme import badge_style, state_text

UNITS = {"X": "mm", "Y": "mm", "Z": "mm", "A": "°", "B": "°"}


class DroPanel(QGroupBox):
    def __init__(self, parent=None):
        super().__init__("Konum", parent)
        v = QVBoxLayout(self)
        top = QHBoxLayout()
        self.badge = QLabel("Bağlantı yok")
        self.badge.setStyleSheet(badge_style("Bağlantı yok"))
        self.tool = QLabel("Takım: T0")
        self.tool.setProperty("role", "title")
        top.addWidget(self.badge)
        top.addStretch(1)
        top.addWidget(self.tool)
        v.addLayout(top)

        g = QGridLayout()
        g.setHorizontalSpacing(14)
        hdr_w = QLabel("İş (G54)")
        hdr_m = QLabel("Makine")
        for h in (hdr_w, hdr_m):
            h.setProperty("role", "muted")
        g.addWidget(hdr_w, 0, 1, Qt.AlignRight)
        g.addWidget(hdr_m, 0, 2, Qt.AlignRight)
        self.work, self.mach = {}, {}
        for i, a in enumerate(AXES, 1):
            name = QLabel(a)
            name.setProperty("role", "axis")
            w = QLabel("—")
            w.setProperty("role", "dro")
            w.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            w.setMinimumWidth(150)
            m = QLabel("—")
            m.setProperty("role", "dro_small")
            m.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            m.setMinimumWidth(100)
            u = QLabel(UNITS[a])
            u.setProperty("role", "muted")
            g.addWidget(name, i, 0)
            g.addWidget(w, i, 1)
            g.addWidget(m, i, 2)
            g.addWidget(u, i, 3)
            self.work[a], self.mach[a] = w, m
        v.addLayout(g)

        bottom = QHBoxLayout()
        self.feed = QLabel("F 0")
        self.speed = QLabel("S 0")
        self.alarm = QLabel("")
        self.alarm.setStyleSheet("color:#ff4d4f; font-weight:700;")
        self.alarm.setWordWrap(True)
        for w in (self.feed, self.speed):
            w.setProperty("role", "dro_small")
            bottom.addWidget(w)
        bottom.addStretch(1)
        v.addLayout(bottom)
        v.addWidget(self.alarm)
        self.last_state = "Bağlantı yok"

    def update_status(self, st: Status, alarm: str | None = None) -> None:
        if st.mpos:
            wp = st.wpos
            for a in AXES:
                if a in st.mpos:
                    self.work[a].setText(f"{wp[a]:9.3f}")
                    self.mach[a].setText(f"{st.mpos[a]:9.3f}")
        self.feed.setText(f"F {st.feed:.0f} mm/dk")
        self.speed.setText(f"S {st.speed:.0f} rpm")
        if st.state != self.last_state:
            self.last_state = st.state
            self.badge.setText(state_text(st.state))
            self.badge.setStyleSheet(badge_style(st.state))
        self.alarm.setText(alarm or "")

    def set_disconnected(self) -> None:
        self.last_state = "Bağlantı yok"
        self.badge.setText("Bağlantı yok")
        self.badge.setStyleSheet(badge_style("Bağlantı yok"))
        for a in AXES:
            self.work[a].setText("—")
            self.mach[a].setText("—")
        self.alarm.setText("")

    def set_tool(self, tool: int) -> None:
        self.tool.setText(f"Takım: T{tool}" if tool else "Takım: yok (T0)")
