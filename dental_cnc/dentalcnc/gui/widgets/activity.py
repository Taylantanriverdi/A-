"""İşlem göstergesi: analiz / hesaplama sürerken yüzde çubuğu, geçen süre ve canlılık işareti.

Dönen işaret arayüzün donmadığını, "son ilerleme" süresi de arka plandaki hesabın
ilerlediğini gösterir. Görsel çizmez; çok hafiftir.
"""
from __future__ import annotations

import time
from typing import Optional

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget


class ActivityView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.title = ""
        self.stage = ""
        self.pct: Optional[int] = None       # None: işlem yok
        self.t0 = 0.0
        self.t_last = 0.0                    # son ilerleme bildirimi
        self.idle_lines: list[tuple[str, str]] = [("", "İş seçin")]
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.update)
        self.setMinimumSize(200, 120)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    # ------------------------------------------------------------ durum
    @property
    def active(self) -> bool:
        return self.pct is not None

    def start(self, title: str, stage: str = "") -> None:
        self.title, self.stage, self.pct = title, stage, 0
        self.t0 = self.t_last = time.monotonic()
        self.timer.start()
        self.update()

    def set_progress(self, pct: int, stage: Optional[str] = None) -> None:
        if self.pct is None:
            self.start(self.title or "İşleniyor", stage or "")
        pct = max(0, min(100, int(pct)))
        if pct != self.pct or (stage and stage != self.stage):
            self.t_last = time.monotonic()
        self.pct = pct
        if stage:
            self.stage = stage
        self.update()

    def finish(self, lines: Optional[list[tuple[str, str]]] = None) -> None:
        """İşlem bitti; lines: (etiket, değer) özet satırları."""
        self.pct = None
        self.timer.stop()
        if lines is not None:
            self.idle_lines = lines
        self.update()

    def set_idle(self, lines: list[tuple[str, str]]) -> None:
        self.idle_lines = lines
        if not self.active:
            self.update()

    # ------------------------------------------------------------ çizim
    def paintEvent(self, ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#0B0D11"))
        if self.active:
            self._paint_busy(p)
        else:
            self._paint_idle(p)

    def _paint_idle(self, p: QPainter) -> None:
        W, H = self.width(), self.height()
        f = QFont()
        f.setPointSize(10)
        rows = [r for r in self.idle_lines if r[0] or r[1]]
        lh = 24
        y = max(8, (H - lh * len(rows)) / 2)
        for lab, val in rows:
            if lab:
                f.setBold(False)
                p.setFont(f)
                p.setPen(QColor("#9AA0AA"))
                p.drawText(QRectF(16, y, W * 0.45 - 16, lh), Qt.AlignLeft | Qt.AlignVCenter, lab)
                f.setBold(True)
                p.setFont(f)
                p.setPen(QColor("#E7E8EA"))
                p.drawText(QRectF(W * 0.45, y, W * 0.55 - 16, lh), Qt.AlignRight | Qt.AlignVCenter, val)
            else:
                f.setBold(False)
                p.setFont(f)
                p.setPen(QColor("#9AA0AA"))
                p.drawText(QRectF(0, y, W, lh), Qt.AlignCenter, val)
            y += lh

    def _paint_busy(self, p: QPainter) -> None:
        W, H = self.width(), self.height()
        now = time.monotonic()
        bw = min(W - 40, 440)
        bh = 22
        x0, y0 = (W - bw) / 2, H / 2 - bh / 2
        f = QFont()
        f.setPointSize(10)
        f.setBold(True)
        p.setFont(f)
        # canlılık işareti: arayüz çalıştığı sürece döner
        r = 9
        cx, cy = x0 + r, y0 - 22
        ang = int((now * 360) % 360)
        p.setPen(QPen(QColor("#2A2F39"), 3))
        p.drawEllipse(QRectF(cx - r, cy - r, 2 * r, 2 * r))
        p.setPen(QPen(QColor("#3B82F6"), 3, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(cx - r, cy - r, 2 * r, 2 * r), -ang * 16, 100 * 16)
        p.setPen(QColor("#E7E8EA"))
        p.drawText(QRectF(x0 + 2 * r + 8, cy - 12, bw, 24), Qt.AlignLeft | Qt.AlignVCenter, self.title.upper())
        f.setPointSize(13)
        p.setFont(f)
        p.drawText(QRectF(x0, cy - 14, bw, 28), Qt.AlignRight | Qt.AlignVCenter, f"%{self.pct}")
        # çubuk
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#1E222B"))
        p.drawRoundedRect(QRectF(x0, y0, bw, bh), bh / 2, bh / 2)
        if self.pct:
            p.setBrush(QColor("#3B82F6"))
            p.drawRoundedRect(QRectF(x0, y0, max(bh, bw * self.pct / 100), bh), bh / 2, bh / 2)
        # aşama, geçen süre, son ilerleme
        f.setPointSize(9)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor("#9AA0AA"))
        p.drawText(QRectF(x0, y0 + bh + 6, bw, 18), Qt.AlignLeft | Qt.AlignVCenter, self.stage)
        el = now - self.t0
        p.drawText(QRectF(x0, y0 + bh + 6, bw, 18), Qt.AlignRight | Qt.AlignVCenter,
                   f"geçen {int(el) // 60}:{int(el) % 60:02d}")
        quiet = now - self.t_last
        if quiet > 15:
            p.setPen(QColor("#F5A623"))
            msg = f"{int(quiet)} sn'dir ilerleme yok: büyük satır işleniyor olabilir, bekleyin"
        else:
            p.setPen(QColor("#2ECC71"))
            msg = "çalışıyor (işaret dönüyorsa program donmadı)"
        p.drawText(QRectF(x0, y0 + bh + 26, bw, 18), Qt.AlignCenter, msg)
        if self.pct and self.pct >= 3 and el > 2:
            left = el * (100 - self.pct) / self.pct
            p.setPen(QColor("#9AA0AA"))
            p.drawText(QRectF(x0, y0 + bh + 46, bw, 18), Qt.AlignCenter,
                       f"tahmini kalan ~{int(left) // 60}:{int(left) % 60:02d}")
