import copy
import time

import pytest

from conftest import TEST_CONFIG
from dentalcnc.config import MachineConfig
from dentalcnc.fakegrbl import FakeGrbl
from dentalcnc.grbl import GrblClient
from dentalcnc.sender import JobError, JobRunner, MachineState
from dentalcnc.translator import Translator

from test_translator import SAMPLE


@pytest.fixture
def cfg():
    return MachineConfig.load(TEST_CONFIG)


def make(cfg, tmp_path, rx=128, delay=0.0, tool=0, pause_answer=True):
    fake = FakeGrbl(cfg, rx_buffer=rx, line_delay=delay)
    g = GrblClient(fake, rx_buffer=rx)
    assert g.wait_welcome(2)
    state = MachineState.load(tmp_path / "state.json")
    state.tool = tool
    msgs, pauses, prog = [], [], []
    runner = JobRunner(g, cfg, state,
                       on_message=lambda l, t: msgs.append((l, t)),
                       on_pause=lambda t, c: pauses.append((t, c)) or pause_answer,
                       on_progress=prog.append)
    return fake, g, runner, msgs, pauses, prog


def run(cfg, runner, lines, tool=0):
    runner.run(Translator(cfg, start_tool=tool).translate(lines))


def test_full_job_with_fake_grbl(cfg, tmp_path):
    fake, g, runner, msgs, pauses, prog = make(cfg, tmp_path)
    run(cfg, runner, SAMPLE)
    assert not fake.overflow
    assert runner.state.tool == 0
    assert len(pauses) == 3 + 2          # T1 manuel (3) + T0 manuel (2)
    assert ("info", "İş tamamlandı") in msgs
    assert any("boy kontrolü tamam" in t for _, t in msgs)
    assert prog[-1] >= len(SAMPLE) - 2
    # durum dosyaya yazildi
    assert MachineState.load(tmp_path / "state.json").tool == 0
    g.close()


def test_flow_control_never_overflows(cfg, tmp_path):
    fake, g, runner, *_ = make(cfg, tmp_path, rx=128, delay=0.0005)
    lines = ["G0 G90 G54"] + [f"G1 X{-i % 20 * 0.5:.3f} Y{i % 7:.3f} Z5 F2000" for i in range(800)]
    run(cfg, runner, lines)
    assert not fake.overflow
    assert fake.max_inflight > 64        # tampon gercekten kullanildi (satir satir degil)
    assert sum(1 for l in fake.log if l.startswith("G1")) == 800
    g.close()


def test_length_check_fails_when_tool_shortened(cfg, tmp_path):
    fake, g, runner, msgs, *_ = make(cfg, tmp_path)
    lines = ["T1 M6"]
    run(cfg, runner, lines)
    fake.probe_touch_z -= 0.5            # frez 0.5 mm kisaldi/kirildi
    with pytest.raises(JobError, match="boyu 0.500 mm"):
        run(cfg, runner, ["M100"], tool=1)
    assert fake.m["Z"] == pytest.approx(cfg.safe_z)   # once yukari kacti
    g.close()


def test_probe_without_tool_stops_job(cfg, tmp_path):
    fake, g, runner, *_ = make(cfg, tmp_path)
    fake.tool_in_spindle = False         # pens bos kapandi
    with pytest.raises(JobError, match="prob temas etmedi"):
        run(cfg, runner, ["T1 M6"])
    g.close()


def test_check_empty_detects_tool(cfg, tmp_path):
    c = copy.deepcopy(cfg)
    c.vars[4030] = 0.0                   # otomatik magazin
    fake, g, runner, *_ = make(c, tmp_path)
    fake.tool_in_spindle = True          # mil bos sanildi ama takim var
    with pytest.raises(JobError, match="milde takım var"):
        run(c, runner, ["T1 M6"])
    g.close()


def test_job_refuses_when_tool_loaded(cfg, tmp_path):
    fake, g, runner, *_ = make(cfg, tmp_path, tool=2)
    with pytest.raises(Exception, match="milde T2 var"):
        run(cfg, runner, SAMPLE, tool=2)
    g.close()


def test_operator_cancel_at_pause(cfg, tmp_path):
    fake, g, runner, *_ = make(cfg, tmp_path, pause_answer=False)
    with pytest.raises(JobError, match="operatör"):
        run(cfg, runner, ["T1 M6"])
    assert 0 not in fake.outputs         # pens hic acilmadi
    g.close()


