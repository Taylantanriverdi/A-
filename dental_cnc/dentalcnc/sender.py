"""Is gonderici: ceviricinin islem akisini grblHAL'e yollar.

Eding'in makro yorumlayicisinin karar verdigi noktalar (prob sonucu,
boy kontrolu, bos mil kontrolu, operator onayi) burada karttan gelen
cevaplarla yurutulur. Hareket satirlari karakter sayma ile akitilir.
"""
from __future__ import annotations

import json
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Optional

from .config import MachineConfig
from .grbl import RT_HOLD, RT_RESUME, GrblClient, GrblError
from .ops import (AssertTool, Comment, Gcode, LengthCheck, Message, Op, Output,
                  Pause, Probe, SetTool, SetToolLength, WaitInput)
from .render import render_op
from .translator import fmt


class JobError(Exception):
    def __init__(self, msg: str, line: Optional[int] = None):
        super().__init__(f"satir {line}: {msg}" if line else msg)
        self.line = line


class JobAborted(JobError):
    pass


@dataclass
class MachineState:
    """Kalici durum (Eding #5008 gibi): mildeki takim ve referans olcumler."""
    tool: int = 0
    ref_touch: dict = field(default_factory=dict)  # "takim" -> temas Z (makine)
    path: Optional[Path] = None

    @classmethod
    def load(cls, path: Path) -> "MachineState":
        try:
            d = json.loads(Path(path).read_text())
            return cls(tool=int(d.get("tool", 0)), ref_touch=d.get("ref_touch", {}), path=Path(path))
        except (OSError, ValueError):
            return cls(path=Path(path))

    def save(self) -> None:
        if self.path:
            self.path.write_text(json.dumps({"tool": self.tool, "ref_touch": self.ref_touch}, indent=2))


def _default_pause(text: str, code: int) -> bool:
    return True


class JobRunner:
    def __init__(self, grbl: GrblClient, cfg: MachineConfig, state: MachineState,
                 on_message: Callable[[str, str], None] = lambda lvl, t: None,
                 on_pause: Callable[[str, int], bool] = _default_pause,
                 on_progress: Callable[[int], None] = lambda line: None,
                 on_tool: Callable[[int], None] = lambda tool: None):
        self.g = grbl
        self.cfg = cfg
        self.state = state
        self.on_message = on_message
        self.on_pause = on_pause
        self.on_progress = on_progress
        self.on_tool = on_tool
        self._abort = threading.Event()
        self.last_touch: Optional[float] = None
        self.acked_line = 0

    # ------------------------------------------------------ operator kontrolu
    def hold(self) -> None:
        self.g.realtime(RT_HOLD)

    def resume(self) -> None:
        self.g.realtime(RT_RESUME)

    def abort(self) -> None:
        self._abort.set()

    # ------------------------------------------------------------- yardimci
    def _drain(self) -> None:
        while True:
            ack = self.g.pop_ack()
            if ack is None:
                return
            self._on_ack(*ack)

    def _on_ack(self, tag, err) -> None:
        if isinstance(tag, int):
            self.acked_line = max(self.acked_line, tag)
            self.on_progress(self.acked_line)
        if err:
            self._emergency()
            raise JobError(f"grblHAL hatasi {err}", tag if isinstance(tag, int) else None)

    def _emergency(self) -> None:
        try:
            self.g.realtime(RT_HOLD)
            self.g.reset()
        except Exception:
            pass

    def _sync(self) -> None:
        self.g.wait_acks(on_ack=self._on_ack)

    def _send(self, line: str, src) -> None:
        if self._abort.is_set():
            self._emergency()
            raise JobAborted("is operator tarafindan durduruldu", src)
        if self.g.alarm:
            raise JobError(f"kart alarmda: {self.g.alarm}", src)
        self.g.send(line, tag=src)
        self._drain()

    def _retract(self) -> None:
        z = self.cfg.mach("Z", self.cfg.safe_z)
        self.g.send(f"G53 G0 Z{fmt(z)}")
        self._sync()

    # ----------------------------------------------------------------- is
    def run(self, ops: Iterable[Op]) -> None:
        try:
            for op in ops:
                self._exec(op)
            self._sync()
            self.on_message("info", "Is tamamlandi")
        except GrblError as e:
            self._emergency()
            raise JobError(str(e), self.acked_line or None) from e
        finally:
            self.state.save()

    def _exec(self, op: Op) -> None:
        src = op.src
        if isinstance(op, Gcode):
            self._send(op.text, src)
        elif isinstance(op, Comment):
            pass
        elif isinstance(op, Output):
            for line in render_op(op):
                self._send(line, src)
        elif isinstance(op, WaitInput):
            self.on_message("info", f"Kontrol: {op.text}")
            for line in render_op(op):
                self._send(line, src)
        elif isinstance(op, Message):
            self._sync()
            self.on_message(op.level, op.text)
            if op.level == "error":
                raise JobError(op.text, src)
        elif isinstance(op, Pause):
            self._sync()
            self.g.wait_idle()
            if not self.on_pause(op.text, op.code):
                raise JobAborted("operator devam etmedi", src)
        elif isinstance(op, Probe):
            self._probe(op)
        elif isinstance(op, SetToolLength):
            self._send(f"G92 Z{fmt(op.work_z)}", src)
            self._sync()
            self.state.ref_touch[str(self.state.tool)] = self.last_touch
            self.state.save()
        elif isinstance(op, LengthCheck):
            self._length_check(op)
        elif isinstance(op, SetTool):
            self._send(f"M61 Q{op.tool}", src)
            self._sync()
            self.state.tool = op.tool
            self.state.save()
            self.on_tool(op.tool)
        elif isinstance(op, AssertTool):
            if self.state.tool != op.expected:
                raise JobError(f"{op.text} (milde T{self.state.tool} var)", src)
        else:
            raise JobError(f"bilinmeyen islem {op!r}", src)

    def _probe(self, op: Probe) -> None:
        self._sync()
        self.g.last_probe = None
        for line in render_op(op):
            if not line.startswith("("):
                self._send(line, op.src)
        try:
            self._sync()
        except (GrblError, JobError) as e:
            raise JobError("prob temas etmedi: milde takim yok ya da sensor arizali "
                           f"({e})", op.src) from e
        pr = self.g.last_probe
        if pr is None:
            raise JobError("prob sonucu gelmedi", op.src)
        if op.purpose == "check_empty":
            if pr.success:
                self._retract()
                raise JobError("milde takim var (bos olmaliydi)", op.src)
            return
        if not pr.success:
            raise JobError("prob temas etmedi", op.src)
        self.last_touch = pr.pos["Z"]

    def _length_check(self, op: LengthCheck) -> None:
        ref = self.state.ref_touch.get(str(op.tool))
        if ref is None or self.last_touch is None:
            self.on_message("warn", f"T{op.tool} icin referans olcum yok, boy kontrolu atlandi")
            return
        diff = abs(self.last_touch - ref)
        if diff > op.tolerance:
            self._retract()
            raise JobError(f"T{op.tool} boyu {diff:.3f} mm degismis (sinir "
                           f"{op.tolerance} mm): frezi kontrol edin", op.src)
        self.on_message("info", f"T{op.tool} boy kontrolu tamam, fark {diff:.3f} mm")
