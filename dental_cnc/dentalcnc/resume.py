"""Kaldigi yerden devam: isi belirli bir kaynak satirindan yeniden baslatir.

1..N-1 satirlari makineye GONDERILMEDEN cevrilir; boylece N satirinda gereken
takim, F, S, sogutma, G0/G1, G90/G91 ve takim ucunun son is koordinati bulunur.
Sonra: guvenli Z -> (gerekirse) takim degisimi, degismezse boy yeniden olculur
(G92 kaybolmus olabilir) -> spindle + bekleme -> A/B -> X/Y -> Z+3 -> yavas G1
ile son Z -> program N satirindan devam eder.
"""
from __future__ import annotations

from typing import Iterator, Optional

from .config import AXES, MachineConfig
from .ops import Comment, Message, Op
from .translator import Translator, fmt, parse_words

APPROACH_MM = 3.0
PLUNGE_FEED = 300.0


def _code(raw: str) -> str:
    return raw.split(";", 1)[0].strip().upper()


def track_position(lines: list[str], upto: int) -> tuple[dict, int]:
    """1..upto-1 satirlarindan programin son is koordinati (G53 haric) ve mesafe modu."""
    pos: dict = {}
    dist = 90
    for raw in lines[: max(0, upto - 1)]:
        c = _code(raw)
        if not c or c.startswith(("(", "GOSUB", "%")):
            continue
        words = parse_words(c)
        gs = [v for L, v in words if L == "G"]
        if 90 in gs:
            dist = 90
        if 91 in gs:
            dist = 91
        if 53 in gs or 30 in gs or 28 in gs:
            continue
        for L, v in words:
            if L in AXES:
                pos[L] = v if dist == 90 or L not in pos else pos[L] + v
    return pos, dist


def program_position(cfg: MachineConfig, tr: Translator, lines: list[str], start_line: int) -> dict:
    """1..start_line-1 satirlarini cevirip simule eder; takim ucunun is koordinatindaki son konumu.
    Basit kelime takibinden farki: makro hareketlerini (orn. GOSUB AZXY_SAFE'in G53 X/Y/A/B'si)
    de hesaba katar; devam eden ilk program satiri dogru noktadan baslar."""
    from .simulator import Simulator

    def ops():
        for n, raw in enumerate(lines[: start_line - 1], 1):
            tr._src = n
            yield from tr.translate_line(raw)
    sim = Simulator(cfg)
    sim.run(ops())
    out = {}
    for a in AXES:
        g92 = sim.g92.get(a, 0.0) if a != "Z" else 0.0   # Z: boy olcumu devamda yeniden yapilir
        out[a] = sim.m[a] - sim.g54[a] - g92
    # Z: is koordinatinda; takim boyu (G92 Z) devamda yeniden olculur, programin son Z'si kullanilir
    zpos, _ = track_position(lines, start_line)
    if "Z" in zpos and not _macro_after_last_z(lines, start_line):
        out["Z"] = zpos["Z"]
    elif "Z" in zpos:
        out.pop("Z")          # son Z bir makrodan geldi (guvenli yukseklik): inme gereksiz
    return out


def _macro_after_last_z(lines: list[str], upto: int) -> bool:
    """Son program Z kelimesinden sonra Z'yi degistiren makro/G53/G28/G30 var mi?"""
    for raw in reversed(lines[: max(0, upto - 1)]):
        c = _code(raw)
        if not c or c.startswith(("(", "%")):
            continue
        if c.startswith("GOSUB"):
            return True
        words = parse_words(c)
        gs = [v for L, v in words if L == "G"]
        ms = [int(v) for L, v in words if L == "M"]
        if 53 in gs or 30 in gs or 28 in gs or 6 in ms or 100 in ms:
            return True
        if any(L == "Z" for L, _ in words):
            return False
    return False


