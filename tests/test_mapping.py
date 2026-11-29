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
            self.assertEqual(sink.joint_count(), 6)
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


class TestTriggers(unittest.TestCase):
    def test_trigger_pair(self):
        # L2 boşta (-1), R2 sonuna kadar (+1) -> eklem artı yönde tam hız
        v = mapping.joint_velocities(
            axes=[0, 0, 0, 0, -1.0, 1.0], buttons=[], num_joints=1,
            axis_to_joint={}, buttons_to_joint={}, deadzone=0.15, joint_speed=1.0,
            triggers_to_joint={0: (4, 5)},
        )
        self.assertAlmostEqual(v[0], 1.0)

    def test_trigger_at_rest_does_not_move(self):
        v = mapping.joint_velocities(
            axes=[0, 0, 0, 0, -1.0, -1.0], buttons=[], num_joints=1,
            axis_to_joint={}, buttons_to_joint={}, deadzone=0.15, joint_speed=1.0,
            triggers_to_joint={0: (4, 5)},
        )
        self.assertEqual(v[0], 0.0)


class TestWizard(unittest.TestCase):
    def setUp(self):
        from robot_arm_sim.controller import ControllerState
        self.S = ControllerState

    def test_detect_kinds(self):
        from robot_arm_sim import tus_ata
        rest = [0, 0, 0, 0, -1, -1]
        st = self.S(axes=[0, -0.9, 0, 0, -1, -1], buttons=[False] * 15, hats=[])
        self.assertEqual(tus_ata.detect_input(st, rest, set()), ("axis", 1, -1))
        st = self.S(axes=[0, 0, 0, 0, -1, 0.5], buttons=[False] * 15, hats=[])
        self.assertEqual(tus_ata.detect_input(st, rest, set()), ("trigger", 5))
        st = self.S(axes=[0] * 4 + [-1, -1], buttons=[False] * 9 + [True] + [False] * 5, hats=[])
        self.assertEqual(tus_ata.detect_input(st, rest, set()), ("button", 9))
        self.assertIsNone(tus_ata.detect_input(st, rest, {("button", 9)}))

    def test_save_settings_keeps_user_lines(self):
        import os
        import tempfile
        from robot_arm_sim import tus_ata
        path = os.path.join(tempfile.mkdtemp(), "ayarlarim.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write("JOINT_SPEED = 0.5\n")
        for home in (6, 7):  # iki kez yaz: eski blok değişmeli, kopyalanmamalı
            block = tus_ata.render_block({1: {"joint": 0, "invert": True, "scale": 1.0}},
                                         {4: (9, 10)}, {5: (4, 5)}, home)
            tus_ata.save_settings(block, path)
        ns = {}
        exec(open(path, encoding="utf-8").read(), ns)
        self.assertEqual(ns["JOINT_SPEED"], 0.5)
        self.assertEqual(ns["HOME_BUTTON"], 7)
        self.assertEqual(ns["TRIGGERS_TO_JOINT"], {5: (4, 5)})
        self.assertEqual(open(path, encoding="utf-8").read().count(tus_ata.BEGIN_MARK), 1)


class TestKeyboard(unittest.TestCase):
    def test_keys_become_virtual_buttons(self):
        from robot_arm_sim.keyboard_input import KeyboardController, help_lines
        events = {}
        kb = KeyboardController(lambda: events, {0: ("a", "q"), 1: ("s", "w")}, " ")
        events.update({ord("q"): 1 | 2})          # Q basıldı
        st = kb.read()
        v = mapping.joint_velocities(st.axes, st.buttons, 2, kb.mapping["axes"], kb.mapping["buttons"],
                                     0.15, 1.0, kb.mapping["triggers"])
        self.assertEqual(v, [1.0, 0.0])
        events.clear(); events.update({ord("q"): 4, ord(" "): 1 | 2})   # Q bırakıldı, boşluk basıldı
        st = kb.read()
        self.assertFalse(st.buttons[1])
        self.assertTrue(st.buttons[kb.mapping["home"]])
        self.assertTrue(any("BOSLUK" in l for l in help_lines({0: ("a", "q")}, ["taban"], " ")))


class TestServoLoad(unittest.TestCase):
    def test_servos_within_safe_load(self):
        """Kol yatay uzanmışken hiçbir servo gücünün yarısından fazlasını kullanmamalı."""
        try:
            from robot_arm_sim import tork
        except ImportError as exc:  # pragma: no cover
            self.skipTest(str(exc))
        for name, servo, need, stall, ratio in tork.worst_case_report():
            self.assertLessEqual(ratio, tork.SAFE_RATIO, f"{name} ({servo}) %{ratio * 100:.0f}")

    def test_run_can_continue_from_current_pose(self):
        """Kumanda kopunca klavyeye geçerken kol başlangıca atlamamalı."""
        try:
            from robot_arm_sim.app import run
            from robot_arm_sim.simulator import PyBulletSink
        except ImportError as exc:  # pragma: no cover
            self.skipTest(str(exc))
        sink = PyBulletSink(config, headless=True)
        try:
            start = [0.5, 0.3, -0.4, 0.0, 0.2, 0.0]
            sink.reset_to(start)
            idle = FakeController([0.0] * 6, [False] * 15)
            run(idle, sink, config, duration=0.3, start=start)
            for a, b in zip(sink.joint_positions(), start):
                self.assertAlmostEqual(a, b, delta=0.05)
        finally:
            sink.close()


if __name__ == "__main__":
    unittest.main()
