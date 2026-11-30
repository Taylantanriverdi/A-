"""Is gonderici: ceviricinin islem akisini grblHAL'e yollar.

Eding'in makro yorumlayicisinin karar verdigi noktalar (prob sonucu,
boy kontrolu, bos mil kontrolu, operator onayi) burada karttan gelen
cevaplarla yurutulur. Hareket satirlari karakter sayma ile akitilir.
"""
from __future__ import annotations

import json
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Optional

from .config import MachineConfig
from .grbl_codes import explain
from .grbl import RT_HOLD, RT_RESUME, GrblClient, GrblError
from .ops import (AssertTool, Comment, Gcode, LengthCheck, Message, Op, Output,
                  Pause, Probe, SetTool, SetToolLength, WaitInput)
from .render import render_op
from .translator import fmt


class JobError(Exception):
    def __init__(self, msg: str, line: Optional[int] = None):
        super().__init__(f"satır {line}: {msg}" if line else msg)
        self.line = line


class JobAborted(JobError):
    pass


DEFAULT_TOOL_LIFE_MIN = 60.0


@dataclass
class MachineState:
    """Kalici durum (Eding #5008 gibi): mildeki takim, referans olcumler,
    magazin/frez omru ve spindle calisma saati."""
    tool: int = 0
    ref_touch: dict = field(default_factory=dict)  # "takim" -> temas Z (makine)
    tools: dict = field(default_factory=dict)      # "n" -> {name, life_min, used_s, present}
    spindle_s: float = 0.0                         # toplam spindle calisma suresi
    devam: Optional[dict] = None                   # yarim is: {file, line, time}
    tc_pending: Optional[str] = None               # yarim kalan takim degisimi (mildeki takim belirsiz)
    path: Optional[Path] = None

    @classmethod
    def load(cls, path: Path) -> "MachineState":
        try:
            d = json.loads(Path(path).read_text())
            return cls(tool=int(d.get("tool", 0)), ref_touch=d.get("ref_touch", {}),
                       tools=d.get("tools", {}), spindle_s=float(d.get("spindle_s", 0.0)),
                       devam=d.get("devam"), tc_pending=d.get("tc_pending"), path=Path(path))
        except (OSError, ValueError):
            return cls(path=Path(path))

    def save(self) -> None:
        if self.path:
            data = {"tool": self.tool, "ref_touch": self.ref_touch, "tools": self.tools,
                    "spindle_s": round(self.spindle_s, 1), "devam": self.devam,
                    "tc_pending": self.tc_pending}
            tmp = Path(str(self.path) + ".tmp")
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False))
            tmp.replace(self.path)

    def tool_info(self, n: int) -> dict:
        """Takim kaydi (yoksa varsayilanla olusturur)."""
        t = self.tools.setdefault(str(n), {})
        t.setdefault("name", "")
        t.setdefault("life_min", DEFAULT_TOOL_LIFE_MIN)
        t.setdefault("used_s", 0.0)
        t.setdefault("present", True)
        return t

    def add_cut_time(self, n: int, seconds: float) -> None:
        if n > 0 and seconds > 0:
            self.tool_info(n)["used_s"] += seconds

    def tool_left_min(self, n: int) -> float:
        t = self.tool_info(n)
        return t["life_min"] - t["used_s"] / 60.0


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
        self._held = threading.Event()
        self.last_touch: Optional[float] = None
        self.acked_line = 0
        from .screwcomp import ScrewComp
        sc = getattr(cfg, "screw_comp", {}) or {}
        self.comp = ScrewComp({a: v for a, v in sc.items() if a in ("X", "Y", "Z")}, sc.get("enabled", False))
        self.acked_hist: deque = deque(maxlen=4096)   # karta ulasan (ok) kaynak satirlari, sirayla
        self.queued_blocks: Optional[int] = None      # planlayicida bekleyen blok (durum raporu Bf)

    # kart 'ok' dedigi satiri planlayiciya almistir, henuz islememis olabilir. Bf yoksa bu kadar
    # satir geri gidilir (grblHAL varsayilan planlayici 35 blok + pay)
    FALLBACK_BACK = 48
    SAFETY_BACK = 6

    def executed_line(self) -> int:
        """Kartin gercekten isledigi (ya da islemekte oldugu) en son kaynak satir tahmini.
        Devam icin kullanilir: bir kac satir fazla geri gitmek zararsizdir (havada tekrar kesim),
        ileri gitmek kazinmamis bolge birakir; bu yuzden tahmin hep geriye dogru pay birakir."""
        h = self.acked_hist
        if not h:
            return 0
        back = (self.queued_blocks + self.SAFETY_BACK) if self.queued_blocks is not None else self.FALLBACK_BACK
        i = len(h) - 1 - back
        return h[max(0, i)] if i >= 0 else max(1, h[0] - 1)

    # ------------------------------------------------------ operator kontrolu
    def hold(self) -> None:
        """DURAKLAT: kart feed hold yapar VE gonderici yeni satir gondermez. Makine o an duruyorsa
        (orn. operator onayi beklenirken) feed hold etkisizdir; gonderici beklemese makine
        'duraklatilmis' gorunurken hareket ederdi."""
        self._held.set()
        self.g.realtime(RT_HOLD)

    def resume(self) -> None:
        self._held.clear()
        self.g.realtime(RT_RESUME)

    @property
    def held(self) -> bool:
        return self._held.is_set()

    def _wait_held(self) -> None:
        while self._held.is_set() and not self._abort.is_set():
            time.sleep(0.05)

    def abort(self, reason: str = "iş operatör tarafından durduruldu") -> None:
        self.abort_reason = reason
        self._abort.set()

    def _wait_motion_done(self) -> None:
        """Kart 'ok' dedigi satirlari planlayicida yurutmeye devam eder: is, makine gercekten
        durana (Idle) kadar 'tamamlandi' sayilmaz. Duraklatilmissa (Hold) beklenir; zaman siniri yok."""
        while not self._abort.is_set():
            try:
                st = self.g.query_status(2.0)
            except GrblError:
                if self.g.alarm:
                    raise
                continue
            if st.state == "Idle":
                return
            if self.g.alarm or st.state.startswith("Alarm"):
                raise GrblError(self.g.alarm or st.state)
            time.sleep(0.05)

    def _why(self) -> str:
        return getattr(self, "abort_reason", "iş operatör tarafından durduruldu")

    # ------------------------------------------------------------- yardimci
    def _drain(self) -> None:
        while True:
            ack = self.g.pop_ack()
            if ack is None:
                return
            self._on_ack(*ack)

    def _on_ack(self, tag, err) -> None:
        if isinstance(tag, int):
            if not self.acked_hist or self.acked_hist[-1] != tag:
                self.acked_hist.append(tag)
            self.acked_line = max(self.acked_line, tag)
            self.on_progress(self.acked_line)
        if err:
            self._emergency()
            raise JobError(explain(f"grblHAL hatası {err}"), tag if isinstance(tag, int) else None)

    def _emergency(self) -> None:
        try:
            self.g.realtime(RT_HOLD)
            self.g.reset()
        except Exception:
            pass

    def _sync(self) -> None:
        self.g.wait_acks(on_ack=self._on_ack)

    def _send(self, line: str, src) -> None:
        self._wait_held()
        if self._abort.is_set():
            self._emergency()
            raise JobAborted(self._why(), src)
        if self.g.alarm:
            raise JobError(f"kart alarmda: {self.g.alarm}", src)
        if self.comp.enabled:
            line = self.comp.apply(line)          # vida hatasi duzeltmesi (G90/G53 X Y Z)
        self.g.send(line, tag=src)
        self._drain()

    def _retract(self) -> None:
        z = self.cfg.mach("Z", self.cfg.safe_z)
        self.g.send(f"G53 G0 Z{fmt(z)}")
        self._sync()

    # ----------------------------------------------------------------- is
    def run(self, ops: Iterable[Op]) -> None:
        if self.comp.enabled:
            try:
                self.comp.set_wco(self.g.query_status(2.0).wco)
            except GrblError:
                self.comp.set_wco(self.g.status.wco)
        try:
            for op in ops:
                self._exec(op)
            self._sync()
            self._wait_motion_done()
            if self._abort.is_set():
                # DURDUR son satirlar gonderildikten sonra basildiysa reset kuyrugu siler;
                # is 'tamamlandi' sayilmamali
                raise JobAborted(self._why(), self.acked_line or None)
            self.on_message("info", "İş tamamlandı")
        except GrblError as e:
            if self._abort.is_set():      # operator DURDUR'a bastiysa sonuc 'durduruldu'dur
                raise JobAborted(self._why(), self.acked_line or None) from e
            self._emergency()
            raise JobError(str(e), self.acked_line or None) from e
        finally:
            self.state.save()

    def _exec(self, op: Op) -> None:
        src = op.src
        if isinstance(op, Gcode):
            self._send(op.text, src)
        elif isinstance(op, Comment):
            if op.text.startswith("TAKIM DEGISIMI"):
                self.state.tc_pending = op.text          # takim degisimi basladi
                self.state.save()
        elif isinstance(op, Output):
            for line in render_op(op):
                self._send(line, src)
        elif isinstance(op, WaitInput):
            self.on_message("info", f"Kontrol: {op.text}")
            for line in render_op(op):
                self._send(line, src)
            # M66 sonucu beklenmeden devam edilmez: grblHAL hatali satirdan sonra tampondaki
            # satirlari calistirmaya devam eder (hava yokken pens acilabilirdi)
            self._sync()
        elif isinstance(op, Message):
            self._sync()
            self.on_message(op.level, op.text)
            if op.level == "error":
                raise JobError(op.text, src)
        elif isinstance(op, Pause):
            self._sync()
            self.g.wait_idle()
            self._wait_held()
            if not self.on_pause(op.text, op.code):
                raise JobAborted("operatör devam etmedi", src)
        elif isinstance(op, Probe):
            self._probe(op)
        elif isinstance(op, SetToolLength):
            self._send(f"G92 Z{fmt(op.work_z)}", src)
            self._sync()
            if self.comp.enabled:                     # G92 is Z ofsetini degistirdi: WCO Z yeniden
                try:
                    mz = self.g.query_status(2.0).mpos.get("Z")
                    if mz is not None:
                        self.comp.set_wco({"Z": mz - op.work_z})
                except GrblError:
                    pass
            self.state.ref_touch[str(self.state.tool)] = self.last_touch
            self.state.save()
        elif isinstance(op, LengthCheck):
            self._length_check(op)
        elif isinstance(op, SetTool):
            self._send(f"M61 Q{op.tool}", src)
            self._sync()
            self.state.tool = op.tool
            if not op.released:
                self.state.tc_pending = None              # takim degisimi tamamlandi
            self.state.save()
            self.on_tool(op.tool)
        elif isinstance(op, AssertTool):
            if self.state.tool != op.expected:
                raise JobError(f"{op.text} (milde T{self.state.tool} var)", src)
        else:
            raise JobError(f"bilinmeyen işlem {op!r}", src)

    def _probe(self, op: Probe) -> None:
        self._sync()
        self.g.last_probe = None
        for line in render_op(op):
            if not line.startswith("("):
                self._send(line, op.src)
        try:
            self._sync()
        except (GrblError, JobError) as e:
            raise JobError("prob temas etmedi: milde takım yok ya da sensör arızalı "
                           f"({e})", op.src) from e
        pr = self.g.last_probe
        if pr is None:
            raise JobError("prob sonucu gelmedi", op.src)
        if op.purpose == "check_empty":
            if pr.success:
                self._retract()
                raise JobError("milde takım var (boş olmalıydı)", op.src)
            return
        if not pr.success:
            raise JobError("prob temas etmedi", op.src)
        self.last_touch = pr.pos["Z"]

    def _length_check(self, op: LengthCheck) -> None:
        ref = self.state.ref_touch.get(str(op.tool))
        if ref is None or self.last_touch is None:
            self.on_message("warn", f"T{op.tool} için referans ölçüm yok, boy kontrolü atlandı")
            return
        diff = abs(self.last_touch - ref)
        if diff > op.tolerance:
            self._retract()
            raise JobError(f"T{op.tool} boyu {diff:.3f} mm değişmiş (sınır "
                           f"{op.tolerance} mm): frezi kontrol edin", op.src)
        self.on_message("info", f"T{op.tool} boy kontrolü tamam, fark {diff:.3f} mm")