def resume_points(lines: list[str]) -> list[tuple[int, int]]:
    """Onerilen devam noktalari: her takim degisiminden (T.. M6) sonraki satir -> (satir, takim)."""
    out = []
    for n, raw in enumerate(lines, 1):
        c = _code(raw)
        if "M6" in c.split() or c.endswith("M6"):
            t = next((int(v) for L, v in parse_words(c) if L == "T"), None)
            if t:
                out.append((n + 1, t))
    return out


def resume_ops(cfg: MachineConfig, lines: list[str], start_line: int,
               current_tool: int) -> Iterator[Op]:
    if start_line < 2 or start_line > len(lines):
        raise ValueError(f"devam satırı 2..{len(lines)} arasında olmalı")
    # 1) on tarama: gonderilmeden cevir (takim/modal durum icin) ve simule et: makrolarin (GOSUB,
    #    G53, G28/G30) hareketleri dahil programin bu satira gelmeden onceki GERCEK konumu bulunur
    tr = Translator(cfg, start_tool=0)
    pos = program_position(cfg, tr, lines, start_line)
    need = tr.tool
    _, dist = track_position(lines, start_line)
    src = start_line

    yield Comment(src=src, text=f"KALDIĞI YERDEN DEVAM: satır {start_line}, gereken takım T{need}")
    yield Message(src=src, text=f"Kaldığı yerden devam · satır {start_line} · T{need}")
    # 2) takim: degistir veya ayni takimin boyunu yeniden olc
    rt = Translator(cfg, start_tool=current_tool)
    rt._src = src
    yield rt._g("M5")
    yield rt._g("M9")
    yield rt.g53(Z=cfg.safe_z)
    if need != current_tool:
        yield from rt.change_tool(need)
    elif need != 0:
        yield from rt.sub_user_1()
    # 3) spindle, sogutma
    tr._src = src
    if tr.prog_spindle in (3, 4) and tr.prog_speed:
        yield tr._g(f"S{fmt(tr.prog_speed)} M{tr.prog_spindle}")
        yield tr.dwell(float(cfg.spindle.get("ramp_up_s", 1.0)))
    if tr.prog_coolant:
        yield tr._g(" ".join(f"M{m}" for m in sorted(tr.prog_coolant)))
    # 4) konuma yaklas: guvenli Z -> A/B -> X/Y -> Z+3 -> yavas G1
    yield tr.g53(Z=cfg.safe_z)
    ab = " ".join(f"{a}{fmt(pos[a])}" for a in ("A", "B") if a in pos)
    if ab:
        yield tr._g(f"G90 G0 {ab}")
    xy = " ".join(f"{a}{fmt(pos[a])}" for a in ("X", "Y") if a in pos)
    if xy:
        yield tr._g(f"G90 G0 {xy}")
    if "Z" in pos:
        yield tr._g(f"G90 G0 Z{fmt(pos['Z'] + APPROACH_MM)}")
        feed = min(tr.prog_feed or PLUNGE_FEED, PLUNGE_FEED)
        yield tr._g(f"G1 Z{fmt(pos['Z'])} F{fmt(feed)}")
    # 5) programin modal durumu ve devam
    words = []
    if tr.prog_motion is not None:
        words.append(f"G{tr.prog_motion}")
    words.append(f"G{dist}")
    if tr.prog_feed:
        words.append(f"F{fmt(tr.prog_feed)}")
    yield tr._g(" ".join(words))
    tr.distance_mode = dist
    for n, raw in enumerate(lines[start_line - 1:], start_line):
        tr._src = n
        yield from tr.translate_line(raw)


def resume_summary(cfg: MachineConfig, lines: list[str], start_line: int) -> Optional[str]:
    try:
        tr = Translator(cfg, start_tool=0)
        for n, raw in enumerate(lines[: start_line - 1], 1):
            tr._src = n
            for _ in tr.translate_line(raw):
                pass
        pos, _ = track_position(lines, start_line)
        p = " ".join(f"{a}{pos[a]:.3f}" for a in AXES if a in pos)
        return f"Gereken takım T{tr.tool}, devir S{fmt(tr.prog_speed or 0)}, son konum {p}"
    except Exception as e:  # pragma: no cover - bilgi amacli
        return f"hata: {e}"
