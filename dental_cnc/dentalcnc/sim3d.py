"""Gercekci 3B simulasyon: islem akisini zaman cizelgesine cevirip HTML uretir.

Cevirici + simulator ile her hareketin makine koordinati, suresi (ivmesiz),
spindle devri, mildeki takim, pens/ufleme/kesim havasi ve prob durumu
kaydedilir. Sonuc 'simulasyon' klasorune index.html + data.js olarak yazilir
ve tarayicida acilir (three.js paketle gelir, internet gerekmez).
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Callable, Iterable, Optional

from .config import AXES, MachineConfig
from .ops import (Comment, Gcode, LengthCheck, Message, Op, Output, Probe, SetTool,
                  SetToolLength, WaitInput)
from .render import render_op
from .simulator import Simulator
from .translator import Translator, parse_words

ASSETS = Path(__file__).resolve().parent / "sim3d_assets"
MAX_FRAMES = 600_000

PROBE_LABEL = {
    "measure": "Takım boyu ölçümü (G38.2)",
    "length_check": "Takım boyu kontrolü - kırık frez? (M100)",
    "check_empty": "Boş mil kontrolü (G38.3) - temas OLMAMALI",
}
PROBE_CODE = {"measure": 1, "length_check": 2, "check_empty": 3}
GOSUB_LABEL = {
    "GOSUB Z_SAFE": "Z güvenli yüksekliğe",
    "GOSUB AZXY_SAFE": "Sensör üstüne güvenli gidiş",
    "GOSUB CHECK_EMPTY_TOOL": "Boş mil kontrolü",
}


class _Recorder(Simulator):
    """Simulator + her hareket/olay icin bir kare (frame) kaydi."""

    def __init__(self, cfg: MachineConfig):
        super().__init__(cfg)
        self.t = 0.0
        self.frames: list[list] = []
        self.rpm = 0
        self.spin = 0
        self.outs: set[int] = set()
        self.cool = 0
        self.tool_vis = 0
        self.pk = 0
        self.lbl = 0
        self.g = 0
        self.labels: list[str] = []
        self._lbl_idx: dict[str, int] = {}
        self.gcode_txt: list[str] = []
        self.port_clamp = cfg.io.get("out_clamp_open", 0)
        self.port_blow = cfg.io.get("out_blow", 1)

    def set_label(self, text: str) -> None:
        i = self._lbl_idx.get(text)
        if i is None:
            i = self._lbl_idx[text] = len(self.labels)
            self.labels.append(text)
        self.lbl = i

    def set_g(self, text: str) -> None:
        if not self.gcode_txt or self.gcode_txt[-1] != text:
            self.gcode_txt.append(text)
        self.g = len(self.gcode_txt) - 1

    def key(self, dur: float, rapid: int = 0) -> None:
        self.t += dur
        self.frames.append([round(self.t, 3)] + [round(self.m[a], 3) for a in AXES] +
                           [self.spin * self.rpm, self.tool_vis,
                            int(self.port_clamp in self.outs), int(self.port_blow in self.outs),
                            self.cool, self.lbl, self.g, rapid, self.pk, self._src or 0])

    def _move_to(self, target, rapid):
        t0 = self.r.time_rapid_s + self.r.time_feed_s
        super()._move_to(target, rapid)
        dur = self.r.time_rapid_s + self.r.time_feed_s - t0
        if dur > 0:
            self.key(max(dur, 0.002), int(rapid))

    def gcode(self, text):
        self.set_g(text)
        w = parse_words(text)
        ms = [int(v) for L, v in w if L == "M"]
        for L, v in w:
            if L == "S":
                self.rpm = int(v)
        if 3 in ms or 4 in ms:
            self.spin = 1
        if 5 in ms:
            self.spin = 0
        if 7 in ms or 8 in ms:
            self.cool = 1
        if 9 in ms:
            self.cool = 0
        d0 = self.r.dwell_s
        super().gcode(text)
        if self.r.dwell_s > d0:
            self.key(self.r.dwell_s - d0)
        elif ms or any(L == "S" for L, _ in w):
            self.key(0.25)


def build_timeline(cfg: MachineConfig, ops: Iterable[Op], source_lines: Optional[list] = None,
                   progress: Optional[Callable[[int], None]] = None) -> dict:
    sim = _Recorder(cfg)
    sim.set_label("Başlangıç: makine G28 konumunda")
    sim.key(0.0)
    phase = "Hazırlık: güvenli konuma gidiş"
    prog = "Kesim"
    n = 0
    for op in ops:
        n += 1
        if progress and n % 20000 == 0:
            progress(op.src or 0)
        sim._src = op.src
        if isinstance(op, Comment):
            if op.text.startswith("TAKIM DEĞİŞİMİ"):
                phase = op.text
            elif len(op.text) < 80:
                prog = op.text
            sim.set_label(phase)
        elif isinstance(op, Message):
            phase = op.text
            sim.set_label(phase)
        elif isinstance(op, Gcode):
            src = source_lines[op.src - 1].strip().upper() if source_lines and op.src else ""
            if sim.spin and "G53" not in op.text and op.text[:2] in ("G0", "G1", "X", "Y", "Z", "A", "B"):
                phase = prog
            elif src.startswith("G30"):
                phase = "G30 park konumu"
            elif src in GOSUB_LABEL and not sim.spin:
                phase = GOSUB_LABEL[src]
            elif sim.spin and "G53" not in op.text and op.text[:1] in "GXYZAB":
                phase = prog
            sim.set_label(phase)
        elif isinstance(op, Output):
            sim.set_g(" ".join(render_op(op)))
            (sim.outs.add if op.on else sim.outs.discard)(op.port)
            sim.run([op])
            sim.key(0.3)
            continue
        elif isinstance(op, WaitInput):
            sim.set_g(render_op(op)[0])
            sim.set_label("Hava basıncı kontrolü (M66)")
            sim.run([op])
            sim.key(0.5)
            sim.set_label(phase)
            continue
        elif isinstance(op, Probe):
            lines = [l for l in render_op(op) if not l.startswith("(")]
            sim.set_g(lines[0])
            sim.pk = PROBE_CODE.get(op.purpose, 1)
            sim.set_label(PROBE_LABEL.get(op.purpose, "Prob"))
            sim.run([op])
            sim.pk = 0
            sim.key(0.2)
            sim.set_label(phase)
            continue
        elif isinstance(op, SetTool):
            sim.set_g(f"M61 Q{op.tool}")
            sim.run([op])
            sim.tool_vis = op.tool
            sim.key(0.2)
            continue
        elif isinstance(op, (SetToolLength, LengthCheck)):
            sim.set_g(render_op(op)[0])
        sim.run([op])

    frames = sim.frames
    if len(frames) > MAX_FRAMES:
        # Cok buyuk dosya: durum degismeyen ara kareleri seyrelt (zaman bilgisi korunur)
        k = len(frames) // MAX_FRAMES + 1
        keep = []
        for i, f in enumerate(frames):
            p = frames[i - 1] if i else None
            if i % k == 0 or p is None or f[6:12] != p[6:12] or f[14] != p[14] or i == len(frames) - 1:
                keep.append(f)
        frames = keep
    r = sim.r
    return dict(geometry(cfg), frames=frames, labels=sim.labels, gcode=sim.gcode_txt,
                ok=r.ok, errors=(r.errors + r.limit_violations + r.unsupported)[:20])


def geometry(cfg: MachineConfig) -> dict:
    """3B sahne icin makine geometrisi (G54, magazin, sensor)."""
    V = cfg.vars
    return {
        "g54": {a: cfg.positions["g54"][a] + cfg.machine_offset[a] for a in AXES},
        "rack": {"x": cfg.mach("X", V.get(4010, 0)),
                 "y": [cfg.mach("Y", V.get(4010 + t, 0)) for t in range(1, 7)],
                 "zPick": cfg.mach("Z", V.get(4000, 0))},
        "sensor": {"x": cfg.mach("X", V.get(4020, 0)), "y": cfg.mach("Y", V.get(4021, 0)),
                   "touch": cfg.mach("Z", cfg.simulation.get("probe_touch_z", -7.0)),
                   "work": V.get(4002, 0.0)},
        "auto": not cfg.manual_tool_change,
        "kin": cfg.kinematics,        # disk tutucu eksen duzeni (stock._to_disc ile ayni)
    }


def write_html(data: dict, out_dir: Path, title: str = "") -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in ("three.min.js", "OrbitControls.js"):
        dst = out_dir / name
        if not dst.exists() or dst.stat().st_size != (ASSETS / name).stat().st_size:
            shutil.copy(ASSETS / name, dst)
    data = dict(data, title=title)
    (out_dir / "data.js").write_text(
        "window.SIMDATA=" + json.dumps(data, separators=(",", ":"), ensure_ascii=True) + ";\n",
        encoding="utf-8")
    page = out_dir / "index.html"
    page.write_text((ASSETS / "template.html").read_text(encoding="utf-8"), encoding="utf-8")
    return page


def yielding(it, every: int = 1000):
    """Uzun Python dongusunde ara ara GIL'i birakir: arka plan hesabi arayuzu kilitlemez."""
    import time as _t
    for i, x in enumerate(it, 1):
        if i % every == 0:
            _t.sleep(0.001)
        yield x


def simulate_file(cfg: MachineConfig, path: Path, out_dir: Path, start_tool: int = 0,
                  progress: Optional[Callable[[int], None]] = None, stock=None,
                  thickness: float = 18.0, tool_names: Optional[dict] = None) -> Path:
    path = Path(path)
    with open(path, encoding="latin-1", newline=None) as fh:
        lines = fh.read().splitlines()
    ops = yielding(Translator(cfg, start_tool=start_tool).translate(lines))
    data = build_timeline(cfg, ops, lines, progress)
    from .stock import compute, payload
    if stock is None:
        stock = compute(cfg, lines, thickness, tool_names or {}, start_tool=start_tool)
    data["stock"] = payload(stock)
    return write_html(data, out_dir, path.name)
