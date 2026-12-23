"""Gamepad detection and button/direction mappings for Neon Breaker."""

from __future__ import annotations

import pygame

GAMEPAD_BUTTON_A = 0
GAMEPAD_BUTTON_B = 1
GAMEPAD_BUTTON_START = 7
AXIS_DEADZONE = 0.55


def button_action(button: int) -> str | None:
    """Map a gamepad button index to a game action name."""
    if button == GAMEPAD_BUTTON_A:
        return "confirm"
    if button == GAMEPAD_BUTTON_B:
        return "back"
    if button == GAMEPAD_BUTTON_START:
        return "pause"
    return None


def clamp_stick(value: float) -> int:
    """Convert an analog stick or D-pad axis value to -1, 0, or 1."""
    if value > AXIS_DEADZONE:
        return 1
    if value < -AXIS_DEADZONE:
        return -1
    return 0


def hat_direction(value: tuple[int, int]) -> tuple[int, int]:
    """Clamp a joystick hat value to a pair of -1, 0, or 1 values."""
    x = max(-1, min(1, int(value[0])))
    y = max(-1, min(1, int(value[1])))
    return x, y


class Gamepad:
    """Wraps the first connected joystick and polls paddle movement."""

    def __init__(self) -> None:
        self.joystick: pygame.joystick.Joystick | None = None
        self.enabled = False
        self._connect()

    def _connect(self) -> None:
        try:
            if not pygame.joystick.get_init():
                pygame.joystick.init()
            if pygame.joystick.get_count() <= 0:
                return
            joystick = pygame.joystick.Joystick(0)
            joystick.init()
            self.joystick = joystick
            self.enabled = True
        except pygame.error:
            self.joystick = None
            self.enabled = False

    def direction(self) -> int:
        """Return -1 for left, 1 for right, or 0 for neutral/no gamepad."""
        joystick = self.joystick
        if joystick is None:
            return 0
        try:
            if joystick.get_numhats() > 0:
                hat_x = int(joystick.get_hat(0)[0])
                if hat_x != 0:
                    return 1 if hat_x > 0 else -1
            if joystick.get_numaxes() > 0:
                return clamp_stick(float(joystick.get_axis(0)))
        except pygame.error:
            return 0
        return 0
