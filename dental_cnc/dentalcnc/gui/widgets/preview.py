"""3D takim yolu onizlemesi (OpenGL gerektirmez).

Noktalar numpy ile dondurulup izdusumu alinir, pyqtgraph.arrayToQPath ile
hizli QPainterPath'e cevrilir. Fare: sol tus dondur, sag/orta tus kaydir,
tekerlek yakinlastir. Calisan isin ilerlemesi ve takim konumu gosterilir.
"""
from __future__ import annotations

import math
from typing import Optional

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

try:
    from pyqtgraph.functions import arrayToQPath
except Exception:  # pragma: no cover - pyqtgraph yoksa yavas yedek
    arrayToQPath = None

from ..workers import Toolpath

C_RAPID = QColor(255, 170, 60, 140)
C_FEED = QColor(80, 180, 255, 210)
C_DONE = QColor(60, 220, 120, 230)
C_TOOL = QColor(255, 80, 80)
C_GRID = QColor(255, 255, 255, 25)


def _path(x: np.ndarray, y: np.ndarray, connect: np.ndarray) -> QPainterPath:
    if len(x) < 2:
        return QPainterPath()
    if arrayToQPath is not None:
        return arrayToQPath(x.astype(np.float64), y.astype(np.float64), connect=connect)
    p = QPainterPath()
    pen_down = False
    for i in range(len(x)):
        if pen_down:
            p.lineTo(float(x[i]), float(y[i]))
        else:
            p.moveTo(float(x[i]), float(y[i]))
        pen_down = bool(connect[i]) if i < len(connect) else False
    return p


