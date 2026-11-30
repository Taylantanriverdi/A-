import copy

import pytest

from conftest import TEST_CONFIG
from dentalcnc.config import MachineConfig
from dentalcnc.ops import Output, Pause, Probe, SetTool, SetToolLength, WaitInput
from dentalcnc.render import render
from dentalcnc.simulator import Simulator
from dentalcnc.translator import TranslationError, Translator

SAMPLE = """%
GOSUB CHECK_EMPTY_TOOL
G0 G17 G40 G49 G54 G80 G90
M9
M5
GOSUB Z_SAFE
GOSUB AZXY_SAFE
G0 B0.0
T1 M6
S22000 M3
M7
G00 G90 B180.0 A0.0
G00 X-2.347 Y24.624
G00 Z11.4
G01 Z7.42 F2000
G01 X-1.902 Y24.739 Z7.0 A-4.0 B178.0 F2500
G00 Z11.4
GOSUB Z_SAFE
G0 A0.0
GOSUB AZXY_SAFE
M9
M5
M100
T0 M6
G30
M101
M30
%
""".splitlines()


@pytest.fixture
def cfg():
    return MachineConfig.load(TEST_CONFIG)


def auto_cfg(cfg):
    c = copy.deepcopy(cfg)
    c.vars[4030] = 0.0
    return c


def test_sample_translates_and_simulates(cfg):
    ops = list(Translator(cfg).translate(SAMPLE))
    r = Simulator(cfg).run(ops)
    assert r.ok, (r.errors, r.limit_violations, r.unsupported)
    assert [(a, b) for _, a, b in r.tool_changes] == [(0, 1), (1, 0)]
    assert r.five_axis_moves == 1
    assert len(r.length_checks) == 1 and r.length_checks[0][2] == 0


def test_no_eding_words_left(cfg):
    text = "\n".join(render(Translator(cfg).translate(SAMPLE)))
    assert "GOSUB" not in text
    assert "M6" not in text.split() and "M100" not in text and "M101" not in text.replace("(M101", "")
    assert "G53 G38" not in text  # grblHAL G53'u prob ile kabul etmez


def test_manual_change_sequence(cfg):
    ops = list(Translator(cfg).translate(["T1 M6"]))
    kinds = [type(o).__name__ for o in ops]
    # once operator onayi, sonra hava kontrolu, sonra pens acma
    assert kinds.index("Pause") < kinds.index("WaitInput") < kinds.index("Output")
    assert sum(isinstance(o, Pause) for o in ops) == 3
    probe = next(o for o in ops if isinstance(o, Probe))
    assert probe.distance == pytest.approx(-12.0) and probe.purpose == "measure"
    assert next(o for o in ops if isinstance(o, SetToolLength)).work_z == pytest.approx(31.116)


def test_auto_change_uses_rack(cfg):
    c = auto_cfg(cfg)
    ops = list(Translator(c).translate(["T2 M6"]))
    text = "\n".join(render(ops, header=False))
    assert "Y-77.166" in text            # #4012 yuva 2
    assert "G53 G1 Z-44.2 F800" in text  # #4000 alma Z
    assert not any(isinstance(o, Pause) for o in ops)
    # pens: bos mil kontrolu sonrasi T0 birakma acik, T2 alinca kapanir
    clamp = [o.on for o in ops if isinstance(o, Output) and o.name == "out_clamp_open"]
    assert clamp[-1] is False
    assert any(isinstance(o, Probe) and o.purpose == "check_empty" for o in ops)
    r = Simulator(c).run(ops)
    assert r.ok, r.errors


def test_auto_rejects_tool_above_6(cfg):
    with pytest.raises(TranslationError):
        list(Translator(auto_cfg(cfg)).translate(["T7 M6"]))


def test_check_empty_tool_fails_when_tool_loaded(cfg):
    with pytest.raises(TranslationError):
        list(Translator(cfg, start_tool=2).translate(["GOSUB CHECK_EMPTY_TOOL"]))


def test_unknown_gosub_and_mcode(cfg):
    with pytest.raises(TranslationError):
        list(Translator(cfg).translate(["GOSUB NE_BU"]))
    with pytest.raises(TranslationError):
        list(Translator(cfg).translate(["M55 P2"]))


def test_outputs_are_synced(cfg):
    lines = list(render([Output(port=0, on=True), WaitInput(port=0, timeout=60)], header=False))
    assert lines == ["G4 P0", "M64 P0", "M66 P0 L3 Q60"]


def test_settings(cfg):
    from dentalcnc.grbl_settings import grbl_settings
    s = "\n".join(grbl_settings(cfg))
    assert "$103=1388.8889" in s and "$23=24" in s


def test_simulator_flags_limit(cfg):
    ops = list(Translator(cfg).translate(["G0 G90 X-100"]))  # G54 X -53.3 -> makine -153.3
    r = Simulator(cfg).run(ops)
    assert r.limit_violations
