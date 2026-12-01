"""Malzeme kaldirma simulasyonu ve parca STL'i."""
import copy

import numpy as np

from conftest import TEST_CONFIG
from dentalcnc import stock
from dentalcnc.config import MachineConfig
from test_translator import SAMPLE


def cfg():
    return MachineConfig.load(TEST_CONFIG)


def test_tool_shape():
    assert stock.tool_shape("Ø2.0 küre") == (1.0, True)
    assert stock.tool_shape("Ø1 düz") == (0.5, False)
    assert stock.tool_shape("") == (stock.DEFAULT_TOOL_R, True)


def test_pocket_depth_and_tool_color():
    c = cfg()
    lines = ["GOSUB CHECK_EMPTY_TOOL", "T1 M6", "S22000 M3", "G0 G90 X10 Y0 Z12",
             "G1 Z7 F500", "G1 X20", "G0 Z12", "M5", "T0 M6", "M30"]
    sr = stock.compute(c, lines, 18.0, {1: "Ø2.0 küre"})
    assert sr.tools == [1] and not sr.crash_lines
    i = int((15 - sr.x0) / sr.res)
    j = int((0 - sr.x0) / sr.res)
    assert abs(sr.top[i, j] - 7.0) < 0.05            # kure ucun en dip noktasi Z7
    assert sr.top_tool[i, j] == 1 and sr.top_line[i, j] == 6
    k = int((15 - sr.x0) / sr.res), int((5 - sr.x0) / sr.res)
    assert abs(sr.top[k] - 9.0) < 1e-6 and sr.top_line[k] == 0   # yolun 5 mm uzagi kesilmedi
    assert 0 < sr.removed_mm3 < 50


def test_rapid_plunge_is_crash():
    c = cfg()
    lines = ["GOSUB CHECK_EMPTY_TOOL", "T1 M6", "S22000 M3", "G0 G90 X10 Y0 Z12", "G0 Z5", "G0 Z12",
             "M5", "T0 M6", "M30"]
    sr = stock.compute(c, lines, 18.0)
    assert 5 in sr.crash_lines


def test_sample_job_flip_cuts_bottom_and_stl_is_closed(tmp_path):
    c = copy.deepcopy(cfg())
    sr = stock.compute(c, SAMPLE, 18.0)
    assert (sr.top_line > 0).sum() + (sr.bot_line > 0).sum() > 0
    v, f = stock.to_mesh(sr, step=4)
    e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    _, cnt = np.unique(e, axis=0, return_counts=True)
    assert (cnt == 2).all()                          # kapali (su gecirmez) yuzey
    r = stock.write_stl(sr, tmp_path / "p.stl", step=4)
    assert r["triangles"] == len(f) and abs(r["size"][2] - 18.0) < 1e-3
    img = stock.shaded_rgb(sr, "top")
    assert img.shape[2] == 3 and img.dtype == np.uint8


def test_progress_is_monotonic_and_reaches_100():
    lines = ["GOSUB CHECK_EMPTY_TOOL", "T1 M6", "S22000 M3", "G0 G90 X-20 Y0 Z12", "G1 Z7 F500"]
    lines += [f"G1 X{x} Y{(x % 7) - 3}" for x in range(-20, 21)]
    lines += ["G0 Z12", "M5", "T0 M6", "M30"]
    seen = []
    stock.compute(cfg(), lines, 18.0, {1: "Ø1.0 küre"}, progress=seen.append)
    assert seen == sorted(seen) and seen[-1] == 100 and len(seen) > 5


