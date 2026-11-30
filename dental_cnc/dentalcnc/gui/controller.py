"""Makine denetleyicisi: grblHAL baglantisi ile Qt arayuzu arasindaki kopru.

- Kartla konusan butun (cevap bekleyen) islemler tek bir is parcacigindan
  (MachineWorker) sirayla yurutulur: komut, homing, is, takim degisimi.
  Boylece 'ok' cevaplari karismaz ve arayuz hic donmaz.
- Gercek zamanli komutlar (durum '?', feed hold '!', devam '~', reset, jog iptal)
  kuyruga girmeden dogrudan gonderilir.
- Okuma is parcacigindan gelen satir ve durum bilgileri Qt sinyalleriyle
  ana is parcacigina tasinir.
"""
from __future__ import annotations

import queue
import threading
import time
import traceback
from pathlib import Path
from typing import Callable, Iterable, Optional

from PySide6.QtCore import QObject, QThread, QTimer, Signal

from ..config import AXES, MachineConfig
from ..grbl import (RT_HOLD, RT_JOG_CANCEL, RT_RESET, RT_RESUME, RT_STATUS, GrblClient,
                    GrblError, Status)
from ..ops import Op
from ..sender import JobAborted, JobError, JobRunner, MachineState
from ..translator import TranslationError, Translator

DEFAULT_STATE = Path(__file__).resolve().parent.parent.parent / "state.json"


class MachineWorker(QThread):
    """Kuyruktaki islemleri sirayla calistiran tek is parcacigi."""

    task_started = Signal(str)
    task_finished = Signal(str, bool, str)  # ad, basarili mi, hata mesaji

    def __init__(self, parent=None):
        super().__init__(parent)
        self._q: "queue.Queue[Optional[tuple[str, Callable]]]" = queue.Queue()
        self.busy = False

    def submit(self, name: str, fn: Callable[[], None]) -> None:
        self._q.put((name, fn))

    def stop(self) -> None:
        self._q.put(None)

    def run(self) -> None:
        while True:
            item = self._q.get()
            if item is None:
                return
            name, fn = item
            self.busy = True
            self.task_started.emit(name)
            ok, err = True, ""
            try:
                fn()
            except (GrblError, JobError, TranslationError, OSError, ConnectionError) as e:
                ok, err = False, str(e)
            except Exception as e:  # beklenmeyen hata: arayuz cokmesin
                ok, err = False, f"{type(e).__name__}: {e}\n{traceback.format_exc()}"
            finally:
                self.busy = False
            self.task_finished.emit(name, ok, err)

    @property
    def queued(self) -> int:
        return self._q.qsize()


