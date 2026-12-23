"""Tuning constants, palette, and shared enums for Neon Breaker."""

from __future__ import annotations

from enum import StrEnum

from .modes import DEFAULT_MODE, mode_speed_for_level
from .version import VERSION as VERSION

# ---------------------------------------------------------------------------
# Window / loop
# ---------------------------------------------------------------------------
WIDTH = 960
HEIGHT = 720
FPS = 60
TITLE = "NEON BREAKER"

# ---------------------------------------------------------------------------
# Arena / HUD layout
# ---------------------------------------------------------------------------
HUD_HEIGHT = 68
ARENA_LEFT = 24
ARENA_RIGHT = WIDTH - 24
ARENA_TOP = 76

# Paddle
PADDLE_Y = 654
PADDLE_WIDTH = 124
PADDLE_EXPANDED_WIDTH = 184
PADDLE_HEIGHT = 14
PADDLE_SPEED = 760.0
PADDLE_ENGLISH = 0.14

# Ball
BALL_RADIUS = 8.0
BALL_BASE_SPEED = 430.0
BALL_SPEED_STEP = 32.0
BALL_MAX_BASE_SPEED = 610.0
BALL_SPEED_CAP = 760.0
LAUNCH_ANGLE_DEG = 26.0
MAX_BOUNCE_ANGLE_DEG = 62.0
MIN_VERTICAL_FACTOR = 0.24
TRAIL_LENGTH = 14
MAX_SUBSTEP = 4.0
MAX_BALLS = 6
MULTIBALL_OFFSETS = (-28.0, 28.0)
MULTIBALL_MAX_ANGLE_DEG = 68.0

# Bricks
BRICK_COLS = 12
BRICK_W = 66
BRICK_H = 26
BRICK_GAP = 6
BRICK_LEFT = (WIDTH - (BRICK_COLS * BRICK_W + (BRICK_COLS - 1) * BRICK_GAP)) // 2
BRICK_TOP = 108
BRICK_ROW_STEP = 34
MAX_LEVEL_ROWS = 7

# Rules
STARTING_LIVES = 3
MAX_LIVES = 5
MAX_COMBO_MULTIPLIER = 8
POWERUP_CHANCE = 0.2
POWERUP_SPEED = 150.0
POWERUP_SIZE = 28
EFFECT_DURATION = 12.0
SLOW_FACTOR = 0.68
LEVEL_CLEAR_DELAY = 2.8
TOAST_DURATION = 1.4
BANNER_DURATION = 1.8
INITIALS_LENGTH = 3
LEADERBOARD_SIZE = 5

# ---------------------------------------------------------------------------
# Colors (hex strings are converted to pygame.Color where needed)
# ---------------------------------------------------------------------------
COLORS: dict[str, str] = {
    "bg_top": "#040611",
    "bg_bottom": "#0d0b25",
    "grid": "#14233f",
    "grid_bright": "#1d3458",
    "cyan": "#27f5ff",
    "magenta": "#ff3ea5",
    "pink": "#ff5c8a",
    "yellow": "#ffe45e",
    "lime": "#7cff6b",
    "purple": "#a56bff",
    "orange": "#ff8a3d",
    "blue": "#5b8cff",
    "gold": "#ffd166",
    "silver": "#e8ecff",
    "white": "#f4f7ff",
    "muted": "#8b97c2",
    "dim": "#46527a",
    "red": "#ff4d6d",
    "panel": "#0a1228",
}

# ---------------------------------------------------------------------------
# Brick types
# ---------------------------------------------------------------------------
BRICK_TYPES: dict[str, dict[str, object]] = {
    "c": {"color": "cyan", "hp": 1, "points": 50},
    "m": {"color": "magenta", "hp": 1, "points": 60},
    "y": {"color": "yellow", "hp": 1, "points": 70},
    "l": {"color": "lime", "hp": 1, "points": 80},
    "p": {"color": "purple", "hp": 1, "points": 90},
    "o": {"color": "orange", "hp": 1, "points": 100},
    "b": {"color": "blue", "hp": 1, "points": 110},
    "T": {"color": "gold", "hp": 2, "points": 120},
    "H": {"color": "silver", "hp": 3, "points": 180},
}

# ---------------------------------------------------------------------------
# Power-ups
# ---------------------------------------------------------------------------
POWERUP_WEIGHTS: dict[str, int] = {
    "wide": 30,
    "slow": 25,
    "multi": 32,
    "life": 13,
}

POWERUP_INFO: dict[str, dict[str, str]] = {
    "wide": {"color": "cyan", "label": "WIDE PADDLE"},
    "slow": {"color": "blue", "label": "SLOW MOTION"},
    "multi": {"color": "magenta", "label": "MULTIBALL"},
    "life": {"color": "lime", "label": "+1 LIFE"},
}


class State(StrEnum):
    """Top-level game states."""

    TITLE = "title"
    PLAYING = "playing"
    PAUSED = "paused"
    LEVEL_CLEAR = "level_clear"
    GAME_OVER = "game_over"


def ball_speed_for_level(level: int, mode: str = DEFAULT_MODE) -> float:
    """Base ball speed for a 1-based level number and difficulty mode."""
    return mode_speed_for_level(level, mode)
