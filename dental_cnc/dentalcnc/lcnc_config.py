"""machine.json'dan LinuxCNC makine yapilandirmasi uretir (simulasyon).

Kullanim:  python -m dentalcnc.lcnc_config ~/linuxcnc/configs/tmot_sim
Uretilen dosyalar:
  tmot_sim.ini   eksenler, hizlar, limitler (machine.json ile ayni)
  tmot_sim.hal   simulasyon: komut = geri besleme, takim sensoru, hava basinci sinyali
  tool.tbl       T1..T16 (boy G92 ile tutulur, tablo boylari 0)
  tmot_sim.var   G54 / G28 / G30 / G92 ve Eding #4000.. degiskenleri (YALNIZ ilk kurulumda;
                 sonra LinuxCNC kendisi gunceller, ustune yazilmaz)
  tmot_filter.sh hyperDENT/Eding .nc dosyasini acilirken LinuxCNC programina cevirir

Koordinatlar grblHAL/TMOT makine koordinatiyla ayni (machine.json min/max). Eksen duzeni:
trivkins XYZAB (hyperDENT ciktisi makine eksenlerine gore hesaplanmis, ek kinematik gerekmez).
"""
from __future__ import annotations

import argparse
import stat
from pathlib import Path

from .config import AXES, MachineConfig

NAME = "tmot_sim"
REF_BASE = 3100
HOME_SEQ = {"Z": 0, "X": 1, "Y": 1, "A": 2, "B": 2}


def _f(v: float) -> str:
    return f"{float(v):.6f}".rstrip("0").rstrip(".") or "0"


def ini_text(cfg: MachineConfig, tmot_dir: Path, cfg_dir: Path | None = None) -> str:
    sp = cfg.spindle
    vmax_lin = max(float(cfg.axes[a]["max_rate"]) for a in "XYZ") / 60.0
    vmax_ang = max(float(cfg.axes[a]["max_rate"]) for a in "AB") / 60.0
    out = [
        "# TMOT 5 eksen dental freze - LinuxCNC SIMULASYON yapilandirmasi",
        "# Bu dosya 'python -m dentalcnc.lcnc_config' ile machine.json'dan uretildi.",
        "",
        "[EMC]",
        "VERSION = 1.1",
        "MACHINE = TMOT-SIM",
        "DEBUG = 0",
        "",
        "[DISPLAY]",
        "DISPLAY = axis",
        "POSITION_OFFSET = RELATIVE",
        "POSITION_FEEDBACK = ACTUAL",
        "MAX_FEED_OVERRIDE = 1.5",
        "MAX_SPINDLE_OVERRIDE = 1.5",
        "MIN_SPINDLE_OVERRIDE = 0.5",
        f"PROGRAM_PREFIX = {Path.home() / 'linuxcnc' / 'nc_files'}",
        "INTRO_GRAPHIC =",
        "INTRO_TIME = 0",
        "INCREMENTS = 1mm .1mm .01mm .001mm",
        f"DEFAULT_LINEAR_VELOCITY = {_f(vmax_lin / 4)}",
        f"MAX_LINEAR_VELOCITY = {_f(vmax_lin)}",
        f"DEFAULT_ANGULAR_VELOCITY = {_f(vmax_ang / 4)}",
        f"MAX_ANGULAR_VELOCITY = {_f(vmax_ang)}",
        "OPEN_FILE =",
        "",
        "[FILTER]",
        "PROGRAM_EXTENSION = .nc hyperDENT / Eding NC (TMOT ile cevrilir)",
        f"nc = {(cfg_dir / 'tmot_filter.sh') if cfg_dir else './tmot_filter.sh'}",
        "",
        "[RS274NGC]",
        f"PARAMETER_FILE = {NAME}.var",
        "FEATURES = 12",
        "",
        "[EMCMOT]",
        "EMCMOT = motmod",
        "COMM_TIMEOUT = 1.0",
        "SERVO_PERIOD = 1000000",
        "",
        "[TASK]",
        "TASK = milltask",
        "CYCLE_TIME = 0.010",
        "",
        "[HAL]",
        f"HALFILE = {NAME}.hal",
        "HALUI = halui",
        "",
        "[HALUI]",
        "",
        "[TRAJ]",
        "COORDINATES = XYZAB",
        "LINEAR_UNITS = mm",
        "ANGULAR_UNITS = degree",
        f"DEFAULT_LINEAR_VELOCITY = {_f(vmax_lin / 4)}",
        f"MAX_LINEAR_VELOCITY = {_f(vmax_lin)}",
        f"DEFAULT_ANGULAR_VELOCITY = {_f(vmax_ang / 4)}",
        f"MAX_ANGULAR_VELOCITY = {_f(vmax_ang)}",
        "SPINDLES = 1",
        "POSITION_FILE = position.txt",
        "NO_FORCE_HOMING = 0",
        "",
        "[EMCIO]",
        "EMCIO = io",
        "CYCLE_TIME = 0.100",
        "TOOL_TABLE = tool.tbl",
        "",
        "[KINS]",
        "KINEMATICS = trivkins coordinates=XYZAB",
        f"JOINTS = {len(AXES)}",
        "",
        "[SPINDLE_0]",
        f"MAX_FORWARD_VELOCITY = {_f(sp.get('rpm_max', 42000))}",
        f"MIN_FORWARD_VELOCITY = {_f(sp.get('rpm_min', 100))}",
        "",
        "# TMOT ozel ayarlar",
        "[TMOT]",
        f"TMOT_DIR = {tmot_dir}",
        f"REF_BASE = {REF_BASE}",
        "",
    ]
    for j, a in enumerate(AXES):
        ax = cfg.axes[a]
        vel = float(ax["max_rate"]) / 60.0
        acc = float(ax["accel"])
        lo, hi = float(ax["min"]), float(ax["max"])
        home = 0.0 if lo <= 0.0 <= hi else lo
        typ = "ANGULAR" if a in "AB" else "LINEAR"
        out += [
            f"[AXIS_{a}]",
            f"MIN_LIMIT = {_f(lo)}",
            f"MAX_LIMIT = {_f(hi)}",
            f"MAX_VELOCITY = {_f(vel)}",
            f"MAX_ACCELERATION = {_f(acc)}",
            "",
            f"[JOINT_{j}]",
            f"TYPE = {typ}",
            f"HOME = {_f(home)}",
            f"MIN_LIMIT = {_f(lo)}",
            f"MAX_LIMIT = {_f(hi)}",
            f"MAX_VELOCITY = {_f(vel)}",
            f"MAX_ACCELERATION = {_f(acc)}",
            "FERROR = 1.0",
            "MIN_FERROR = 0.25",
            f"HOME_OFFSET = {_f(home)}",
            "HOME_SEARCH_VEL = 0",
            "HOME_LATCH_VEL = 0",
            "HOME_USE_INDEX = NO",
            "HOME_IGNORE_LIMITS = NO",
            f"HOME_SEQUENCE = {HOME_SEQ.get(a, 0)}",
            "",
        ]
    return "\n".join(out)