def _two_sided(bottom_xy):
    import math
    L = ["GOSUB CHECK_EMPTY_TOOL", "T1 M6", "S24000 M3"]

    def pocket(cx, cy, z, b):
        L.extend([f"G00 G90 B{b} A0.0", f"G00 X{cx} Y{cy}", "G00 Z12"])
        for r in (1, 2, 3, 4, 5):
            for k in range(0, 361, 15):
                a = math.radians(k)
                L.append(f"G01 X{cx + r * math.cos(a):.3f} Y{cy + r * math.sin(a):.3f} Z{z} F2000")
        L.append("G00 Z12")
    pocket(20, 10, 6, 0)
    pocket(-25, 15, 8, 0)
    pocket(*bottom_xy, 6, 180)
    L += ["G00 Z12", "G0 B0", "M5", "T0 M6", "M30"]
    return L


def test_kinematics_auto_aligns_top_and_bottom():
    """Alt yüz (B=180) kazıması üstteki cebin altına denk gelmeli; eksen düzeni otomatik seçilir."""
    c = cfg()
    for xy, want in (((-20, 10), "iso"), ((20, -10), "legacy")):
        sr = stock.compute(c, _two_sided(xy), 18.0, {1: "Ø2.0 küre"}, res=0.5)
        assert sr.kin == want and sr.align[want] > 0.9 and sr.align[{"iso": "legacy", "legacy": "iso"}[want]] < 0.2
        i, j = int((20 - sr.x0) / sr.res), int((10 - sr.x0) / sr.res)
        assert sr.top[i, j] < 7 and sr.bot[i, j] > -7          # ayni disk noktasi iki yuzden de kazindi
    c.simulation["kinematics"] = "legacy"                        # elle sabitlenince otomatik secim yok
    sr = stock.compute(c, _two_sided((-20, 10)), 18.0, {1: "Ø2.0 küre"}, res=0.5)
    assert sr.kin == "legacy"


def test_autocal_math():
    from dentalcnc.autocal import compute
    r = 35.0
    # X yonunde 0.035 mm/35mm egim (saat 3 yuksek), Y duz, merkez 9.10 (T=18 -> 0.10 yuksek)
    pts = {"merkez": 9.10, "saat 3": 9.135, "saat 9": 9.065, "saat 6": 9.10, "saat 12": 9.10}
    res = compute(pts, r, 18.0)
    assert abs(res["sx"] - 0.001) < 1e-9 and abs(res["sy"]) < 1e-12
    assert abs(res["dB"] - 0.0572958) < 1e-5 and abs(res["dA"]) < 1e-9
    assert abs(res["h"] - 0.10) < 1e-9 and abs(res["bow"]) < 1e-9 and not res["warn"]


def test_rotcal_recovers_pivot_on_fake_disc():
    """Gizli dönme merkezi olan disk modelinde ölçüm -> merkez bulunur (iso ve işaretler otomatik)."""
    import math
    from dentalcnc.rotcal import compute
    P = (0.8, -1.2, -0.6)       # gizli donme merkezi (is koord.)
    h = 9.0

    def plane(x, y, a, b):
        a, b = math.radians(a), math.radians(b)
        nx, ny, nz = math.sin(b), -math.sin(a) * math.cos(b), math.cos(a) * math.cos(b)
        return (nx * P[0] + ny * P[1] + nz * P[2] + h - P[2] - nx * x - ny * y) / nz
    cx, cy, d, th = 0.0, 0.0, 10.0, 20.0
    data = {"cx": cx, "cy": cy, "d": d, "theta": th, "h0": plane(cx, cy, 0, 0)}
    for ax in ("A", "B"):
        a, b = (th, 0) if ax == "A" else (0, th)
        data[ax] = {"x+": plane(cx + d, cy, a, b), "x-": plane(cx - d, cy, a, b), "y+": plane(cx, cy + d, a, b),
                    "y-": plane(cx, cy - d, a, b), "c+": plane(cx, cy, a, b), "c-": plane(cx, cy, -a, -b)}
    res = compute(data)
    c = res["center"]
    assert abs(c["X"] - P[0]) < 1e-6 and abs(c["Y"] - P[1]) < 1e-6 and abs(c["Z"] - P[2]) < 1e-6
    assert res["kinematics"] == "iso" and abs(res["z_gap"]) < 1e-6 and not res["warn"]
