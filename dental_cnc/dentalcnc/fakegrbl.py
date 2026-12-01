"""Sahte grblHAL: donanim yokken gondericiyi ve arayuzu test etmek icin.

Gercek kart gibi 'ok'/'error'/'ALARM' cevaplari, durum raporu (<...>) ve
prob sonucu ([PRB:...]) uretir. time_scale=0 ise hareketler aninda biter;
time_scale>0 ise her hareket (ivmesiz) gercek suresinin 1/time_scale'i kadar
surer ve durum raporu ara konumu gosterir (1 = gercek zaman).
"""
from __future__ import annotations

import math
import threading
import time

from .config import AXES, MachineConfig
from .transport import Transport
from .translator import parse_words

SUPPORTED_G = {0, 1, 4, 10, 17, 20, 21, 38.2, 38.3, 40, 49, 53, 54, 80, 90, 91, 92, 94}
SUPPORTED_M = {0, 2, 3, 4, 5, 7, 8, 9, 30, 61, 62, 63, 64, 65, 66}


class FakeGrbl(Transport):
    def __init__(self, cfg: MachineConfig, rx_buffer: int = 1024, line_delay: float = 0.0,
                 time_scale: float = 0.0):
        self.cfg = cfg
        self.line_delay = line_delay
        self.time_scale = time_scale
        self._anim = None          # (baslangic, hedef, t0, sure)
        self.feed_ov = 100         # ilerleme orani (%)
        self._anim_cancel = False
        self._hold_pos = None
        self._vend = 0.0
        self.overflow = False
        self._closed = False
        self.rx_buffer = rx_buffer
        self.out = bytearray()
        self.cv = threading.Condition()
        self.inbuf = b""
        self.log: list[str] = []
        self.probe_touch_z = cfg.mach("Z", cfg.simulation.get("probe_touch_z", -7.0))
        self.air_ok = True
        self.frozen = False        # True: kart hic cevap vermez (sessiz baglanti kopmasi)
        # test icin disk modeli: {"pivot": (x, y, z) is koord., "h": ust yuz is Z} -> prob diske degir
        self.disc = None
        self.tool_in_spindle = None  # None: M61'e gore; True/False: zorla
        self.max_inflight = 0
        self.settings = self._default_settings()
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
            while self.state.startswith("Hold") and not self._closed and not self._anim_cancel:
                time.sleep(0.01)
            if self.line_delay:
                time.sleep(self.line_delay)
            line = raw.decode().strip()
            before = dict(self.m)
            self._line(line)
            if self.time_scale > 0 and not self.alarm:
                self._animate(before, line)

    # ---------------------------------------------------- gercek zaman
    def _duration(self, before: dict, line: str) -> float:
        words = parse_words(line.upper())
        if line.startswith("$") or line.startswith("("):
            return 0.0
        gs = [v for L, v in words if L == "G"]
        if 4 in gs:
            return next((v for L, v in words if L == "P"), 0.0)
        d = {a: self.m[a] - before[a] for a in AXES}
        if not any(abs(v) > 1e-9 for v in d.values()):
            return 0.0
        rate = {a: max(self.cfg.axes[a]["max_rate"], 1e-6) for a in AXES}
        axis_t = max(abs(d[a]) / rate[a] for a in AXES) * 60.0
        probe = any(g in (38.2, 38.3) for g in gs)
        if self.motion == 0 and not probe:
            return axis_t
        dist = math.sqrt(sum(v * v for v in d.values()))
        return max(dist / max(self.feed, 1e-6) * 60.0, axis_t)

    def _animate(self, before: dict, line: str) -> None:
        dur = self._duration(before, line) / self.time_scale
        if self.motion != 0 and not line.upper().startswith("G4"):
            dur *= 100.0 / max(self.feed_ov, 1)
        if dur <= 0:
            return
        self._anim_cancel = False
        now = time.monotonic()
        # Sanal saat: hareket bir oncekinin bittigi anda baslar (gercek kartin
        # planlayicisi gibi). Uyku/isleme gecikmeleri birikmez, satirlar arasinda
        # durma olmaz; geride kalinirsa yetisilir.
        start = self._vend if self._vend and 0 <= now - self._vend < 0.25 else now
        self._anim = (before, dict(self.m), start, dur)
        held = 0.0
        while not self._closed and not self._anim_cancel:
            now = time.monotonic()
            if self.state.startswith("Hold"):
                h0 = now
                self._hold_pos = self._live_pos()
                while self.state.startswith("Hold") and not self._closed and not self._anim_cancel:
                    time.sleep(0.02)
                held += time.monotonic() - h0
                self._hold_pos = None
                self._anim = (before, self._anim[1], start + held, dur)
                continue
            left = start + held + dur - now
            if left <= 0:
                break
            time.sleep(min(0.005, left))
        self._vend = start + held + dur
        self._anim = None

    def _home(self) -> None:
        """HOME: once Z, sonra X Y, sonra A B anahtarlara gider (time_scale>0 ise sureli)."""
        target = {a: self.cfg.mach(a, 0.0) for a in AXES}
        groups = (("Z",), ("X", "Y"), ("A", "B"))
        self.state = "Home"
        for grp in groups:
            before = dict(self.m)
            for a in grp:
                self.m[a] = target[a]
            if self.time_scale > 0:
                d = max(abs(self.m[a] - before[a]) for a in grp)
                dur = d / 1500.0 * 60.0 / self.time_scale      # arama hizi ~1500 mm/dk
                if dur > 0:
                    self._anim_cancel = False
                    t0 = time.monotonic()
                    self._anim = (before, dict(self.m), t0, dur)
                    while time.monotonic() - t0 < dur and not self._anim_cancel and not self._closed:
                        time.sleep(0.01)
                    self._anim = None
                    if self._anim_cancel:
                        self.alarm = "6"           # home iptal edildi
                        self._emit("ALARM:6")
                        return
        self.state = "Idle"

    def _live_pos(self) -> dict:
        if self._hold_pos is not None:
            return self._hold_pos
        an = self._anim
        if not an:
            return self.m
        a0, a1, t0, dur = an
        k = min(1.0, max(0.0, (time.monotonic() - t0) / dur)) if dur > 0 else 1.0
        return {a: a0[a] + (a1[a] - a0[a]) * k for a in AXES}

    def close(self) -> None:
        self._closed = True

    def _reset_state(self):
        """Guc verildigindeki durum (konum g28'de, ofsetler kayitli degerler)."""
        self.m = {a: self.cfg.mach(a, self.cfg.positions["g28"][a]) for a in AXES}
        self.g54 = {a: self.cfg.positions["g54"][a] + self.cfg.machine_offset[a] for a in AXES}
        self.g92 = {a: 0.0 for a in AXES}
        self.tool = 0
        self.outputs = set()
        self._soft_reset_state()
        self.alarm = None

    def _soft_reset_state(self):
        """Soft reset (0x18): gercek kart gibi konum, G54/G92, takim ve aux cikislar KORUNUR;
        modal durum, spindle ve sogutma sifirlanir."""
        self.state = "Idle"
        self.absolute = True
        self.motion = 0
        self.spindle_on = False
        self.spindle_speed = 0.0
        self.feed = 0.0
        self.coolant = set()
        self.last_prb = {a: 0.0 for a in AXES}
        self.prb_ok = False

    def _default_settings(self) -> dict:
        from .grbl_settings import grbl_settings
        out = {}
        for line in grbl_settings(self.cfg):
            line = line.split(";", 1)[0].strip()
            if line.startswith("$") and "=" in line:
                k, v = line[1:].split("=", 1)
                out[int(k)] = v.strip()
        return out

    # --------------------------------------------------------- Transport
    def write(self, data: bytes) -> None:
        if self.frozen:
            return
        if not any(c in data for c in b"?!~\x18") and not any(b >= 0x80 for b in data):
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
            elif c == b"!":
                if not self.alarm and (self._anim is not None or b"\n" in self.inbuf):
                    self.state = "Hold:0"
            elif c == b"~":
                if self.state.startswith("Hold"):
                    self.state = "Idle"
            elif c in (b"\x90", b"\x91", b"\x92", b"\x93", b"\x94"):
                step = {b"\x90": 0, b"\x91": 10, b"\x92": -10, b"\x93": 1, b"\x94": -1}[c]
                self.feed_ov = 100 if step == 0 else max(10, min(200, self.feed_ov + step))
            elif c == b"\x85":
                pass  # jog iptal: hareketler aninda bittigi icin bir sey yapma
            elif c == b"\x18":
                moving = self._anim is not None and not self.state.startswith("Hold")
                self._anim_cancel = True
                with self.cv:
                    self.inbuf = b""
                self._hold_pos = None
                self._soft_reset_state()
                self._emit("GrblHAL 1.1f ['$' or '$HELP' for help]")
                if moving:  # hareket sirasinda reset: konum kaybi alarmi (grblHAL ALARM:3)
                    self.alarm = "3"
                    self._emit("ALARM:3")
            else:
                with self.cv:
                    self.inbuf += c
                    self.max_inflight = max(self.max_inflight, len(self.inbuf))
                    if len(self.inbuf) > self.rx_buffer:
                        self.overflow = True  # akis kontrolu hatasi
                    self.cv.notify_all()

    PLANNER = 35          # Bf icin planlayici boyutu (sahte kart satiri 'ok'dan sonra isler: derinlik 1)

    def read(self, timeout: float = 0.1) -> bytes:
        if self._closed:                    # USB cekildi: gercek seri port gibi hata verir
            raise OSError("cihaz baglantisi kesildi")
        if self.frozen:                     # ag kablosu koptu: TCP gibi sessizce susar
            time.sleep(timeout)
            return b""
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
        if st == "Idle" and self.time_scale > 0 and (self._anim or b"\n" in self.inbuf):
            st = "Run"
        spd = self.spindle_speed if self.spindle_on else 0
        acc = ("S" if self.spindle_on else "") + ("F" if 8 in self.coolant else "") + \
              ("M" if 7 in self.coolant else "")
        free = self.PLANNER - (1 if self._anim is not None else 0)
        extra = (f"|Bf:{free},{max(0, self.rx_buffer - len(self.inbuf))}" + (f"|A:{acc}" if acc else "")
                 + f"|Ov:{self.feed_ov},100,100")
        self._emit(f"<{st}|MPos:{self._fmt(self._live_pos())}|FS:{self.feed:.0f},{spd:.0f}"
                   f"|WCO:{self._fmt(wco)}{extra}>")

    def _line(self, line: str) -> None:
        self.log.append(line)
        if self.alarm and not line.startswith("$"):
            self._emit("error:9")
            return
        if line.startswith("$"):
            self._dollar(line)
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

    def _dollar(self, line: str) -> None:
        up = line.upper()
        if up.startswith("$J="):
            if self.alarm:
                self._emit("error:8")
                return
            saved = (dict(self.m), self.absolute, self.motion)
            try:
                self._jog(up[3:])
            except ValueError as e:
                self.m, self.absolute, self.motion = saved
                self._emit(f"error:{e}")
                return
            self.absolute, self.motion = saved[1], saved[2]
            self._emit("ok")
            return
        if up == "$X":
            self.alarm = None
        elif up == "$H":
            self.alarm = None
            self._home()
        elif up == "$I":
            self._emit("[VER:1.1f.20250101:DENTAL]")
            self._emit(f"[OPT:VNMSL,{self.PLANNER},{self.rx_buffer},5,0]")
        elif up == "$$":
            for k in sorted(self.settings):
                self._emit(f"${k}={self.settings[k]}")
        elif up == "$#":
            self._emit(f"[G54:{self._fmt(self.g54)}]")
            self._emit(f"[G92:{self._fmt(self.g92)}]")
            self._emit(f"[PRB:{self._fmt(self.last_prb)}:{1 if self.prb_ok else 0}]")
        elif "=" in up and up[1:].split("=")[0].isdigit():
            k, v = up[1:].split("=", 1)
            self.settings[int(k)] = v.strip()
        elif up not in ("$", "$G", "$N", "$SLP", "$RST=#", "$RST=$", "$RST=*"):
            self._emit("error:3")
            return
        self._emit("ok")

    def _jog(self, body: str) -> None:
        words = parse_words(body)
        gs = [v for L, v in words if L == "G"]
        axes = {L: v for L, v in words if L in AXES}
        if not any(L == "F" for L, _ in words):
            raise ValueError("22")
        rel = 91 in gs
        g53 = 53 in gs
        for a, v in axes.items():
            if rel:
                tgt = self.m[a] + v
            elif g53:
                tgt = v
            else:
                tgt = v + self.g54[a] + self.g92[a]
            lo = self.cfg.mach(a, self.cfg.axes[a]["min"])
            hi = self.cfg.mach(a, self.cfg.axes[a]["max"])
            if not lo - 1e-6 <= tgt <= hi + 1e-6:
                raise ValueError("15")  # jog hedefi strok disinda
            self.m[a] = tgt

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
        if "F" in w:
            self.feed = w["F"]
        if "S" in w:
            self.spindle_speed = w["S"]
        if 3 in ms or 4 in ms:
            self.spindle_on = True
        if 5 in ms:
            self.spindle_on = False
        if 7 in ms or 8 in ms:
            self.coolant.add(7 if 7 in ms else 8)
        if 9 in ms:
            self.coolant.clear()
        if 10 in gs:
            L = int(w.get("L", 0))
            if int(w.get("P", 1)) != 1 or L not in (2, 20):
                raise ValueError("3")
            for a, v in axes.items():
                self.g54[a] = v if L == 2 else self.m[a] - self.g92[a] - v
            return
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

    def _disc_contact_z(self) -> float | None:
        """Disk modeli: takim ucunun XY'sinde donmus ust yuzun makine Z'si (iso: p = P + Rx(A)Ry(B)(q-P))."""
        import math
        if not self.disc:
            return None
        w = {k: self.m[k] - self.g54[k] - self.g92[k] for k in self.m}
        if math.hypot(w["X"], w["Y"]) > 49.0:          # disk disinda (sensor vb.)
            return None
        a, b = math.radians(w["A"]), math.radians(w["B"])
        nx, ny, nz = math.sin(b), -math.sin(a) * math.cos(b), math.cos(a) * math.cos(b)
        if abs(nz) <= 0.05:
            return None
        px, py, pz = self.disc["pivot"]
        h = self.disc["h"] if nz > 0 else self.disc["h"] - self.disc.get("T", 18.0)   # cevrilmis: alt yuz ustte
        z = (nx * px + ny * py + nz * pz + h - pz - nx * w["X"] - ny * w["Y"]) / nz
        return z + self.g54["Z"] + self.g92["Z"]

    def _probe(self, kind: float, axes: dict) -> None:
        start = self.m["Z"]
        end = start + axes["Z"] if not self.absolute else axes["Z"] + self.g54["Z"] + self.g92["Z"]
        has_tool = self.tool != 0 if self.tool_in_spindle is None else self.tool_in_spindle
        dz = self._disc_contact_z()
        if has_tool and dz is not None and end <= dz <= start:
            self.m["Z"] = dz
            self.prb_ok = True
        elif has_tool and end <= self.probe_touch_z <= start:
            self.m["Z"] = self.probe_touch_z
            self.prb_ok = True
        else:
            self.m["Z"] = end
            self.prb_ok = False
        self.last_prb = dict(self.m)
        self._emit(f"[PRB:{self._fmt(self.m)}:{1 if self.prb_ok else 0}]")
        if not self.prb_ok:
            if kind == 38.2:
                self.alarm = "5"
                self._emit("ALARM:5")
