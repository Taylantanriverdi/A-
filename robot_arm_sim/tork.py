"""
Servo yük hesabı:  python -m robot_arm_sim.tork

Kolu en zor duruşta (dümdüz yatay uzanmış) tutmak için her servonun
vermesi gereken torku hesaplar ve servonun gücüyle karşılaştırır.
Kütleler 3D tasarımdan hesaplanmıştır (robot_kol.urdf).

Kural: sürekli yük servonun durma torkunun %50'sini geçmemeli; geçerse
servo ısınır, titrer ve ömrü kısalır.
"""

import math
import sys

from . import config

SAFE_RATIO = 0.5


def gravity_torques(urdf_path: str, q: list[float]) -> list[float]:
    """Verilen duruşu hareketsiz tutmak için gereken eklem torkları (N·m)."""
    import pybullet as p
    cid = p.connect(p.DIRECT)
    try:
        p.setGravity(0, 0, -9.81, physicsClientId=cid)
        robot = p.loadURDF(urdf_path, useFixedBase=True, physicsClientId=cid)
        zeros = [0.0] * len(q)
        return list(p.calculateInverseDynamics(robot, list(q), zeros, zeros, physicsClientId=cid))
    finally:
        p.disconnect(cid)


def worst_case_report(urdf_path: str | None = None):
    """Her eklem için (ad, servo, gereken tork, servo torku, oran) listesi."""
    urdf = urdf_path or config.URDF_PATH
    q = [0.0, math.pi / 2, 0.0, 0.0, 0.0, 0.0]          # omuz 90°: kol yatay
    tau = gravity_torques(urdf, q)
    rows = []
    for i, t in enumerate(tau):
        servo = config.SERVOS[i]
        stall = config.SERVO_STALL_TORQUE[servo]
        rows.append((config.KEYBOARD_JOINT_NAMES[i], servo, abs(t), stall, abs(t) / stall))
    return rows


def main() -> int:
    rows = worst_case_report()
    print("Kol yatay uzanmışken servolara binen yük (6 V):\n")
    print(f"{'Eklem':16s} {'Servo':8s} {'Gereken':>10s} {'Servo gücü':>12s} {'Oran':>6s}")
    ok = True
    for name, servo, need, stall, ratio in rows:
        flag = "" if ratio <= SAFE_RATIO else "  <-- FAZLA"
        ok &= ratio <= SAFE_RATIO
        print(f"{name:16s} {servo:8s} {need * 10.2:7.1f} kg·cm {stall * 10.2:9.1f} kg·cm {ratio * 100:5.0f}%{flag}")
    print("\nSonuç:", "Bütün servolar güvenli sınırda." if ok else "Bazı servolar zorlanıyor!")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
