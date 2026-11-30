"""grblHAL istemcisi: cevaplari ayristirir, karakter sayma ile akis kontrolu yapar.

Karakter sayma protokolu: karta gonderilip henuz 'ok' veya 'error' almamis
satirlarin toplam uzunlugu, kartin alma tamponunu (RX) asmayacak sekilde
yeni satir gonderilir. Boylece hizli ve kayipsiz akis saglanir.
"""
from __future__ import annotations

import queue
import re
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Optional

from .transport import Transport

RT_STATUS = b"?"
RT_HOLD = b"!"
RT_RESUME = b"~"
RT_RESET = b"\x18"
RT_JOG_CANCEL = b"\x85"

STATUS_RE = re.compile(r"^<([^|>]+)(.*)>$")
PRB_RE = re.compile(r"^\[PRB:([-\d.,]+):(\d)\]$")

AXES = ("X", "Y", "Z", "A", "B")


class GrblError(Exception):
    pass


@dataclass
class Status:
    state: str = "Unknown"          # Idle, Run, Hold:0, Alarm, Door, Home, ...
    mpos: dict = field(default_factory=dict)
    wco: dict = field(default_factory=dict)
    feed: float = 0.0
    speed: float = 0.0
    pins: str = ""
    acc: Optional[str] = None       # |A: alani (S/C spindle, F flood, M mist); None = rapor yok
    feed_ov: Optional[int] = None   # |Ov: ilerleme orani (%)
    bf: Optional[tuple] = None      # |Bf: (planlayicida bos blok, rx tamponunda bos bayt)
    time: float = 0.0

    @property
    def wpos(self) -> dict:
        return {a: self.mpos[a] - self.wco.get(a, 0.0) for a in self.mpos}


def _axes(vals: str) -> dict:
    nums = [float(v) for v in vals.split(",")]
    return dict(zip(AXES, nums))


@dataclass
class Probe:
    pos: dict
    success: bool


