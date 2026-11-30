"""machine.json'dan grblHAL $ ayarlarini uretir (ilk devreye alma icin taslak)."""
from __future__ import annotations

from .config import AXES, MachineConfig


def grbl_settings(cfg: MachineConfig) -> list[str]:
    ax = cfg.axes
    lines = ["; grblHAL ayar taslagi - Eding cnc.ini degerlerinden"]
    for i, a in enumerate(AXES):
        lines.append(f"${100 + i}={ax[a]['steps_per_unit']:.4f}  ; {a} adim/birim")
    for i, a in enumerate(AXES):
        lines.append(f"${110 + i}={ax[a]['max_rate']:.1f}  ; {a} maks. hiz (birim/dk)")
    for i, a in enumerate(AXES):
        lines.append(f"${120 + i}={ax[a]['accel']:.1f}  ; {a} ivme (birim/s^2)")
    for i, a in enumerate(AXES):
        travel = ax[a]["max"] - ax[a]["min"]
        lines.append(f"${130 + i}={travel:.3f}  ; {a} maks. strok")
    neg_mask = sum(1 << i for i, a in enumerate(AXES) if ax[a]["home_dir"] == "-")
    lines += [
        f"$23={neg_mask}  ; homing yon maskesi (A,B negatif)",
        "$22=1  ; homing acik",
        "$20=1  ; yazilim limitleri acik",
        "$44=4  ; homing 1. adim: Z",
        "$45=1  ; homing 2. adim: X",
        "$46=2  ; homing 3. adim: Y",
        "$47=8  ; homing 4. adim: A",
        "$48=16  ; homing 5. adim: B",
        f"$30={cfg.spindle['rpm_max']:.0f}  ; spindle maks. devir",
        f"$31={cfg.spindle['rpm_min']:.0f}  ; spindle min. devir",
        f"$33={cfg.spindle['pwm_freq']}  ; spindle PWM frekansi (Hz)",
        "; NOT: B ekseni sonsuz donuslu; soft limit gerekirse ayri ele alinacak.",
        "; NOT: Homing hizlari, pull-off ve pin inversiyonlari baglanti asamasinda.",
    ]
    return lines
