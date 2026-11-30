"""Yeni blok: diskin üst yüzüne kenara yakın bir yay üzerine numara / isim kazıma.

PrimerMill 2'deki Blok-Kazima-NC / Blok-Birlesik-Uret ile birebir aynı geometri
(makinede denenmiş): tek çizgili 4x6 ızgara yazı tipi, r=41.5 mm yay, 0.25 mm
parçalama, dalma F40, ilerleme F200, S24000, referans çizgisi r 45.5 -> 48.7 ve
iç uçta 3 mm dik çizgi. Üretilen program Eding lehçesindedir (GOSUB, T M6);
DentalMill çeviricisi grblHAL'e çevirir.
"""
from __future__ import annotations

import math
import re
import time
from pathlib import Path

FONT = {
    '0': [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0)]],
    '1': [[(1, 5), (2, 6), (2, 0)], [(1, 0), (3, 0)]],
    '2': [[(0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (0, 0), (4, 0)]],
    '3': [[(0, 6), (4, 6), (2, 3.5), (3, 3.5), (4, 2.5), (4, 1), (3, 0), (1, 0), (0, 1)]],
    '4': [[(3, 0), (3, 6), (0, 2), (4, 2)]],
    '5': [[(4, 6), (0, 6), (0, 3.5), (3, 3.5), (4, 2.5), (4, 1), (3, 0), (0, 0)]],
    '6': [[(4, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1), (4, 2.5), (3, 3.5), (0, 3.5)]],
    '7': [[(0, 6), (4, 6), (1.5, 0)]],
    '8': [[(1, 3.5), (0, 4.5), (0, 5), (1, 6), (3, 6), (4, 5), (4, 4.5), (3, 3.5), (1, 3.5), (0, 2.5),
           (0, 1), (1, 0), (3, 0), (4, 1), (4, 2.5), (3, 3.5)]],
    '9': [[(4, 3), (1, 3), (0, 4), (0, 5), (1, 6), (3, 6), (4, 5), (4, 1), (3, 0), (0, 0)]],
    'A': [[(0, 0), (0, 4), (2, 6), (4, 4), (4, 0)], [(0, 2.5), (4, 2.5)]],
    'B': [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)], [(3, 3), (4, 2), (4, 1), (3, 0), (0, 0)]],
    'C': [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1)]],
    'D': [[(0, 0), (0, 6), (2.5, 6), (4, 4.5), (4, 1.5), (2.5, 0), (0, 0)]],
    'E': [[(4, 6), (0, 6), (0, 0), (4, 0)], [(0, 3), (3, 3)]],
    'F': [[(4, 6), (0, 6), (0, 0)], [(0, 3), (3, 3)]],
    'G': [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1), (4, 3), (2, 3)]],
    'H': [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    'I': [[(1, 6), (3, 6)], [(2, 6), (2, 0)], [(1, 0), (3, 0)]],
    'J': [[(4, 6), (4, 1), (3, 0), (1, 0), (0, 1)]],
    'K': [[(0, 0), (0, 6)], [(4, 6), (0, 2.5)], [(1.5, 3.5), (4, 0)]],
    'L': [[(0, 6), (0, 0), (4, 0)]],
    'M': [[(0, 0), (0, 6), (2, 3), (4, 6), (4, 0)]],
    'N': [[(0, 0), (0, 6), (4, 0), (4, 6)]],
    'O': [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0)]],
    'P': [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)]],
    'Q': [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0)], [(2.5, 1.5), (4, 0)]],
    'R': [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)], [(2, 3), (4, 0)]],
    'S': [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 4), (1, 3), (3, 3), (4, 2), (4, 1), (3, 0), (1, 0), (0, 1)]],
    'T': [[(0, 6), (4, 6)], [(2, 6), (2, 0)]],
    'U': [[(0, 6), (0, 1), (1, 0), (3, 0), (4, 1), (4, 6)]],
    'V': [[(0, 6), (2, 0), (4, 6)]],
    'W': [[(0, 6), (1, 0), (2, 3), (3, 0), (4, 6)]],
    'X': [[(0, 0), (4, 6)], [(0, 6), (4, 0)]],
    'Y': [[(0, 6), (2, 3), (4, 6)], [(2, 3), (2, 0)]],
    'Z': [[(0, 6), (4, 6), (0, 0), (4, 0)]],
    '-': [[(1, 3), (3, 3)]],
    '.': [[(2, 0), (2, 0.4)]],
    '/': [[(0, 0), (4, 6)]],
}
KONUM_ACI = {"12": -90.0, "3": 0.0, "6": 90.0, "9": 180.0}
DALMA_F = 40
ILERLEME_F = 200
R0 = 41.5


