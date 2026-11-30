"""Takim yolu onizlemesini STL'e cevirir.

Onizleme (is koordinatinda XYZ takim ucu yolu) cizgilerden olusur; cizginin
hacmi olmadigi icin takim ucunun gectigi yol `radius` yaricapli bir kureyle
supurulur, voksel izgarasinda doldurulur, hafifce yumusatilip marching cubes
ile yuzeye cevrilir ve ikili (binary) STL olarak yazilir.

Not: Bu, DentalMill'deki gorunumun (takim ucu zarfi) katı modelidir; malzeme
kaldirma simulasyonu (frezelenmis parca) degildir. Onizleme gibi A/B donusleri
hesaba katilmaz (B=180 alt yuz gecisleri ust yuzle ayni koordinatta gorunur).
"""
from __future__ import annotations

import struct
from pathlib import Path
from typing import Callable, Optional

import numpy as np

MAX_CELLS = 24_000_000      # bellek siniri (~100 MB float32)


def _densify(pts: np.ndarray, kind: np.ndarray, step: float, rapid: bool) -> np.ndarray:
    a, b = pts[:-1], pts[1:]
    use = np.ones(len(b), bool) if rapid else (kind[1:] == 1)
    a, b = a[use], b[use]
    if len(a) == 0:
        return np.zeros((0, 3), np.float32)
    seg = b - a
    n = np.maximum(1, np.ceil(np.linalg.norm(seg, axis=1) / step).astype(np.int64))
    rep = np.repeat(np.arange(len(a)), n)
    first = np.cumsum(n) - n
    t = (np.arange(n.sum()) - np.repeat(first, n)) / np.repeat(n, n)
    out = a[rep] + seg[rep] * t[:, None]
    return np.vstack([out, b[-1:]]).astype(np.float32)


def _ball(r: int) -> np.ndarray:
    g = np.arange(-r, r + 1)
    x, y, z = np.meshgrid(g, g, g, indexing="ij")
    return np.argwhere(x * x + y * y + z * z <= r * r + 0.5) - r


def toolpath_to_mesh(pts: np.ndarray, kind: np.ndarray, voxel: float = 0.12,
                     radius: float = 0.35, include_rapid: bool = False,
                     smooth: float = 0.8,
                     progress: Optional[Callable[[int, str], None]] = None):
    """(vertices (N,3), faces (M,3)) dondurur; birim mm, is koordinati."""
    from skimage.filters import gaussian
    from skimage.measure import marching_cubes

    prog = progress or (lambda p, s: None)
    pts = np.asarray(pts, np.float64)
    kind = np.asarray(kind)
    if len(pts) < 2:
        raise ValueError("takim yolu bos")
    sel = pts if include_rapid else pts[np.r_[False, kind[1:] == 1] | np.r_[kind[1:] == 1, False]]
    if len(sel) < 2:
        raise ValueError("kesim (G1) hareketi yok")
    lo = sel.min(0) - radius - 3 * voxel
    hi = sel.max(0) + radius + 3 * voxel
    # izgara cok buyuksa voksel boyunu buyut
    while np.prod(np.ceil((hi - lo) / voxel) + 1) > MAX_CELLS:
        voxel *= 1.15
    shape = tuple(int(v) for v in np.ceil((hi - lo) / voxel) + 1)
    prog(10, f"Yol sikilastiriliyor (voksel {voxel:.2f} mm)")
    dense = _densify(pts, kind, voxel * 0.7, include_rapid)
    idx = np.rint((dense - lo) / voxel).astype(np.int64)
    ok = np.all((idx >= 0) & (idx < np.array(shape)), axis=1)
    idx = np.unique(idx[ok], axis=0)
    prog(30, f"Hacim olusturuluyor ({len(idx):,} nokta)".replace(",", "."))
    occ = np.zeros(shape, bool)
    r = max(1, int(round(radius / voxel)))
    for off in _ball(r):
        j = idx + off
        good = np.all((j >= 0) & (j < np.array(shape)), axis=1)
        j = j[good]
        occ[j[:, 0], j[:, 1], j[:, 2]] = True
    prog(60, "Yuzey yumusatiliyor")
    vol = occ.astype(np.float32)
    del occ
    if smooth > 0:
        vol = gaussian(vol, sigma=smooth, preserve_range=True)
    prog(75, "Yuzey cikariliyor (marching cubes)")
    verts, faces, _n, _v = marching_cubes(vol, level=0.5, spacing=(voxel, voxel, voxel))
    verts += lo
    # Yuzey yonu: normaller disari baksin (isaretli hacim pozitif olmali)
    tri = verts[faces].astype(np.float64)
    if np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() < 0:
        faces = faces[:, ::-1]
    prog(95, "STL yaziliyor")
    return verts.astype(np.float32), faces.astype(np.int64)


def write_stl(path: Path, verts: np.ndarray, faces: np.ndarray, name: str = "DentalMill") -> None:
    tri = verts[faces]                                   # (M,3,3)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    n = np.divide(n, ln, out=np.zeros_like(n), where=ln > 0)
    rec = np.zeros(len(faces), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"] = n
    rec["v"] = tri
    with open(path, "wb") as fh:
        fh.write(name.encode("ascii", "replace")[:80].ljust(80, b" "))
        fh.write(struct.pack("<I", len(faces)))
        fh.write(rec.tobytes())


def toolpath_to_stl(pts, kind, path: Path, **kw) -> dict:
    verts, faces = toolpath_to_mesh(pts, kind, **kw)
    write_stl(Path(path), verts, faces, "DentalMill toolpath " + Path(path).stem)
    size = verts.max(0) - verts.min(0)
    return {"triangles": int(len(faces)), "size": [float(s) for s in size],
            "bytes": Path(path).stat().st_size}
