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
    assert g[k + 3].startswith("G1 X-1.902")


def test_tool_life_counter(cfg, tmp_path):
    state = MachineState.load(tmp_path / "s.json")
    state.tool_info(2)["life_min"] = 1.0
    state.add_cut_time(2, 90)
    assert state.tool_left_min(2) == -0.5
    state.save()
    assert MachineState.load(tmp_path / "s.json").tools["2"]["used_s"] == 90


def test_dollar_commands_survive_alarm_status_race():
    """Alarmda $X/$H: arada gelen 'Alarm' durum raporu komutu hata saydırmamalı."""
    import time as _t
    from dentalcnc.fakegrbl import FakeGrbl
    from dentalcnc.grbl import GrblClient
    c = MachineConfig.load(TEST_CONFIG)
    f = FakeGrbl(c)
    g = GrblClient(f)
    assert g.wait_welcome(2)
    f.alarm = "1"
    for _ in range(5):
        g.query_status()
        g.alarm = "ALARM"                      # durum raporundan gelen genel alarm
        g.command("$X", timeout=5)             # hata vermemeli
        assert f.alarm is None
        f.alarm = "1"
    g.close()


def test_executed_line_steps_back_over_planner():
    from dentalcnc.sender import JobRunner
    r = JobRunner.__new__(JobRunner)
    from collections import deque
    r.acked_hist = deque(range(100, 200))
    r.queued_blocks = 10
    assert r.executed_line() == 199 - 10 - JobRunner.SAFETY_BACK
    r.queued_blocks = None
    assert r.executed_line() == 199 - JobRunner.FALLBACK_BACK
    r.acked_hist = deque([5, 6])
    assert 1 <= r.executed_line() <= 5


def test_held_runner_sends_nothing(tmp_path):
    import threading
    import time as _t
    from dentalcnc.fakegrbl import FakeGrbl
    from dentalcnc.grbl import GrblClient
    from dentalcnc.sender import JobRunner, MachineState
    c = MachineConfig.load(TEST_CONFIG)
    f = FakeGrbl(c)
    g = GrblClient(f)
    assert g.wait_welcome(2)
    r = JobRunner(g, c, MachineState.load(tmp_path / "s.json"))
    r.hold()
    th = threading.Thread(target=lambda: r.run(Translator(c).translate(["G90 G54 G1 F600", "X-20", "X-5"])))
    th.start()
    _t.sleep(0.5)
    assert not [x for x in f.log if "X-20" in x]      # duraklatılmışken satır gitmedi
    r.resume()
    th.join(5)
    assert [x for x in f.log if "X-5" in x]
    g.close()


def test_job_complete_only_after_motion_finished(tmp_path):
    """Kart son satiri 'ok'ladiginda hareket suruyor olabilir: is ancak makine Idle olunca biter."""
    c = MachineConfig.load(TEST_CONFIG)
    f = FakeGrbl(c, time_scale=20.0)
    g = GrblClient(f)
    assert g.wait_welcome(2)
    r = JobRunner(g, c, MachineState.load(tmp_path / "s.json"))
    r.run(Translator(c).translate(["G90 G54 G1 F600", "X-30", "X-5"]))
    assert f._anim is None and f.state == "Idle"
    g.close()


def test_resume_position_includes_macro_moves(cfg):
    """Son X/Y yazildiktan sonra bir makro (AZXY_SAFE) XY'yi degistirdiyse devam o noktadan baslar."""
    from dentalcnc.ops import Gcode
    from dentalcnc.resume import resume_ops
    lines = ["GOSUB CHECK_EMPTY_TOOL", "T1 M6", "S22000 M3", "G00 G90 B0 A0", "G00 X-2.347 Y24.624",
             "G01 Z7.42 F2000", "G00 Z11.4", "GOSUB AZXY_SAFE", "G00 Z11.4", "G01 Z7 F2000", "M30"]
    i = lines.index("G00 Z11.4", 7) + 1           # makrodan sonraki satirdan devam
    ops = list(resume_ops(cfg, lines, i, current_tool=1))
    g = [o.text for o in ops if isinstance(o, Gcode)]
    xy = next(t for t in g if t.startswith("G90 G0 X"))

    assert "X-2.347" not in xy and abs(float(xy.split("X")[1].split()[0]) - (cfg.mach("X", cfg.var(4020)) - (cfg.positions["g54"]["X"] + cfg.machine_offset["X"]))) < 0.01
    assert not any(t.startswith("G1 Z7.42") for t in g)    # son Z makrodan geldi: eski Z'ye inilmez


def test_screw_comp_lines():
    from dentalcnc.screwcomp import ScrewComp, validate
    sc = ScrewComp({"X": [[-100, 0.0], [0, 0.020]]}, True)
    sc.set_wco({"X": -50.0})
    assert abs(sc.error("X", -50) - 0.010) < 1e-9
    assert sc.apply("G1 X0 Y5 F500") == "G1 X-0.0100 Y5 F500"        # is 0 -> makine -50 -> e=0.010
    assert sc.apply("G53 G0 X-100") == "G53 G0 X-100"                  # e=0: degismez
    assert sc.apply("G91 G1 X1") == "G91 G1 X1"                        # goreli: dokunulmaz
    assert sc.apply("G1 X1") == "G1 X1"                                # hala G91 modunda
    sc.apply("G90")
    assert sc.apply("G2 X10 Y0 I5 J0").startswith("G2 X9.9")
    assert validate({"X": [[0, 0], [0, 0.1]]}) and validate({"X": [[0, 0], [10, 0.5]]})
    assert not validate({"X": [[0, 0], [10, 0.01]]})


def test_screw_comp_in_job(tmp_path):
    """Tablo acikken kart duzeltilmis konuma gider (makine X'te +0.015 fazla gidiyorsa 0.015 eksik komut)."""
    c = MachineConfig.load(TEST_CONFIG)
    c.screw_comp = {"enabled": True, "X": [[-200, 0.015], [50, 0.015]]}
    f = FakeGrbl(c)
    g = GrblClient(f)
    assert g.wait_welcome(2)
    r = JobRunner(g, c, MachineState.load(tmp_path / "s.json"))
    r.run(Translator(c).translate(["G90 G54 G1 F600", "X-10", "M30"]))
    wx = f.m["X"] - f.g54["X"] - f.g92["X"]
    assert abs(wx - (-10.015)) < 1e-6
    g.close()
