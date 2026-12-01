"""LinuxCNC program uretici (lcnc_render) ve yapilandirma uretici (lcnc_config) testleri."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from dentalcnc.config import MachineConfig
from dentalcnc.lcnc_config import hal_text, ini_text, var_text, write_config
from dentalcnc.lcnc_render import render_ngc
from dentalcnc.ops import (AssertTool, Gcode, LengthCheck, Message, Output, Pause, Probe,
                           SetTool, SetToolLength, WaitInput)
from dentalcnc.translator import Translator

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "machine.json"

JOB = """%
(T1 ile kisa is)
G0 G17 G40 G49 G54 G80 G90
T1 M6
S24000 M3
G0 X0 Y0 Z5
G1 Z-1 F300
G1 X5 Y5
T2 M6
G1 X1 Y1 F500
M100
G0 Z10
M30
"""


@pytest.fixture
def cfg():
    return MachineConfig.load(CFG)


def ngc_for(cfg, text, tool=0):
    return render_ngc(Translator(cfg, tool).translate(text.splitlines()), cfg)


def check_ngc(lines):
    """LinuxCNC yorumlayicisinin reddedecegi temel sorunlar."""
    opened = []
    for i, ln in enumerate(lines, 1):
        assert len(ln) < 255, f"satir {i} cok uzun"
        assert all(32 <= ord(c) < 127 for c in ln), f"satir {i} ASCII degil: {ln!r}"
        body = re.sub(r"\([^)]*\)", "", ln)
        assert "(" not in body and ")" not in body, f"satir {i} parantez dengesiz: {ln!r}"
        m = re.match(r"o(\d+)\s+(if|else|endif)\b", ln.strip())
        if m:
            n, kw = m.groups()
            if kw == "if":
                opened.append(n)
            elif kw == "else":
                assert opened and opened[-1] == n, f"satir {i} else eslesmiyor"
            else:
                assert opened and opened.pop() == n, f"satir {i} endif eslesmiyor"
    assert not opened, f"kapanmamis o-if: {opened}"


def test_render_job_structure(cfg):
    lines, srcmap = ngc_for(cfg, JOB)
    check_ngc(lines)
    assert len(lines) == len(srcmap)
    text = "\n".join(lines)
    assert "G38.2" in text                       # takim boyu olcumu
    assert "#5070" in text                       # prob sonucu kontrolu
    assert "M61 Q1" in text and "M61 Q2" in text
    assert "G92 Z" in text
    assert "M66 P" in text and "#5399" in text   # hava basinci bekleme
    assert "(ABORT," in text
    assert lines[-1].strip() in ("M30", "M2") or "M30" in text
    # kaynak satir eslemesi: G1 X5 Y5 dosyanin 8. satiri
    i = lines.index("G1 X5 Y5")
    assert srcmap[i] == 8


def test_render_each_op(cfg):
    from dentalcnc.lcnc_render import NgcRenderer
    r = NgcRenderer(cfg)
    r.op(Output(src=1, port=0, on=True))
    assert r.lines[-2:] == ["M66 P0 L0", "M64 P0"]
    r.op(WaitInput(src=2, port=0, state=True, timeout=60, text="hava"))
    assert r.lines[-4] == "M66 P0 L3 Q60" and "#5399 LT 0" in r.lines[-3]
    r.op(Pause(src=3, text="Takim takin"))
    assert r.lines[-1] == "M0" and r.lines[-2].startswith("(MSG,")
    r.op(Message(src=4, text="kötü şey (x)", level="error"))
    assert r.lines[-1] == "(ABORT, kotu sey [x])"
    r.op(Probe(src=5, distance=-12, feed=50, purpose="check_empty"))
    assert any("G38.3" in ln for ln in r.lines) and "#5070 EQ 1" in "\n".join(r.lines)
    r.op(SetTool(src=6, tool=3))
    assert r.lines[-1] == "M61 Q3"
    r.op(AssertTool(src=7, expected=0, text="mil bos olmali"))
    assert "#5400 NE 0" in r.lines[-3]
    r.op(SetToolLength(src=8, work_z=31.116))
    assert "G92 Z31.116" in r.lines and "#[3100 + #5400] = #<_tmot_touch>" in r.lines
    r.op(LengthCheck(src=9, tool=3, tolerance=0.2))
    assert any("ABS[#<_tmot_touch> - #3103] GT 0.2" in ln for ln in r.lines)
    r.op(Gcode(src=10, text="G1 X1"))
    check_ngc(r.lines)


def test_end_not_duplicated(cfg):
    lines, _ = ngc_for(cfg, "G0 X0\nM30\n")
    assert lines.count("M2") == 0
    lines, _ = ngc_for(cfg, "G0 X0\n")
    assert lines[-1] == "M2"


SAMPLES = sorted(p for d in ("/tmp/claude-0/sim", "/tmp/claude-0/e2e2", "/tmp/claude-0/align")
                 for p in Path(d).glob("*.nc")) if Path("/tmp/claude-0").exists() else []


@pytest.mark.skipif(not SAMPLES, reason="ornek NC dosyalari yok")
@pytest.mark.parametrize("path", SAMPLES, ids=lambda p: p.name)
def test_real_files_render(cfg, path):
    from dentalcnc.translator import TranslationError
    try:
        lines, srcmap = ngc_for(cfg, path.read_text(errors="replace"))
    except TranslationError:
        pytest.skip("dosya TMOT tarafindan zaten reddediliyor")
    check_ngc(lines)


def test_config_files(cfg, tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    ini = ini_text(cfg, ROOT)
    assert "COORDINATES = XYZAB" in ini and "JOINTS = 5" in ini
    for j in range(5):
        assert f"[JOINT_{j}]" in ini
    assert "MIN_LIMIT = -129" in ini and "MAX_LIMIT = 45.8" in ini
    hal = hal_text(cfg)
    assert "motion.probe-input" in hal and "num_dio=4" in hal
    var = var_text(cfg)
    keys = [int(ln.split("\t")[0]) for ln in var.splitlines()]
    assert keys == sorted(keys)
    assert "5223\t208.898000" in var        # G54 Z
    assert "5213\t-247.002000" in var       # G92 Z ofseti
    out = tmp_path / "cfg"
    written = write_config(out, cfg, ROOT)
    assert "tmot_sim.var" in written
    (out / "tmot_sim.var").write_text("5221\t1.0\n")
    written2 = write_config(out, cfg, ROOT)
    assert "tmot_sim.var" not in written2    # kullanicinin var dosyasi korunur
    assert (out / "tmot_sim.var").read_text() == "5221\t1.0\n"
    assert (out / "tmot_filter.sh").stat().st_mode & 0o111


def test_sim_sensor_inside_probe_path(cfg):
    """Simule takim sensorunun temas Z'si, olcum probunun tarama araliginda olmali."""
    start = cfg.mach("Z", cfg.var(4003))
    end = cfg.mach("Z", cfg.var(4004))
    touch = float(cfg.simulation["probe_touch_z"])
    assert end < touch < start


