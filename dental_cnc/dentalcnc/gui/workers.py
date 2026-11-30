"""Arka plan isleri: dosya analizi (cevir + simule et) ve takim yolu onizlemesi."""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PySide6.QtCore import QThread, Signal

from ..config import MachineConfig
from ..simulator import Simulator
from ..translator import TranslationError, Translator

MAX_PREVIEW_POINTS = 400_000
_WORD = re.compile(r"([GXYZAB])\s*([-+]?(?:\d+\.?\d*|\.\d+))")


@dataclass
class Toolpath:
    pts: np.ndarray      # (N, 3) is koordinati XYZ
    kind: np.ndarray     # (N,) bu noktaya gelen hareket: 0=G0, 1=G1
    src: np.ndarray      # (N,) kaynak satir numarasi
    total_points: int    # azaltma oncesi nokta sayisi

    @property
    def empty(self) -> bool:
        return len(self.pts) < 2


def count_lines(path: Path) -> int:
    n = 0
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            n += chunk.count(b"\n")
    return n


def extract_toolpath(path: Path, progress=None, total: int = 0) -> Toolpath:
    """hyperDENT dosyasindan is koordinatinda XYZ yolunu cikarir (G53 hareketleri haric)."""
    pos = {"X": 0.0, "Y": 0.0, "Z": 0.0}
    motion = 0
    xs, ys, zs, kinds, srcs = [], [], [], [], []
    step = max(1, total // 100)
    with open(path, encoding="latin-1", newline=None) as fh:
        for n, line in enumerate(fh, 1):
            if progress and n % step == 0:
                progress(n)
            s = line.upper()
            if not s or s[0] not in "GXYZAB" or "G53" in s:
                continue
            moved = False
            for L, v in _WORD.findall(s):
                if L == "G":
                    g = float(v)
                    if g in (0.0, 1.0, 2.0, 3.0):
                        motion = int(g)
                elif L in pos:
                    pos[L] = float(v)
                    moved = True
            if moved:
                xs.append(pos["X"]); ys.append(pos["Y"]); zs.append(pos["Z"])
                kinds.append(0 if motion == 0 else 1)
                srcs.append(n)
    pts = np.column_stack([xs, ys, zs]).astype(np.float32) if xs else np.zeros((0, 3), np.float32)
    kind = np.asarray(kinds, np.int8)
    src = np.asarray(srcs, np.int32)
    total_pts = len(pts)
    if total_pts > MAX_PREVIEW_POINTS:
        stride = int(np.ceil(total_pts / MAX_PREVIEW_POINTS))
        keep = np.zeros(total_pts, bool)
        keep[::stride] = True
        keep[-1] = True
        change = np.flatnonzero(np.diff(kind))
        keep[change] = True
        keep[np.minimum(change + 1, total_pts - 1)] = True
        pts, kind, src = pts[keep], kind[keep], src[keep]
    return Toolpath(pts, kind, src, total_pts)


class AnalyzeWorker(QThread):
    """Dosyayi okur: onizleme yolu + ceviri + simulasyon raporu."""

    progress = Signal(int, str)            # yuzde, asama
    preview_ready = Signal(object)         # Toolpath
    finished_ok = Signal(object, int, float)   # SimReport, satir sayisi, sure
    failed = Signal(str)

    def __init__(self, path: Path, cfg: MachineConfig, start_tool: int, parent=None, preview: bool = False):
        super().__init__(parent)
        self.path = Path(path)
        self.cfg = cfg
        self.start_tool = start_tool
        self.preview = preview          # takim yolu onizlemesi (arayuzde gosterilmiyor; varsayilan kapali)

    def run(self) -> None:
        t0 = time.time()
        try:
            total = count_lines(self.path)
            base = 0
            if self.preview:
                base = 40
                tp = extract_toolpath(self.path, lambda n: self.progress.emit(int(40 * n / max(total, 1)),
                                                                              "Önizleme hazırlanıyor"),
                                      total)
                self.preview_ready.emit(tp)
            sim = Simulator(self.cfg)
            tr = Translator(self.cfg, start_tool=self.start_tool)
            step = max(1, total // 100)

            def lines():
                with open(self.path, encoding="latin-1", newline=None) as fh:
                    for n, line in enumerate(fh, 1):
                        if n % 1000 == 0:
                            time.sleep(0.001)   # GIL'i birak: arayuz akici kalsin
                        if n % step == 0:
                            self.progress.emit(base + int((100 - base) * n / max(total, 1)),
                                               f"satır {n:,} / {total:,} kontrol ediliyor".replace(",", "."))
                        yield line

            report = sim.run(tr.translate(lines()))
            self.progress.emit(100, "Hazir")
            self.finished_ok.emit(report, total, time.time() - t0)
        except TranslationError as e:
            self.failed.emit(f"Çeviri hatası: {e}")
        except Exception as e:
            self.failed.emit(f"{type(e).__name__}: {e}")


class Sim3DWorker(QThread):
    """Dosyadan gercekci 3B simulasyon sayfasi uretir (simulasyon/index.html)."""

    progress = Signal(int)          # yuzde
    done = Signal(str)              # index.html yolu
    failed = Signal(str)

    def __init__(self, path: Path, cfg: MachineConfig, start_tool: int, out_dir: Path,
                 total_lines: int = 0, parent=None, stock=None, thickness: float = 18.0):
        super().__init__(parent)
        self.stock, self.thickness = stock, thickness
        self.path = Path(path)
        self.cfg = cfg
        self.start_tool = start_tool
        self.out_dir = Path(out_dir)
        self.total = total_lines

    def run(self) -> None:
        from ..sim3d import simulate_file
        try:
            page = simulate_file(self.cfg, self.path, self.out_dir, self.start_tool,
                                 lambda n: self.progress.emit(int(100 * n / max(self.total, 1))),
                                 stock=self.stock, thickness=self.thickness)
            self.done.emit(str(page))
        except TranslationError as e:
            self.failed.emit(f"Çeviri hatası: {e}")
        except Exception as e:
            self.failed.emit(f"{type(e).__name__}: {e}")


class StlExportWorker(QThread):
    """Onizlemedeki takim yolunu STL'e cevirir (takim ucu zarfi)."""

    progress = Signal(int, str)
    done = Signal(object)            # sonuc sozlugu
    failed = Signal(str)

    def __init__(self, tp: "Toolpath", out: Path, parent=None, **kw):
        super().__init__(parent)
        self.tp = tp
        self.out = Path(out)
        self.kw = kw

    def run(self) -> None:
        try:
            from ..stl_export import toolpath_to_stl
            r = toolpath_to_stl(self.tp.pts, self.tp.kind, self.out,
                                progress=lambda p, s: self.progress.emit(p, s), **self.kw)
            r["path"] = str(self.out)
            self.done.emit(r)
        except ImportError:
            self.failed.emit("scikit-image paketi yok. GUNCELLE.bat ile guncelleyin.")
        except Exception as e:
            self.failed.emit(f"{type(e).__name__}: {e}")


class StockWorker(QThread):
    """Malzeme kaldirma simulasyonu (isin sonunda olusacak parca)."""

    progress = Signal(int)
    done = Signal(object)            # StockResult
    failed = Signal(str)

    def __init__(self, path: Path, cfg: MachineConfig, start_tool: int, thickness: float,
                 tool_names: dict, parent=None):
        super().__init__(parent)
        self.path, self.cfg, self.start_tool = Path(path), cfg, start_tool
        self.thickness, self.tool_names = thickness, tool_names

    def run(self) -> None:
        try:
            from ..stock import compute
            with open(self.path, encoding="latin-1", newline=None) as fh:
                lines = fh.read().splitlines()
            sr = compute(self.cfg, lines, self.thickness, self.tool_names, start_tool=self.start_tool,
                         progress=self.progress.emit)
            self.done.emit(sr)
        except Exception as e:
            self.failed.emit(f"{type(e).__name__}: {e}")
