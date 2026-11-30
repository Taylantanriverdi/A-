"""Parça görünümü: diskin üst ve alt yüzü, kazınan yerler takım rengiyle (çizgi yerine)."""
from __future__ import annotations

from typing import Optional

import numpy as np
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget

from ...stock import TOOL_RGB, StockResult, shaded_rgb


class StockView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.sr: Optional[StockResult] = None
        self.imgs: list = []
        self.upto: Optional[int] = None
        self.message = "Parça görünümü: iş seçin"
        self.busy: Optional[int] = None    # hesaplama yüzdesi (None: hesaplanmıyor)
        self.setMinimumSize(200, 120)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_busy(self, pct: Optional[int]) -> None:
        """Parça hesaplanırken yüzde çubuğu; None: çubuğu kaldır."""
        self.busy = None if pct is None else max(0, min(100, int(pct)))
        self.update()

    def set_stock(self, sr: Optional[StockResult]) -> None:
        self.sr = sr
        if sr is not None:
            self.busy = None
        self.upto = None
        self._render()

    def set_progress(self, line: Optional[int]) -> None:
        """line=None: işin sonu; aksi halde o satıra kadar kazınan kısım."""
        if self.sr is None or line == self.upto:
            return
        self.upto = line
        self._render()

    def _render(self) -> None:
        self.imgs = []
        if self.sr is not None:
            for side in ("top", "bot"):
                a = shaded_rgb(self.sr, side, self.upto)
                h, w, _ = a.shape
                img = QImage(a.data, w, h, 3 * w, QImage.Format_RGB888).copy()
                self.imgs.append(img)
        self.update()

    def paintEvent(self, ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#0B0D11"))
        if self.busy is not None:
            self._paint_bar(p)
            return
        if not self.imgs:
            p.setPen(QColor("#9AA0AA"))
            p.drawText(self.rect(), Qt.AlignCenter, self.message)
            return
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        W, H = self.width(), self.height()
        gap, lab = 10, 18
        side = min((W - 3 * gap) / 2, H - lab - 2 * gap)
        y0 = (H - lab - side) / 2 + lab
        f = QFont()
        f.setPointSize(9)
        f.setBold(True)
        p.setFont(f)
        titles = ("ÜST YÜZ", "ALT YÜZ (disk çevrilmiş)")
        for i, img in enumerate(self.imgs):
            x0 = gap + i * (side + gap) + (W - 2 * side - 3 * gap) / 2
            p.drawImage(QRectF(x0, y0, side, side), img)
            p.setPen(QColor("#9AA0AA"))
            p.drawText(QRectF(x0, y0 - lab, side, lab), Qt.AlignCenter, titles[i])
        # lejant: kullanilan takimlar
        x = 8
        for t in (self.sr.tools if self.sr else []):
            r, g, b = TOOL_RGB.get(t, (150, 150, 150))
            p.fillRect(QRectF(x, H - 16, 12, 12), QColor(r, g, b))
            p.setPen(QColor("#E7E8EA"))
            p.drawText(QRectF(x + 16, H - 18, 40, 16), Qt.AlignLeft | Qt.AlignVCenter, f"T{t}")
            x += 56
        if self.upto is not None:
            p.setPen(QColor("#9AA0AA"))
            p.drawText(QRectF(0, H - 18, W - 8, 16), Qt.AlignRight | Qt.AlignVCenter, f"satır {self.upto:,}".replace(",", "."))

    def _paint_bar(self, p: QPainter) -> None:
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        bw = min(W - 40, 420)
        bh = 22
        x0, y0 = (W - bw) / 2, H / 2 - bh / 2 + 10
        f = QFont()
        f.setPointSize(10)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#9AA0AA"))
        p.drawText(QRectF(x0, y0 - 30, bw, 24), Qt.AlignLeft | Qt.AlignVCenter, "PARÇA HESAPLANIYOR")
        p.setPen(QColor("#E7E8EA"))
        p.drawText(QRectF(x0, y0 - 30, bw, 24), Qt.AlignRight | Qt.AlignVCenter, f"%{self.busy}")
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#1E222B"))
        p.drawRoundedRect(QRectF(x0, y0, bw, bh), bh / 2, bh / 2)
        if self.busy > 0:
            p.setBrush(QColor("#3B82F6"))
            p.drawRoundedRect(QRectF(x0, y0, max(bh, bw * self.busy / 100), bh), bh / 2, bh / 2)
        step = "takım yolu okunuyor" if self.busy < 40 else "kazıma hesaplanıyor" if self.busy < 95 else "tamamlanıyor"
        f.setBold(False)
        f.setPointSize(9)
        p.setFont(f)
        p.setPen(QColor("#9AA0AA"))
        p.drawText(QRectF(x0, y0 + bh + 6, bw, 20), Qt.AlignCenter, step)
