"""hyperDENT / Eding lehcesindeki G-code'u grblHAL islem akisina cevirir.

Dosya DEGISTIRILMEDEN okunur. Eding'e ozgu satirlar (GOSUB ..., T/M6,
M100, M101, G30) macro.cnc'deki davranisin birebir karsiligina acilir.
Diger satirlar oldugu gibi gecer.
"""
from __future__ import annotations

import re
from typing import Iterable, Iterator

from .config import MachineConfig
from .ops import (AssertTool, Comment, Gcode, LengthCheck, Message, Op, Output,
                  Pause, Probe, SetTool, SetToolLength, WaitInput)

COMMENT_RE = re.compile(r"\(([^()]*)\)")
VAR_SET_RE = re.compile(r"^#\s*(\d+)\s*=\s*([-+]?\d*\.?\d+)$")
WORD_RE = re.compile(r"([A-Z])\s*([-+]?(?:\d+\.?\d*|\.\d+))")
# hyperDENT dosyalarinda grblHAL'e oldugu gibi gecebilen komutlar
PASS_G = {0, 1, 2, 3, 4, 17, 18, 19, 20, 21, 40, 49, 54, 55, 56, 57, 58, 59, 80, 90, 91, 94}
PASS_M = {0, 1, 3, 4, 5, 7, 8, 9}
END_M = {2, 30}
MAX_RACK_TOOL = 6


class TranslationError(Exception):
    def __init__(self, msg: str, line: int | None = None):
        super().__init__(f"satır {line}: {msg}" if line else msg)
        self.line = line


def fmt(v: float) -> str:
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def parse_words(text: str) -> list[tuple[str, float]]:
    return [(L, float(v)) for L, v in WORD_RE.findall(text)]


def param_problems(cfg: MachineConfig) -> list[str]:
    """Olcum/degisim parametrelerinde makineyi tehlikeye sokacak tutarsizliklar."""
    v = cfg.var
    out = []
    if v(4004) >= v(4003):
        out.append(f"#4004 prob alt sınırı ({v(4004):g}) #4003 prob başlangıcının "
                   f"({v(4003):g}) altında olmalı: prob aşağı inmeli")
    if v(4003) >= cfg.safe_z:
        out.append(f"#4003 prob başlangıcı ({v(4003):g}) güvenli Z'nin ({cfg.safe_z:g}) altında olmalı")
    if not cfg.manual_tool_change and v(4010) != 0 and v(4001) <= v(4000):
        out.append(f"#4001 yaklaşma Z ({v(4001):g}) #4000 alma Z'nin ({v(4000):g}) üstünde olmalı")
    if v(4005) <= 0:
        out.append(f"#4005 boy değişimi sınırı ({v(4005):g}) pozitif olmalı")
    return out


