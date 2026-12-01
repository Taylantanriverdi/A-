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
        self.gate = threading.Event()      # RESET surerken kapali: siradaki isler beklesin
        self.gate.set()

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
            self.gate.wait(10.0)           # RESET bitmeden yeni hareket baslamasin (reset onu keserdi)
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
    conn_lost = Signal(str)                # baglanti koptu (okuma is parcacigindan)
    task_done = Signal(str, bool, str)     # gorev bitti (ad, basarili, hata) - ana is parcaciginda
    calib_points = Signal(object)          # oto kalibrasyon olcumleri {ad: is Z}
    rot_points = Signal(object)            # donme merkezi olcumleri
    job_finished = Signal(bool, str)       # basarili, mesaj
    tool_changed = Signal(int)
    pause_requested = Signal(str, int)     # metin, kod (ana is parcacigina)
    settings_read = Signal(list)           # $$ satirlari
    estop_changed = Signal(bool)           # yazilim ACIL STOP kilidi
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
        self.estop = False             # yazilim ACIL STOP kilidi (kalici; MainWindow saklar)
        self.last_slot: Optional[str] = None   # son YUVAYA GIT yapilan yuva (YAKLAS icin)
        self.clean_stage = 0           # TEMIZLIK (0) -> PARK (1)
        self.op_wait_total = 0.0       # bu iste operator onayi beklenen toplam sure
        self.op_wait_since = None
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
        self.conn_lost.connect(self._on_conn_lost)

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
            info = []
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
            g.on_reset = self.live.on_reset
            g.on_dead = lambda why: self.conn_lost.emit(f"okuma hatası: {why}")
            for line in info:
                if line.startswith("[OPT:"):
                    parts = line[5:-1].split(",")
                    if len(parts) >= 2 and parts[1].isdigit():
                        g.planner_size = int(parts[1])
            self._last_status_t = time.time()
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
        self._last_status_t = time.time()
        r = self.runner
        if r is not None and st.bf and st.state.startswith(("Run", "Hold")):
            size = self.grbl.planner_size if self.grbl else 0
            r.queued_blocks = max(0, size - st.bf[0]) if size else None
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

    STATUS_TIMEOUT = 4.0       # bu kadar sure durum raporu gelmezse baglanti kopmus sayilir

    def _poll(self) -> None:
        g = self.grbl
        if g is not None:
            try:
                g.realtime(RT_STATUS)
            except Exception as e:
                self._on_conn_lost(f"yazma hatası: {e}")
                return
            # kablo / ag koptugunda TCP sessizce susar: durum raporu gelmiyorsa baglanti yok say
            if time.time() - getattr(self, "_last_status_t", time.time()) > self.STATUS_TIMEOUT:
                self._on_conn_lost(f"{self.STATUS_TIMEOUT:.0f} sn'dir karttan cevap yok")

    def _on_conn_lost(self, why: str) -> None:
        """Baglanti koptu: is durur (devam kaydi kalir), baglanti kapatilir, HOME gerekli olur."""
        g = self.grbl
        if g is None:
            return
        self.log.emit("error", f"BAĞLANTI KOPTU: {why}. İş durduruldu; kablo/ağı kontrol edip yeniden bağlanın.")
        g.alarm = f"bağlantı koptu: {why}"
        if self.runner is not None:
            self.runner.abort(f"bağlantı koptu ({why})")
            self._pause_answer = False
            self._pause_evt.set()
        with g._space:
            g._space.notify_all()
        self.homed = False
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
        self.task_done.emit(name, ok, err)        # ana is parcaciginda (arayuz zincirleri icin)

    # ---------------------------------------------------------- komutlar
    def _require(self) -> GrblClient:
        if self.grbl is None:
            raise GrblError("kart bağlı değil")
        return self.grbl

    # ------------------------------------------------------- ACIL STOP
    def _blocked(self, name: str = "") -> bool:
        """ACIL STOP kilidi varken hicbir hareket/komut gonderilmez."""
        if self.estop:
            self.log.emit("error", f"ACİL STOP basılı: '{name}' gönderilmedi. Önce kilidi kaldırın.")
            return True
        return False

    def emergency_stop(self) -> None:
        """Yazilim ACIL STOP: isi keser, karti resetler, spindle/sogutma/ufleme kapatilir; kilit kalir."""
        first = not self.estop
        self.estop = True
        self.last_slot = None
        if self.runner is not None:
            self.runner.abort("ACİL STOP ile kesildi")
        g = self.grbl
        if g is not None:
            try:
                g.realtime(RT_HOLD)
                g.reset()
            except Exception:
                pass
            self.homed = False
            threading.Thread(target=self._estop_cleanup, args=(g,), daemon=True).start()
        if first:
            self.log.emit("error", "ACİL STOP: iş kesildi, kart resetlendi. Hareketler kilitli.")
        self.estop_changed.emit(True)

    def _estop_cleanup(self, g: GrblClient) -> None:
        g.wait_welcome(2.0)
        io = self.cfg.io
        for line in ("M5", "M9", f"M65 P{io.get('out_blow', 1)}"):
            try:
                g.command(line, timeout=3)
            except Exception:
                pass  # kart alarmdaysa komut reddedilir; reset zaten spindle'i durdurur

    def release_estop(self) -> None:
        self.estop = False
        self.log.emit("warn", "ACİL STOP kilidi kaldırıldı. Makine kendiliğinden hareket etmez; "
                              "gerekirse HOME yapın.")
        self.estop_changed.emit(False)

    # ------------------------------------------------- ilerleme orani
    def feed_override(self, step: int) -> None:
        """step: +10, -10 veya 0 (=%100). grblHAL gercek zamanli komutlari 0x91/0x92/0x90."""
        cmd = {10: b"\x91", -10: b"\x92", 0: b"\x90"}[step]
        self.realtime(cmd)

    def command(self, line: str, name: str | None = None) -> None:
        if self._blocked(name or line):
            return
        self.last_slot = None

        def task():
            self._require().command(line, timeout=120)
        self.worker.submit(name or line, task)

    def commands(self, lines: Iterable[str], name: str) -> None:
        if self._blocked(name):
            return
        lines = list(lines)

        def task():
            g = self._require()
            for line in lines:
                g.command(line, timeout=120)
        self.worker.submit(name, task)

    def realtime(self, cmd: bytes) -> None:
        if self.grbl is not None:
            self.grbl.realtime(cmd)

    MOVING = ("Run", "Jog", "Home")

    @property
    def hw_estop(self) -> bool:
        """Donanim acil stop butonu basili (grblHAL ALARM:10 / Alarm:10 / pin 'E')."""
        if not self.is_connected:
            return False
        st = self.status
        g = self.grbl
        return (st.state == "Alarm:10" or "E" in (st.pins or "")
                or bool(g and g.alarm and g.alarm.strip() == "ALARM:10"))

    def is_moving(self) -> bool:
        return self.status.state.startswith(self.MOVING)

    def home(self) -> None:
        """HOME (PrimerMill: CncReset + home_all): tutuk/duraklatilmis durumdan once reset, sonra $H.
        DURDUR ile iptal edilebilir (kart ALARM:6 verir, HOME gerekli kalir)."""
        if self._blocked("HOME"):
            return
        self.last_slot = None
        self.clean_stage = 0

        def task():
            g = self._require()
            st = self.status.state
            if st.startswith(("Hold", "Door", "Run", "Jog")):
                self._stop_sequence(g, log=False)    # yavaslayarak dur + reset (surucular hazir)
                g.wait_welcome(2.0)
            g.alarm = None
            self.homed = False
            n_reset = g.resets
            g.command("$H", timeout=300)
            # reset (ACIL STOP / DURDUR / RESET) bekleyen $H'yi cevapsiz bitirir: tamamlandi sayilmaz
            if g.resets != n_reset or self.estop:
                raise GrblError("HOME iptal edildi")
            st = g.query_status(2.0)
            if st.state.startswith("Alarm"):
                raise GrblError(f"HOME tamamlanamadı ({st.state})")
            self.homed = True
            self.log.emit("ok", "HOME tamamlandı")
        self.worker.submit("Homing (tüm eksenler)", task)

    def reset_machine(self) -> None:
        """RESET (PrimerMill Btn-Reset): calisan isi/islemi keser, yavaslayarak durur, karti sifirlar,
        alarm kilidini acar ($X). Konum korunur; alarm konum kaybindan geldiyse HOME gerekli kalir.
        ACIL STOP kilidi bununla kalkmaz (KILIDI KALDIR)."""
        if self.grbl is None:
            return
        if self.runner is not None:
            self.runner.abort("RESET ile durduruldu")
            self._pause_answer = False
            self._pause_evt.set()
        self.last_slot = None
        self.clean_stage = 0
        g = self.grbl

        self.worker.gate.clear()

        def seq():
            try:
                self._stop_sequence(g, log=False)
                g.wait_welcome(2.0)
                time.sleep(0.2)
                if self.status.state.startswith("Alarm") or g.alarm:
                    g.alarm = None
                    g.command("$X", timeout=5)
                self.log.emit("ok", "RESET: kart sıfırlandı" + ("" if self.homed else " · HOME gerekli"))
            except Exception as e:
                self.log.emit("error", f"RESET sırasında hata: {e}")
            finally:
                self.worker.gate.set()
        threading.Thread(target=seq, daemon=True).start()

    def stop_motion(self) -> None:
        """DURDUR (is yokken): suren islemi (HOME, takim degisimi, park, jog...) keser."""
        if self.runner is not None:
            self.abort_job()
            return
        g = self.grbl
        if g is None:
            return
        homing = self.status.state.startswith("Home")
        self._gated(self._stop_sequence, g)
        if homing:
            self.homed = False
        self.log.emit("warn", "DURDUR: işlem durduruluyor")

    def unlock(self) -> None:
        def task():
            g = self._require()
            g.alarm = None
            g.command("$X")
        self.worker.submit("Kilit aç ($X)", task)

    def soft_reset(self) -> None:
        if self.runner:
            self.runner.abort("RESET ile durduruldu")
        if self.grbl is not None:
            self.grbl.reset()                 # hareket sirasindaysa kart ALARM verir -> homed duser
            self.log.emit("warn", "Soft reset gönderildi")

    def feed_hold(self) -> None:
        r = self.runner
        if r is not None:
            r.hold()               # gonderici de bekler (makine o an dursa bile)
        else:
            self.realtime(RT_HOLD)

    def resume(self) -> None:
        r = self.runner
        if r is not None:
            r.resume()
        else:
            self.realtime(RT_RESUME)

    # ------------------------------------------------- oto kalibrasyon (dokunmatik pin)
    CAL_R_MAX = 41.0          # disk yaricapi 49: kenar/tutucu payi (bu sinir asilmaz)
    CAL_DEPTH_MAX = 8.0       # baslangictan en fazla bu kadar asagi prob

    @staticmethod
    def calib_layout(r: float) -> list:
        """Merkez ve saat 3-6-9-12 (disk koordinati; on = +Y, saat 6)."""
        return [("merkez", 0.0, 0.0), ("saat 3", r, 0.0), ("saat 6", 0.0, r),
                ("saat 9", -r, 0.0), ("saat 12", 0.0, -r)]

    def calib_check(self, cx: float, cy: float, r: float, z_start: float) -> str:
        """Olcum baslamadan guvenlik kontrolu; bos dize = uygun."""
        if not self.is_connected:
            return "kart bağlı değil"
        if self.estop or self.hw_estop:
            return "ACİL STOP basılı"
        if not self.homed:
            return "önce HOME yapın"
        if not (5.0 <= r <= self.CAL_R_MAX):
            return f"ölçüm yarıçapı 5–{self.CAL_R_MAX:g} mm olmalı (blok sınırı aşılmaz)"
        if (cx * cx + cy * cy) ** 0.5 + r > self.CAL_R_MAX + 1e-6:
            return f"merkez disk merkezinden {(cx * cx + cy * cy) ** 0.5:.1f} mm kaçık: noktalar sınırı aşar"
        st = self.status
        if not st.mpos:
            return "konum bilinmiyor"
        wco = st.wco
        for name, dx, dy in self.calib_layout(r):
            for a, v in (("X", cx + dx), ("Y", cy + dy)):
                m = v + wco.get(a, 0.0)
                lo = self.cfg.mach(a, self.cfg.axes[a]["min"])
                hi = self.cfg.mach(a, self.cfg.axes[a]["max"])
                if not lo <= m <= hi:
                    return f"{name}: {a} makine limiti dışında ({m:.2f}, sınır {lo:.1f}…{hi:.1f})"
        zm = z_start + wco.get("Z", 0.0)
        if zm - self.CAL_DEPTH_MAX < self.cfg.mach("Z", self.cfg.axes["Z"]["min"]):
            return "Z başlangıcı çok aşağıda (Z limiti)"
        return ""

    def calibrate_probe(self, cx: float, cy: float, r: float, z_start: float,
                        f_fast: float = 60.0, f_slow: float = 15.0) -> None:
        """Pin ile 5 noktaya dokunur (merkez + saat 3-6-9-12); sonuc calib_points ile gelir.
        Her nokta: guvenli Z -> XY -> baslangic Z -> G38.2 hizli -> 0.8 yukari -> G38.2 yavas -> geri."""
        why = self.calib_check(cx, cy, r, z_start)
        if why:
            self.log.emit("error", f"Oto kalibrasyon başlamadı: {why}")
            return
        if self._blocked("Oto kalibrasyon"):
            return
        safe = self.cfg.mach("Z", self.cfg.safe_z)
        pts = self.calib_layout(r)

        def task():
            g = self._require()
            res = {}
            try:
                g.command("M5")
                g.command(f"G53 G0 Z{safe:.4f}")
                g.command("G90 G0 A0 B0")                 # disk duz
                for name, dx, dy in pts:
                    g.command(f"G90 G0 X{cx + dx:.4f} Y{cy + dy:.4f}")
                    g.command(f"G90 G0 Z{z_start:.4f}")
                    g.last_probe = None
                    g.command(f"G91 G38.2 Z-{self.CAL_DEPTH_MAX:.3f} F{f_fast:.0f}")
                    g.command("G90")
                    if not (g.last_probe and g.last_probe.success):
                        raise GrblError(f"{name}: temas olmadı (pin/blok iletkenliği, kablo)")
                    g.command("G91 G0 Z0.8")
                    g.last_probe = None
                    g.command(f"G91 G38.2 Z-1.6 F{f_slow:.0f}")
                    g.command("G90")
                    if not (g.last_probe and g.last_probe.success):
                        raise GrblError(f"{name}: hassas temas olmadı")
                    wco_z = g.query_status().wco.get("Z", 0.0)
                    res[name] = g.last_probe.pos["Z"] - wco_z
                    self.log.emit("info", f"Kalibrasyon {name}: Z {res[name]:.3f}")
                    g.command(f"G90 G0 Z{z_start:.4f}")
            finally:
                try:
                    g.command("G90")
                    g.command(f"G53 G0 Z{safe:.4f}")
                except GrblError:
                    pass
            self.calib_points.emit({"points": res, "r": r, "cx": cx, "cy": cy})
        self.worker.submit("Oto kalibrasyon (pin)", task)

    # ------------------------------------------------- A/B donme merkezi (dokunmatik pin)
    ROT_THETA_MAX = 25.0

    def rotcal_probe(self, cx: float, cy: float, z_start: float, theta: float = 20.0, d: float = 10.0,
                     f_fast: float = 80.0, f_slow: float = 15.0, thickness: float | None = None) -> None:
        """A=B=0 merkez, sonra A ve B icin +θ'da 4 egim noktasi + merkez, -θ'da merkez. Aci degisimleri
        Z en ustte ve disk disindaki park XY'sinde yapilir (disk pin altinda donmez)."""
        why = self.calib_check(cx, cy, d, z_start)
        if not why and not (5.0 <= theta <= self.ROT_THETA_MAX):
            why = f"açı 5–{self.ROT_THETA_MAX:g}° olmalı"
        if not why:
            for ax in ("A", "B"):
                for sgn in (1, -1):
                    m = sgn * theta + self.status.wco.get(ax, 0.0)
                    lo = self.cfg.mach(ax, self.cfg.axes[ax]["min"])
                    hi = self.cfg.mach(ax, self.cfg.axes[ax]["max"])
                    if not lo <= m <= hi:
                        why = f"{ax} {sgn * theta:+g}° makine limiti dışında (sınır {lo:.1f}…{hi:.1f})"
        if why:
            self.log.emit("error", f"Dönme merkezi ölçümü başlamadı: {why}")
            return
        if self._blocked("Dönme merkezi ölçümü"):
            return
        import math
        safe = self.cfg.mach("Z", self.cfg.safe_z)
        g30 = self.cfg.positions["g30"]
        park = (self.cfg.mach("X", g30["X"]), self.cfg.mach("Y", g30["Y"]))

        def task():
            g = self._require()
            data = {"cx": cx, "cy": cy, "d": d, "theta": theta}
            if thickness:
                data["T"] = thickness

            def to_angle(a, b):
                g.command(f"G53 G0 Z{safe:.4f}")
                g.command(f"G53 G0 X{park[0]:.4f} Y{park[1]:.4f}")      # disk disinda don
                g.command(f"G90 G0 A{a:.4f} B{b:.4f}")

            def probe(x, y, zs, depth):
                g.command(f"G90 G0 X{x:.4f} Y{y:.4f}")
                g.command(f"G90 G0 Z{zs:.4f}")
                g.last_probe = None
                g.command(f"G91 G38.2 Z-{depth:.3f} F{f_fast:.0f}")
                g.command("G90")
                if not (g.last_probe and g.last_probe.success):
                    raise GrblError(f"X{x:.1f} Y{y:.1f}: temas olmadı")
                g.command("G91 G0 Z0.8")
                g.last_probe = None
                g.command(f"G91 G38.2 Z-1.6 F{f_slow:.0f}")
                g.command("G90")
                if not (g.last_probe and g.last_probe.success):
                    raise GrblError(f"X{x:.1f} Y{y:.1f}: hassas temas olmadı")
                z = g.last_probe.pos["Z"] - g.query_status().wco.get("Z", 0.0)
                g.command(f"G90 G0 Z{zs:.4f}")
                return z
            try:
                g.command("M5")
                to_angle(0.0, 0.0)
                data["h0"] = h0 = probe(cx, cy, z_start, self.CAL_DEPTH_MAX)
                self.log.emit("info", f"Dönme merkezi: üst yüz Z {h0:.3f}")
                t = math.radians(theta)
                zs = h0 / math.cos(t) + d * math.tan(t) + 5.0        # egik yuzeyin en yuksek noktasinin ustu
                depth = 2 * d * math.tan(t) + 12.0
                for ax in ("A", "B"):
                    meas = {}
                    to_angle(theta if ax == "A" else 0.0, theta if ax == "B" else 0.0)
                    for key, x, y in (("x+", cx + d, cy), ("x-", cx - d, cy), ("y+", cx, cy + d),
                                      ("y-", cx, cy - d), ("c+", cx, cy)):
                        meas[key] = probe(x, y, zs, depth)
                    to_angle(-theta if ax == "A" else 0.0, -theta if ax == "B" else 0.0)
                    meas["c-"] = probe(cx, cy, zs, depth)
                    data[ax] = meas
                    self.log.emit("info", f"Dönme merkezi: {ax} ölçüldü")
                if thickness:                 # B=180: alt yuz uste gelir -> eksen yuksekligi (saglam yontem)
                    to_angle(0.0, 180.0)
                    zs180 = max(h0, thickness - h0) + 5.0
                    data["z180"] = probe(cx, cy, zs180, 15.0)
                    self.log.emit("info", f"Dönme merkezi: B180 alt yüz Z {data['z180']:.3f}")
                to_angle(0.0, 0.0)
            finally:
                try:
                    g.command("G90")
                    g.command(f"G53 G0 Z{safe:.4f}")
                except GrblError:
                    pass
            self.rot_points.emit(data)
        self.worker.submit("Dönme merkezi ölçümü (pin)", task)

    def jog(self, axis: str, distance: float, feed: float) -> None:
        if self.job_active or self.grbl is None or self._blocked("Jog"):
            return
        self.command(f"$J=G91 G21 {axis}{distance:.4f} F{feed:.0f}", f"Jog {axis}")

    def jog_continuous(self, axis: str, direction: int, feed: float) -> None:
        """Yazilim limitine kadar jog; birakinca jog_cancel cagrilir."""
        if self.job_active or self.grbl is None or not self.status.mpos or self._blocked("Jog"):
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

    def run_ops(self, name: str, make_ops: Callable[[], Iterable[Op]],
                keep_slot: Optional[str] = None) -> None:
        """Kisa islem akisini (takim degisimi, olcum, guvenli hareket) calistir."""
        if self._blocked(name):
            return
        self.last_slot = None

        def task():
            runner = self._make_runner()
            self.runner = runner
            tool_before = self.state.tool
            try:
                runner.run(make_ops())
                if keep_slot:
                    self.last_slot = keep_slot
            finally:
                self.runner = None
                if self.state.tool != tool_before:
                    self.tool_changed.emit(self.state.tool)
        self.worker.submit(name, task)

    # ------------------------------------------- konumlar / yuvalar
    def clean(self) -> None:
        """TEMIZLIK: Z en ust, kol yatay (G54 A/B) - disk/talas temizligi icin."""
        cfg = self.cfg
        tr = Translator(cfg, start_tool=self.state.tool)
        g54 = cfg.positions["g54"]
        ops = [tr.g53(Z=cfg.safe_z), tr.g53(A=g54["A"], B=g54["B"])]
        self.run_ops("Temizlik konumu", lambda: ops)
        self.clean_stage = 1

    def park(self) -> None:
        """PARK: Z ust + G30 (park konumu)."""
        tr = Translator(self.cfg, start_tool=self.state.tool)
        ops = list(tr.go_g30())
        self.run_ops("Park (G30)", lambda: ops)
        self.clean_stage = 0

    def clean_or_park(self) -> str:
        """Eski tek dugme davranisi (1. basis TEMIZLIK, 2. basis PARK); uyumluluk icin."""
        if self.clean_stage == 0:
            self.clean()
            return "temizlik"
        self.park()
        return "park"

    def slot_target(self, slot: str) -> Optional[dict]:
        """Yuva hedefi (makine koordinati icin Eding degerleri). slot: '1'..'6', 'sensor', 'manuel'."""
        v = self.cfg.var
        if slot == "sensor":
            if not v(4020) or not v(4021):
                return None
            return {"X": v(4020), "Y": v(4021), "A": self.cfg.positions["g54"]["A"],
                    "B": self.cfg.positions["g54"]["B"]}
        if slot == "manuel":
            if not v(4031) or not v(4032):
                return None
            return {"X": v(4031), "Y": v(4032), "A": self.cfg.positions["g54"]["A"],
                    "B": self.cfg.positions["g54"]["B"]}
        t = int(slot)
        if not v(4010) or not v(4010 + t):
            return None
        return {"X": v(4010), "Y": v(4010 + t), "A": v(4017), "B": v(4018)}

    def go_slot(self, slot: str) -> bool:
        """YUVAYA GIT: frezeye dokunmadan yuvanin ustunde durur (guvenli Z)."""
        tgt = self.slot_target(slot)
        if tgt is None:
            self.log.emit("warn", f"Yuva {slot} ayarlı değil (Kalibrasyon)")
            return False
        tr = Translator(self.cfg, start_tool=self.state.tool)
        ops = [tr.g53(Z=self.cfg.safe_z), tr.g53(A=tgt["A"], B=tgt["B"]), tr.g53(X=tgt["X"], Y=tgt["Y"])]
        self.run_ops(f"Yuvaya git: {slot}", lambda: ops, keep_slot=slot)
        return True

    def approach_slot(self, slot: str) -> str:
        """YAKLAS: yalniz mil bosken ve son YUVAYA GIT bu yuvaya yapildiysa #4001'e iner.
        Bos dize = gonderildi, aksi halde neden."""
        if self.state.tool != 0:
            return f"İş milinde frez var (T{self.state.tool}): yaklaşma kapalı"
        if self.last_slot != slot:
            return "Önce bu yuvaya YUVAYA GİT yapın (araya hareket girmeden)"
        if slot in ("sensor", "manuel"):
            return "Yaklaşma yalnız takım yuvalarında"
        tr = Translator(self.cfg, start_tool=self.state.tool)
        op = tr.g53("G1", feed=300, Z=self.cfg.var(4001))
        self.run_ops(f"Yaklaş: T{slot}", lambda: [op], keep_slot=slot)
        return ""

    def spindle_up(self) -> None:
        tr = Translator(self.cfg, start_tool=self.state.tool)
        op = tr.g53(Z=self.cfg.safe_z)
        self.run_ops("Yukarı (Z en üst)", lambda: [op])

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
        if self._blocked("İş başlat"):
            self.job_finished.emit(False, "ACİL STOP basılı")
            return
        self.last_slot = None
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
                self.job_progress.emit(total_lines)        # seyreltme son bildirimi yutmasin
            except JobAborted as e:
                msg = f"İş durduruldu: {e}"
            except (JobError, TranslationError, GrblError, ValueError) as e:
                msg = str(e)
            finally:
                self.runner = None
                self.job_active = False
                self._log_history(path, start_line, t0, ok, msg, tools_used)
                # yarim is kaydi (program kapansa da kalir)
                if ok:
                    self.state.devam = None
                else:
                    done = runner.executed_line()          # kartin isledigi satir (tampon payi dusulur)
                    if start_line > 1:
                        done = max(done, start_line)
                    self.last_job_line = done
                    if done > 1:
                        self.state.devam = {"file": str(path), "line": int(done),
                                            "time": time.strftime("%Y-%m-%d %H:%M")}
                try:
                    self.state.save()
                except OSError:
                    pass
                if self.state.tool != tool_before:
                    self.tool_changed.emit(self.state.tool)
                self.job_finished.emit(ok, msg)
        self.job_active = True
        self.worker.submit(f"İş: {Path(path).name}", task)

    def abort_job(self) -> None:
        """DURDUR: once feed hold ile yavaslayarak durur, sonra reset. Boylece grblHAL konumu
        kaybetmez (hareket sirasindaki reset ALARM:3 verir ve HOME gerektirir)."""
        r = self.runner
        if r is not None:
            r.abort()
            self._pause_answer = False
            self._pause_evt.set()
            g = self.grbl
            if g is not None:
                self._gated(self._stop_sequence, g)
            self.log.emit("warn", "DURDUR: iş durduruluyor (yavaşlayarak durma, sonra reset)")

    def _gated(self, fn, *args) -> None:
        """Durdurma/reset dizisini ayri is parcaciginda calistirir; bitene kadar kuyruktaki yeni
        isler (PARK, HOME ...) baslamaz, yoksa dizinin sonundaki reset onlari keserdi."""
        self.worker.gate.clear()

        def run():
            try:
                fn(*args)
                time.sleep(0.15)          # resetten sonra karsilama / durum raporu otursun
            finally:
                self.worker.gate.set()
        threading.Thread(target=run, daemon=True).start()

    def _stop_sequence(self, g: GrblClient, timeout: float = 3.0, log: bool = True) -> None:
        try:
            if not self.status.state.startswith("Home"):     # homing'de feed hold etkisiz: dogrudan reset
                g.realtime(RT_HOLD)
                t0 = time.time()
                while time.time() - t0 < timeout:
                    st = self.status.state
                    if st in ("Hold:0", "Idle") or st.startswith("Alarm"):
                        break
                    time.sleep(0.05)
            g.reset()
            if log:
                self.log.emit("warn", "DURDUR: durduruldu, spindle kapatıldı (konum korundu)")
        except Exception as e:
            self.log.emit("error", f"DURDUR sırasında hata: {e}")

    # ------------------------------------------------------ operator onayi
    def _ask_pause(self, text: str, code: int) -> bool:
        """Is parcacigindan cagrilir; ana is parcacigindaki diyalogu bekler."""
        if self.pause_handler is not None:
            return bool(self.pause_handler(text, code))
        self._pause_evt.clear()
        self._pause_answer = None
        self.op_wait_since = time.monotonic()
        try:
            self.pause_requested.emit(text, code)
            while not self._pause_evt.wait(0.2):
                if self.runner is not None and self.runner._abort.is_set():
                    return False
            return bool(self._pause_answer)
        finally:
            self.op_wait_total = getattr(self, "op_wait_total", 0.0) + time.monotonic() - self.op_wait_since
            self.op_wait_since = None

    def answer_pause(self, ok: bool) -> None:
        self._pause_answer = ok
        self._pause_evt.set()

    # ------------------------------------------------------- yardimci
    def set_tool_state(self, tool: int) -> None:
        self.state.tool = tool
        self.state.tc_pending = None
        self.state.save()
        self.tool_changed.emit(tool)

    def reset_ref(self) -> None:
        self.state.ref_touch.clear()
        self.state.save()
