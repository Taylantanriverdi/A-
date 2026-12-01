"""A/B dönme merkezi kalibrasyonu (dokunmatik pin, düz blok üst yüzü).

Disk düz yüzü, dönme ekseni etrafında φ kadar döndürülünce yüzey çizgisi (eksene dik düzlemde,
u = eğimin görüldüğü yatay koordinat):
    z(u) = zc + (h0 - zc + sin φ · (u - uc)) / cos φ
  h0: A=B=0'da üst yüz yüksekliği (iş Z), (uc, zc): dönme ekseninin konumu (iş koordinatı).
Aynı u = up noktasında +θ ve -θ ile ölçülen z+, z-:
    uc = up - (z+ - z-) / (2 s tan θ)                      s: +θ'da eğim işareti
    zc = ((z+ + z-)/2 - h0/cos θ) / (1 - 1/cos θ)
θ olarak +θ'da ölçülen gerçek eğim açısı (atan|eğim|) kullanılır; komut verilen açıyla farkı
eksenin açı ölçeği (adım/derece) hatasını gösterir.
Uç düzeltmesi (eğik yüzeyde temas noktası kayar): düz pim yarıçapı r -> z - r·tan|φ|,
küre yarıçapı r -> z - r·(1/cos φ - 1).
"""
from __future__ import annotations

import math


def tip_correct(z: float, phi: float, tip: str, radius: float) -> float:
    if tip == "ball":
        return z - radius * (1.0 / math.cos(phi) - 1.0)
    return z - radius * math.tan(abs(phi))


def axis_result(meas: dict, cx: float, cy: float, d: float, theta_deg: float, h0: float,
                tip: str = "flat", radius: float = 0.0) -> dict:
    """meas: {'x+','x-','y+','y-','c+','c-'} (+θ'da 4 eğim noktası + merkez, -θ'da merkez)."""
    sx = (meas["x+"] - meas["x-"]) / (2 * d)
    sy = (meas["y+"] - meas["y-"]) / (2 * d)
    u = "X" if abs(sx) >= abs(sy) else "Y"
    slope = sx if u == "X" else sy
    if abs(slope) < 1e-6:
        raise ValueError("eğim ölçülemedi: eksen dönmedi mi?")
    s = 1.0 if slope > 0 else -1.0
    phi = math.atan(abs(slope))                       # gercek egim acisi
    zp = tip_correct(meas["c+"], phi, tip, radius)
    zm = tip_correct(meas["c-"], phi, tip, radius)
    up = cx if u == "X" else cy
    uc = up - (zp - zm) / (2 * s * math.tan(phi))
    k = 1.0 - 1.0 / math.cos(phi)
    zc = ((zp + zm) / 2.0 - h0 / math.cos(phi)) / k
    cross = sy if u == "X" else sx                    # diger yondeki egim (eksen capraz kacikligi)
    return {"u": u, "sign": int(s), "angle": math.degrees(phi), "angle_cmd": theta_deg,
            "scale": math.degrees(phi) / theta_deg, "uc": uc, "zc": zc,
            "cross_deg": math.degrees(math.atan(cross))}


def compute(data: dict, tip: str = "flat", radius: float = 0.0) -> dict:
    """data: {'cx','cy','d','theta','h0','A': meas, 'B': meas} -> merkezler ve düzeltmeler."""
    out = {"axes": {}, "warn": []}
    for ax in ("A", "B"):
        if ax in data:
            r = axis_result(data[ax], data["cx"], data["cy"], data["d"], data["theta"], data["h0"], tip, radius)
            out["axes"][ax] = r
            if abs(r["scale"] - 1) > 0.02:
                out["warn"].append(f"{ax}: ölçülen açı {r['angle']:.2f}° (komut {r['angle_cmd']:g}°): "
                                   f"{ax} adım/derece %{(r['scale'] - 1) * 100:+.1f} hatalı olabilir")
            if abs(r["cross_deg"]) > 0.5:
                out["warn"].append(f"{ax}: diğer yönde {r['cross_deg']:+.2f}° eğim: blok düz oturmamış "
                                   "ya da eksen eğik")
    ax = out["axes"]
    if "A" in ax and "B" in ax:
        if ax["A"]["u"] == ax["B"]["u"]:
            out["warn"].append("A ve B aynı yönde eğiliyor: ölçüm hatalı (eksenler karışmış olabilir)")
        x = next((r["uc"] for r in ax.values() if r["u"] == "X"), None)
        y = next((r["uc"] for r in ax.values() if r["u"] == "Y"), None)
        z_tilt = (ax["A"]["zc"] + ax["B"]["zc"]) / 2.0
        out["center"] = {"X": x, "Y": y, "Z": z_tilt}
        out["z_method"] = "eğim"
        out["z_gap"] = ax["A"]["zc"] - ax["B"]["zc"]
        if "z180" in data and data.get("T"):
            # B=180 cevirme: alt yuz (B0'da h0-T) eksen etrafinda doner -> z180 = 2 zc - (h0 - T)
            z_flip = (data["z180"] + data["h0"] - data["T"]) / 2.0
            out["center"]["Z"] = z_flip
            out["z_method"] = "B180 çevirme"
            out["z_tilt"] = z_tilt
            if abs(z_flip - ax["B"]["zc"]) > 0.3:
                out["warn"].append(f"eğimden bulunan Z ({ax['B']['zc']:+.2f}) çevirme Z'sinden ({z_flip:+.2f}) farklı: "
                                   "uç tipi/yarıçapı ya da blok kalınlığı yanlış girilmiş olabilir")
        elif abs(out["z_gap"]) > 0.1:
            out["warn"].append(f"A ve B eksenleri {out['z_gap']:+.3f} mm farklı yükseklikte (eğim yöntemi uç "
                               "geometrisine çok duyarlı; kalınlık girip B180 ölçümüyle doğrulayın)")
        out["kinematics"] = "iso" if ax["A"]["u"] == "Y" else "legacy"
    for k in ("X", "Y", "Z"):
        v = out.get("center", {}).get(k)
        if v is not None and abs(v) > 5:
            out["warn"].append(f"dönme merkezi {k}'de {v:+.2f} mm uzakta: büyük düzeltme, ölçümü tekrarlayın")
    return out