def hal_text(cfg: MachineConfig) -> str:
    touch = float(cfg.simulation.get("probe_touch_z", -7.0))
    sx = cfg.mach("X", cfg.var(4020))     # takim sensoru konumu (Eding #4020/#4021)
    sy = cfg.mach("Y", cfg.var(4021))
    io = cfg.io
    air = int(io.get("in_air_pressure", 0))
    n = len(AXES)
    lines = [
        "# TMOT SIMULASYON HAL dosyasi (gercek donanim yok: komut = geri besleme)",
        "loadrt [KINS]KINEMATICS",
        f"loadrt [EMCMOT]EMCMOT servo_period_nsec=[EMCMOT]SERVO_PERIOD num_joints=[KINS]JOINTS num_dio=4",
        "loadrt comp names=probe-comp,tool-comp",
        "loadrt wcomp names=sens-x,sens-y",
        "loadrt conv_s32_float names=tool-f",
        "loadrt logic names=probe-and personality=0x104",
        "",
        "addf motion-command-handler servo-thread",
        "addf motion-controller servo-thread",
        "addf tool-f servo-thread",
        "addf tool-comp servo-thread",
        "addf probe-comp servo-thread",
        "addf sens-x servo-thread",
        "addf sens-y servo-thread",
        "addf probe-and servo-thread",
        "",
        "# eksenler: komut edilen konum = gercek konum",
    ]
    for j in range(n):
        if AXES[j] == "Z":
            lines.append(f"net j{j}pos joint.{j}.motor-pos-cmd => joint.{j}.motor-pos-fb probe-comp.in0")
        elif AXES[j] in "XY":
            lines.append(f"net j{j}pos joint.{j}.motor-pos-cmd => joint.{j}.motor-pos-fb sens-{AXES[j].lower()}.in")
        else:
            lines.append(f"net j{j}pos joint.{j}.motor-pos-cmd => joint.{j}.motor-pos-fb")
    lines += [
        "",
        "# takim boyu sensoru (simulasyon): milde takim varken, sensorun ustunde (X/Y +-2 mm)",
        "# makine Z'si temas noktasinin altina inerse temas olur",
        f"setp probe-comp.in1 {_f(touch)}",
        f"setp sens-x.min {_f(sx - 2)}",
        f"setp sens-x.max {_f(sx + 2)}",
        f"setp sens-y.min {_f(sy - 2)}",
        f"setp sens-y.max {_f(sy + 2)}",
        "net tool-num iocontrol.0.tool-number => tool-f.in",
        "net tool-num-f tool-f.out => tool-comp.in1",
        "setp tool-comp.in0 0.5",
        "net probe-z probe-comp.out => probe-and.in-00",
        "net tool-present tool-comp.out => probe-and.in-01",
        "net sens-x-ok sens-x.out => probe-and.in-02",
        "net sens-y-ok sens-y.out => probe-and.in-03",
        "net probe-in probe-and.and => motion.probe-input",
        "",
        "# acil stop zinciri (simulasyonda her zaman saglam)",
        "net estop-loop iocontrol.0.user-enable-out => iocontrol.0.emc-enable-in",
        "",
        "# takim degisimi LinuxCNC'nin M6'siyla yapilmiyor (TMOT makrolari); iletisim halkasi",
        "net tool-change iocontrol.0.tool-change => iocontrol.0.tool-changed",
        "net tool-prep iocontrol.0.tool-prepare => iocontrol.0.tool-prepared",
        "",
        "# spindle hemen devrine ulasir",
        "setp spindle.0.at-speed 1",
        "",
        f"# hava basinci saglam (M66 P{air})",
        f"setp motion.digital-in-{air:02d} 1",
        "",
    ]
    return "\n".join(lines)


