"""Vida hatası düzeltme tablosu (ballscrew pitch error compensation).

Tablo eksen başına [(makine konumu, hata), ...]: hata = gerçek konum - komut verilen konum (mm),
grblHAL makine koordinatında (DRO'daki MAK değeri). Konum P'ye gerçekten gitmek için karta
P - e(P) gönderilir (e, tablodan doğrusal ara değer; tablo dışında uçtaki değer).

Gönderilen G-code satırlarına uygulanır (JobRunner):
  - G90 (mutlak) satırlarda X/Y/Z: iş koordinatı -> makine (iş + WCO) -> düzelt -> geri
  - G53 satırlarda X/Y/Z doğrudan makine koordinatıdır
  - G91 (göreli: prob, küçük geri çekilmeler), G92/G10/$ satırları ve A/B değiştirilmez
"""
from __future__ import annotations

import bisect
import re

AXES_COMP = ("X", "Y", "Z")
MAX_CORR = 0.2          # mm: tek noktada izin verilen en büyük düzeltme
_WORD = re.compile(r"([A-Z])\s*([-+]?(?:\d+\.?\d*|\.\d+))")


def validate(tables: dict) -> list[str]:
    """Tabloda hata varsa açıklamalar (boş liste = uygun)."""
    out = []
    for a, pts in tables.items():
        if a not in AXES_COMP:
            out.append(f"{a}: yalnız X, Y, Z düzeltilir")
            continue
        if len(pts) < 2:
            out.append(f"{a}: en az 2 nokta gerekir")
            continue
        xs = [float(p[0]) for p in pts]
        if any(b <= a_ for a_, b in zip(xs, xs[1:])):
            out.append(f"{a}: konumlar küçükten büyüğe ve tekrarsız olmalı")
        big = [p for p in pts if abs(float(p[1])) > MAX_CORR]
        if big:
            out.append(f"{a}: {len(big)} noktada hata {MAX_CORR} mm'den büyük (ölçüm/vida kontrol edilmeli)")
    return out


class ScrewComp:
    def __init__(self, tables: dict, enabled: bool = True):
        self.enabled = bool(enabled) and bool(tables)
        self.t = {}
        for a, pts in (tables or {}).items():
            if a in AXES_COMP and len(pts) >= 2:
                pts = sorted((float(p), float(e)) for p, e in pts)
                self.t[a] = ([p for p, _ in pts], [e for _, e in pts])
        self.absolute = True
        self.wco = {a: 0.0 for a in AXES_COMP}

    def error(self, axis: str, m: float) -> float:
        tab = self.t.get(axis)
        if not tab:
            return 0.0
        xs, es = tab
        if m <= xs[0]:
            return es[0]
        if m >= xs[-1]:
            return es[-1]
        i = bisect.bisect_right(xs, m)
        x0, x1, e0, e1 = xs[i - 1], xs[i], es[i - 1], es[i]
        return e0 + (e1 - e0) * (m - x0) / (x1 - x0)

    def set_wco(self, wco: dict) -> None:
        for a in AXES_COMP:
            if a in wco:
                self.wco[a] = float(wco[a])

    def apply(self, line: str) -> str:
        """Satırı düzeltilmiş haliyle döndürür (gerekmiyorsa aynısı)."""
        s = line.strip()
        if not self.enabled or not s or s[0] in "($" or not self.t:
            return line
        up = s.upper()
        words = _WORD.findall(up)
        gs = [float(v) for L, v in words if L == "G"]
        if 90 in gs:
            self.absolute = True
        if 91 in gs:
            self.absolute = False
        if any(g in (92, 92.1, 10, 28, 30, 38.2, 38.3, 38.4, 38.5) for g in gs):
            return line
        g53 = 53 in gs
        if not g53 and not self.absolute:
            return line
        changed = False

        def fix(m):
            nonlocal changed
            L, v = m.group(1), m.group(2)
            if L not in self.t:
                return m.group(0)
            val = float(v)
            mach = val if g53 else val + self.wco[L]
            e = max(-MAX_CORR, min(MAX_CORR, self.error(L, mach)))
            if abs(e) < 1e-7:
                return m.group(0)
            changed = True
            new = mach - e - (0.0 if g53 else self.wco[L])
            return f"{L}{new:.4f}"
        out = _WORD.sub(fix, up)
        return out if changed else line
