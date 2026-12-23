"""Difficulty modes and their tuning rules for Neon Breaker."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModeRules:
    """Tuning values for one difficulty mode."""

    key: str
    label: str
    starting_lives: int
    max_lives: int
    paddle_width: int
    paddle_expanded_width: int
    ball_base_speed: float
    ball_speed_step: float
    ball_max_base_speed: float
    powerup_chance: float


MODE_ORDER: tuple[str, ...] = ("casual", "standard", "hard")
DEFAULT_MODE = "standard"

MODES: dict[str, ModeRules] = {
    "casual": ModeRules(
        key="casual",
        label="CASUAL",
        starting_lives=4,
        max_lives=5,
        paddle_width=144,
        paddle_expanded_width=204,
        ball_base_speed=390.0,
        ball_speed_step=26.0,
        ball_max_base_speed=550.0,
        powerup_chance=0.24,
    ),
    "standard": ModeRules(
        key="standard",
        label="STANDARD",
        starting_lives=3,
        max_lives=5,
        paddle_width=124,
        paddle_expanded_width=184,
        ball_base_speed=430.0,
        ball_speed_step=32.0,
        ball_max_base_speed=610.0,
        powerup_chance=0.20,
    ),
    "hard": ModeRules(
        key="hard",
        label="HARD",
        starting_lives=2,
        max_lives=5,
        paddle_width=108,
        paddle_expanded_width=160,
        ball_base_speed=470.0,
        ball_speed_step=36.0,
        ball_max_base_speed=660.0,
        powerup_chance=0.18,
    ),
}


def normalize_mode(mode: object) -> str:
    """Return a valid mode key, falling back to Standard."""
    if isinstance(mode, str) and mode in MODES:
        return mode
    return DEFAULT_MODE


def mode_rules(mode: object) -> ModeRules:
    """Return the tuning rules for a mode key or label."""
    if isinstance(mode, str):
        lowered = mode.lower()
        if lowered in MODES:
            return MODES[lowered]
    return MODES[DEFAULT_MODE]


def mode_speed_for_level(level: int, mode: object = DEFAULT_MODE) -> float:
    """Base ball speed for a 1-based level in the given mode."""
    rules = mode_rules(mode)
    level = max(1, int(level))
    return min(
        rules.ball_base_speed + rules.ball_speed_step * (level - 1),
        rules.ball_max_base_speed,
    )