def tool_table() -> str:
    return "\n".join(f"T{t} P{t} Z0 D1 ;T{t}" for t in range(1, 17)) + "\n"


def var_text(cfg: MachineConfig) -> str:
    p = cfg.positions
    v: dict[int, float] = {}

    def put(base: int, pos: dict):
        for i, a in enumerate(AXES):
            v[base + i] = float(pos.get(a, 0.0))

    put(5161, p.get("g28", {}))
    put(5181, p.get("g30", {}))
    v[5210] = 1.0
    put(5211, p.get("g92", {}))
    v[5220] = 1.0
    put(5221, p.get("g54", {}))
    for t in range(1, 17):
        v[REF_BASE + t] = 0.0
    for k, val in cfg.vars.items():
        if 31 <= int(k) <= 5000:
            v[int(k)] = float(val)
    return "".join(f"{k}\t{val:.6f}\n" for k, val in sorted(v.items()))


def filter_text(tmot_dir: Path) -> str:
    return (
        "#!/bin/sh\n"
        "# LinuxCNC FILTER: hyperDENT/Eding .nc dosyasini acilirken TMOT ile LinuxCNC programina cevirir\n"
        f"cd \"{tmot_dir}\" || exit 1\n"
        "exec .venv/bin/python -m dentalcnc.lcnc_render --filter \"$1\"\n"
    )


def write_config(target: Path, cfg: MachineConfig, tmot_dir: Path) -> list[str]:
    target.mkdir(parents=True, exist_ok=True)
    written = []

    def w(name: str, text: str, keep: bool = False, exe: bool = False):
        p = target / name
        if keep and p.exists():
            return
        p.write_text(text, encoding="utf-8")
        if exe:
            p.chmod(p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        written.append(name)

    w(f"{NAME}.ini", ini_text(cfg, tmot_dir, target.resolve()))
    w(f"{NAME}.hal", hal_text(cfg))
    w("tool.tbl", tool_table(), keep=True)
    w(f"{NAME}.var", var_text(cfg), keep=True)
    w("tmot_filter.sh", filter_text(tmot_dir), exe=True)
    (Path.home() / "linuxcnc" / "nc_files").mkdir(parents=True, exist_ok=True)
    return written


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="machine.json -> LinuxCNC simulasyon yapilandirmasi")
    ap.add_argument("hedef", nargs="?", default=str(Path.home() / "linuxcnc" / "configs" / NAME))
    ap.add_argument("--config", default=None, help="machine.json yolu")
    a = ap.parse_args(argv)
    cfg = MachineConfig.load(a.config)
    tmot_dir = Path(__file__).resolve().parent.parent
    written = write_config(Path(a.hedef).expanduser(), cfg, tmot_dir)
    print(f"LinuxCNC yapilandirmasi: {a.hedef}")
    for n in written:
        print(f"  yazildi: {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
