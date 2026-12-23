"""Game objects for Neon Breaker."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import pygame

from .config import (
    ARENA_LEFT,
    ARENA_RIGHT,
    BALL_RADIUS,
    PADDLE_HEIGHT,
    PADDLE_SPEED,
    PADDLE_WIDTH,
    PADDLE_Y,
    POWERUP_SIZE,
    POWERUP_SPEED,
    WIDTH,
)


@dataclass
class Paddle:
    """Player-controlled paddle. ``x`` is its horizontal center."""

    x: float = WIDTH / 2
    y: float = float(PADDLE_Y)
    width: float = float(PADDLE_WIDTH)
    height: float = float(PADDLE_HEIGHT)
    speed: float = PADDLE_SPEED
    vx: float = 0.0

    def __post_init__(self) -> None:
        self.x = self._clamp(self.x)

    def _clamp(self, x: float) -> float:
        half = self.width / 2.0
        return min(max(x, ARENA_LEFT + half), ARENA_RIGHT - half)

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(
            round(self.x - self.width / 2.0), round(self.y), int(self.width), int(self.height)
        )

    def move(self, direction: int, dt: float) -> None:
        """Move by keyboard input. Sets ``vx`` from actual displacement."""
        if direction == 0 or dt <= 0.0:
            self.vx = 0.0
            return
        old_x = self.x
        step = max(-1, min(1, int(direction))) * self.speed * dt
        self.x = self._clamp(self.x + step)
        self.vx = (self.x - old_x) / dt

    def move_to(self, x: float) -> None:
        """Move directly (mouse control)."""
        self.x = self._clamp(float(x))
        self.vx = 0.0

    def set_width(self, width: float) -> None:
        self.width = float(width)
        self.x = self._clamp(self.x)

    def reset(self, width: float = PADDLE_WIDTH) -> None:
        self.width = float(width)
        self.x = WIDTH / 2.0
        self.vx = 0.0


@dataclass
class Ball:
    """A ball with float position/velocity. ``stuck`` balls ride the paddle."""

    x: float = WIDTH / 2
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    radius: float = BALL_RADIUS
    stuck: bool = True
    trail: list[tuple[float, float]] = field(default_factory=list)

    @property
    def speed(self) -> float:
        return math.hypot(self.vx, self.vy)

    @property
    def rect(self) -> pygame.Rect:
        r = round(self.radius)
        return pygame.Rect(round(self.x) - r, round(self.y) - r, r * 2, r * 2)

    def set_speed(self, speed: float) -> None:
        """Scale the current velocity to ``speed`` (no-op when stationary)."""
        current = self.speed
        if current > 1e-9:
            scale = speed / current
            self.vx *= scale
            self.vy *= scale
        elif speed > 0.0:
            self.vx = 0.0
            self.vy = -speed

    def launch(self, angle_rad: float, speed: float) -> None:
        """Launch upward, where 0 radians is straight up and + turns right."""
        self.vx = math.sin(angle_rad) * speed
        self.vy = -math.cos(angle_rad) * speed
        self.stuck = False
        self.trail.clear()


@dataclass
class Brick:
    """A destructible brick. ``kind`` is the layout character."""

    rect: pygame.Rect
    row: int
    col: int
    hp: int
    max_hp: int
    color: str
    points: int
    kind: str = "c"
    alive: bool = True
    flash: float = 0.0

    @property
    def center(self) -> tuple[float, float]:
        return float(self.rect.centerx), float(self.rect.centery)


@dataclass
class PowerUp:
    """A falling capsule that grants an effect when caught by the paddle."""

    x: float
    y: float
    kind: str
    vy: float = POWERUP_SPEED
    age: float = 0.0

    @property
    def rect(self) -> pygame.Rect:
        half = POWERUP_SIZE // 2
        return pygame.Rect(round(self.x) - half, round(self.y) - half, POWERUP_SIZE, POWERUP_SIZE)

    def update(self, dt: float) -> None:
        self.y += self.vy * dt
        self.age += dt


@dataclass
class Particle:
    """Small shard or spark particle."""

    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    size: float
    color: tuple[int, int, int]
    gravity: float = 0.0
    drag: float = 0.0
    shape: str = "circle"

    @property
    def alive(self) -> bool:
        return self.life > 0.0

    @property
    def fade(self) -> float:
        if self.max_life <= 0.0:
            return 0.0
        return max(0.0, min(1.0, self.life / self.max_life))

    def update(self, dt: float) -> None:
        self.life -= dt
        if self.life <= 0.0:
            return
        if self.drag > 0.0:
            damping = max(0.0, 1.0 - self.drag * dt)
            self.vx *= damping
            self.vy *= damping
        self.vy += self.gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt


@dataclass
class FloatingText:
    """Rising, fading pop-up text (scores, pickups, callouts)."""

    x: float
    y: float
    text: str
    color: tuple[int, int, int]
    life: float = 0.95
    max_life: float = 0.95
    vy: float = -52.0
    size: int = 18

    @property
    def alive(self) -> bool:
        return self.life > 0.0

    @property
    def fade(self) -> float:
        if self.max_life <= 0.0:
            return 0.0
        return max(0.0, min(1.0, self.life / self.max_life))

    def update(self, dt: float) -> None:
        self.life -= dt
        if self.life <= 0.0:
            return
        self.y += self.vy * dt
        self.vy *= max(0.0, 1.0 - 1.8 * dt)
