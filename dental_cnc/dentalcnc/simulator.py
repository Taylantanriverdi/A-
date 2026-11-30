"""Donanimsiz simulasyon: cevrilen akisi grblHAL gibi yurutur ve dogrular.

Kontroller:
- grblHAL'in tanimadigi G/M kodu kaldi mi
- Makine koordinatinda yazilim limitleri asiliyor mu
- Takim degisimi, prob, bekleme ve duraklama sayilari
- Tahmini sure (ivmesiz alt sinir)
"""
from __future__ import annotations

import math
from array import array
from dataclasses import dataclass, field
from typing import Iterable

from .config import AXES, MachineConfig
from .ops import (AssertTool, Comment, Gcode, LengthCheck, Message, Op, Output,
                  Pause, Probe, SetTool, SetToolLength, WaitInput)
from .translator import parse_words

GRBL_G = {0, 1, 2, 3, 4, 17, 18, 19, 20, 21, 38.2, 38.3, 40, 49, 53, 54, 55, 56, 57,
          58, 59, 80, 90, 91, 92, 94}
GRBL_M = {0, 1, 2, 3, 4, 5, 7, 8, 9, 30, 61, 62, 63, 64, 65, 66}
MAX_REPORTED = 20


@dataclass
class SimReport:
    gcode_lines: int = 0
    g0_moves: int = 0
    g1_moves: int = 0
    five_axis_moves: int = 0
    tool_changes: list = field(default_factory=list)
    probes: int = 0
    pauses: list = field(default_factory=list)
    outputs: int = 0
    waits: int = 0
    dwell_s: float = 0.0
    time_feed_s: float = 0.0       # grblHAL: F tum eksenlerin vektorune uygulanir
    time_feed_xyz_s: float = 0.0   # alternatif: F sadece XYZ yoluna uygulanirsa
    time_rapid_s: float = 0.0
    spindle_speeds: set = field(default_factory=set)
    mrange: dict = field(default_factory=dict)  # makine koordinati min/max
    limit_violations: list = field(default_factory=list)
    unsupported: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    length_checks: list = field(default_factory=list)
    # kaynak satir -> o satira kadar gecen tahmini sure (ilerleme/kalan sure icin)
    tool_cut_s: dict = field(default_factory=dict)   # takim -> tahmini kesim (G1) suresi
    line_no: array = field(default_factory=lambda: array("i"))
    line_t: array = field(default_factory=lambda: array("d"))

    def time_at_line(self, line: int) -> float:
        """Kaynak satira kadar gecen tahmini sure (sn)."""
        import bisect
        if not self.line_no:
            return 0.0
        i = bisect.bisect_right(self.line_no, line) - 1
        return self.line_t[i] if i >= 0 else 0.0

    @property
    def total_s(self) -> float:
        return self.time_feed_s + self.time_rapid_s + self.dwell_s

    @property
    def ok(self) -> bool:
        return not (self.limit_violations or self.unsupported or self.errors)


