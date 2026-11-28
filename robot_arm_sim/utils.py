"""Küçük yardımcı fonksiyonlar. Harici kütüphaneye bağımlı değildir."""

import logging


def clamp(value: float, low: float, high: float) -> float:
    """Değeri [low, high] aralığına sıkıştırır."""
    return max(low, min(high, value))


def apply_deadzone(value: float, deadzone: float) -> float:
    """
    Ölü bölgeyi uygular ve kalan aralığı 0..1'e yeniden ölçekler.
    Böylece ölü bölgenin hemen dışında hareket 0'dan yumuşakça başlar.
    """
    if deadzone >= 1.0:
        return 0.0
    magnitude = abs(value)
    if magnitude < deadzone:
        return 0.0
    scaled = (magnitude - deadzone) / (1.0 - deadzone)
    scaled = min(scaled, 1.0)
    return scaled if value > 0 else -scaled


def slew_toward(current: float, target: float, max_step: float) -> float:
    """Mevcut değeri hedefe en fazla max_step kadar yaklaştırır."""
    delta = target - current
    if delta > max_step:
        return current + max_step
    if delta < -max_step:
        return current - max_step
    return target


def setup_logging(verbose: bool = False) -> logging.Logger:
    """Konsol loglamasını ayarlar ve paket logger'ını döndürür."""
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )
    return logging.getLogger("robot_arm_sim")