def _f(v: float) -> str:
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def metni_temizle(t: str) -> str:
    t = t.upper()
    for a, b in (("Ç", "C"), ("Ğ", "G"), ("İ", "I"), ("Ö", "O"), ("Ş", "S"), ("Ü", "U")):
        t = t.replace(a, b)
    return "".join(c for c in t if c in FONT or c == " ").strip()[:10]


def kazima_nc(metin: str, kalinlik: float, takim: int = 2, yukseklik: float = 4.0,
              konum: str = "9", derin: float = 0.2, ref_cizgi: bool = True) -> list[str]:
    """Kazıma programı (Eding lehçesi, PrimerMill ile aynı)."""
    s = yukseklik / 6.0
    adim = 6 * s
    uzun = len(metin) * adim - 2 * s
    phi0 = math.radians(KONUM_ACI[konum])
    yuz = kalinlik / 2.0
    z_kes, z_guv = yuz - derin, yuz + 3
    L = [f"(PrimerMill blok numarasi: {metin})", "G0 G17 G40 G49 G54 G80 G90", "M5",
         "GOSUB Z_SAFE", "GOSUB AZXY_SAFE", "G0 B0.0", f"T{takim} M6", "S24000 M3",
         "GOSUB Z_SAFE", "G0 A0.0", "GOSUB AZXY_SAFE", "G00 G90 B0.0 A0.0"]
    ilk_hareket = True
    for i, ch in enumerate(metin):
        if ch not in FONT:
            continue
        for cizgi in FONT[ch]:
            noktalar, onceki = [], None
            for nx, ny in cizgi:
                u1, v1 = -uzun / 2 + i * adim + nx * s, ny * s
                if onceki:
                    n = max(1, math.ceil(math.hypot(u1 - onceki[0], v1 - onceki[1]) / 0.25))
                    for q in range(1, n + 1):
                        noktalar.append((onceki[0] + (u1 - onceki[0]) * q / n,
                                         onceki[1] + (v1 - onceki[1]) * q / n))
                else:
                    noktalar.append((u1, v1))
                onceki = (u1, v1)
            ilk = True
            for u, v in noktalar:
                # makinede ilk deneme ayna görüntüsü çıktı: yazı yay boyunca ters yönde ilerler
                if konum == "6":
                    phi, rr = phi0 + u / (R0 + yukseklik), R0 + yukseklik - v
                else:
                    phi, rr = phi0 - u / R0, R0 + v
                x, y = rr * math.cos(phi), rr * math.sin(phi)
                if ilk:
                    if ilk_hareket:
                        L.append(f"G0 X{_f(x)} Y{_f(y)}")
                        ilk_hareket = False
                    L.append(f"G0 X{_f(x)} Y{_f(y)} Z{_f(z_guv)}")
                    L.append(f"G1 Z{_f(z_kes)} F{DALMA_F}")
                    ilk = False
                else:
                    L.append(f"G1 X{_f(x)} Y{_f(y)} F{ILERLEME_F}")
            L.append(f"G0 Z{_f(yuz + 1)}")
    if ref_cizgi:
        L.append("(referans cizgisi - kenara kadar)")
        c, sn = math.cos(phi0), math.sin(phi0)
        ri, ro = max(45.5, R0 + yukseklik + 1.0), 48.7
        L += [f"G0 X{_f(ri * c)} Y{_f(ri * sn)} Z{_f(z_guv)}", f"G1 Z{_f(z_kes)} F{DALMA_F}",
              f"G1 X{_f(ro * c)} Y{_f(ro * sn)} F{ILERLEME_F}", f"G0 Z{_f(yuz + 1)}"]
        tx, ty = -sn, c
        L += [f"G0 X{_f(ri * c - 1.5 * tx)} Y{_f(ri * sn - 1.5 * ty)}", f"G1 Z{_f(z_kes)} F{DALMA_F}",
              f"G1 X{_f(ri * c + 1.5 * tx)} Y{_f(ri * sn + 1.5 * ty)} F{ILERLEME_F}", f"G0 Z{_f(yuz + 1)}"]
    L += [f"G0 Z{_f(z_guv)}", "M5", "GOSUB Z_SAFE", "(blok numarasi bitti)"]
    return L