class ToolpathView(QWidget):
    view_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(320, 260)
        self.setMouseTracking(True)
        self.tp: Optional[Toolpath] = None
        self.yaw = math.radians(-35)
        self.pitch = math.radians(55)
        self.zoom = 1.0
        self.pan = QPointF(0, 0)
        self.progress_line = 0
        self.tool_pos: Optional[tuple] = None
        self.show_rapid = True
        self._cache = None
        self._drag = None
        self.message = "Dosya acin: hyperDENT .nc"

    # --------------------------------------------------------------- veri
    def set_toolpath(self, tp: Optional[Toolpath]) -> None:
        self.tp = tp
        self.progress_line = 0
        self.fit()

    def set_progress(self, src_line: int) -> None:
        if src_line != self.progress_line:
            self.progress_line = src_line
            self._cache = None
            self.update()

    def set_tool_position(self, wpos: Optional[dict]) -> None:
        self.tool_pos = None if wpos is None else (wpos.get("X", 0), wpos.get("Y", 0), wpos.get("Z", 0))
        self.update()

    def set_view(self, name: str) -> None:
        views = {"iso": (-35, 55), "ust": (0, 0), "on": (0, 90), "yan": (-90, 90)}
        yaw, pitch = views.get(name, (-35, 55))
        self.yaw, self.pitch = math.radians(yaw), math.radians(pitch)
        self.fit()

    def fit(self) -> None:
        self.zoom = 1.0
        self.pan = QPointF(0, 0)
        self._cache = None
        self.update()

    # ---------------------------------------------------------- izdusum
    def _rotation(self) -> np.ndarray:
        cy, sy = math.cos(self.yaw), math.sin(self.yaw)
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)
        rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]], np.float32)
        rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]], np.float32)
        return rx @ rz

    def _project(self, pts: np.ndarray):
        r = self._rotation()
        p = pts @ r.T
        return p[:, 0], -p[:, 1]

    def _transform(self):
        tp = self.tp
        x, y = self._project(tp.pts)
        xmin, xmax, ymin, ymax = float(x.min()), float(x.max()), float(y.min()), float(y.max())
        w, h = max(xmax - xmin, 1e-3), max(ymax - ymin, 1e-3)
        scale = 0.88 * min(self.width() / w, self.height() / h) * self.zoom
        cx = self.width() / 2 + self.pan.x() - scale * (xmin + xmax) / 2
        cy = self.height() / 2 + self.pan.y() - scale * (ymin + ymax) / 2
        return x, y, scale, cx, cy

    def _build(self):
        tp = self.tp
        x, y, s, cx, cy = self._transform()
        sx, sy = x * s + cx, y * s + cy
        nxt = tp.kind[1:]
        n = len(sx)
        rapid = np.zeros(n, np.int32)
        feed = np.zeros(n, np.int32)
        rapid[:-1] = nxt == 0
        feed[:-1] = nxt == 1
        done = np.zeros(n, np.int32)
        if self.progress_line:
            reached = tp.src[1:] <= self.progress_line
            done[:-1] = reached & (nxt == 1)
            feed[:-1] &= ~reached
        self._cache = {
            "rapid": _path(sx, sy, rapid) if self.show_rapid else QPainterPath(),
            "feed": _path(sx, sy, feed),
            "done": _path(sx, sy, done) if done.any() else QPainterPath(),
            "xf": (s, cx, cy),
            "size": (self.width(), self.height(), self.yaw, self.pitch, self.zoom,
                     self.pan.x(), self.pan.y()),
        }

    # ------------------------------------------------------------- cizim
    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#0d1015"))
        p.setRenderHint(QPainter.Antialiasing, False)
        if self.tp is None or self.tp.empty:
            p.setPen(QColor("#6b7383"))
            p.setFont(QFont(self.font().family(), 12))
            p.drawText(self.rect(), Qt.AlignCenter, self.message)
            return
        key = (self.width(), self.height(), self.yaw, self.pitch, self.zoom, self.pan.x(), self.pan.y())
        if self._cache is None or self._cache["size"] != key:
            self._build()
        c = self._cache
        p.setPen(QPen(C_RAPID, 1, Qt.DashLine))
        p.drawPath(c["rapid"])
        p.setPen(QPen(C_FEED, 1))
        p.drawPath(c["feed"])
        if not c["done"].isEmpty():
            p.setPen(QPen(C_DONE, 1.5))
            p.drawPath(c["done"])
        self._draw_axes(p)
        if self.tool_pos is not None:
            s, cx, cy = c["xf"]
            x, y = self._project(np.array([self.tool_pos], np.float32))
            pt = QPointF(float(x[0]) * s + cx, float(y[0]) * s + cy)
            p.setRenderHint(QPainter.Antialiasing, True)
            p.setPen(QPen(C_TOOL, 2))
            p.setBrush(QColor(255, 80, 80, 90))
            p.drawEllipse(pt, 7, 7)
        p.setPen(QColor("#6b7383"))
        info = f"{self.tp.total_points:,} nokta".replace(",", ".")
        if len(self.tp.pts) < self.tp.total_points:
            info += f" (gosterilen {len(self.tp.pts):,})".replace(",", ".")
        p.drawText(QRectF(8, self.height() - 22, self.width() - 16, 18), Qt.AlignLeft, info)
        p.drawText(QRectF(8, self.height() - 22, self.width() - 16, 18), Qt.AlignRight,
                   "Sol: dondur  Sag: kaydir  Tekerlek: yakinlastir  Cift tik: sigdir")

    def _draw_axes(self, p: QPainter) -> None:
        r = self._rotation()
        origin = QPointF(42, self.height() - 48)
        p.setRenderHint(QPainter.Antialiasing, True)
        for vec, col, name in (((1, 0, 0), "#ff6b6b", "X"), ((0, 1, 0), "#6bff8f", "Y"),
                               ((0, 0, 1), "#6bb8ff", "Z")):
            v = r @ np.array(vec, np.float32)
            end = QPointF(origin.x() + 26 * float(v[0]), origin.y() - 26 * float(v[1]))
            p.setPen(QPen(QColor(col), 2))
            p.drawLine(origin, end)
            p.drawText(end + QPointF(3, 3), name)

    # ------------------------------------------------------------- fare
    def mousePressEvent(self, ev) -> None:
        self._drag = (ev.position(), ev.button(), self.yaw, self.pitch, QPointF(self.pan))

    def mouseMoveEvent(self, ev) -> None:
        if not self._drag:
            return
        start, btn, yaw, pitch, pan = self._drag
        d = ev.position() - start
        if btn == Qt.LeftButton:
            self.yaw = yaw + d.x() * 0.01
            self.pitch = min(max(pitch + d.y() * 0.01, 0.0), math.pi)
        else:
            self.pan = pan + d
        self.update()

    def mouseReleaseEvent(self, _ev) -> None:
        self._drag = None

    def mouseDoubleClickEvent(self, _ev) -> None:
        self.fit()

    def wheelEvent(self, ev) -> None:
        f = 1.15 if ev.angleDelta().y() > 0 else 1 / 1.15
        self.zoom = min(max(self.zoom * f, 0.2), 200.0)
        self.update()
