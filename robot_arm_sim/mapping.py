"""
Kumanda girdisini eklem hedeflerine çeviren saf fonksiyonlar.

Bu modül ne pygame ne de pybullet import eder; bu sayede aynı mantık
ileride gerçek robot kolda (ESP32 hedefi) da değişmeden kullanılabilir
ve kolayca test edilebilir.
"""

from typing import Mapping, Sequence

from .utils import apply_deadzone, clamp, slew_toward


def joint_velocities(
    axes: Sequence[float],
    buttons: Sequence[bool],
    num_joints: int,
    axis_to_joint: Mapping[int, Mapping],
    buttons_to_joint: Mapping[int, tuple],
    deadzone: float,
    joint_speed: float,
    triggers_to_joint: Mapping[int, tuple] | None = None,
) -> list[float]:
    """Eksen, buton ve tetiklerden her eklem için hız (rad/s) hesaplar."""
    velocities = [0.0] * num_joints

    # Çubuk eksenleri
    for axis_index, spec in axis_to_joint.items():
        joint = spec["joint"]
        if axis_index >= len(axes) or not 0 <= joint < num_joints:
            continue  # kumandada bu eksen yok ya da robotta bu eklem yok
        value = apply_deadzone(axes[axis_index], deadzone)
        if spec.get("invert", False):
            value = -value
        velocities[joint] += value * joint_speed * spec.get("scale", 1.0)

    # Buton çiftleri (biri eksi, biri artı yön)
    for joint, (neg_button, pos_button) in buttons_to_joint.items():
        if not 0 <= joint < num_joints:
            continue
        direction = 0.0
        if neg_button is not None and neg_button < len(buttons) and buttons[neg_button]:
            direction -= 1.0
        if pos_button is not None and pos_button < len(buttons) and buttons[pos_button]:
            direction += 1.0
        velocities[joint] += direction * joint_speed

    # Tetik çiftleri (L2/R2 gibi): boştayken -1, sonuna kadar basılıyken +1
    for joint, (neg_axis, pos_axis) in (triggers_to_joint or {}).items():
        if not 0 <= joint < num_joints:
            continue
        amount = trigger_value(axes, pos_axis, deadzone) - trigger_value(axes, neg_axis, deadzone)
        velocities[joint] += amount * joint_speed

    return velocities


def trigger_value(axes: Sequence[float], axis_index, deadzone: float) -> float:
    """Tetik eksenini (-1..1) basılma miktarına (0..1) çevirir."""
    if axis_index is None or axis_index >= len(axes):
        return 0.0
    return max(0.0, apply_deadzone((axes[axis_index] + 1.0) / 2.0, deadzone))


def update_targets(
    targets: Sequence[float],
    velocities: Sequence[float],
    limits: Sequence[tuple],
    dt: float,
) -> list[float]:
    """Hedef açıları hıza göre ilerletir ve eklem limitleri içinde tutar."""
    return [
        clamp(t + v * dt, lo, hi)
        for t, v, (lo, hi) in zip(targets, velocities, limits)
    ]


def slew_commands(
    commanded: Sequence[float],
    targets: Sequence[float],
    max_rate: float,
    dt: float,
) -> list[float]:
    """Gönderilen açıları hedefe sınırlı hızla yaklaştırır (yumuşak hareket)."""
    max_step = max_rate * dt
    return [slew_toward(c, t, max_step) for c, t in zip(commanded, targets)]


def home_targets(
    home_position: Sequence[float],
    limits: Sequence[tuple],
) -> list[float]:
    """
    Home pozisyonunu eklem sayısına uydurur (eksikler 0) ve limitlere sıkıştırır.
    """
    result = []
    for i, (lo, hi) in enumerate(limits):
        value = home_position[i] if i < len(home_position) else 0.0
        result.append(clamp(value, lo, hi))
    return result


def button_pressed_edge(
    buttons: Sequence[bool],
    previous: Sequence[bool],
    index,
) -> bool:
    """Butona bu adımda yeni basıldıysa True (basılı tutmak tekrar tetiklemez)."""
    if index is None or index >= len(buttons):
        return False
    was_down = index < len(previous) and previous[index]
    return bool(buttons[index]) and not was_down
