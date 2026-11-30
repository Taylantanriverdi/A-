"""Sahte grblHAL: donanim yokken gondericiyi ve arayuzu test etmek icin.

Gercek kart gibi 'ok'/'error'/'ALARM' cevaplari, durum raporu (<...>) ve
prob sonucu ([PRB:...]) uretir. Hareketler aninda tamamlanir.
"""
from __future__ import annotations

import threading
import time

from .config import AXES, MachineConfig
from .transport import Transport
from .translator import parse_words

SUPPORTED_G = {0, 1, 4, 17, 21, 38.2, 38.3, 40, 49, 53, 54, 80, 90, 91, 92, 94}
SUPPORTED_M = {0, 2, 3, 5, 7, 9, 30, 61, 64, 65, 66}


class FakeGrbl(Transport):
    def __init__(self, cfg: MachineConfig, rx_buffer: int = 1024, line_delay: float = 0.0):
        self.cfg = cfg
        self.line_delay = line_delay
        self.overflow = False
        self._closed = False
        self.rx_buffer = rx_buffer
        self.out = bytearray()
        self.cv = threading.Condition()
        self.inbuf = b""
        self.log: list[str] = []
        self.probe_touch_z = cfg.mach("Z", cfg.simulation.get("probe_touch_z", -7.0))
        self.air_ok = True
        self.tool_in_spindle = None  # None: M61'e gore; True/False: zorla
        self.max_inflight = 0
        self._reset_state()
        self._emit("GrblHAL 1.1f ['$' or '$HELP' for help]")
        self._worker = threading.Thread(target=self._work, daemon=True)
        self._worker.start()

    def _work(self):
        while not self._closed:
            with self.cv:
                while b"\n" not in self.inbuf and not self._closed:
                    self.cv.wait(0.1)
                if self._closed:
                    return
                raw, self.inbuf = self.inbuf.split(b"\n", 1)
            if self.line_delay:
                time.sleep(self.line_delay)
            self._line(raw.decode().strip())

    def close(self) -> None:
        self._closed = True

    def _reset_state(self):
        self.state = "Idle"
        self.m = {a: self.cfg.mach(a, self.cfg.positions["g28"][a]) for a in AXES}
        self.g54 = {a: self.cfg.positions["g54"][a] + self.cfg.machine_offset[a] for a in AXES}
        self.g92 = {a: 0.0 for a in AXES}
        self.absolute = True
        self.motion = 0
        self.tool = 0
        self.outputs = set()
        self.alarm = None

    # --------------------------------------------------------- Transport
    def write(self, data: bytes) -> None:
        if not any(c in data for c in b"?!~\x18"):
            with self.cv:
                self.inbuf += data
                self.max_inflight = max(self.max_inflight, len(self.inbuf))
                if len(self.inbuf) > self.rx_buffer:
                    self.overflow = True
                self.cv.notify_all()
            return
        for b in data:
            c = bytes([b])
            if c == b"?":
                self._status()
            elif c in (b"!", b"~"):
                pass
            elif c == b"\x18":
                with self.cv:
                    self.inbuf = b""
                self._reset_state()
                self._emit("GrblHAL 1.1f ['$' or '$HELP' for help]")
            else:
                with self.cv:
                    self.inbuf += c
                    self.max_inflight = max(self.max_inflight, len(self.inbuf))
                    if len(self.inbuf) > self.rx_buffer:
                        self.overflow = True  # akis kontrolu hatasi
                    self.cv.notify_all()

    def read(self, timeout: float = 0.1) -> bytes:
        with self.cv:
            if not self.out:
                self.cv.wait_for(lambda: self.out, timeout)
            data, self.out[:] = bytes(self.out), b""
            return data

    # --------------------------------------------------------- yardimci
    def _emit(self, line: str) -> None:
        with self.cv:
            self.out += (line + "\r\n").encode()
            self.cv.notify_all()

    def _fmt(self, d: dict) -> str:
        return ",".join(f"{d[a]:.3f}" for a in AXES)

    def _status(self) -> None:
        wco = {a: self.g54[a] + self.g92[a] for a in AXES}
        st = "Alarm" if self.alarm else self.state
        self._emit(f"<{st}|MPos:{self._fmt(self.m)}|FS:0,0|WCO:{self._fmt(wco)}>")

    def _line(self, line: str) -> None:
        self.log.append(line)
        if self.alarm and not line.startswith("$"):
            self._emit("error:9")
            return
        if line.startswith("$"):
            if line == "$X":
                self.alarm = None
            elif line == "$H":
                self.m = {a: 0.0 for a in AXES}
            elif line == "$I":
                self._emit("[VER:1.1f.20250101:DENTAL]")
                self._emit(f"[OPT:VNMSL,35,{self.rx_buffer},5,0]")
            self._emit("ok")
            return
        if line.startswith("(") and line.endswith(")"):
            self._emit("ok")
            return
        try:
            self._gcode(line)
        except ValueError as e:
            self._emit(f"error:{e}")
            return
        if not self.alarm:
            self._emit("ok")

    def _gcode(self, line: str) -> None:
        words = parse_words(line.upper())
        gs = [v for L, v in words if L == "G"]
        ms = [int(v) for L, v in words if L == "M"]
        if any(g not in SUPPORTED_G for g in gs) or any(m not in SUPPORTED_M for m in ms):
            raise ValueError("20")
        w = {L: v for L, v in words}
        axes = {L: v for L, v in words if L in AXES}
        for g in gs:
            if g in (0, 1):
                self.motion = int(g)
            elif g == 90:
                self.absolute = True
            elif g == 91:
                self.absolute = False
        if 53 in gs and self.motion not in (0, 1) and not any(g in (0, 1) for g in gs):
            raise ValueError("25")
        if 61 in ms:
            self.tool = int(w.get("Q", 0))
        if 64 in ms:
            self.outputs.add(int(w["P"]))
        if 65 in ms:
            self.outputs.discard(int(w["P"]))
        if 66 in ms and not self.air_ok:
            raise ValueError("80")  # zaman asimi
        if 92 in gs:
            for a, v in axes.items():
                self.g92[a] = self.m[a] - self.g54[a] - v
            return
        probe = next((g for g in gs if g in (38.2, 38.3)), None)
        if probe is not None:
            self._probe(probe, axes)
            return
        if not axes:
            return
        for a, v in axes.items():
            if 53 in gs:
                self.m[a] = v
            elif self.absolute:
                self.m[a] = v + self.g54[a] + self.g92[a]
            else:
                self.m[a] += v

    def _probe(self, kind: float, axes: dict) -> None:
        start = self.m["Z"]
        end = start + axes["Z"] if not self.absolute else axes["Z"] + self.g54["Z"] + self.g92["Z"]
        has_tool = self.tool != 0 if self.tool_in_spindle is None else self.tool_in_spindle
        if has_tool and end <= self.probe_touch_z <= start:
            self.m["Z"] = self.probe_touch_z
            self._emit(f"[PRB:{self._fmt(self.m)}:1]")
        else:
            self.m["Z"] = end
            self._emit(f"[PRB:{self._fmt(self.m)}:0]")
            if kind == 38.2:
                self.alarm = "5"
                self._emit("ALARM:5")