def test_ecat_sim_config(cfg, tmp_path, monkeypatch):
    import xml.dom.minidom
    from dentalcnc.lcnc_config import ECAT_NAME, panel_xml, postgui_text
    monkeypatch.setenv("HOME", str(tmp_path))
    hal = hal_text(cfg, ecat=True)
    for a in "xyzab":
        assert f"net {a}-pos-fb drv-{a}.out => joint." in hal
        assert f"net {a}-torque trqabs-{a}.out" in hal
        assert f"net {a}-ferror-um ferr-{a}.out" in hal
    assert "motor-pos-cmd => joint" not in hal          # geri besleme surucu modelinden gelir
    assert "probe-comp.in0" in hal and "sens-x.in" in hal
    xml.dom.minidom.parseString(panel_xml())
    post = postgui_text()
    for a in "xyzab":
        assert f"pyvcp.{a}-torque" in post and f'"{a}-torque"' in panel_xml()
    ini = ini_text(cfg, ROOT, tmp_path, ecat=True)
    assert "PYVCP = ecat_panel.xml" in ini and "POSTGUI_HALFILE = ecat_postgui.hal" in ini
    assert f"PARAMETER_FILE = {ECAT_NAME}.var" in ini
    written = write_config(tmp_path / "ec", cfg, ROOT, ecat=True)
    assert {f"{ECAT_NAME}.ini", f"{ECAT_NAME}.hal", "ecat_panel.xml", "ecat_postgui.hal"} <= set(written)
