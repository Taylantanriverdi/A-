"""
Klavye ile kontrol (kumanda bulunamadığında yedek giriş).

Ne pygame ne pybullet import eder: tuş olaylarını dışarıdan verilen bir
fonksiyondan alır (simülasyonda PyBulletSink.keyboard_events). Tuşları
"sanal butonlara" çevirir; böylece ana döngü kumandayla aynı şekilde çalışır.
"""

from .controller import ControllerState

KEY_IS_DOWN = 1  # PyBullet tuş durumu biti: tuş basılı


class KeyboardController:
    name = "Klavye"
    num_axes = 0
    num_hats = 0

    def __init__(self, events_fn, keyboard_to_joint: dict, home_key: str):
        self._events_fn = events_fn
        self._keys: list[int] = []          # sanal buton sırası -> tuş kodu
        buttons = {}
        for joint, (neg, pos) in keyboard_to_joint.items():
            buttons[joint] = (self._add(neg), self._add(pos))
        self.mapping = {"axes": {}, "buttons": buttons, "triggers": {}, "home": self._add(home_key)}
        self._down: set[int] = set()

    def _add(self, key: str) -> int:
        self._keys.append(ord(key.lower()))
        return len(self._keys) - 1

    @property
    def num_buttons(self) -> int:
        return len(self._keys)

    def read(self) -> ControllerState:
        for code, state in self._events_fn().items():
            if state & KEY_IS_DOWN:
                self._down.add(code)
            else:
                self._down.discard(code)
        return ControllerState(axes=[], buttons=[k in self._down for k in self._keys], hats=[])

    def close(self) -> None:
        pass


def help_lines(keyboard_to_joint: dict, joint_names: list, home_key: str) -> list[str]:
    """Ekranda ve konsolda gösterilecek tuş listesi."""
    lines = ["KLAVYE (simulasyon penceresine tikla):"]
    for joint, (neg, pos) in keyboard_to_joint.items():
        name = joint_names[joint] if joint < len(joint_names) else f"eklem {joint}"
        lines.append(f"  {pos.upper()} / {neg.upper()} : {name}")
    lines.append(f"  {'BOSLUK' if home_key == ' ' else home_key.upper()} : baslangic pozisyonu")
    return lines