class MachineController(QObject):
    connected_changed = Signal(bool, str)
    status_changed = Signal(object)        # Status
    line_received = Signal(str)            # karttan gelen satir
    log = Signal(str, str)                 # seviye, metin
    busy_changed = Signal(bool, str)       # mesgul mu, gorev adi
    task_failed = Signal(str, str)         # gorev adi, hata
    job_progress = Signal(int)             # kaynak satir
    job_finished = Signal(bool, str)       # basarili, mesaj
    tool_changed = Signal(int)
    pause_requested = Signal(str, int)     # metin, kod (ana is parcacigina)
    settings_read = Signal(list)           # $$ satirlari
    offsets_read = Signal(dict)            # {"G54": {...}, "G92": {...}}

    def __init__(self, cfg: MachineConfig, state_path: Path | str = DEFAULT_STATE, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.state = MachineState.load(Path(state_path))
        self.grbl: Optional[GrblClient] = None
        self.transport = None
        self.demo_speed = 0.0
        self.conn_desc = ""
        from .live import LiveState
        self.live = LiveState(cfg)
        self.homed = False             # bu baglantida basarili HOME yapildi mi
        self.last_job_line = 0         # son isin ulastigi kaynak satir (devam icin)
        self._cut_t: float | None = None
        self._cut_saved = 0.0
        self.live.set_tool(self.state.tool)
        self.status = Status()
        self.runner: Optional[JobRunner] = None
        self.job_active = False
        self._pause_answer: Optional[bool] = None
        self._pause_evt = threading.Event()
        self.pause_handler: Optional[Callable[[str, int], bool]] = None  # testler icin
        self.tool_changed.connect(self.live.set_tool)
        self.log.connect(self.live.message)
        self.job_progress.connect(self.live.set_line)

        self.worker = MachineWorker(self)
        self.worker.task_started.connect(lambda n: self.busy_changed.emit(True, n))
        self.worker.task_finished.connect(self._on_task_finished)
        self.worker.start()

        self.poll = QTimer(self)
        self.poll.setInterval(50)  # 20 Hz durum sorgusu (DRO ve canli 3B akici olsun)
        self.poll.timeout.connect(self._poll)

    # ------------------------------------------------------------- baglanti
    @property
    def is_connected(self) -> bool:
        return self.grbl is not None

    def connect_board(self, kind: str, target: str = "", baud: int = 115200) -> None:
        """kind: 'fake' | 'serial' | 'tcp'."""
        if self.is_connected:
            self.disconnect_board()

        def task():
            from ..transport import SerialTransport, TcpTransport
            if kind == "fake":
                from ..fakegrbl import FakeGrbl
                t = FakeGrbl(self.cfg, time_scale=self.demo_speed)
                desc = "Sahte kart (demo)"
            elif kind == "tcp":
                host, _, port = target.partition(":")
                t = TcpTransport(host.strip(), int(port or 23))
                desc = f"Ethernet {host}:{port or 23}"
            else:
                t = SerialTransport(target, baud)
                desc = f"USB {target} @ {baud}"
            g = GrblClient(t, on_line=self.line_received.emit, on_status=self._on_status)
            if not g.wait_welcome(2.5):
                g.reset()
                g.wait_welcome(2.5)
            try:
                info = g.query_lines("$I", timeout=3)
                for line in info:
                    if line.startswith("[OPT:"):
                        parts = line[5:-1].split(",")
                        if len(parts) >= 3 and parts[2].isdigit():
                            g.rx_buffer = max(128, int(parts[2]) - 8)
            except GrblError:
                pass  # alarmdaysa $I yine calisir; olmazsa varsayilan tampon
            g.on_sent = self.live.on_sent
            g.on_executed = self.live.on_executed
            self.transport, self.grbl, self.conn_desc = t, g, desc
            if kind == "fake":
                g.command(f"M61 Q{self.state.tool}")
            self.homed = False
            self.live.set_connected(desc)
            self.live.set_tool(self.state.tool)
            self.connected_changed.emit(True, desc)

        self.worker.submit("Bağlanılıyor", task)

    def set_demo_speed(self, speed: float) -> None:
        """Sahte kartin hareket hizi (0 = aninda, 1 = gercek zaman)."""
        self.demo_speed = float(speed)
        t = self.transport
        if t is not None and hasattr(t, "time_scale"):
            t.time_scale = self.demo_speed

    def disconnect_board(self) -> None:
        g = self.grbl
        self.grbl = None
        self.poll.stop()
        if g:
            try:
                g.close()
            except Exception:
                pass
        if self.transport and hasattr(self.transport, "close"):
            try:
                self.transport.close()
            except Exception:
                pass
        self.transport = None
        self.live.set_connected("")
        self.connected_changed.emit(False, "")

    def shutdown(self) -> None:
        self.abort_job()
        self.disconnect_board()
        self.worker.stop()
        self.worker.wait(3000)

    # -------------------------------------------------------------- durum
    def _on_status(self, st: Status) -> None:  # okuma is parcacigi
        self.status = st
        self.live.set_status(st)
        if st.state.startswith("Alarm"):
            self.homed = False
        self._count_cut_time(st)
        self.status_changed.emit(st)

    def _count_cut_time(self, st: Status) -> None:
        """Spindle donerken calisma suresini takima (frez omru) ve spindle saatine ekler."""
        now = st.time or time.time()
        spinning = self.live.snapshot()["rpm"] > 0
        if self._cut_t is not None and spinning:
            dt = min(max(now - self._cut_t, 0.0), 1.0)
            self.state.spindle_s += dt
            if st.state.startswith("Run"):
                self.state.add_cut_time(self.state.tool, dt)
            if now - self._cut_saved > 30:
                self._cut_saved = now
                try:
                    self.state.save()
                except OSError:
                    pass
        self._cut_t = now if spinning else None

    def _poll(self) -> None:
        g = self.grbl
        if g is not None:
            try:
                g.realtime(RT_STATUS)
            except Exception as e:
                self.log.emit("error", f"Bağlantı hatası: {e}")
                self.disconnect_board()

    def _on_task_finished(self, name: str, ok: bool, err: str) -> None:
        if name == "Bağlanılıyor":
            if ok:
                self.poll.start()
            else:
                self.live.set_connected("")
                self.connected_changed.emit(False, "")
        if not ok:
            self.task_failed.emit(name, err)
            self.log.emit("error", f"{name}: {err}")
        self.busy_changed.emit(self.worker.busy or self.worker.queued > 0, "")

    # ---------------------------------------------------------- komutlar
    def _require(self) -> GrblClient:
        if self.grbl is None:
            raise GrblError("kart bağlı değil")
        return self.grbl

    def command(self, line: str, name: str | None = None) -> None:
        def task():
            self._require().command(line, timeout=120)
        self.worker.submit(name or line, task)

    def commands(self, lines: Iterable[str], name: str) -> None:
        lines = list(lines)

        def task():
            g = self._require()
            for line in lines:
                g.command(line, timeout=120)
        self.worker.submit(name, task)

    def realtime(self, cmd: bytes) -> None:
        if self.grbl is not None:
            self.grbl.realtime(cmd)

    def home(self) -> None:
        def task():
            g = self._require()
            g.alarm = None
            self.homed = False
            g.command("$H", timeout=300)
            self.homed = True
        self.worker.submit("Homing (tüm eksenler)", task)

    def unlock(self) -> None:
        def task():
            g = self._require()
            g.alarm = None
            g.command("$X")
        self.worker.submit("Kilit aç ($X)", task)

    def soft_reset(self) -> None:
        if self.runner:
            self.runner.abort()
        if self.grbl is not None:
            self.grbl.reset()
            self.homed = False
            self.log.emit("warn", "Soft reset gönderildi")

    def feed_hold(self) -> None:
        self.realtime(RT_HOLD)

    def resume(self) -> None:
        self.realtime(RT_RESUME)

    def jog(self, axis: str, distance: float, feed: float) -> None:
        if self.job_active or self.grbl is None:
            return
        self.command(f"$J=G91 G21 {axis}{distance:.4f} F{feed:.0f}", f"Jog {axis}")

    def jog_continuous(self, axis: str, direction: int, feed: float) -> None:
        """Yazilim limitine kadar jog; birakinca jog_cancel cagrilir."""
        if self.job_active or self.grbl is None or not self.status.mpos:
            return
        lim = self.cfg.axes[axis]
        lo, hi = self.cfg.mach(axis, lim["min"]), self.cfg.mach(axis, lim["max"])
        cur = self.status.mpos.get(axis, 0.0)
        target = (hi if direction > 0 else lo) - 0.05 * direction
        dist = target - cur
        if dist * direction <= 0:
            return
        self.command(f"$J=G91 G21 {axis}{dist:.4f} F{feed:.0f}", f"Jog {axis}")

    def jog_cancel(self) -> None:
        self.realtime(RT_JOG_CANCEL)

    def read_settings(self) -> None:
        def task():
            self.settings_read.emit(self._require().query_lines("$$"))
        self.worker.submit("Ayarlar okunuyor ($$)", task)

    def read_offsets(self) -> None:
        def task():
            out = {}
            for line in self._require().query_lines("$#"):
                if line.startswith("[") and ":" in line:
                    key, _, vals = line[1:-1].partition(":")
                    nums = vals.split(":")[0].split(",")
                    try:
                        out[key] = dict(zip(AXES, (float(v) for v in nums)))
                    except ValueError:
                        pass
            self.offsets_read.emit(out)
        self.worker.submit("Koordinat sistemleri okunuyor ($#)", task)

    # -------------------------------------------------------- islem akisi
    def _make_runner(self, on_progress=None) -> JobRunner:
        return JobRunner(self._require(), self.cfg, self.state,
                         on_message=lambda lvl, t: self.log.emit(lvl, t),
                         on_pause=self._ask_pause,
                         on_progress=on_progress or (lambda line: None),
                         on_tool=self.tool_changed.emit)

    def run_ops(self, name: str, make_ops: Callable[[], Iterable[Op]]) -> None:
        """Kisa islem akisini (takim degisimi, olcum, guvenli hareket) calistir."""
        def task():
            runner = self._make_runner()
            self.runner = runner
            tool_before = self.state.tool
            try:
                runner.run(make_ops())
            finally:
                self.runner = None
                if self.state.tool != tool_before:
                    self.tool_changed.emit(self.state.tool)
        self.worker.submit(name, task)

    def run_lines(self, name: str, lines: list[str]) -> None:
        """Eding lehcesindeki satirlari (orn. 'T2 M6', 'GOSUB Z_SAFE') cevirip calistir."""
        self.run_ops(name, lambda: Translator(self.cfg, start_tool=self.state.tool).translate(lines))

    def history_path(self) -> Path:
        base = Path(self.cfg.path).parent if self.cfg.path else Path.home()
        return base / "is_gecmisi.csv"

    def _log_history(self, path: Path, start_line: int, t0: float, ok: bool, msg: str,
                     tools: list) -> None:
        import csv
        hp = self.history_path()
        new = not hp.exists()
        try:
            with open(hp, "a", newline="", encoding="utf-8-sig") as fh:
                w = csv.writer(fh, delimiter=";")
                if new:
                    w.writerow(["Başlangıç", "Bitiş", "Süre (dk)", "Dosya", "Başlangıç satırı",
                                "Sonuç", "Takımlar", "Mesaj"])
                w.writerow([time.strftime("%Y-%m-%d %H:%M", time.localtime(t0)),
                            time.strftime("%Y-%m-%d %H:%M"), f"{(time.time() - t0) / 60:.1f}",
                            Path(path).name, start_line, "TAMAM" if ok else "DURDU",
                            " ".join(f"T{t}" for t in tools), msg])
        except OSError as e:
            self.log.emit("warn", f"İş geçmişi yazılamadı: {e}")

    def start_job(self, path: Path, total_lines: int, start_line: int = 1) -> None:
        self.live.set_job(Path(path).name, total_lines)
        self.last_job_line = 0

        def task():
            last = [0.0]

            def progress(line):
                now = time.monotonic()
                self.last_job_line = max(self.last_job_line, line)
                if now - last[0] > 0.1 or line >= total_lines:
                    last[0] = now
                    self.job_progress.emit(line)

            runner = self._make_runner(progress)
            self.runner = runner
            self.job_active = True
            tool_before = self.state.tool
            tools_used: list = []
            emit_tool = runner.on_tool

            def on_tool(t):
                if t and t not in tools_used:
                    tools_used.append(t)
                emit_tool(t)
            runner.on_tool = on_tool
            t0 = time.time()
            ok, msg = False, ""
            try:
                if start_line > 1:
                    from ..resume import resume_ops
                    with open(path, encoding="latin-1", newline=None) as fh:
                        lines = fh.read().splitlines()
                    runner.run(resume_ops(self.cfg, lines, start_line, self.state.tool))
                else:
                    with open(path, encoding="latin-1", newline=None) as fh:
                        runner.run(Translator(self.cfg, start_tool=self.state.tool).translate(fh))
                ok, msg = True, "İş tamamlandı"
            except JobAborted as e:
                msg = f"İş durduruldu: {e}"
            except (JobError, TranslationError, GrblError, ValueError) as e:
                msg = str(e)
            finally:
                self.runner = None
                self.job_active = False
                self._log_history(path, start_line, t0, ok, msg, tools_used)
                if self.state.tool != tool_before:
                    self.tool_changed.emit(self.state.tool)
                self.job_finished.emit(ok, msg)
        self.job_active = True
        self.worker.submit(f"İş: {Path(path).name}", task)

    def abort_job(self) -> None:
        r = self.runner
        if r is not None:
            r.abort()
            self._pause_answer = False
            self._pause_evt.set()
            if self.grbl is not None:
                self.grbl.reset()
            self.log.emit("warn", "STOP: iş iptal edildi, soft reset gönderildi")

    # ------------------------------------------------------ operator onayi
    def _ask_pause(self, text: str, code: int) -> bool:
        """Is parcacigindan cagrilir; ana is parcacigindaki diyalogu bekler."""
        if self.pause_handler is not None:
            return bool(self.pause_handler(text, code))
        self._pause_evt.clear()
        self._pause_answer = None
        self.pause_requested.emit(text, code)
        while not self._pause_evt.wait(0.2):
            if self.runner is not None and self.runner._abort.is_set():
                return False
        return bool(self._pause_answer)

    def answer_pause(self, ok: bool) -> None:
        self._pause_answer = ok
        self._pause_evt.set()

    # ------------------------------------------------------- yardimci
    def set_tool_state(self, tool: int) -> None:
        self.state.tool = tool
        self.state.save()
        self.tool_changed.emit(tool)

    def reset_ref(self) -> None:
        self.state.ref_touch.clear()
        self.state.save()
