"""Konsol: karttan gelen satirlar, olay gunlugu ve MDI (elle komut)."""
from __future__ import annotations

import html
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHBoxLayout, QLineEdit, QPushButton, QTextEdit, QVBoxLayout,
                               QWidget)

from ...grbl_codes import explain
from ..controller import MachineController

COLORS = {"info": "#c9d1dc", "warn": "#f5a623", "error": "#ff4d4f", "rx": "#7fd1ff",
          "tx": "#9be28f"}
MAX_LINES = 4000


class MdiLine(QLineEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.history: list[str] = []
        self.idx = 0

    def push(self, text: str) -> None:
        if text and (not self.history or self.history[-1] != text):
            self.history.append(text)
        self.idx = len(self.history)

    def keyPressEvent(self, ev) -> None:
        if ev.key() == Qt.Key_Up and self.history:
            self.idx = max(0, self.idx - 1)
            self.setText(self.history[self.idx])
        elif ev.key() == Qt.Key_Down and self.history:
            self.idx = min(len(self.history), self.idx + 1)
            self.setText(self.history[self.idx] if self.idx < len(self.history) else "")
        else:
            super().keyPressEvent(ev)


class ConsoleTab(QWidget):
    def __init__(self, ctl: MachineController, parent=None):
        super().__init__(parent)
        self.ctl = ctl
        v = QVBoxLayout(self)
        self.view = QTextEdit()
        self.view.setReadOnly(True)
        self.view.document().setMaximumBlockCount(MAX_LINES)
        self.view.setStyleSheet("font-family: Consolas, 'DejaVu Sans Mono', monospace; font-size: 10pt;")
        v.addWidget(self.view, 1)
        row = QHBoxLayout()
        self.mdi = MdiLine()
        self.mdi.setPlaceholderText("MDI: G-code veya $ komutu yazın, Enter ile gönderin "
                                    "(orn. G53 G0 Z0, $$, $#)")
        self.send_btn = QPushButton("Gönder")
        self.clear_btn = QPushButton("Temizle")
        row.addWidget(self.mdi, 1)
        row.addWidget(self.send_btn)
        row.addWidget(self.clear_btn)
        v.addLayout(row)
        self.mdi.returnPressed.connect(self.send)
        self.send_btn.clicked.connect(self.send)
        self.clear_btn.clicked.connect(self.view.clear)
        ctl.line_received.connect(
            lambda line: self.append("error" if line.upper().startswith(("ALARM", "ERROR")) else "rx",
                                     explain(line)))
        ctl.log.connect(self.append)

    def append(self, level: str, text: str) -> None:
        color = COLORS.get(level, COLORS["info"])
        ts = time.strftime("%H:%M:%S")
        self.view.append(f"<span style='color:#5b6372'>{ts}</span> "
                         f"<span style='color:{color}'>{html.escape(text)}</span>")

    def send(self) -> None:
        text = self.mdi.text().strip()
        if not text or not self.ctl.is_connected or self.ctl.job_active:
            return
        self.mdi.push(text)
        self.mdi.clear()
        self.append("tx", f"> {text}")
        self.ctl.command(text, f"MDI: {text}")

    def set_enabled_for(self, connected: bool, job: bool) -> None:
        self.mdi.setEnabled(connected and not job)
        self.send_btn.setEnabled(connected and not job)
