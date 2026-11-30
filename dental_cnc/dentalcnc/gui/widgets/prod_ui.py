"""Üretim ekranı bileşenleri: kutusuna sığan yazı (FitLabel) ve işin takım sırası şeridi."""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

MONO = ["Consolas", "DejaVu Sans Mono", "Courier New"]
SANS = ["Segoe UI", "DejaVu Sans", "Arial"]


class FitLabel(QWidget):
    """Metni, verilen en büyük boyutu aşmadan kutusuna sığacak en büyük yazı boyutuyla çizer.
    Ölçü QFontMetrics ile gerçekten alınır (Windows/Linux yazı tipi farkı kesilmeye yol açmaz).
    Yazı büyüdükçe pencere büyümez: boyut ipucu küçüktür."""

    def __init__(self, text: str = "", color: str = "#E7E8EA", max_pt: float = 40, min_pt: float = 8,
                 mono: bool = True, bold: bool = True, align=Qt.AlignRight | Qt.AlignVCenter,
                 min_h: int = 24, parent=None):
        super().__init__(parent)
        self._text, self.color, self.max_pt, self.min_pt = text, color, max_pt, min_pt
        self.mono, self.bold, self.align = mono, bold, align
        self._min_h = min_h
        self._cache = None
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumHeight(min_h)

    def sizeHint(self):  # noqa: N802
        return QSize(40, self._min_h)

    def minimumSizeHint(self):  # noqa: N802
        return QSize(20, self._min_h)

    def text(self) -> str:
        return self._text

    def setText(self, t: str) -> None:  # noqa: N802
        if t != self._text:
            self._text = t
            self.update()

    def set_color(self, c: str) -> None:
        if c != self.color:
            self.color = c
            self.update()

    def _font(self, pt: float) -> QFont:
        f = QFont()
        f.setFamilies(MONO if self.mono else SANS)
        f.setPointSizeF(pt)
        f.setBold(self.bold)
        return f

    def _fit(self) -> QFont:
        w, h = self.width() - 4, self.height() - 2
        key = (len(self._text), w, h)
        if self._cache and self._cache[0] == key:
            return self._cache[1]
        sample = self._text if not self.mono else "8" * max(1, len(self._text))   # sabit genislik: en genis hal
        lo, hi = self.min_pt, self.max_pt
        for _ in range(12):
            mid = (lo + hi) / 2
            fm = QFontMetricsF(self._font(mid))
            if fm.horizontalAdvance(sample) <= w and fm.height() <= h:
                lo = mid
            else:
                hi = mid
        f = self._font(lo)
        self._cache = (key, f)
        return f

    def paintEvent(self, ev) -> None:  # noqa: N802
        if not self._text:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setFont(self._fit())
        p.setPen(QColor(self.color))
        p.drawText(QRectF(self.rect()).adjusted(2, 0, -2, 0), int(self.align), self._text)


class ToolSequence(QWidget):
    """İşin takım sırası: T1 → T2 → T3. Biten soluk ✓, çalışan dolu, sıradaki çerçeveli."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.seq: list[int] = []
        self.current = -1           # seq içindeki çalışan takımın sırası (-1: iş yok)
        self.names: dict = {}
        self.setMinimumHeight(30)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def sizeHint(self):  # noqa: N802
        return QSize(200, 30)

    def set_state(self, seq: list, current: int, names: dict) -> None:
        if (seq, current, names) != (self.seq, self.current, self.names):
            self.seq, self.current, self.names = list(seq), current, dict(names)
            self.update()

    def paintEvent(self, ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        f = QFont()
        f.setFamilies(SANS)
        f.setPointSizeF(9.5)
        f.setBold(True)
        p.setFont(f)
        fm = QFontMetricsF(f)
        h = self.height() - 4
        x = 0.0
        if not self.seq:
            p.setPen(QColor("#6B7280"))
            p.drawText(QRectF(self.rect()), int(Qt.AlignLeft | Qt.AlignVCenter), "Takım sırası: iş seçin")
            return
        for i, t in enumerate(self.seq):
            name = self.names.get(t, "")
            label = f"T{t}" + (f"  {name}" if name else "")
            if i < self.current:
                label = "✓ " + label
            w = fm.horizontalAdvance(label) + 22
            if x + w > self.width():
                p.setPen(QColor("#6B7280"))
                p.drawText(QRectF(x, 0, 30, self.height()), int(Qt.AlignVCenter), "…")
                break
            r = QRectF(x, 2, w, h)
            if i == self.current:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#3B82F6"))
                fg = QColor("white")
            elif i < self.current:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#1F2A1F"))
                fg = QColor("#7FBF8F")
            else:
                p.setPen(QPen(QColor("#3A4150"), 1.2))
                p.setBrush(Qt.NoBrush)
                fg = QColor("#C9CDD4")
            p.drawRoundedRect(r, h / 2, h / 2)
            p.setPen(fg)
            p.drawText(r, int(Qt.AlignCenter), label)
            x += w
            if i < len(self.seq) - 1:
                p.setPen(QColor("#4B5260"))
                p.drawText(QRectF(x, 0, 18, self.height()), int(Qt.AlignCenter), "›")
                x += 18
