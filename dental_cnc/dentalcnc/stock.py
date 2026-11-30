"""Malzeme kaldırma simülasyonu: diskin işten sonra alacağı biçim.

Disk (Ø98, kalınlık T) iki yükseklik haritasıyla modellenir: üst yüz (başta +T/2)
ve alt yüz (başta -T/2). Spindle dönerken takım ucunun geçtiği her nokta disk
eksen takımına çevrilir (A eğme, B döndürme; 3B simülasyondaki ile aynı model),
takım ekseni yukarı bakıyorsa üst yüzü, aşağı bakıyorsa (B≈180) alt yüzü keser.
Uç küresel (Ø adından okunur, "düz" yazıyorsa düz uç) kabul edilir.

Her hücre için: son yükseklik, ilk kesildiği kaynak satır (ilerlemeli gösterim)
ve en derin kesen takım saklanır.

Sınırlar: takım ekseni disk normaline paralel kabul edilir (A eğikken kesik
geometri yaklaşıktır), alt kesimler (undercut) temsil edilemez. A/B dönme
merkezleri disk merkezi (iş sıfırı) kabul edilir.
"""
from __future__ import annotations

import math
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Optional

import numpy as np

from .config import AXES, MachineConfig
from .sim3d import _Recorder, yielding
from .translator import Translator

DISK_R = 49.0
DEFAULT_TOOL_R = 0.5


def tool_shape(name: str) -> tuple[float, bool]:
    """Takım adından (ör. 'Ø2.0 küre', 'Ø1 düz') yarıçap ve uç tipi. (yarıçap, küresel_mi)."""
    m = re.search(r"[Øø⌀]?\s*(\d+(?:[.,]\d+)?)", name or "")
    r = float(m.group(1).replace(",", ".")) / 2 if m else DEFAULT_TOOL_R
    if not 0.05 <= r <= 5:
        r = DEFAULT_TOOL_R
    ball = "düz" not in (name or "").lower() and "duz" not in (name or "").lower()
    return r, ball


@dataclass
class StockResult:
    res: float
    x0: float
    y0: float
    n: int
    thickness: float
    top: np.ndarray            # (n, n) float32, NaN = disk dışı
    bot: np.ndarray
    top_line: np.ndarray       # (n, n) int32, 0 = kesilmedi
    bot_line: np.ndarray
    top_tool: np.ndarray       # (n, n) uint8
    bot_tool: np.ndarray
    removed_mm3: float = 0.0
    tools: list = field(default_factory=list)
    crash_lines: list = field(default_factory=list)   # G0 (hizli) ile kalan malzemeye dalinan satirlar
    kin: str = "iso"                                   # kullanilan eksen duzeni
    align: dict = field(default_factory=dict)          # {duzen: ust/alt ortusme orani} (iki yuzlu islerde)

    @property
    def inside(self) -> np.ndarray:
        return ~np.isnan(self.top)

    def grid_xy(self):
        c = self.x0 + (np.arange(self.n) + 0.5) * self.res
        return np.meshgrid(c, c, indexing="ij")


class _CutRecorder(_Recorder):
    """Spindle dönerken yapılan hareketleri iş koordinatında (X Y Z A B) kaydeder."""

    def __init__(self, cfg):
        super().__init__(cfg)
        self.segs: list = []

    def _move_to(self, target, rapid):
        before = [self.work(a) for a in AXES]
        super()._move_to(target, rapid)
        if self.spin and self.tool and not getattr(self, "_probing", False):
            after = [self.work(a) for a in AXES]
            if before != after:
                rot = abs(after[3] - before[3]) > 1e-6 or abs(after[4] - before[4]) > 1e-6
                if rapid and rot:
                    return      # G0 ile A/B donusu: kesim sayilmaz (donme merkezleri sematik)
                flat = all(abs(v) < 0.01 for v in (before[3], before[4], after[3], after[4]))
                # carpisma kontrolu yalniz disk duzken (A=B=0): donme merkezinden bagimsiz
                self.segs.append((before, after, self.tool, self._src or 0, bool(rapid) and flat))


