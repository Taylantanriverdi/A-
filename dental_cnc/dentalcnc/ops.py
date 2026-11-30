"""Cevirmenin urettigi islemler.

Cevirici bir hyperDENT/Eding dosyasini bu islemlerin akisina donusturur.
- Gonderici (PC yazilimi) bunlari grblHAL'e sirayla yollar, beklemeleri ve
  kontrolleri karttan gelen cevaplarla yurutur.
- render.py ayni akisi duz grblHAL G-code metnine cevirir.
- simulator.py akisi donanim olmadan dogrular.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class Op:
    src: Optional[int] = None  # kaynak dosyadaki satir numarasi


@dataclass
class Gcode(Op):
    text: str = ""


@dataclass
class Comment(Op):
    text: str = ""


@dataclass
class Message(Op):
    """level: info | warn | error (error isi durdurur)."""
    text: str = ""
    level: str = "info"


@dataclass
class Pause(Op):
    """M0: operator onayi bekler. code = panel icin istek kodu (Eding #4034)."""
    text: str = ""
    code: int = 0


@dataclass
class Output(Op):
    """Dijital cikis (M64/M65). Hareket bittikten sonra uygulanir."""
    port: int = 0
    on: bool = True
    name: str = ""


@dataclass
class WaitInput(Op):
    """Giris belirtilen duruma gelene kadar bekle (M66)."""
    port: int = 0
    state: bool = True
    timeout: float = 60.0
    name: str = ""
    text: str = ""


@dataclass
class Probe(Op):
    """Simdiki konumdan Z yonunde goreceli prob (G38.2)."""
    distance: float = 0.0
    feed: float = 50.0
    purpose: str = ""  # "measure" | "check_empty" | "length_check"


@dataclass
class SetToolLength(Op):
    """Prob temas noktasinda is Z'sini ayarla (Eding: G92 Z#4002)."""
    work_z: float = 0.0


@dataclass
class LengthCheck(Op):
    """M100: son prob ile kayitli referansi karsilastir, fark > tolerans ise hata."""
    tolerance: float = 0.2
    tool: int = 0


@dataclass
class SetTool(Op):
    """Mildeki takim numarasini kaydet (grblHAL: M61 Qn).

    released=True: takim degisiminin ortasinda eski takim magazine birakildi
    (mil artik bos). Takim degisimi listesine ayri adim olarak yazilmaz.
    """
    tool: int = 0
    released: bool = False


@dataclass
class AssertTool(Op):
    """Mildeki takim beklenenden farkliysa hata."""
    expected: int = 0
    text: str = ""
