"""
PyBullet simülasyonu.

PyBullet'e bağımlıdır ama pygame'den habersizdir. RobotSink arayüzünü
uygular; yani "eklemlere şu açıları uygula" komutunu alıp simülasyondaki
kola uygular.
"""

import os

import pybullet as p
import pybullet_data

from .sink import RobotSink

# Kontrol edilebilir eklem türleri (sabit eklemler atlanır).
_MOVABLE_JOINT_TYPES = (p.JOINT_REVOLUTE, p.JOINT_PRISMATIC)


class PyBulletSink(RobotSink):
    """URDF'ten yüklenen bir kolu PyBullet'te POSITION_CONTROL ile sürer."""

    def __init__(self, cfg, urdf_path: str | None = None, headless: bool = False):
        self._cfg = cfg
        self._client = p.connect(p.DIRECT if headless else p.GUI)
        if self._client < 0:
            raise RuntimeError("PyBullet'e bağlanılamadı (GUI açılamadı mı?). --headless deneyebilirsin.")

        p.setAdditionalSearchPath(pybullet_data.getDataPath(), physicsClientId=self._client)
        p.setGravity(0, 0, cfg.GRAVITY, physicsClientId=self._client)
        p.setTimeStep(1.0 / (cfg.CONTROL_HZ * cfg.PHYSICS_STEPS_PER_CONTROL), physicsClientId=self._client)

        if not headless:
            p.configureDebugVisualizer(p.COV_ENABLE_GUI, 0, physicsClientId=self._client)
            # PyBullet'in kendi tuş kısayollarını kapat (klavye ile kol kontrolü için)
            p.configureDebugVisualizer(p.COV_ENABLE_KEYBOARD_SHORTCUTS, 0, physicsClientId=self._client)
            p.resetDebugVisualizerCamera(
                cfg.CAMERA_DISTANCE, cfg.CAMERA_YAW, cfg.CAMERA_PITCH, cfg.CAMERA_TARGET,
                physicsClientId=self._client,
            )

        p.loadURDF("plane.urdf", physicsClientId=self._client)

        # Elektronik plaka (ESP32, PCA9685, güç kaynağı, kablolar) — sadece görsel
        scene = getattr(cfg, "ELECTRONICS_URDF", None)
        if scene and getattr(cfg, "SHOW_ELECTRONICS", True) and os.path.exists(scene):
            p.loadURDF(scene, useFixedBase=True, physicsClientId=self._client)

        path = urdf_path or cfg.URDF_PATH
        self.urdf_path = path
        try:
            self._robot = p.loadURDF(
                path,
                basePosition=cfg.URDF_BASE_POSITION,
                useFixedBase=cfg.URDF_FIXED_BASE,
                physicsClientId=self._client,
            )
        except p.error as exc:
            p.disconnect(self._client)
            hint = "" if os.path.exists(path) else " (dosya bulunamadı)"
            raise RuntimeError(f"URDF yüklenemedi: {path}{hint}") from exc

        self._read_joints()

    def _read_joints(self) -> None:
        """URDF'teki hareketli eklemleri ve limitlerini çıkarır."""
        self._joint_ids: list[int] = []
        self._names: list[str] = []
        self._limits: list[tuple[float, float]] = []
        fallback = self._cfg.CONTINUOUS_JOINT_LIMIT

        for i in range(p.getNumJoints(self._robot, physicsClientId=self._client)):
            info = p.getJointInfo(self._robot, i, physicsClientId=self._client)
            if info[2] not in _MOVABLE_JOINT_TYPES:
                continue
            lo, hi = info[8], info[9]
            if lo >= hi:  # limit tanımsız (sürekli eklem)
                lo, hi = -fallback, fallback
            self._joint_ids.append(i)
            self._names.append(info[1].decode("utf-8"))
            self._limits.append((lo, hi))

        if not self._joint_ids:
            p.disconnect(self._client)
            raise RuntimeError(f"URDF'te hareketli eklem yok: {self.urdf_path}")

        # Motor gücü: config'teki servo torkları eklem sayısına uyuyorsa onları kullan
        # (kol ağırsa gerçekteki gibi sarkar); uymuyorsa (ör. KUKA) genel MOTOR_FORCE.
        torques = getattr(self._cfg, "JOINT_MAX_TORQUE", None)
        if torques and len(torques) == len(self._joint_ids):
            self._forces = list(torques)
        else:
            self._forces = [self._cfg.MOTOR_FORCE] * len(self._joint_ids)

    # --- RobotSink ---------------------------------------------------------

    def joint_count(self) -> int:
        return len(self._joint_ids)

    def joint_limits(self) -> list[tuple[float, float]]:
        return list(self._limits)

    def joint_names(self) -> list[str]:
        return list(self._names)

    def reset_to(self, positions: list[float]) -> None:
        """Eklemleri fizik çalıştırmadan doğrudan verilen açılara koyar (başlangıç için)."""
        for jid, q in zip(self._joint_ids, positions):
            p.resetJointState(self._robot, jid, q, physicsClientId=self._client)
        self.apply_joint_targets(positions)

    def apply_joint_targets(self, targets: list[float]) -> None:
        cfg = self._cfg
        for jid, q, force in zip(self._joint_ids, targets, self._forces):
            p.setJointMotorControl2(
                self._robot, jid, p.POSITION_CONTROL,
                targetPosition=q,
                force=force,
                positionGain=cfg.MOTOR_POSITION_GAIN,
                maxVelocity=cfg.MOTOR_MAX_VELOCITY,
                physicsClientId=self._client,
            )

    def step(self) -> None:
        for _ in range(self._cfg.PHYSICS_STEPS_PER_CONTROL):
            p.stepSimulation(physicsClientId=self._client)

    def joint_positions(self) -> list[float]:
        """Simülasyondaki gerçek eklem açıları."""
        states = p.getJointStates(self._robot, self._joint_ids, physicsClientId=self._client)
        return [s[0] for s in states]

    def keyboard_events(self) -> dict:
        """Simülasyon penceresindeki tuş olayları: {tuş kodu: durum bitleri}."""
        return p.getKeyboardEvents(physicsClientId=self._client)

    def show_text(self, lines: list[str], position=(-0.30, 0.0, 0.12)) -> None:
        """Sahneye yardım yazısı ekler (sadece pencereli modda görünür)."""
        x, y, z = position
        for i, line in enumerate(lines):
            p.addUserDebugText(line, [x, y, z + 0.022 * (len(lines) - i)], textColorRGB=[0.1, 0.1, 0.1],
                               textSize=1.2, physicsClientId=self._client)

    def is_alive(self) -> bool:
        return p.isConnected(self._client)

    def close(self) -> None:
        if p.isConnected(self._client):
            p.disconnect(self._client)
