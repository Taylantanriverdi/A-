"""Islem akisini LinuxCNC'nin dogrudan calistirabilecegi tek bir NGC programina cevirir.

grblHAL'de calisma anindaki kontrolleri (prob temas etti mi, boy degisti mi, hava var mi,
milde takim var mi) PC yazilimi yurutuyordu. LinuxCNC bunlari kendi G-code dilinde yapabildigi
icin kontroller programin icine gomulur:
  - G38.2 sonucu #5070 (1 = temas), temas Z'si #5063 (aktif is koordinatinda)
  - M66 sonucu #5399 (-1 = zaman asimi)
  - mildeki takim #5400 (M61 ile ayarlanir)
  - hata: (ABORT, mesaj)  -> program durur, mesaj TMOT'a hata olarak gelir
Kalici degiskenler (LinuxCNC .var dosyasi):
  #3101..#3116  takim referans temas Z'si (makine koordinati; boy kontrolu icin)

render_ngc() satirlari ve her satirin kaynak dosyadaki satir numarasini (srcmap) dondurur;
TMOT ilerlemeyi ve devam noktasini LinuxCNC'nin satir numarasindan bu tabloyla bulur.
"""
from __future__ import annotations

import re
from typing import Iterable

from .config import MachineConfig
from .ops import (AssertTool, Comment, Gcode, LengthCheck, Message, Op, Output,
                  Pause, Probe, SetTool, SetToolLength, WaitInput)
from .translator import fmt

REF_BASE = 3100          # #3101 = T1 referans temas Z'si (makine)
TOUCH = "#<_tmot_touch>"  # son prob temasinin makine Z'si
# Calisma anindaki kontroller yalniz gercek calistirmada (#<_task> = 1); AXIS/TMOT onizlemesinde
# (#<_task> = 0) prob/M66 sonuclari bos oldugu icin kontrol edilmez.
TASK = "[#<_task> EQ 1]"

HEADER = [
    "(TMOT: hyperDENT/Eding -> LinuxCNC)",
    "G21 G90 G94 G17 G40 G49 G80",
]

_TR = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosuCGIOSUaiu")


def _txt(text: str) -> str:
    """LinuxCNC yorumu icin guvenli metin (parantez yok, yalniz ASCII)."""
    t = text.translate(_TR).replace("(", "[").replace(")", "]")
    return "".join(c if 32 <= ord(c) < 127 else "?" for c in t).strip()


class NgcRenderer:
    def __init__(self, cfg: MachineConfig):
        self.cfg = cfg
        self.lines: list[str] = []
        self.srcmap: list[int | None] = []
        self._o = 0

    # ------------------------------------------------------------ yardimcilar
    def emit(self, line: str, src: int | None) -> None:
        self.lines.append(line)
        self.srcmap.append(src)

    def _label(self) -> int:
        self._o += 1
        return 1000 + self._o

    def _retract(self, src) -> None:
        z = self.cfg.mach("Z", self.cfg.safe_z)
        self.emit(f"G53 G0 Z{fmt(z)}", src)

    def _abort_if(self, cond: str, msg: str, src, retract: bool = False) -> None:
        n = self._label()
        self.emit(f"o{n} if [{TASK} AND [{cond}]]", src)
        if retract:
            self._retract(src)
        self.emit(f"(ABORT, {_txt(msg)})", src)
        self.emit(f"o{n} endif", src)

    # ------------------------------------------------------------ islemler
    def op(self, op: Op) -> None:
        s = op.src
        if isinstance(op, Gcode):
            self.emit(op.text, s)
        elif isinstance(op, Comment):
            self.emit(f"({_txt(op.text)})", s)
        elif isinstance(op, Message):
            if op.level == "error":
                self.emit(f"(ABORT, {_txt(op.text)})", s)
            else:
                prefix = "UYARI: " if op.level == "warn" else ""
                self.emit(f"(MSG, {prefix}{_txt(op.text)})", s)
        elif isinstance(op, Pause):
            self.emit(f"(MSG, {_txt(op.text)})", s)
            self.emit("M0", s)
        elif isinstance(op, Output):
            # M66 L0 kuyrugu bosaltir: cikis, onceki hareket bittikten sonra degisir
            self.emit(f"M66 P{op.port} L0", s)
            self.emit(f"{'M64' if op.on else 'M65'} P{op.port}", s)
        elif isinstance(op, WaitInput):
            mode = 3 if op.state else 4
            self.emit(f"M66 P{op.port} L{mode} Q{fmt(op.timeout)}", s)
            self._abort_if("#5399 LT 0", f"{op.text or op.name}: beklenen sinyal gelmedi", s)
        elif isinstance(op, Probe):
            self._probe(op)
        elif isinstance(op, SetToolLength):
            self.emit(f"G92 Z{fmt(op.work_z)}", s)
            n = self._label()
            # referans: bu takimin olcum temas Z'si (boy kontrolu bununla karsilastirir)
            self.emit(f"o{n} if [{TASK} AND [#5400 GT 0]]", s)
            self.emit(f"#[{REF_BASE} + #5400] = {TOUCH}", s)
            self.emit(f"o{n} endif", s)
        elif isinstance(op, LengthCheck):
            ref = f"#{REF_BASE + op.tool}"
            t = self._label()
            self.emit(f"o{t} if [{TASK}]", s)
            n = self._label()
            self.emit(f"o{n} if [{ref} EQ 0]", s)
            self.emit(f"(MSG, UYARI: T{op.tool} icin referans olcum yok, boy kontrolu atlandi)", s)
            self.emit(f"o{n} else", s)
            self._abort_if(f"ABS[{TOUCH} - {ref}] GT {fmt(op.tolerance)}",
                           f"T{op.tool} boyu {fmt(op.tolerance)} mm'den fazla degismis: frezi kontrol edin",
                           s, retract=True)
            self.emit(f"o{n} endif", s)
            self.emit(f"o{t} endif", s)
        elif isinstance(op, SetTool):
            self.emit(f"M61 Q{op.tool}", s)
        elif isinstance(op, AssertTool):
            self._abort_if(f"#5400 NE {op.expected}", op.text or f"milde T{op.expected} olmali", s)
        else:
            raise TypeError(f"bilinmeyen islem: {op!r}")

    def _probe(self, op: Probe) -> None:
        s = op.src
        if op.purpose == "check_empty":
            self.emit("(BOS MIL KONTROLU: temas olursa milde takim var)", s)
            self.emit(f"G91 G38.3 Z{fmt(op.distance)} F{fmt(op.feed)}", s)
            self.emit("G90", s)
            self._abort_if("#5070 EQ 1", "milde takim var (bos olmaliydi)", s, retract=True)
            return
        self.emit(f"G91 G38.2 Z{fmt(op.distance)} F{fmt(op.feed)}", s)
        self.emit("G90", s)
        # G38.2 temas etmezse LinuxCNC zaten hata verir; yine de sonucu dogrula
        self._abort_if("#5070 NE 1", "prob temas etmedi: milde takim yok ya da sensor arizali", s)
        # temas Z'si -> makine koordinati (aktif is sistemi ofseti + G92 ofseti)
        self.emit(f"{TOUCH} = [#5063 + #[5203 + 20 * #5220] + #5213 * #5210]", s)


