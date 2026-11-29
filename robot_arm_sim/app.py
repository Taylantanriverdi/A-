"""
Ana kontrol döngüsü: kumanda -> eşleme -> çıktı (RobotSink).

Ne pygame ne pybullet import eder; kumanda ve çıktı nesneleri dışarıdan
verilir. Böylece aynı döngü simülasyonla da, gelecekteki gerçek kolla da çalışır.
"""

import logging
import time

from . import mapping

log = logging.getLogger("robot_arm_sim")


def run(controller, sink, cfg, duration: float | None = None, start: list[float] | None = None) -> None:
    """
    controller : read() -> ControllerState döndüren nesne
    sink       : RobotSink uygulaması
    duration   : saniye; None ise Ctrl+C'ye (veya pencere kapanana) kadar çalışır
    start      : kolun şu anki açıları; verilirse kol başlangıç duruşuna atlatılmaz
    """
    dt = 1.0 / cfg.CONTROL_HZ
    limits = sink.joint_limits()
    n = sink.joint_count()

    home = mapping.home_targets(cfg.HOME_POSITION, limits)
    if start is not None:
        targets = list(start)     # kaldığı yerden devam
        commanded = list(start)
    else:
        targets = list(home)      # kumandanın istediği açı
        commanded = list(home)    # yumuşatılmış, gerçekten gönderilen açı
        if hasattr(sink, "reset_to"):
            sink.reset_to(home)
        else:
            sink.apply_joint_targets(home)

    # Kontrolcü kendi eşlemesini getirebilir (ör. klavye); yoksa config'teki kumanda eşlemesi
    m = getattr(controller, "mapping", None) or {
        "axes": cfg.AXIS_TO_JOINT, "buttons": cfg.BUTTONS_TO_JOINT,
        "triggers": getattr(cfg, "TRIGGERS_TO_JOINT", {}), "home": cfg.HOME_BUTTON,
    }
    quit_button = None if getattr(controller, "mapping", None) else cfg.QUIT_BUTTON

    previous_buttons: list[bool] = []
    start = time.monotonic()
    next_tick = start
    last_status = start

    while sink.is_alive():
        now = time.monotonic()
        if duration is not None and now - start >= duration:
            log.info("Süre doldu (%.1f s), çıkılıyor.", duration)
            break

        state = controller.read()

        if mapping.button_pressed_edge(state.buttons, previous_buttons, quit_button):
            log.info("Çıkış butonuna basıldı.")
            break

        if mapping.button_pressed_edge(state.buttons, previous_buttons, m["home"]):
            log.info("Başlangıç pozisyonuna dönülüyor.")
            targets = list(home)
        else:
            velocities = mapping.joint_velocities(
                state.axes, state.buttons, n,
                m["axes"], m["buttons"],
                cfg.DEADZONE, cfg.JOINT_SPEED,
                m["triggers"],
            )
            targets = mapping.update_targets(targets, velocities, limits, dt)

        previous_buttons = state.buttons
        commanded = mapping.slew_commands(commanded, targets, cfg.MAX_SLEW_RATE, dt)
        sink.apply_joint_targets(commanded)
        sink.step()

        if cfg.STATUS_LOG_INTERVAL and now - last_status >= cfg.STATUS_LOG_INTERVAL:
            last_status = now
            log.info("Eklemler (rad): %s", " ".join(f"{q:+.2f}" for q in commanded))

        # Sabit frekansta çalış; geride kalırsak yetişmeye çalışma, saati sıfırla.
        next_tick += dt
        sleep_for = next_tick - time.monotonic()
        if sleep_for > 0:
            time.sleep(sleep_for)
        else:
            next_tick = time.monotonic()
    else:
        log.info("Simülasyon penceresi kapatıldı.")
