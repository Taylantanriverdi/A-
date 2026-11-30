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