def _rot(axis: str, ang: np.ndarray, x, y, z):
    """Makine ekseni etrafinda saga-el donusu (ang radyan, dizi)."""
    c, s_ = np.cos(ang), np.sin(ang)
    if axis == "X":
        return x, c * y - s_ * z, s_ * y + c * z
    if axis == "Y":
        return c * x + s_ * z, y, -s_ * x + c * z
    return c * x - s_ * y, s_ * x + c * y, z


def _to_disc(p: np.ndarray, a_deg: np.ndarray, b_deg: np.ndarray, kin: str = "iso"):
    """Is koordinati (x,y,z) ve A/B -> disk koordinati (X, Y, yukseklik) + takim ekseninin disk
    normaline gore yonu (z bileseni). Disk tutucu: p = R_A · R_B · disk (A distaki, B icteki eksen).
      iso    : A makine X, B makine Y etrafinda  -> disk = R_Y(-B) · R_X(-A) · p
      legacy : A makine Y, B makine X etrafinda  -> disk = R_X(-B) · R_Y(+A) · p
    3B sayfadaki aG / bG donusleriyle birebir aynidir (template.html KIN)."""
    a, b = np.radians(a_deg), np.radians(b_deg)
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    one = np.ones_like(a)
    if kin == "legacy":
        x, y, z = _rot("Y", a, x, y, z)
        x, y, z = _rot("X", -b, x, y, z)
        tx, ty, tz = _rot("X", -b, *_rot("Y", a, 0 * one, 0 * one, one))
    else:
        x, y, z = _rot("X", -a, x, y, z)
        x, y, z = _rot("Y", -b, x, y, z)
        tx, ty, tz = _rot("Y", -b, *_rot("X", -a, 0 * one, 0 * one, one))
    return np.column_stack([x, y, z]), tz

