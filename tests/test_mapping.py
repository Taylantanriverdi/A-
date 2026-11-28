"""Saf eşleme mantığı ve uçtan uca simülasyon testleri.

Çalıştırma:  python -m unittest discover tests
"""

import unittest

from robot_arm_sim import config, mapping
from robot_arm_sim.utils import apply_deadzone, clamp, slew_toward

AXES_CFG = {1: {"joint": 0, "invert": True}, 0: {"joint": 1}}
BTN_CFG = {2: (0, 1)}


class TestUtils(unittest.TestCase):
    def test_clamp(self):
        self.assertEqual(clamp(5, -1, 1), 1)
        self.assertEqual(clamp(-5, -1, 1), -1)
        self.assertEqual(clamp(0.3, -1, 1), 0.3)

    def test_deadzone(self):
        self.assertEqual(apply_deadzone(0.1, 0.15), 0.0)
        self.assertEqual(apply_deadzone(-0.14, 0.15), 0.0)
        self.assertAlmostEqual(apply_deadzone(1.0, 0.15), 1.0)
        self.assertAlmostEqual(apply_deadzone(-1.0, 0.15), -1.0)
        self.assertGreater(apply_deadzone(0.2, 0.15), 0.0)

    def test_slew(self):
        self.assertEqual(slew_toward(0, 10, 1), 1)
        self.assertEqual(slew_toward(0, -10, 1), -1)
        self.assertEqual(slew_toward(0, 0.5, 1), 0.5)


class TestMapping(unittest.TestCase):
    def test_velocities_from_axes_and_buttons(self):
        v = mapping.joint_velocities(
            axes=[1.0, -1.0], buttons=[False, True], num_joints=3,
            axis_to_joint=AXES_CFG, buttons_to_joint=BTN_CFG,
            deadzone=0.15, joint_speed=2.0,
        )
        self.assertAlmostEqual(v[0], 2.0)   # ters çevrilmiş sol Y
        self.assertAlmostEqual(v[1], 2.0)
        self.assertAlmostEqual(v[2], 2.0)   # artı butonu

    def test_missing_axes_and_joints_are_ignored(self):
        v = mapping.joint_velocities(
            axes=[], buttons=[], num_joints=1,
            axis_to_joint={5: {"joint": 0}, 0: {"joint": 9}},
            buttons_to_joint={0: (20, 21)},
            deadzone=0.15, joint_speed=1.0,
        )
        self.assertEqual(v, [0.0])

    def test_targets_are_clamped(self):
        t = mapping.update_targets([0.9], [10.0], [(-1.0, 1.0)], dt=1.0)
        self.assertEqual(t, [1.0])

    def test_home_targets_padded_and_clamped(self):
        h = mapping.home_targets([5.0], [(-1, 1), (-1, 1)])
        self.assertEqual(h, [1, 0.0])

    def test_button_edge(self):
        self.assertTrue(mapping.button_pressed_edge([True], [False], 0))
        self.assertFalse(mapping.button_pressed_edge([True], [True], 0))
        self.assertFalse(mapping.button_pressed_edge([True], [], None))


class FakeController:
    """Gerçek kumanda yerine sabit girdi veren sahte kumanda."""

    def __init__(self, axes, buttons):
        from robot_arm_sim.controller import ControllerState
        self.state = ControllerState(axes=axes, buttons=buttons, hats=[])

    def read(self):
        return self.state


class TestSimulation(unittest.TestCase):
    def test_arm_moves_and_stays_in_limits(self):
        try:
            from robot_arm_sim.app import run
            from robot_arm_sim.simulator import PyBulletSink
        except ImportError as exc:  # pragma: no cover
            self.skipTest(f"pybullet/pygame yok: {exc}")

        sink = PyBulletSink(config, headless=True)
        try:
            self.assertEqual(sink.joint_count(), 7)
            # Sol çubuk tam yukarı (Y = -1) -> eklem 0 artı yönde dönmeli
            axes = [0.0, -1.0, 0.0, 0.0, -1.0, -1.0]
            buttons = [False] * 15
            run(FakeController(axes, buttons), sink, config, duration=1.0)
            q = sink.joint_positions()
            home = mapping.home_targets(config.HOME_POSITION, sink.joint_limits())
            self.assertGreater(q[0], home[0] + 0.2)
            for value, (lo, hi) in zip(q, sink.joint_limits()):
                self.assertGreaterEqual(value, lo - 1e-3)
                self.assertLessEqual(value, hi + 1e-3)
        finally:
            sink.close()


if __name__ == "__main__":
    unittest.main()
