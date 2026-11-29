"""
Giriş noktası:  python -m robot_arm_sim

Seçenekler için:  python -m robot_arm_sim --help
"""

import argparse
import sys

from . import config
from .utils import setup_logging


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m robot_arm_sim",
        description="PS4 kumandasıyla PyBullet'te robot kol kontrolü.",
    )
    parser.add_argument("--joystick-index", type=int, default=config.JOYSTICK_INDEX,
                        help="Birden fazla kumanda varsa hangisi kullanılacak (varsayılan: %(default)s)")
    parser.add_argument("--urdf", default=None,
                        help="Farklı bir URDF dosyası yükle (varsayılan: config.URDF_PATH)")
    parser.add_argument("--headless", action="store_true",
                        help="Pencere açmadan çalış, sadece konsola yaz")
    parser.add_argument("--duration", type=float, default=None,
                        help="Bu kadar saniye sonra kendiliğinden kapan (test için)")
    parser.add_argument("-v", "--verbose", action="store_true", help="Ayrıntılı log")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    log = setup_logging(args.verbose)

    # İçe aktarmalar burada: --help gibi durumlarda pygame/pybullet yüklenmesin.
    from .app import run
    from .controller import GamepadController, NoGamepadError

    from .simulator import PyBulletSink

    controller = None
    try:
        controller = GamepadController(args.joystick_index)
    except NoGamepadError as exc:
        log.warning("%s", exc)
        if args.headless:
            log.error("Pencere olmadan (--headless) klavye kullanılamaz, çıkılıyor.")
            return 1
        log.warning("Kumanda olmadan devam ediliyor: kolu KLAVYE ile oynatabilirsin.")

    if controller is not None:
        log.info("Kumanda      : %s", controller.name)
        log.info("Eksen sayısı : %d  |  Buton: %d  |  Yön tuşu (hat): %d",
                 controller.num_axes, controller.num_buttons, controller.num_hats)

    try:
        sink = PyBulletSink(config, urdf_path=args.urdf, headless=args.headless)
    except RuntimeError as exc:
        log.error("%s", exc)
        if controller is not None:
            controller.close()
        return 1

    def keyboard():
        from .keyboard_input import KeyboardController, help_lines
        lines = help_lines(config.KEYBOARD_TO_JOINT, config.KEYBOARD_JOINT_NAMES, config.KEYBOARD_HOME)
        for line in lines:
            log.info("%s", line)
        sink.show_text(lines)
        return KeyboardController(sink.keyboard_events, config.KEYBOARD_TO_JOINT, config.KEYBOARD_HOME)

    if controller is None:
        controller = keyboard()

    log.info("URDF         : %s", sink.urdf_path)
    log.info("Eklem sayısı : %d  (%s)", sink.joint_count(), ", ".join(sink.joint_names()))
    log.info("Kapatmak için Ctrl+C ya da simülasyon penceresini kapat.")

    try:
        try:
            run(controller, sink, config, duration=args.duration)
        except NoGamepadError as exc:          # kumanda çalışırken koptu
            log.warning("%s", exc)
            controller.close()
            if args.headless:
                return 1
            log.warning("Klavyeye geçiliyor; kol kaldığı yerden devam ediyor.")
            controller = keyboard()
            run(controller, sink, config, duration=args.duration, start=sink.joint_positions())
    except KeyboardInterrupt:
        log.info("Ctrl+C alındı, kapatılıyor...")
    finally:
        sink.close()        # p.disconnect()
        controller.close()  # pygame.quit()
        log.info("Temiz kapanış tamam.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