class Translator:
    def __init__(self, cfg: MachineConfig, start_tool: int = 0):
        self.cfg = cfg
        self.tool = start_tool      # mildeki takim (Eding #5008)
        self.pending_tool = None    # son T kelimesi
        self.distance_mode = 90
        self.prog_vars: dict = {}   # programin '#n = deger' atamalari
        # Programin kendi modal durumu (makrolardan sonra geri yuklenir)
        self.prog_motion: int | None = None   # 0/1/2/3
        self.prog_feed: float | None = None
        self.prog_speed: float | None = None
        self.prog_spindle = 5                 # 3/4 acik, 5 kapali
        self.prog_coolant: set[int] = set()   # {7, 8}
        self._macro_stopped = False           # makro spindle/sogutmayi kapatti mi
        self._src = None
        self.tool_changes: list[tuple[int, int, int]] = []  # (satir, eski, yeni)

    # ------------------------------------------------------------ yardimcilar
    def _g(self, text: str) -> Gcode:
        return Gcode(src=self._src, text=text)

    def _msg(self, text: str, level: str = "info") -> Message:
        return Message(src=self._src, text=text, level=level)

    def g53(self, motion: str = "G0", feed: float | None = None, **axes: float) -> Gcode:
        """Eding makine koordinatlariyla G53 hareketi."""
        words = " ".join(f"{a}{fmt(self.cfg.mach(a, v))}" for a, v in axes.items())
        f = f" F{fmt(feed)}" if feed else ""
        return self._g(f"G53 {motion} {words}{f}")

    def v(self, n: int) -> float:
        return self.cfg.var(n)

    @property
    def g54(self) -> dict:
        return self.cfg.positions["g54"]

    def out(self, key: str, on: bool) -> Output:
        return Output(src=self._src, port=self.cfg.io[key], on=on, name=key)

    def dwell(self, s: float) -> Gcode:
        return self._g(f"G4 P{fmt(s)}")

    # ------------------------------------------------------------- ana dongu
    def translate(self, lines: Iterable[str]) -> Iterator[Op]:
        for n, raw in enumerate(lines, 1):
            self._src = n
            yield from self.translate_line(raw)

    def translate_line(self, raw: str) -> Iterator[Op]:
        line = raw.strip()
        if not line or line == "%":
            return
        code = line.split(";", 1)[0].strip().upper()
        if code.startswith("/"):                 # blok atlama isareti: Eding'de kapali, satir calisir
            code = code[1:].strip()
        if not code:
            return
        if code.startswith("("):
            yield Comment(src=self._src, text=code.strip("()"))
            return
        # satir ici aciklamalar: 'M100 (GOSUB user_1)', 'N544 (RETRACT TO SAFE HEIGHT)'
        if "(" in code:
            note = " ".join(m.strip() for m in COMMENT_RE.findall(code))
            code = COMMENT_RE.sub(" ", code).strip()
            if "(" in code:                      # kapanmamis parantez: satir sonuna kadar aciklama (Eding)
                code, _, rest = code.partition("(")
                note = (note + " " + rest).strip()
                code = code.strip()
            if ")" in code:
                raise TranslationError(f"açılmamış açıklama parantezi: {line!r}", self._src)
            if note:
                yield Comment(src=self._src, text=note)
            if not code:
                return
        # program numarasi 'O1234': hareket yok
        if re.match(r"^O\s*\d+$", code):
            yield Comment(src=self._src, text=f"program {code}")
            return
        # Eding degisken atamasi '#4100 = 0' (sabit deger): hareket yok. Makine ayarina YAZILMAZ
        # (analiz machine.json'u degistirmesin); yalniz bu cevirinin yerel degiskeni
        m = VAR_SET_RE.match(code)
        if m:
            self.prog_vars[int(m.group(1))] = float(m.group(2))
            yield Comment(src=self._src, text=f"#{m.group(1)} = {m.group(2)}")
            return

        if code.startswith("GOSUB"):
            name = code[5:].strip().lower()
            sub = getattr(self, f"sub_{name}", None)
            if sub is None:
                raise TranslationError(f"bilinmeyen alt program: GOSUB {name}", self._src)
            yield from sub()
            if name != "check_empty_tool":
                yield from self.restore_program_state()
            return

        words = parse_words(code)
        rest = WORD_RE.sub("", code).strip()
        if rest:
            raise TranslationError(f"anlasilmayan ifade: {line!r}", self._src)
        if words and all(L == "N" for L, _ in words):      # yalniz satir numarasi: islem yok
            return

        g_codes = [v for L, v in words if L == "G"]
        m_codes = [int(v) for L, v in words if L == "M"]

        for L, v in words:
            if L == "T":
                self.pending_tool = int(v)

        if 90 in g_codes:
            self.distance_mode = 90
        if 91 in g_codes:
            self.distance_mode = 91
        for g in g_codes:
            if g in (0, 1, 2, 3):
                self.prog_motion = int(g)
        for L, v in words:
            if L == "F":
                self.prog_feed = v
            elif L == "S":
                self.prog_speed = v
        for m in m_codes:
            if m in (3, 4, 5):
                self.prog_spindle = m
            elif m in (7, 8):
                self.prog_coolant.add(m)
            elif m == 9:
                self.prog_coolant.clear()

        # yol modu G61/G64 (Eding): grblHAL kendi koseleme ayarini kullanir, satir dusurulur
        if any(g in (61, 61.1, 64) for g in g_codes):
            others = [(L, v) for L, v in words if not (L == "G" and v in (61, 61.1, 64)) and L != "P"]
            yield Comment(src=self._src, text="yol modu G61/G64 yok sayıldı")
            if not others:
                return
            words = others
            g_codes = [v for L, v in words if L == "G"]
        # G53: Eding makine koordinati -> grblHAL makine koordinati (makine ofseti eklenir)
        if 53 in g_codes:
            axes = {L: v for L, v in words if L in "XYZAB"}
            other = [(L, v) for L, v in words if L not in "XYZABGF"]
            gs = [g for g in g_codes if g != 53]
            if other or any(g not in (0, 1) for g in gs) or not axes:
                raise TranslationError(f"G53 yalnız G0/G1 ve eksenlerle destekleniyor: {line!r}", self._src)
            feed = next((v for L, v in words if L == "F"), None)
            motion = "G1" if (gs and gs[-1] == 1) else "G0"
            if motion == "G1" and not feed:
                feed = self.prog_feed or 300.0
            yield self.g53(motion, feed if motion == "G1" else None, **axes)
            yield from self.restore_program_state(motion_only=True)
            return
        if 30 in g_codes:
            if len(words) != 1:
                raise TranslationError("G30 sadece eksensiz destekleniyor", self._src)
            yield from self.go_g30()
            yield from self.restore_program_state(motion_only=True)
            return

        special = [m for m in m_codes if m in (6, 100, 101)]
        # Ozel komut disindaki kelimeler once gonderilir (orn. 'S22000 M3' gibi)
        keep = [(L, v) for L, v in words
                if not (L == "T" or (L == "M" and int(v) in (6, 100, 101)))]

        for L, v in keep:
            if L == "G" and v not in PASS_G:
                raise TranslationError(f"desteklenmeyen G kodu: G{fmt(v)}", self._src)
            if L == "M" and int(v) not in PASS_M | END_M:
                raise TranslationError(f"desteklenmeyen M kodu: M{int(v)}", self._src)
            if L not in "GMXYZABFSPIJKRN":
                raise TranslationError(f"desteklenmeyen kelime: {L}", self._src)

        if keep:
            yield self._g(" ".join(_word(L, v) for L, v in keep))

        for m in special:
            if m == 6:
                if self.pending_tool is None:
                    raise TranslationError("M6 için T numarası yok", self._src)
                yield from self.change_tool(self.pending_tool)
                self._macro_stopped = False
                self.prog_spindle, self.prog_coolant = 5, set()   # degisim spindle/sogutmayi kapatir
                yield from self.restore_program_state(motion_only=True)
            elif m == 100:
                yield from self.sub_m100()
                yield from self.restore_program_state()
            elif m == 101:
                yield Comment(src=self._src, text="M101 (Eding'de boş makro)")

    # ------------------------------------------- program durumunu geri yukle
    def restore_program_state(self, motion_only: bool = False) -> Iterator[Op]:
        """Makro (takim degisimi, prob, G53 hareketleri) programin modal durumunu
        degistirir: G0/G1, G90/G91, F (prob F50, takim alma F800). Bir sonraki
        program satiri F yazmazsa yanlis hizla kesilmesin diye geri yuklenir.
        motion_only=False ise (M100, GOSUB) program spindle/sogutmayi acik
        biraktiysa yeniden acilir ve devrin oturmasi beklenir."""
        words = []
        if self.prog_motion is not None:
            words.append(f"G{self.prog_motion}")
        words.append(f"G{self.distance_mode}")
        if self.prog_feed:
            words.append(f"F{fmt(self.prog_feed)}")
        yield Comment(src=self._src, text="PROGRAM DURUMU GERİ YÜKLENDİ")
        yield self._g(" ".join(words))
        stopped, self._macro_stopped = self._macro_stopped, False
        if motion_only or not stopped:
            return
        if self.prog_spindle in (3, 4) and self.prog_speed:
            yield self._g(f"S{fmt(self.prog_speed)} M{self.prog_spindle}")
            yield self.dwell(float(self.cfg.spindle.get("ramp_up_s", 1.0)))
        if self.prog_coolant:
            yield self._g(" ".join(f"M{m}" for m in sorted(self.prog_coolant)))

    # ------------------------------------------------- dosyadaki GOSUB'lar
    def sub_check_empty_tool(self) -> Iterator[Op]:
        yield AssertTool(src=self._src, expected=0,
                         text="Program başlamadan önce milde takım olmamalı.")
        if self.tool != 0:
            raise TranslationError(
                f"programa başlarken milde T{self.tool} var (boş olmalı)", self._src)

    def sub_z_safe(self) -> Iterator[Op]:
        yield self.g53(Z=self.cfg.safe_z)

    def sub_azxy_safe(self) -> Iterator[Op]:
        yield self.g53(Z=self.cfg.safe_z, A=self.g54["A"])
        yield self.g53(X=self.v(4020), Y=self.v(4021))

    def go_g30(self) -> Iterator[Op]:
        p = self.cfg.positions["g30"]
        yield self.g53(Z=p["Z"])
        yield self.g53(X=p["X"], Y=p["Y"], A=p["A"], B=p["B"])

    # ------------------------------------------------- macro.cnc karsiliklari
    def sensor_check(self) -> None:
        if self.v(4020) == 0 or self.v(4021) == 0:
            raise TranslationError("takım sensörü konumu ayarlı değil (#4020 #4021)", self._src)
        for msg in param_problems(self.cfg):
            raise TranslationError(msg, self._src)

    def blow_pulse(self) -> Iterator[Op]:
        yield self.out("out_blow", True)
        yield self.dwell(0.5)
        yield self.out("out_blow", False)

    def check_pressure(self, code: int = 0) -> Iterator[Op]:
        yield WaitInput(src=self._src, port=self.cfg.io["in_air_pressure"], state=True,
                        timeout=self.cfg.timing["air_wait_timeout_s"], name="in_air_pressure",
                        text="hava basıncı (düşükse kompresörü açın)")

    def probe_rel(self, purpose: str) -> Probe:
        return Probe(src=self._src, distance=self.v(4004) - self.v(4003),
                     feed=self.cfg.timing["probe_feed"], purpose=purpose)

    def go_sensor(self, move_a: bool) -> Iterator[Op]:
        self.sensor_check()
        yield self._g("M5")
        yield self._g("M9")
        self._macro_stopped = True
        if move_a:
            yield self.g53(Z=self.cfg.safe_z, A=self.g54["A"])
        else:
            yield self.g53(Z=self.cfg.safe_z)
        yield self.g53(X=self.v(4020), Y=self.v(4021))
        yield from self.blow_pulse()
        yield self.g53(Z=self.v(4003))
        # Eding: M56 P61 ile prob hasar kontrolu. grblHAL, prob zaten tetikliyse
        # G38.2'yi hata ile reddeder; ayrica kontrol gerekmez.

    def sub_user_1(self) -> Iterator[Op]:
        """Takim boyu olcumu: sensore deg, is Z'sini #4002 yap (G92)."""
        yield from self.go_sensor(move_a=True)
        yield self.probe_rel("measure")
        yield SetToolLength(src=self._src, work_z=self.v(4002))
        yield self.g53(Z=self.cfg.safe_z)

    def sub_m100(self) -> Iterator[Op]:
        """Takim boyu kontrolu (kirik/asinmis frez)."""
        yield from self.go_sensor(move_a=False)
        yield self.probe_rel("length_check")
        yield LengthCheck(src=self._src, tolerance=self.v(4005), tool=self.tool)
        yield self.g53(Z=self.cfg.safe_z)

    def is_empty_tool(self) -> Iterator[Op]:
        yield from self.go_sensor(move_a=False)
        yield self.probe_rel("check_empty")
        yield self.g53(Z=self.cfg.safe_z)

    def change_tool(self, new: int) -> Iterator[Op]:
        cur = self.tool
        self.tool_changes.append((self._src, cur, new))
        yield Comment(src=self._src, text=f"TAKIM DEĞİŞİMİ T{cur} -> T{new}")
        self.sensor_check()
        manual = self.cfg.manual_tool_change
        if not manual and (self.v(4010) == 0 or self.v(4011) == 0):
            raise TranslationError("takım magazini ayarlı değil (#4010-#4018)", self._src)
        yield self._g("M5")
        yield self._g("M9")

        if new == cur:
            yield self._msg("Takım zaten milde")
        elif manual:
            yield from self.manual_change(cur, new)
        else:
            if new > MAX_RACK_TOOL:
                raise TranslationError(f"T{new}: 1-{MAX_RACK_TOOL} arası takım seçin", self._src)
            yield self.g53(Z=self.cfg.safe_z)
            yield self.g53(A=self.g54["A"], B=self.g54["B"])
            yield self.g53(X=self.v(4020))
            yield from self.drop_tool(cur)
            yield from self.pick_tool(new)

        self.tool = new
        yield SetTool(src=self._src, tool=new)
        yield self._msg(f"T{cur} yerine T{new} takıldı")
        if new != 0:
            yield from self.sub_user_1()
            if manual:
                yield Pause(src=self._src, code=4000 + new,
                            text=f"MANUEL: T{new} takıldı ve ölçüldü, DEVAM ile kesim başlar")
        yield self._g("G0")

    def manual_change(self, cur: int, new: int) -> Iterator[Op]:
        if self.v(4031) == 0 or self.v(4032) == 0:
            raise TranslationError("manuel değişim noktası ayarlı değil (#4031 #4032)", self._src)
        yield self.g53(Z=self.cfg.safe_z)
        yield self.g53(A=self.g54["A"], B=self.g54["B"])
        yield self.g53(X=self.v(4031), Y=self.v(4032))
        if self.v(4033) != 0:
            yield self.g53(Z=self.v(4033))
        yield Pause(src=self._src, code=1000 + new,
                    text=f"MANUEL: T{cur} -> T{new}. Frezi tutun, DEVAM pensi açar")
        yield from self.check_pressure()
        yield self.out("out_clamp_open", True)
        yield self.dwell(0.5)
        yield from self.blow_pulse()
        text = (f"MANUEL: T{new} frezini takın ve tutun, DEVAM pensi kapatır" if new
                else "MANUEL: frezi çıkarın, DEVAM pensi kapatır")
        yield Pause(src=self._src, code=2000 + new, text=text)
        yield self.out("out_clamp_open", False)
        yield self.dwell(1.0)
        yield self.g53(Z=self.cfg.safe_z)

    def _slot_y(self, t: int) -> float:
        return self.v(4010 + t)

    def drop_tool(self, t: int) -> Iterator[Op]:
        if t == 0:
            yield from self.is_empty_tool()
            yield from self.check_pressure()
            yield self.out("out_clamp_open", True)
            yield self.dwell(1.0)
            yield self.g53(Z=self.cfg.safe_z)
            yield self._msg("Takım 0 bırakılıyor")
            return
        yield self.g53(Z=self.cfg.safe_z)
        yield self.g53(A=self.v(4017), B=self.v(4018))
        yield self.g53(X=self.v(4010), Y=self._slot_y(t))
        yield from self.blow_pulse()
        yield self.g53(Z=self.v(4000) + 1)
        yield from self.check_pressure()
        yield self.out("out_clamp_open", True)
        yield self.dwell(1.0)
        yield self.g53(Z=self.cfg.safe_z)
        # Takim magazinde, mil bos: bos mil kontrolu ve kesinti sonrasi durum
        # (Eding #5008) icin hemen T0 kaydedilir.
        yield SetTool(src=self._src, tool=0, released=True)
        yield self.g53(A=self.g54["A"], B=self.g54["B"])
        yield self._msg(f"Takım {t} bırakıldı")
        if self.v(4006) != 0:
            yield self.out("out_clamp_open", False)
            yield from self.is_empty_tool()
            yield self.out("out_clamp_open", True)

    def pick_tool(self, t: int) -> Iterator[Op]:
        yield self._msg(f"Takım {t} alınıyor")
        if t == 0:
            yield self.out("out_clamp_open", False)
            yield self.g53(Z=self.cfg.safe_z)
            yield self.g53(X=self.v(4020), Y=self.v(4021))
            return
        yield self.g53(Z=self.cfg.safe_z)
        yield self.g53(A=self.v(4017), B=self.v(4018))
        yield self.g53(X=self.v(4010), Y=self._slot_y(t))
        yield from self.blow_pulse()
        yield self.g53(Z=self.v(4001))
        yield from self.check_pressure()
        yield self.g53("G1", feed=self.cfg.timing["pick_feed"], Z=self.v(4000))
        yield self.out("out_clamp_open", False)
        yield self.dwell(1.0)
        yield self.g53(Z=self.cfg.safe_z)
        yield self.g53(A=self.g54["A"], B=self.g54["B"])
        yield self.g53(X=self.v(4020), Y=self.v(4021))


def _word(L: str, v: float) -> str:
    if L in "GM" and v == int(v):
        return f"{L}{int(v)}"
    if L in "STNP" and v == int(v):
        return f"{L}{int(v)}"
    return f"{L}{fmt(v)}"