def sadece_isim_nc(metin: str, kalinlik: float, **kw) -> list[str]:
    """Yalnız ismi kazıyan bağımsız program: boş mil kontrolü + kazıma + T0 + M30."""
    return ["%", "GOSUB CHECK_EMPTY_TOOL"] + kazima_nc(metin, kalinlik, **kw) + ["T0 M6", "M30", "%"]


def birlesik_uret(is_dosyasi: Path, metin: str, kalinlik: float, hedef_klasor: Path, **kw) -> Path:
    """Kazımayı işin başına ekler; işin kendi CHECK_EMPTY_TOOL'u kaldırılır (milde kazıyan frez var)."""
    with open(is_dosyasi, encoding="latin-1", newline=None) as fh:
        satirlar = fh.read().splitlines()
    kaz = kazima_nc(metin, kalinlik, **kw)
    out, eklendi, kontrol_silindi = [], False, False
    for l in satirlar:
        t = l.strip()
        if not eklendi and t != "%" and not t.startswith("("):
            if re.match(r"(?i)^GOSUB\s+CHECK_EMPTY_TOOL", t):
                out.append(l)
                out += kaz
                eklendi = kontrol_silindi = True
                continue
            out.append("GOSUB CHECK_EMPTY_TOOL")
            out += kaz
            eklendi = True
        if eklendi and not kontrol_silindi and re.match(r"(?i)^GOSUB\s+CHECK_EMPTY_TOOL", t):
            kontrol_silindi = True
            continue
        out.append(l)
    hedef_klasor.mkdir(parents=True, exist_ok=True)
    ad = re.sub(r"[^A-Za-z0-9\-]", "", metin)
    hedef = hedef_klasor / f"{Path(is_dosyasi).stem}_blok{ad}.nc"
    hedef.write_text("\n".join(out) + "\n", encoding="latin-1")
    return hedef


def sonraki_no(kayit: Path) -> int:
    son = 0
    try:
        for l in kayit.read_text(encoding="utf-8-sig").splitlines()[1:]:
            p = l.split(";")
            if len(p) > 1 and p[1].isdigit():
                son = max(son, int(p[1]))
    except OSError:
        pass
    return son + 1


def kaydet(kayit: Path, metin: str, is_dosyasi: str, kalinlik: float) -> None:
    yeni = not kayit.exists()
    with open(kayit, "a", encoding="utf-8-sig" if yeni else "utf-8") as fh:
        if yeni:
            fh.write("tarih;no;ilk_is;disk_mm\n")
        fh.write(f"{time.strftime('%Y-%m-%d %H:%M')};{metin};{Path(is_dosyasi).name if is_dosyasi else ''};{_f(kalinlik)}\n")
