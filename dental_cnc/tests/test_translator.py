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


def _gcodes(ops):
    from dentalcnc.ops import Gcode
    return [o.text for o in ops if isinstance(o, Gcode)]


def test_program_feed_restored_after_tool_change(cfg):
    """Prob (F50) ve takim alma (F800) programin F'sini bozmamali."""
    lines = ["G90 G1 F2500", "GOSUB CHECK_EMPTY_TOOL", "T1 M6", "X1 Y1 Z5"]
    g = _gcodes(Translator(auto_cfg(cfg)).translate(lines))
    i = g.index("X1 Y1 Z5")
    assert g[i - 1] == "G1 G90 F2500", g[i - 3:i + 1]


def test_spindle_restored_after_m100_only_if_stopped(cfg):
    lines = ["G90 G1 F2000", "GOSUB CHECK_EMPTY_TOOL", "T1 M6", "S24000 M3", "M7",
             "X1", "GOSUB Z_SAFE", "X2", "M100", "X3"]
    g = _gcodes(Translator(auto_cfg(cfg)).translate(lines))
    # Z_SAFE spindle'i durdurmaz: yeniden baslatma ve bekleme yok
    i2 = g.index("X2")
    assert "S24000 M3" not in g[g.index("X1"):i2]
    # M100 sensore gider (M5 M9): spindle, bekleme ve sogutma geri gelir
    i3 = g.index("X3")
    tail = g[i2:i3]
    assert tail[-4:] == ["G1 G90 F2000", "S24000 M3", "G4 P1", "M7"], tail[-6:]


def test_distance_mode_restored_after_probe(cfg):
    lines = ["GOSUB CHECK_EMPTY_TOOL", "T1 M6", "G91 G1 F1000", "M100", "X1"]
    g = _gcodes(Translator(auto_cfg(cfg)).translate(lines))
    i = g.index("X1")
    assert "G91" in g[i - 1].split() and "G90" not in g[i - 1].split()


def test_time_at_line_monotonic(cfg):
    r = Simulator(cfg).run(Translator(cfg).translate(SAMPLE))
    assert len(r.line_no) > 5
    ts = [r.time_at_line(n) for n in range(1, len(SAMPLE) + 1)]
    assert ts == sorted(ts) and ts[-1] <= r.total_s + 1e-9 and ts[-1] > 0.5 * r.total_s


def test_dangerous_probe_params_block_job(cfg):
    from dentalcnc.translator import param_problems
    assert param_problems(cfg) == []
    c = copy.deepcopy(cfg)
    c.vars[4004] = 5.0                   # prob yukari giderdi
    assert any("#4004" in p for p in param_problems(c))
    with pytest.raises(TranslationError, match="#4004"):
        list(Translator(c).translate(["GOSUB CHECK_EMPTY_TOOL", "T1 M6"]))
    c = auto_cfg(cfg)
    c.vars[4001] = c.vars[4000] - 1      # yaklasma alma Z'nin altinda: yuvaya carpar
    assert any("#4001" in p for p in param_problems(c))


def test_eding_syntax_variants():
    from dentalcnc.translator import Translator
    c = MachineConfig.load(TEST_CONFIG)
    tr = Translator(c, start_tool=1)
    tr._src = 1
    out = lambda l: [getattr(o, "text", "") for o in tr.translate_line(l)]   # noqa: E731
    assert out("N544 (RETRACT TO SAFE HEIGHT)") == ["RETRACT TO SAFE HEIGHT"]
    assert out("O1234") == ["program O1234"]
    assert "G0 X1" in out("/G0 X1 (yorum")
    assert "G1 X1 F100" in out("G64 G1 X1 F100")
    assert out("G53 G0 Z0")[0].startswith("G53 G0 Z")
