"""
Kumanda test aracı:  python -m robot_arm_sim.joy_test

Çubukları oynatıp butonlara bastıkça hangi numaranın değiştiğini canlı gösterir.
Bu numaralarla config.py içindeki AXIS_TO_JOINT / BUTTONS_TO_JOINT / HOME_BUTTON
ayarlarını kendi kumandana göre düzenleyebilirsin. Çıkmak için Ctrl+C.
"""

import argparse
import sys
import time

from .controller import GamepadController, NoGamepadError, list_gamepads


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m robot_arm_sim.joy_test")
    parser.add_argument("--joystick-index", type=int, default=0)
    args = parser.parse_args(argv)

    try:
        controller = GamepadController(args.joystick_index)
    except NoGamepadError as exc:
        print(f"HATA: {exc}")
        return 1

    print("Bağlı kumandalar:")
    for i, name in enumerate(list_gamepads()):
        print(f"  [{i}] {name}")
    print(f"\nKullanılan: {controller.name}")
    print(f"Eksen: {controller.num_axes}  Buton: {controller.num_buttons}  Hat: {controller.num_hats}")
    print("Çubukları oynat, butonlara bas. Çıkmak için Ctrl+C.\n")

    try:
        while True:
            s = controller.read()
            axes = " ".join(f"A{i}:{v:+.2f}" for i, v in enumerate(s.axes))
            pressed = [str(i) for i, b in enumerate(s.buttons) if b]
            hats = " ".join(f"H{i}:{h}" for i, h in enumerate(s.hats))
            line = f"{axes} | Basılı butonlar: {','.join(pressed) or '-'} | {hats}"
            sys.stdout.write("\r" + line.ljust(120))
            sys.stdout.flush()
            time.sleep(0.05)
    except KeyboardInterrupt:
        print("\nÇıkılıyor.")
    finally:
        controller.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
