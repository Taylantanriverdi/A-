"""Oto kalibrasyon (dokunmatik pin): blok üst yüzünde merkez + saat 3-6-9-12 temaslarından
A/B eğim ve Z (#4002) düzeltmesi.

Formüller PrimerMill disk kalibrasyonuyla aynı (KazimaBaslat.ps1, DİSK KALİBRASYONU):
  s_x = (z[saat 3] - z[saat 9]) / (2 r)      X yönünde eğim  ->  dB = atan(s_x)
  s_y = (z[saat 6] - z[saat 12]) / (2 r)     Y yönünde eğim  ->  dA = atan(s_y)
  h   = z[merkez] - T/2                      üst yüz beklenenden h yüksek -> #4002 -= h
İşaret (dA, dB'nin G54'e + mı - mi ekleneceği) makinede ilk ölçümle doğrulanır: uygulamadan sonra
tekrar ölçülür; eğim küçülmediyse GERİ AL ve 'işareti ters çevir' ile uygulanır.
Z: iş Z0 disk orta düzlemi (üst yüz +T/2); pin boyu sensörde ölçülmüş olmalı (G92 = #4002).
"""
from __future__ import annotations

import math

NAMES = ("merkez", "saat 3", "saat 6", "saat 9", "saat 12")


def compute(points: dict, r: float, thickness: float, sign_a: int = 1, sign_b: int = 1) -> dict:
    missing = [n for n in NAMES if n not in points]
    if missing:
        raise ValueError("eksik ölçüm: " + ", ".join(missing))
    z = {n: float(points[n]) for n in NAMES}
    sx = (z["saat 3"] - z["saat 9"]) / (2.0 * r)
    sy = (z["saat 6"] - z["saat 12"]) / (2.0 * r)
    d_b = math.degrees(math.atan(sx))
    d_a = math.degrees(math.atan(sy))
    edges = [z["saat 3"], z["saat 6"], z["saat 9"], z["saat 12"]]
    plane_c = sum(edges) / 4.0                      # duzlemin merkezdeki degeri
    bow = z["merkez"] - plane_c                     # disk kamburlugu / cukurlugu
    h = z["merkez"] - thickness / 2.0
    spread = max(edges) - min(edges)
    warn = []
    if abs(bow) > 0.05:
        warn.append(f"merkez ile kenar düzlemi arası {bow:+.3f} mm: blok düz değil ya da yüzeyde talaş/kir var")
    if abs(d_a) > 3 or abs(d_b) > 3:
        warn.append("eğim 3°'den büyük: blok tutucuya düzgün oturmamış olabilir (uygulamadan önce kontrol)")
    if abs(h) > 2:
        warn.append(f"Z farkı {h:+.2f} mm büyük: blok kalınlığı ya da pin boyu ölçümü yanlış olabilir")
    return {"z": z, "sx": sx, "sy": sy, "dA": sign_a * d_a, "dB": sign_b * d_b, "bow": bow, "h": h,
            "spread": spread, "warn": warn}