class GrblClient:
    def __init__(self, transport: Transport, rx_buffer: int = 1024,
                 on_line: Optional[Callable[[str], None]] = None,
                 on_status: Optional[Callable[[Status], None]] = None):
        self.t = transport
        self.rx_buffer = rx_buffer
        self.on_line = on_line
        self.on_status = on_status
        self.on_sent: Optional[Callable[[str], None]] = None      # satir karta yazildi
        self.on_executed: Optional[Callable[[str], None]] = None  # kart satiri isledi ('ok')
        self.on_reset: Optional[Callable[[], None]] = None        # kart acildi / resetlendi (karsilama)
        self.on_dead: Optional[Callable[[str], None]] = None      # baglanti koptu (okuma hatasi)
        self.planner_size = 0     # planlayici blok sayisi ($I OPT ya da en buyuk Bf)
        self.resets = 0           # gonderilen reset sayisi (bekleyen komut reset ile mi bitti?)
        self._collect: Optional[list] = None  # $$ / $# / $I cevaplarini toplamak icin
        self.status = Status()
        self.last_probe: Optional[Probe] = None
        self.alarm: Optional[str] = None
        self.messages: deque[str] = deque(maxlen=200)
        self._inflight: deque[tuple[int, object, str]] = deque()  # (uzunluk, etiket, satir)
        self._acks: "queue.Queue[tuple[object, Optional[str]]]" = queue.Queue()
        self._status_evt = threading.Event()
        self._welcome = threading.Event()
        self._lock = threading.Lock()
        self._space = threading.Condition(self._lock)
        self._stop = False
        self._buf = b""
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()

    # -------------------------------------------------------------- okuma
    def _read_loop(self) -> None:
        while not self._stop:
            try:
                data = self.t.read(0.05)
            except Exception as e:  # baglanti koptu
                self.alarm = f"bağlantı koptu: {e}"
                with self._space:
                    self._space.notify_all()
                if self.on_dead and not self._stop:
                    try:
                        self.on_dead(str(e))
                    except Exception:
                        pass
                return
            if not data:
                continue
            self._buf += data
            while b"\n" in self._buf:
                raw, self._buf = self._buf.split(b"\n", 1)
                line = raw.decode("latin-1").strip()
                if line:
                    self._handle(line)

    def _handle(self, line: str) -> None:
        if self.on_line and not line.startswith("<") and line != "ok":
            self.on_line(line)
        if self._collect is not None and line != "ok" and not line.startswith(("<", "error:")):
            self._collect.append(line)
        if line == "ok" or line.startswith("error:"):
            with self._space:
                n, tag, text = self._inflight.popleft() if self._inflight else (0, None, "")
                self._space.notify_all()
            if self.on_executed and text and line == "ok":
                try:
                    self.on_executed(text)
                except Exception:
                    pass
            self._acks.put((tag, None if line == "ok" else line))
            return
        m = STATUS_RE.match(line)
        if m:
            self._parse_status(m.group(1), m.group(2))
            return
        m = PRB_RE.match(line)
        if m:
            self.last_probe = Probe(_axes(m.group(1)), m.group(2) == "1")
            return
        if line.startswith("ALARM:"):
            self.alarm = line
            with self._space:
                self._space.notify_all()
            return
        if line.lower().startswith("grbl"):
            self._welcome.set()
            if self.on_reset:
                try:
                    self.on_reset()
                except Exception:
                    pass
            return
        self.messages.append(line)

    def _parse_status(self, state: str, rest: str) -> None:
        st = Status(state=state, wco=dict(self.status.wco), time=time.time(),
                    feed_ov=self.status.feed_ov)
        for part in rest.split("|")[1:]:
            key, _, val = part.partition(":")
            if key == "MPos":
                st.mpos = _axes(val)
            elif key == "WPos":
                st.mpos = {a: v + st.wco.get(a, 0.0) for a, v in _axes(val).items()}
            elif key == "WCO":
                st.wco = _axes(val)
            elif key == "FS":
                f, _, s = val.partition(",")
                st.feed, st.speed = float(f), float(s or 0)
            elif key == "Pn":
                st.pins = val
            elif key == "A":
                st.acc = val
            elif key == "Bf":
                try:
                    a, _, b = val.partition(",")
                    st.bf = (int(a), int(b or 0))
                    self.planner_size = max(self.planner_size, st.bf[0])
                except ValueError:
                    pass
            elif key == "Ov":
                try:
                    st.feed_ov = int(float(val.split(",")[0]))
                except ValueError:
                    pass
        if not st.mpos:
            st.mpos = dict(self.status.mpos)
        if state.startswith("Alarm"):
            self.alarm = self.alarm or "ALARM"
        self.status = st
        self._status_evt.set()
        if self.on_status:
            self.on_status(st)

    # -------------------------------------------------------------- yazma
    def realtime(self, cmd: bytes) -> None:
        self.t.write(cmd)

    def send(self, line: str, tag: object = None, timeout: float = 30.0) -> None:
        """Satiri tampon yer actiginda gonderir (cevabi beklemez)."""
        data = (line.strip() + "\n").encode("ascii")
        if len(data) > self.rx_buffer:
            raise GrblError(f"satır çok uzun: {line[:40]}")
        deadline = time.time() + timeout
        with self._space:
            while sum(e[0] for e in self._inflight) + len(data) > self.rx_buffer:
                if self.alarm:
                    raise GrblError(self.alarm)
                if not self._space.wait(timeout=0.5) and time.time() > deadline:
                    raise GrblError("kart cevap vermiyor (tampon dolu)")
            self._inflight.append((len(data), tag, line.strip()))
            self.t.write(data)
        if self.on_sent:
            try:
                self.on_sent(line.strip())
            except Exception:
                pass

    def pop_ack(self, timeout: float = 0.0):
        """Gelen bir cevabi (etiket, hata|None) dondurur; yoksa None."""
        try:
            return self._acks.get(timeout=timeout)
        except queue.Empty:
            return None

    @property
    def pending(self) -> int:
        return len(self._inflight)

    def wait_acks(self, timeout: float = 600.0, on_ack=None, ignore_alarm: bool = False) -> None:
        """Gonderilen tum satirlarin cevabini bekler."""
        deadline = time.time() + timeout
        while self.pending or not self._acks.empty():
            ack = self.pop_ack(0.1)
            if ack is not None:
                if on_ack:
                    on_ack(*ack)
                elif ack[1]:
                    raise GrblError(ack[1])
            # ignore_alarm: yalniz durum raporundan gelen genel 'ALARM' yok sayilir; kartin bu komut
            # sirasinda bildirdigi 'ALARM:n' (orn. HOME basarisiz) ve baglanti kopmasi yine hatadir
            if self.alarm and (not ignore_alarm or self.alarm != "ALARM"):
                raise GrblError(self.alarm)
            if time.time() > deadline:
                raise GrblError("cevap zaman aşımı")

    def query_status(self, timeout: float = 1.0) -> Status:
        self._status_evt.clear()
        self.realtime(RT_STATUS)
        if not self._status_evt.wait(timeout):
            raise GrblError("durum raporu gelmedi")
        return self.status

    def wait_idle(self, timeout: float = 600.0, poll: float = 0.1) -> Status:
        """Hareket tamamen bitene kadar bekler (tum cevaplar + Idle)."""
        self.wait_acks(timeout)
        deadline = time.time() + timeout
        while True:
            st = self.query_status()
            if st.state == "Idle":
                return st
            if self.alarm or st.state.startswith("Alarm"):
                raise GrblError(self.alarm or st.state)
            if time.time() > deadline:
                raise GrblError(f"Idle beklenirken zaman aşımı ({st.state})")
            time.sleep(poll)

    def command(self, line: str, timeout: float = 30.0) -> None:
        """Tek komut gonder ve cevabini bekle (hata varsa istisna). '$' komutlari ($X, $H, $$ ...)
        alarm durumunda da calisir: arada gelen 'Alarm' durum raporu onlari hata saydirmaz."""
        dollar = line.strip().startswith("$")
        if dollar:
            self.alarm = None
        self.send(line)
        self.wait_acks(timeout, ignore_alarm=dollar)

    def query_lines(self, line: str, timeout: float = 5.0) -> list[str]:
        """Komut gonderir ve 'ok'a kadar gelen bilgi satirlarini dondurur ($$, $#, $I)."""
        self._collect = []
        try:
            self.command(line, timeout)
            return list(self._collect)
        finally:
            self._collect = None

    def wait_welcome(self, timeout: float = 3.0) -> bool:
        return self._welcome.wait(timeout)

    def reset(self) -> None:
        with self._space:
            self._inflight.clear()
            self._space.notify_all()
        while not self._acks.empty():
            self._acks.get_nowait()
        self.alarm = None
        self.resets += 1
        self._welcome.clear()
        self.realtime(RT_RESET)

    def close(self) -> None:
        self._stop = True
        self._reader.join(timeout=1)
        self.t.close()
