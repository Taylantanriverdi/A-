"""Islem akisini duz grblHAL G-code metnine cevirir.

Bu cikti stok grblHAL'e (ioSender vb.) dogrudan gonderilebilir. Calisma
anindaki karar gerektiren kontroller (boy kontrolu, bos mil kontrolu)
burada yorum olarak kalir; tam guvenlik icin PC yazilimimizin gondericisi
bu kontrolleri karttan gelen prob sonucuyla yurutur.
"""
from __future__ import annotations

from typing import Iterable, Iterator

from .ops import (AssertTool, Comment, Gcode, LengthCheck, Message, Op, Output,
                  Pause, Probe, SetTool, SetToolLength, WaitInput)
from .translator import fmt

HEADER = [
    "(dentalcnc: hyperDENT/Eding -> grblHAL)",
    "G21 G90 G94 G17",
    "G80 F100",
]


def _clean(text: str) -> str:
    return text.replace("(", "[").replace(")", "]")


def render_op(op: Op) -> list[str]:
    if isinstance(op, Gcode):
        return [op.text]
    if isinstance(op, Comment):
        return [f"({_clean(op.text)})"]
    if isinstance(op, Message):
        prefix = {"warn": "UYARI: ", "error": "HATA: "}.get(op.level, "")
        out = [f"(MSG, {prefix}{_clean(op.text)})"]
        if op.level == "error":
            out.append("M0")
        return out
    if isinstance(op, Pause):
        return [f"(MSG, {_clean(op.text)})", "M0"]
    if isinstance(op, Output):
        # G4 P0 planlayiciyi bosaltir: cikis, onceki hareket bittikten sonra degisir
        return ["G4 P0", f"{'M64' if op.on else 'M65'} P{op.port}"]
    if isinstance(op, WaitInput):
        mode = 3 if op.state else 4  # L3: HIGH bekle, L4: LOW bekle
        return [f"M66 P{op.port} L{mode} Q{fmt(op.timeout)}"]
    if isinstance(op, Probe):
        g = "G38.3" if op.purpose == "check_empty" else "G38.2"
        out = [f"G91 {g} Z{fmt(op.distance)} F{fmt(op.feed)}", "G90"]
        if op.purpose == "check_empty":
            out.insert(0, "(BOS MIL KONTROLU: temas olursa milde takim var)")
        return out
    if isinstance(op, SetToolLength):
        return [f"G92 Z{fmt(op.work_z)}"]
    if isinstance(op, LengthCheck):
        return [f"(BOY KONTROLU T{op.tool}: fark > {fmt(op.tolerance)} mm ise DUR)"]
    if isinstance(op, SetTool):
        return [f"M61 Q{op.tool}"]
    if isinstance(op, AssertTool):
        return [f"(KONTROL: milde T{op.expected} olmali)"]
    raise TypeError(f"bilinmeyen islem: {op!r}")


def render(ops: Iterable[Op], header: bool = True) -> Iterator[str]:
    if header:
        yield from HEADER
    for op in ops:
        yield from render_op(op)
