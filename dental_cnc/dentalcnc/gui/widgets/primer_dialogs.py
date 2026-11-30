"""PrimerMill 2 diyalogları: tehlikeli onay, HOME geri sayımı, yarım iş, yeni blok."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QGridLayout, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QSpinBox, QVBoxLayout)

from ..theme import ERR, GOLD, MUTED, OK, WARN


def _btn(text: str, bg: str, fg: str = "white", h: int = 54) -> QPushButton:
    b = QPushButton(text)
    b.setMinimumHeight(h)
    b.setStyleSheet(f"QPushButton{{background:{bg}; color:{fg}; border-radius:10px; font-size:13pt;"
                    f"font-weight:800; padding:6px 18px;}}")
    return b


class DangerDialog(QDialog):
    """TEHLİKELİ İŞLEM: eski/yeni değerler ve alınan yedek gösterilir; varsayılan VAZGEÇ."""

    def __init__(self, title: str, text: str, rows: list[tuple[str, str, str]], backup: str = "",
                 parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tehlikeli işlem")
        self.setMinimumWidth(620)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 12)
        head = QLabel(f"⚠  TEHLİKELİ İŞLEM — {title}")
        head.setStyleSheet(f"background:{ERR}; color:white; font-size:15pt; font-weight:900; padding:14px 18px;")
        v.addWidget(head)
        body = QVBoxLayout()
        body.setContentsMargins(20, 8, 20, 0)
        lab = QLabel(text)
        lab.setWordWrap(True)
        body.addWidget(lab)
        g = QGridLayout()
        for c, h in enumerate(("DEĞER", "ESKİ", "YENİ")):
            x = QLabel(h)
            x.setStyleSheet(f"color:{MUTED}; font-weight:700;")
            g.addWidget(x, 0, c, Qt.AlignLeft if c == 0 else Qt.AlignRight)
        for r, (name, old, new) in enumerate(rows, 1):
            g.addWidget(QLabel(f"<b>{name}</b>"), r, 0)
            o = QLabel(old)
            n = QLabel(new)
            o.setStyleSheet("font-family:Consolas,monospace;")
            n.setStyleSheet(f"font-family:Consolas,monospace; color:{WARN if old != new else MUTED};")
            g.addWidget(o, r, 1, Qt.AlignRight)
            g.addWidget(n, r, 2, Qt.AlignRight)
        body.addLayout(g)
        if backup:
            b = QLabel(f"🖫  Yedek alındı:  {backup}")
            b.setStyleSheet(f"color:{OK}; font-weight:700;")
            b.setWordWrap(True)
            body.addWidget(b)
        v.addLayout(body)
        row = QHBoxLayout()
        row.setContentsMargins(20, 10, 20, 0)
        self.no = _btn("✕  VAZGEÇ", "#1F242D")
        self.yes = _btn("⚠  EVET, UYGULA", ERR)
        row.addWidget(self.no)
        row.addWidget(self.yes)
        v.addLayout(row)
        self.no.clicked.connect(self.reject)
        self.yes.clicked.connect(self.accept)
        self.no.setDefault(True)
        self.no.setFocus()


class CountdownDialog(QDialog):
    """Açılışta HOME öncesi geri sayım (İPTAL / ŞİMDİ BAŞLA). Süre bitince kabul edilir."""

    def __init__(self, seconds: int, text: str = "HOME (tüm eksenler)", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Otomatik hazırlık")
        self.left = seconds
        v = QVBoxLayout(self)
        self.lab = QLabel()
        self.lab.setAlignment(Qt.AlignCenter)
        self.text = text
        v.addWidget(self.lab)
        row = QHBoxLayout()
        cancel = _btn("İPTAL", "#1F242D")
        now = _btn("ŞİMDİ BAŞLA", "#166534")
        row.addWidget(cancel)
        row.addWidget(now)
        v.addLayout(row)
        cancel.clicked.connect(self.reject)
        now.clicked.connect(self.accept)
        cancel.setFocus()
        self._show()
        self.t = QTimer(self)
        self.t.timeout.connect(self._tick)
        self.t.start(1000)

    def _show(self) -> None:
        self.lab.setText(f"<div style='font-size:13pt'>{self.text}</div>"
                         f"<div style='font-size:44pt; font-weight:900; color:{GOLD}'>{self.left}</div>"
                         f"<div style='color:{MUTED}'>saniye sonra başlayacak. Çalışma alanının boş olduğundan "
                         f"emin olun.</div>")

    def _tick(self) -> None:
        self.left -= 1
        if self.left <= 0:
            self.t.stop()
            self.accept()
        else:
            self._show()


class DevamDialog(QDialog):
    """Yarım kalan iş: KALDIĞI YERDEN / TAKIM BAŞINDAN / BAŞTAN / VAZGEÇ."""

    def __init__(self, name: str, line: int, tool_point: tuple[int, int] | None, when: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Yarım kalan iş")
        self.setMinimumWidth(560)
        self.choice = None
        v = QVBoxLayout(self)
        lab = QLabel(f"<div style='font-size:14pt; font-weight:800'>{name} yarım kalmış</div>"
                     f"<div style='color:{MUTED}'>Son ulaşılan satır {line:,} {('· ' + when) if when else ''}</div>"
                     .replace(",", "."))
        lab.setWordWrap(True)
        v.addWidget(lab)
        b1 = _btn(f"KALDIĞI YERDEN  (satır {line:,})".replace(",", "."), "#166534")
        b1.setToolTip("Gerekli takım takılır/ölçülür, spindle açılır, takım son konuma üstten iner.")
        v.addWidget(b1)
        b1.clicked.connect(lambda: self._pick(line))
        if tool_point:
            n, t = tool_point
            b2 = _btn(f"T{t} BAŞINDAN  (satır {n:,}, en güvenli)".replace(",", "."), "#1D4ED8")
            v.addWidget(b2)
            b2.clicked.connect(lambda: self._pick(n))
        b3 = _btn("BAŞTAN", "#1F242D")
        v.addWidget(b3)
        b3.clicked.connect(lambda: self._pick(1))
        b4 = _btn("VAZGEÇ", "#1F242D", h=44)
        v.addWidget(b4)
        b4.clicked.connect(self.reject)

    def _pick(self, line: int) -> None:
        self.choice = line
        self.accept()


class BlokDialog(QDialog):
    """Yeni blok: diske isim/numara kazıma (PrimerMill 2 'YENİ BLOK')."""

    def __init__(self, default_name: str, has_job: bool, side: str = "9", thickness: float = 18.0, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Yeni blok")
        self.setMinimumWidth(560)
        self.action = None
        v = QVBoxLayout(self)
        v.addWidget(QLabel("<div style='font-size:14pt; font-weight:800'>Yeni blok takıldı</div>"
                           f"<div style='color:{MUTED}'>İsim/numara diskin kenarına, yay üzerine kazınır "
                           "(PrimerMill ile aynı yazı ve referans çizgisi).</div>"))
        g = QGridLayout()
        self.name = QLineEdit(default_name)
        self.name.setMaxLength(10)
        self.thick = QDoubleSpinBox()
        self.thick.setRange(10, 30)
        self.thick.setDecimals(1)
        self.thick.setValue(thickness)
        self.thick.setSuffix(" mm")
        self.depth = QDoubleSpinBox()
        self.depth.setRange(0.05, 0.5)
        self.depth.setSingleStep(0.05)
        self.depth.setValue(0.2)
        self.depth.setSuffix(" mm")
        self.side = QComboBox()
        self.side.addItem("Saat 9", "9")
        self.side.addItem("Saat 3", "3")
        self.side.setCurrentIndex(0 if side == "9" else 1)
        self.tool = QSpinBox()
        self.tool.setRange(1, 6)
        self.tool.setValue(2)
        self.tool.setPrefix("T")
        for r, (lab, w) in enumerate((("İsim (en çok 10)", self.name), ("Disk kalınlığı", self.thick),
                                      ("Kazıma derinliği", self.depth), ("Konum", self.side),
                                      ("Takım", self.tool))):
            g.addWidget(QLabel(lab), r, 0)
            g.addWidget(w, r, 1)
        v.addLayout(g)
        b1 = _btn("KAZI VE İŞE BAŞLA", "#166534")
        b1.setEnabled(has_job)
        if not has_job:
            b1.setToolTip("Önce bir iş seçin")
        b2 = _btn("SADECE İSMİ KAZI", "#1D4ED8")
        b3 = _btn("VAZGEÇ", "#1F242D", h=44)
        for b in (b1, b2, b3):
            v.addWidget(b)
        b1.clicked.connect(lambda: self._act("birlesik"))
        b2.clicked.connect(lambda: self._act("sadece"))
        b3.clicked.connect(self.reject)

    def _act(self, a: str) -> None:
        self.action = a
        self.accept()

    def values(self) -> dict:
        from ...blok import metni_temizle
        return {"metin": metni_temizle(self.name.text()), "kalinlik": self.thick.value(),
                "derin": self.depth.value(), "konum": self.side.currentData(), "takim": self.tool.value()}