def compute(cfg: MachineConfig, lines: Iterable[str], thickness: float = 18.0,
            tool_names: Optional[dict] = None, res: float = 0.15, start_tool: int = 0,
            progress: Optional[Callable[[int], None]] = None) -> StockResult:
    tool_names = tool_names or {}
    lines = list(lines)
    total = max(len(lines), 1)
    last = [-1]

    def report(pct: int) -> None:
        if progress and pct != last[0]:
            last[0] = pct
            progress(pct)

    def ops():
        for op in Translator(cfg, start_tool=start_tool).translate(lines):
            if isinstance(op.src, int):
                report(min(40, int(40 * op.src / total)))
            yield op

    rec = _CutRecorder(cfg)
    rec.run(yielding(ops()))
    report(40)
    n = int(math.ceil(2 * DISK_R / res))
    x0 = -n * res / 2
    xs = x0 + (np.arange(n) + 0.5) * res
    gx, gy = np.meshgrid(xs, xs, indexing="ij")
    inside = gx * gx + gy * gy <= DISK_R * DISK_R
    half = thickness / 2.0
    top = np.where(inside, half, np.nan).astype(np.float32).ravel()
    bot = np.where(inside, -half, np.nan).astype(np.float32).ravel()
    big = np.int32(2 ** 31 - 1)
    top_line = np.full(n * n, big, np.int32)
    bot_line = np.full(n * n, big, np.int32)
    top_tool = np.zeros(n * n, np.uint8)
    bot_tool = np.zeros(n * n, np.uint8)
    top_best = top.copy()
    bot_best = bot.copy()

    # yol noktaları (sıklaştırılmış)
    P, A, B, T, L, R = [], [], [], [], [], []
    step = res * 0.7
    for before, after, tool, src, risky in rec.segs:
        b, a = np.array(before), np.array(after)
        d = math.dist(b[:3], a[:3])
        k = max(1, int(math.ceil(d / step)), int(math.ceil(abs(a[3] - b[3]) / 0.5)),
                int(math.ceil(abs(a[4] - b[4]) / 0.5)))
        t = (np.arange(1, k + 1) / k)[:, None]
        pts = b + (a - b) * t
        P.append(pts[:, :3])
        A.append(pts[:, 3])
        B.append(pts[:, 4])
        T.append(np.full(k, tool, np.uint8))
        L.append(np.full(k, src, np.int32))
        R.append(np.full(k, risky, bool))
    if not P:
        return StockResult(res, x0, x0, n, thickness, top.reshape(n, n), bot.reshape(n, n),
                           np.zeros((n, n), np.int32), np.zeros((n, n), np.int32),
                           top_tool.reshape(n, n), bot_tool.reshape(n, n))
    P, A, B = np.concatenate(P), np.concatenate(A), np.concatenate(B)
    T, L, R = np.concatenate(T), np.concatenate(L), np.concatenate(R)
    kin = cfg.kinematics
    align = _alignment(P[~R], A[~R], B[~R], thickness / 2.0)
    if cfg.kinematics_mode == "auto" and align:
        other = "legacy" if kin == "iso" else "iso"
        if align[other] >= 0.5 and align[other] > align[kin] + 0.25:
            kin = other                  # ust ve alt yuz bu duzende denk geliyor
    disc, ty = _to_disc(P, A, B, kin)

    up = ty >= 0
    tools_used = sorted(set(int(x) for x in np.unique(T)))
    work_total = max(int((~R).sum()), 1)
    work_done = 0
    for tool in tools_used:
        r, ball = tool_shape(tool_names.get(tool, ""))
        kr = int(math.ceil(r / res))
        oi, oj = np.meshgrid(np.arange(-kr, kr + 1), np.arange(-kr, kr + 1), indexing="ij")
        rho2 = (oi * res) ** 2 + (oj * res) ** 2
        m = rho2 <= r * r
        oi, oj = oi[m], oj[m]
        dz = (r - np.sqrt(np.maximum(r * r - rho2[m], 0))) if ball else np.zeros(m.sum())
        sel_t = (T == tool) & ~R        # yuzeyi yalniz kesim hareketleri olusturur
        for side_up in (True, False):
            sel = sel_t & (up if side_up else ~up)
            if not sel.any():
                continue
            pts, lines_ = disc[sel], L[sel]
            ci = np.floor((pts[:, 0] - x0) / res).astype(np.int64)
            cj = np.floor((pts[:, 1] - x0) / res).astype(np.int64)
            chunk = max(1, 3_000_000 // max(len(oi), 1))
            for s0 in range(0, len(pts), chunk):
                work_done += min(chunk, len(pts) - s0)
                report(40 + int(55 * work_done / work_total))
                ii = (ci[s0:s0 + chunk, None] + oi[None, :]).ravel()
                jj = (cj[s0:s0 + chunk, None] + oj[None, :]).ravel()
                z = pts[s0:s0 + chunk, 2:3]
                h = (z + dz[None, :] if side_up else z - dz[None, :]).ravel().astype(np.float32)
                ln = np.repeat(lines_[s0:s0 + chunk], len(oi))
                ok = (ii >= 0) & (ii < n) & (jj >= 0) & (jj < n)
                idx = ii[ok] * n + jj[ok]
                h, ln = h[ok], ln[ok]
                if side_up:
                    cut = h < top[idx]
                    idx_c, h_c, ln_c = idx[cut], h[cut], ln[cut]
                    np.minimum.at(top_line, idx_c, ln_c)
                    np.minimum.at(top, idx_c, h_c)
                    better = h_c < top_best[idx_c]
                    top_tool[idx_c[better]] = tool
                    np.minimum.at(top_best, idx_c[better], h_c[better])
                else:
                    cut = h > bot[idx]
                    idx_c, h_c, ln_c = idx[cut], h[cut], ln[cut]
                    np.minimum.at(bot_line, idx_c, ln_c)
                    np.maximum.at(bot, idx_c, h_c)
                    better = h_c > bot_best[idx_c]
                    bot_tool[idx_c[better]] = tool
                    np.maximum.at(bot_best, idx_c[better], h_c[better])
    # carpisma kontrolu: hizli hareket / A-B donusu sirasinda takim ucu, isin sonunda hala
    # duran malzemenin icine girdi mi? (kesilmis cepten geri cekilme carpisma degildir)
    crash = []
    if R.any():
        pr, lr = disc[R], L[R]
        ci = np.floor((pr[:, 0] - x0) / res).astype(np.int64)
        cj = np.floor((pr[:, 1] - x0) / res).astype(np.int64)
        ok = (ci >= 0) & (ci < n) & (cj >= 0) & (cj < n)
        idx = ci[ok] * n + cj[ok]
        z = pr[ok, 2]
        hit = (z < top[idx] - 0.05) & (z > bot[idx] + 0.05)
        crash = sorted(set(int(x) for x in lr[ok][hit]))
    # üst ve alt yüz birbirini geçtiyse (delik): üst = alt
    over = top < bot
    top[over] = bot[over]
    top_line[top_line == big] = 0
    bot_line[bot_line == big] = 0
    ins = inside.ravel()
    removed = float(np.nansum((half - top[ins]) + (bot[ins] + half)) * res * res)
    report(100)
    return StockResult(res, x0, x0, n, thickness, top.reshape(n, n), bot.reshape(n, n),
                       top_line.reshape(n, n), bot_line.reshape(n, n),
                       top_tool.reshape(n, n), bot_tool.reshape(n, n), removed, tools_used, crash,
                       kin, align)


def _alignment(P: np.ndarray, A: np.ndarray, B: np.ndarray, half: float, cell: float = 1.0) -> dict:
    """Iki yuzlu islerde ust ve alt yuzden kesilen bolgelerin (disk duzleminde) ortusmesi, her
    eksen duzeni icin. Ayni restorasyonun ust ve alt yuzu ayni yerdedir: dogru duzende ortusme
    yuksek, yanlista dusuktur. Tek yuzlu islerde bos sozluk."""
    out = {}
    if len(P) == 0:
        return out
    step = max(1, len(P) // 400000)
    P, A, B = P[::step], A[::step], B[::step]
    for k in ("iso", "legacy"):
        d, tz = _to_disc(P, A, B, k)
        top = (tz > 0.5) & (d[:, 2] < half - 0.05)
        bot = (tz < -0.5) & (d[:, 2] > -half + 0.05)
        if top.sum() < 50 or bot.sum() < 50:
            return {}
        n = int(2 * DISK_R / cell) + 2

        def occ(m):
            g = np.zeros((n, n), bool)
            ij = np.floor((d[m, :2] + DISK_R) / cell).astype(int).clip(0, n - 1)
            g[ij[:, 0], ij[:, 1]] = True
            return g
        t, b = occ(top), occ(bot)
        out[k] = round(float((t & b).sum()) / max(1, min(t.sum(), b.sum())), 3)
    return out


# ---------------------------------------------------------------- STL
def to_mesh(sr: StockResult, step: int = 1):
    """Kapalı yüzey: üst ızgara + alt ızgara + disk kenarı. (vertices, faces)."""
    top = sr.top[::step, ::step]
    bot = sr.bot[::step, ::step]
    n = top.shape[0]
    res = sr.res * step
    c = sr.x0 + (np.arange(n) + 0.5) * res
    gx, gy = np.meshgrid(c, c, indexing="ij")
    valid = ~np.isnan(top)
    vid = -np.ones((n, n), np.int64)
    vid[valid] = np.arange(valid.sum())
    nv = int(valid.sum())
    vt = np.column_stack([gx[valid], gy[valid], top[valid]])
    vb = np.column_stack([gx[valid], gy[valid], bot[valid]])
    verts = np.vstack([vt, vb]).astype(np.float32)
    a, b_, c_, d = vid[:-1, :-1], vid[1:, :-1], vid[1:, 1:], vid[:-1, 1:]
    q = (a >= 0) & (b_ >= 0) & (c_ >= 0) & (d >= 0)
    a, b_, c_, d = a[q], b_[q], c_[q], d[q]
    ft = np.vstack([np.column_stack([a, b_, c_]), np.column_stack([a, c_, d])])
    fb = np.vstack([np.column_stack([a, c_, b_]), np.column_stack([a, d, c_])]) + nv
    # kenar: dörtgen hücre kümesinin sınır kenarları
    edges = {}
    for f in np.column_stack([a, b_, c_, d]):
        for i in range(4):
            e = (int(f[i]), int(f[(i + 1) % 4]))
            k = (min(e), max(e))
            edges[k] = None if k in edges else e
    side = []
    for e in edges.values():
        if e is None:
            continue
        u, v = e
        side.append((u, v + nv, v))
        side.append((u, u + nv, v + nv))
    faces = np.vstack([ft, fb, np.array(side, np.int64).reshape(-1, 3)])
    tri = verts[faces].astype(np.float64)
    if np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() < 0:
        faces = faces[:, ::-1]
    return verts, faces


def write_stl(sr: StockResult, path: Path, step: int = 1) -> dict:
    from .stl_export import write_stl as _w
    verts, faces = to_mesh(sr, step)
    _w(Path(path), verts, faces, "DentalMill parca " + Path(path).stem)
    return {"triangles": int(len(faces)), "bytes": Path(path).stat().st_size,
            "size": [float(x) for x in verts.max(0) - verts.min(0)], "path": str(path)}


# ---------------------------------------------------------------- görüntü
# 3B sayfadaki makine renkleriyle (mavi XYZ, turuncu A, mor B, kirmizi prob) karismaz
TOOL_RGB = {1: (24, 163, 91), 2: (10, 165, 200), 3: (214, 51, 108), 4: (132, 204, 22),
            5: (161, 98, 7), 6: (107, 114, 128)}
STOCK_RGB = (237, 230, 216)


def shaded_rgb(sr: StockResult, side: str = "top", upto_line: Optional[int] = None) -> np.ndarray:
    """Üstten görünüm: gölgeli, kesilen yerler takım rengiyle (n, n, 3) uint8.
    upto_line verilirse yalnız o satıra kadar kesilen hücreler kesik gösterilir."""
    h = sr.top if side == "top" else -sr.bot
    ln = sr.top_line if side == "top" else sr.bot_line
    tl = sr.top_tool if side == "top" else sr.bot_tool
    half = sr.thickness / 2
    hh = np.where(np.isnan(h), half, h)
    cut = ln > 0
    if upto_line is not None:
        cut &= ln <= upto_line
    hh = np.where(cut, hh, half)
    gx, gy = np.gradient(hh, sr.res)
    # ışık: sol üstten
    nx, ny, nz = -gx, -gy, np.ones_like(hh)
    norm = np.sqrt(nx * nx + ny * ny + nz * nz)
    light = (nx * -0.45 + ny * 0.45 + nz * 0.77) / norm
    shade = np.clip(0.35 + 0.75 * light, 0.2, 1.15)
    base = np.empty(hh.shape + (3,), np.float32)
    base[:] = STOCK_RGB
    depth = np.clip((half - hh) / max(sr.thickness, 1e-6), 0, 1)
    for t, rgb in TOOL_RGB.items():
        m = cut & (tl == t)
        if m.any():
            col = np.array(rgb, np.float32)
            base[m] = col * (1.0 - 0.45 * depth[m, None]) + 40 * (1 - depth[m, None])
    img = np.clip(base * shade[..., None], 0, 255)
    img[np.isnan(h)] = (15, 17, 21)
    # Görüntü: satır = Y (yukarı +Y), sütun = X. Alt yüz, disk X ekseni etrafında çevrilmiş
    # gibi (alttan bakış) gösterilir: Y ters.
    img = img.transpose(1, 0, 2)
    if side == "top":
        img = np.flipud(img)
    return np.ascontiguousarray(img.astype(np.uint8))


def payload(sr: StockResult, step: int = 2) -> dict:
    """3B sayfa icin seyreltilmis yukseklik haritasi (base64): yukseklik mm*100 (int16,
    -32768 = disk disi), ilk kesildigi satir (int32), takim (uint8)."""
    import base64

    def b64(a):
        return base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()

    out = {"n": int(sr.top[::step, ::step].shape[0]), "res": sr.res * step, "x0": sr.x0 + sr.res * (step - 1) / 2,
           "T": sr.thickness, "tools": sr.tools, "crash": sr.crash_lines[:20], "kin": sr.kin}
    for side, h, ln, tl in (("top", sr.top, sr.top_line, sr.top_tool), ("bot", sr.bot, sr.bot_line, sr.bot_tool)):
        hh = h[::step, ::step]
        q = np.where(np.isnan(hh), -32768, np.round(hh * 100)).astype("<i2")
        out[side] = {"h": b64(q), "line": b64(ln[::step, ::step].astype("<i4")),
                     "tool": b64(tl[::step, ::step].astype(np.uint8))}
    return out