SKIP_IN_AIR = (Probe, SetToolLength, LengthCheck, WaitInput, Output, AssertTool)
_G49_RE = re.compile(r"G\s*49(?![0-9.])")


def render_ngc(ops: Iterable[Op], cfg: MachineConfig,
               air_lift: float | None = None) -> tuple[list[str], list[int | None]]:
    """air_lift (mm): HAVADA KESIM. Sensor/hava/pens adimlari atlanir; is koordinatli butun hareketler
    G43.1 Z<air_lift> ile yukarida yapilir (G53 makine hareketleri etkilenmez)."""
    r = NgcRenderer(cfg)
    for h in HEADER:
        r.emit(h, None)
    r.emit(f"{TOUCH} = 0", None)
    lift = f"G43.1 Z{fmt(air_lift)}" if air_lift else None
    if lift:
        r.emit(f"(MSG, HAVADA KESIM: is {fmt(air_lift)} mm yukarida, prob/hava/pens adimlari atlandi)", None)
        r.emit(lift, None)
    ended = False
    for op in ops:
        if lift and isinstance(op, SKIP_IN_AIR):
            continue
        r.op(op)
        if lift and isinstance(op, Gcode) and _G49_RE.search(re.sub(r"\([^)]*\)", "", op.text.upper())):
            r.emit(lift, op.src)
        if isinstance(op, Gcode) and _is_end(op.text):
            ended = True
    if not ended:
        r.emit("M2", None)
    return r.lines, r.srcmap


_END_RE = re.compile(r"M\s*0*(2|30)(?![0-9.])")


def _is_end(text: str) -> bool:
    return bool(_END_RE.search(re.sub(r"\([^)]*\)", "", text.upper())))


def _tool_in_spindle() -> int:
    """Calisan LinuxCNC'den mildeki takim (yoksa 0)."""
    try:
        import linuxcnc  # LinuxCNC'nin python modulu (sistem paketi)
        s = linuxcnc.stat()
        s.poll()
        return int(s.tool_in_spindle)
    except Exception:
        return 0


def main(argv=None) -> int:
    """Komut satiri:
      python -m dentalcnc.lcnc_render girdi.nc cikti.ngc [--tool N]
      python -m dentalcnc.lcnc_render --filter girdi.nc    (LinuxCNC FILTER: stdout'a yazar)
    """
    import argparse
    import json
    import sys
    from pathlib import Path

    from .translator import TranslationError, Translator

    ap = argparse.ArgumentParser(description="hyperDENT/Eding NC -> LinuxCNC NGC")
    ap.add_argument("girdi")
    ap.add_argument("cikti", nargs="?")
    ap.add_argument("--filter", action="store_true", help="LinuxCNC filtresi olarak stdout'a yaz")
    ap.add_argument("--tool", type=int, default=None, help="milde baslangicta takim (varsayilan: LinuxCNC'den)")
    ap.add_argument("--havada", type=float, default=None, metavar="MM",
                    help="havada kesim: is MM kadar yukarida, sensor/hava/pens adimlari atlanir")
    ap.add_argument("--config", default=None, help="machine.json yolu")
    a = ap.parse_args(argv)
    cfg = MachineConfig.load(a.config)
    tool = a.tool if a.tool is not None else _tool_in_spindle()
    tr = Translator(cfg, tool)
    try:
        with open(a.girdi, encoding="utf-8", errors="replace") as f:
            lines, srcmap = render_ngc(tr.translate(f), cfg, a.havada)
    except TranslationError as e:
        print(f"TMOT ceviri hatasi: {e}", file=sys.stderr)
        return 1
    if a.filter or not a.cikti or a.cikti == "-":
        sys.stdout.buffer.write(("\n".join(lines) + "\n").encode("ascii", "replace"))
        return 0
    out = Path(a.cikti)
    out.write_text("\n".join(lines) + "\n", encoding="ascii", errors="replace")
    out.with_suffix(out.suffix + ".map.json").write_text(json.dumps(srcmap))
    print(f"{len(lines)} satir yazildi: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