def test_grbl_error_reports_source_line(cfg, tmp_path):
    fake, g, runner, *_ = make(cfg, tmp_path)
    with pytest.raises(JobError, match="satır 3"):
        run(cfg, runner, ["G0 G90", "G1 X-1 F100", "G2 X1 Y1 I1"])  # fake G2 bilmez
    g.close()


def test_air_pressure_timeout(cfg, tmp_path):
    fake, g, runner, *_ = make(cfg, tmp_path)
    fake.air_ok = False
    with pytest.raises(JobError, match="error:80"):
        run(cfg, runner, ["T1 M6"])
    assert 0 not in fake.outputs         # hava yokken pens acilmadi
    g.close()


def test_auto_change_between_tools_empty_check(cfg, tmp_path):
    """T1 -> T2: T1 magazine birakildiktan sonra bos mil kontrolu temas etmemeli
    (eskiden M61 hala T1 dedigi icin 'milde takim var' hatasi veriyordu)."""
    c = copy.deepcopy(cfg)
    c.vars[4030] = 0.0                   # otomatik magazin
    c.vars[4006] = 1.0                   # birakmadan sonra bos mil kontrolu acik
    fake, g, runner, msgs, pauses, prog = make(c, tmp_path)
    tools = []
    runner.on_tool = tools.append
    run(c, runner, ["T1 M6", "G0 X0", "T2 M6", "G0 X0", "T0 M6"])
    assert runner.state.tool == 0
    assert tools == [1, 0, 2, 0, 0]      # arayuz her degisimde guncellenir
    assert "M61 Q0" in fake.log
    g.close()


def test_simulator_flags_tool_in_empty_check(cfg):
    from dentalcnc.simulator import Simulator
    c = copy.deepcopy(cfg)
    c.vars[4030] = 0.0
    lines = ["T1 M6", "G0 X0", "T2 M6", "T0 M6"]
    r = Simulator(c).run(Translator(c).translate(lines))
    assert not any("milde takım var" in e for e in map(str, r.errors))
    assert [(a, b) for _, a, b in r.tool_changes] == [(0, 1), (1, 2), (2, 0)]


def test_fake_realtime_motion(cfg):
    """time_scale>0: hareket gercek suresine gore surer, durum ara konumu gosterir."""
    fake = FakeGrbl(cfg, time_scale=10.0)
    g = GrblClient(fake)
    assert g.wait_welcome(2)
    t0 = time.monotonic()
    # 30 mm @ 600 mm/dk = 3 sn gercek -> x10 ile 0.3 sn
    g.command("G53 G1 X-30 F600")
    g.wait_idle()
    el = time.monotonic() - t0
    assert 0.25 < el < 1.5, el
    assert abs(fake.m["X"] - (-30)) < 1e-6
    g.close()


def test_resume_after_tool_change_runs_to_end(cfg, tmp_path):
    from dentalcnc.resume import resume_ops, resume_points
    pts = resume_points(SAMPLE)
    assert pts and pts[0][1] == 1
    start = pts[0][0]
    fake, g, runner, msgs, pauses, prog = make(cfg, tmp_path, tool=0)
    runner.run(resume_ops(cfg, SAMPLE, start, current_tool=0))
    assert runner.state.tool == 0                       # dosyanin sonunda T0 M6
    assert "M61 Q1" in fake.log                         # once T1 takildi
    assert min(prog) >= start                           # onceki satirlar gonderilmedi
    g.close()


def test_resume_mid_path_approaches_from_above(cfg):
    from dentalcnc.ops import Gcode, Probe
    from dentalcnc.resume import resume_ops
    i = next(n for n, l in enumerate(SAMPLE, 1) if l.startswith("G01 X-1.902"))
    ops = list(resume_ops(cfg, SAMPLE, i, current_tool=1))
    g = [o.text for o in ops if isinstance(o, Gcode)]
    assert any(isinstance(o, Probe) and o.purpose == "measure" for o in ops)  # ayni takim: yeniden olc
    assert "S22000 M3" in g and "M7" in g
    k = g.index("G90 G0 Z10.42")
    assert g[k - 1] == "G90 G0 X-2.347 Y24.624" and g[k + 1] == "G1 Z7.42 F300"
    assert g[k + 2] == "G1 G90 F2000"                   # programin modal durumu (onceki G01 F2000)
    assert g[k + 3].startswith("G01 X-1.902")


def test_tool_life_counter(cfg, tmp_path):
    state = MachineState.load(tmp_path / "s.json")
    state.tool_info(2)["life_min"] = 1.0
    state.add_cut_time(2, 90)
    assert state.tool_left_min(2) == -0.5
    state.save()
    assert MachineState.load(tmp_path / "s.json").tools["2"]["used_s"] == 90
