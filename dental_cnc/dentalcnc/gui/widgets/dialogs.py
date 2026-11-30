"""Operator diyaloglari: manuel takim degisimi ve is duraklamalari."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

STEPS = {
    1: ("1/3  FREZI TUTUN", "Milde takili frezi elinizle tutun.\nDEVAM'a basinca pens havayla ACILIR."),
    2: ("2/3  YENI FREZI TAKIN", "Eski frezi cikarin, yeni frezi pense sonuna kadar takip tutun.\n"
                                 "DEVAM'a basinca pens KAPANIR."),
    3: ("HAVA BEKLENIYOR", "Hava basinci yok. Kompresoru acin."),
    4: ("3/3  OLCULDU", "Frez takildi ve boyu olculdu.\nDEVAM'a basinca KESIM BASLAR."),
}


def describe(code: int) -> tuple[str, str, int]:
    """Eding #4034 istek kodunu (1000+T, 2000+T, 3000+T, 4000+T) aciklar."""
    kind, tool = divmod(code, 1000) if code else (0, 0)
    title, body = STEPS.get(kind, ("ONAY GEREKLI", ""))
    return title, body, tool


class PauseDialog(QDialog):
    def __init__(self, text: str, code: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Operator onayi")
        self.setModal(True)
        self.setMinimumWidth(560)
        title, body, tool = describe(code)
        v = QVBoxLayout(self)
        t = QLabel(title)
        t.setStyleSheet("font-size:20pt; font-weight:800; color:#f5a623;")
        v.addWidget(t)
        if tool:
            tl = QLabel(f"T{tool}")
            tl.setAlignment(Qt.AlignCenter)
            tl.setStyleSheet("font-size:56pt; font-weight:900; color:#2f9bff;")
            v.addWidget(tl)
        if body:
            b = QLabel(body)
            b.setWordWrap(True)
            b.setStyleSheet("font-size:13pt;")
            v.addWidget(b)
        m = QLabel(text)
        m.setWordWrap(True)
        m.setProperty("role", "muted")
        v.addWidget(m)
        row = QHBoxLayout()
        self.cancel = QPushButton("IPTAL (isi durdur)")
        self.cancel.setProperty("role", "danger")
        self.ok = QPushButton("DEVAM")
        self.ok.setProperty("role", "ok")
        for btn in (self.cancel, self.ok):
            btn.setMinimumHeight(56)
            btn.setStyleSheet("font-size:14pt;")
        row.addWidget(self.cancel)
        row.addWidget(self.ok)
        v.addLayout(row)
        self.ok.clicked.connect(self.accept)
        self.cancel.clicked.connect(self.reject)
        self.ok.setDefault(True)
