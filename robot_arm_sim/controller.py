"""
Kumanda (gamepad) okuma katmanı.

pygame'e bağımlıdır ama PyBullet'ten tamamen habersizdir. Sadece ham
eksen/buton değerlerini okur; bu değerlerin eklemlere nasıl dönüşeceğine
mapping.py karar verir.
"""

import os
from dataclasses import dataclass, field

# pygame import edilmeden ÖNCE ayarlanmalı:
# - Karşılama yazısını gizle.
# - Pencere odakta değilken de (PyBullet penceresi öndeyken) kumanda okunabilsin.
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")

import pygame  # noqa: E402


def _init_pygame() -> None:
    """Sadece gereken pygame alt sistemlerini başlatır (ses gerekmez)."""
    pygame.display.init()   # olay kuyruğu için gerekli, pencere açmaz
    pygame.joystick.init()


class NoGamepadError(RuntimeError):
    """Sistemde kullanılabilir bir kumanda bulunamadığında fırlatılır."""


@dataclass
class ControllerState:
    """Kumandanın tek bir andaki ham durumu."""

    axes: list[float] = field(default_factory=list)     # -1.0 .. 1.0
    buttons: list[bool] = field(default_factory=list)
    hats: list[tuple[int, int]] = field(default_factory=list)


class GamepadController:
    """pygame üzerinden tek bir kumandayı okur."""

    def __init__(self, joystick_index: int = 0):
        _init_pygame()

        count = pygame.joystick.get_count()
        if count == 0:
            pygame.quit()
            raise NoGamepadError(
                "Hiç kumanda bulunamadı. PS4 kumandasının USB kabloyla veya "
                "Bluetooth ile bağlı olduğundan emin ol, sonra tekrar dene. "
                "(Yardım için README.md -> 'Kumandayı bağlama')"
            )
        if not 0 <= joystick_index < count:
            pygame.quit()
            raise NoGamepadError(
                f"{joystick_index} numaralı kumanda yok. Bağlı kumanda sayısı: {count} "
                f"(geçerli numaralar: 0..{count - 1})."
            )

        self._joystick = pygame.joystick.Joystick(joystick_index)
        self._joystick.init()

    # --- Bilgi -------------------------------------------------------------

    @property
    def name(self) -> str:
        return self._joystick.get_name()

    @property
    def num_axes(self) -> int:
        return self._joystick.get_numaxes()

    @property
    def num_buttons(self) -> int:
        return self._joystick.get_numbuttons()

    @property
    def num_hats(self) -> int:
        return self._joystick.get_numhats()

    # --- Okuma -------------------------------------------------------------

    def read(self) -> ControllerState:
        """Olayları işler ve kumandanın güncel durumunu döndürür."""
        # Olay kuyruğu boşaltılmazsa değerler güncellenmez.
        for event in pygame.event.get():
            if event.type == pygame.JOYDEVICEREMOVED:
                raise NoGamepadError("Kumanda bağlantısı koptu.")

        js = self._joystick
        return ControllerState(
            axes=[js.get_axis(i) for i in range(js.get_numaxes())],
            buttons=[bool(js.get_button(i)) for i in range(js.get_numbuttons())],
            hats=[js.get_hat(i) for i in range(js.get_numhats())],
        )

    def close(self) -> None:
        pygame.joystick.quit()
        pygame.quit()


def list_gamepads() -> list[str]:
    """Bağlı tüm kumandaların isimlerini döndürür (teşhis için)."""
    _init_pygame()
    names = [
        pygame.joystick.Joystick(i).get_name()
        for i in range(pygame.joystick.get_count())
    ]
    return names
