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

    try:
        controller = GamepadController(args.joystick_index)
    except NoGamepadError as exc:
        log.error("%s", exc)
        return 1

    log.info("Kumanda      : %s", controller.name)
    log.info("Eksen sayısı : %d  |  Buton: %d  |  Yön tuşu (hat): %d",
             controller.num_axes, controller.num_buttons, controller.num_hats)

    from .simulator import PyBulletSink

    try:
        sink = PyBulletSink(config, urdf_path=args.urdf, headless=args.headless)
    except RuntimeError as exc:
        log.error("%s", exc)
        controller.close()
        return 1

    log.info("URDF         : %s", sink.urdf_path)
    log.info("Eklem sayısı : %d  (%s)", sink.joint_count(), ", ".join(sink.joint_names()))
    log.info("Kapatmak için Ctrl+C. Başlangıç pozisyonu için buton %s.", config.HOME_BUTTON)

    try:
        run(controller, sink, config, duration=args.duration)
    except KeyboardInterrupt:
        log.info("Ctrl+C alındı, kapatılıyor...")
    except NoGamepadError as exc:
        log.error("%s", exc)
        return 1
    finally:
        sink.close()        # p.disconnect()
        controller.close()  # pygame.quit()
        log.info("Temiz kapanış tamam.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