class Simulator:
    def __init__(self, cfg: MachineConfig):
        self.cfg = cfg
        off = cfg.machine_offset
        self.lim = {a: (cfg.axes[a]["min"] + off[a], cfg.axes[a]["max"] + off[a]) for a in AXES}
        self.vmax = {a: cfg.axes[a]["max_rate"] for a in AXES}
        g28 = cfg.positions["g28"]
        self.m = {a: cfg.mach(a, g28[a]) for a in AXES}  # makine konumu (homing sonrasi)
        self.g54 = {a: cfg.positions["g54"][a] + off[a] for a in AXES}
        self.g92 = dict(cfg.positions["g92"])
        self.motion = 0
        self.absolute = True
        self.feed = 100.0
        self.tool = 0
        self._tool_before_change = 0
        self.ref_touch = {}  # takim -> olcumdeki temas Z'si (makine)
        self.last_touch = None
        self.r = SimReport()
        self._src = None

    # ------------------------------------------------------------- yardimci
    def work(self, a: str) -> float:
        return self.m[a] - self.g54[a] - self.g92.get(a, 0.0)

    def _note(self, lst: list, text: str) -> None:
        if len(lst) < MAX_REPORTED:
            lst.append(f"satır {self._src}: {text}")

    def _move_to(self, target: dict, rapid: bool) -> None:
        d = {a: target[a] - self.m[a] for a in AXES}
        dist = math.sqrt(sum(v * v for v in d.values()))
        if dist == 0:
            return
        axis_t = max(abs(d[a]) / self.vmax[a] for a in AXES) * 60.0
        if rapid:
            self.r.time_rapid_s += axis_t
            self.r.g0_moves += 1
        else:
            f = max(self.feed, 1e-6)
            dt = max(dist / f * 60.0, axis_t)
            self.r.time_feed_s += dt
            if self.tool and not getattr(self, "_probing", False):
                self.r.tool_cut_s[self.tool] = self.r.tool_cut_s.get(self.tool, 0.0) + dt
            xyz = math.sqrt(d["X"] ** 2 + d["Y"] ** 2 + d["Z"] ** 2)
            self.r.time_feed_xyz_s += max(xyz / f * 60.0, axis_t) if xyz else axis_t
            self.r.g1_moves += 1
            if (d["A"] or d["B"]) and xyz:
                self.r.five_axis_moves += 1
        for a in AXES:
            v = target[a]
            lo, hi = self.r.mrange.get(a, (v, v))
            self.r.mrange[a] = (min(lo, v), max(hi, v))
            mn, mx = self.lim[a]
            if v < mn - 1e-6 or v > mx + 1e-6:
                self._note(self.r.limit_violations,
                           f"{a}={v:.3f} makine limiti disinda [{mn}, {mx}]")
        self.m = dict(target)

    # ----------------------------------------------------------- G-code
    def gcode(self, text: str) -> None:
        self.r.gcode_lines += 1
        words = parse_words(text)
        gs = [v for L, v in words if L == "G"]
        ms = [int(v) for L, v in words if L == "M"]
        for g in gs:
            if g not in GRBL_G:
                self._note(self.r.unsupported, f"G{g:g}")
        for mm in ms:
            if mm not in GRBL_M:
                self._note(self.r.unsupported, f"M{mm}")
        axes = {L: v for L, v in words if L in AXES}
        for L, v in words:
            if L == "F":
                self.feed = v
            elif L == "S":
                self.r.spindle_speeds.add(int(v))
        g53 = 53 in gs
        for g in gs:
            if g in (0, 1, 2, 3):
                self.motion = int(g)
            elif g == 90:
                self.absolute = True
            elif g == 91:
                self.absolute = False
            elif g == 4:
                p = next((v for L, v in words if L == "P"), 0.0)
                self.r.dwell_s += p
        if 92 in gs:
            for a, v in axes.items():
                self.g92[a] = self.m[a] - self.g54[a] - v
            return
        if g53 and self.motion not in (0, 1):
            self._note(self.r.errors, "G53 sadece G0/G1 ile kullanilabilir")
        if any(g in (2, 3) for g in gs) or self.motion in (2, 3) and axes:
            self._note(self.r.unsupported, "G2/G3 simülasyonda yok")
            return
        if not axes:
            return
        target = dict(self.m)
        for a, v in axes.items():
            if g53:
                target[a] = v
            elif self.absolute:
                target[a] = v + self.g54[a] + self.g92.get(a, 0.0)
            else:
                target[a] = self.m[a] + v
        self._move_to(target, rapid=self.motion == 0)

    # ------------------------------------------------------------- islemler
    def run(self, ops: Iterable[Op]) -> SimReport:
        r = self.r
        for op in ops:
            if op.src and (not r.line_no or op.src > r.line_no[-1]):
                r.line_no.append(op.src)
                r.line_t.append(r.total_s)
            self._src = op.src
            if isinstance(op, Gcode):
                self.gcode(op.text)
            elif isinstance(op, (Comment, Message)):
                if isinstance(op, Message) and op.level == "error":
                    self._note(self.r.errors, op.text)
            elif isinstance(op, Pause):
                self.r.pauses.append((op.src, op.text))
            elif isinstance(op, Output):
                self.r.outputs += 1
            elif isinstance(op, WaitInput):
                self.r.waits += 1
            elif isinstance(op, Probe):
                self.probe(op)
            elif isinstance(op, SetToolLength):
                self.g92["Z"] = self.m["Z"] - self.g54["Z"] - op.work_z
                self.ref_touch[self.tool] = self.m["Z"]
            elif isinstance(op, LengthCheck):
                ref = self.ref_touch.get(op.tool)
                if ref is None:
                    self._note(self.r.errors, f"T{op.tool} için referans ölçüm yok")
                else:
                    diff = abs(self.last_touch - ref)
                    self.r.length_checks.append((op.src, op.tool, diff))
                    if diff > op.tolerance:
                        self._note(self.r.errors, f"T{op.tool} boy farkı {diff:.3f} mm")
            elif isinstance(op, SetTool):
                if not op.released:
                    self.r.tool_changes.append((op.src, self._tool_before_change, op.tool))
                    self._tool_before_change = op.tool
                self.tool = op.tool
            elif isinstance(op, AssertTool):
                if self.tool != op.expected:
                    self._note(self.r.errors, op.text)
        return self.r

    def probe(self, op: Probe) -> None:
        self.r.probes += 1
        start = self.m["Z"]
        end = start + op.distance
        touch = self.cfg.mach("Z", self.cfg.simulation.get("probe_touch_z", end))
        target = dict(self.m)
        has_tool = self.tool != 0 or op.purpose != "check_empty"
        if has_tool and end <= touch <= start:
            target["Z"] = touch
            self.last_touch = touch
            if op.purpose == "check_empty":
                self._note(self.r.errors, "boş mil kontrolünde temas: milde takım var")
        else:
            target["Z"] = end
            if op.purpose != "check_empty":
                self._note(self.r.errors, "prob temas etmedi (milde takım yok?)")
        saved = self.feed
        self.feed = op.feed
        self._probing = True
        self._move_to(target, rapid=False)
        self._probing = False
        self.feed = saved
