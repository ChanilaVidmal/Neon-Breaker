"""Drawing helpers and cached sprites for Neon Breaker."""

from __future__ import annotations

import math
import random
from functools import lru_cache

import pygame

from .config import (
    ARENA_LEFT,
    ARENA_RIGHT,
    ARENA_TOP,
    BRICK_H,
    BRICK_W,
    COLORS,
    HEIGHT,
    HUD_HEIGHT,
    POWERUP_INFO,
    POWERUP_SIZE,
    WIDTH,
)

RGB = tuple[int, int, int]

BRICK_MARGIN = 8
PADDLE_MARGIN = 12
POWERUP_MARGIN = 12


# ---------------------------------------------------------------------------
# Color and font helpers
# ---------------------------------------------------------------------------
@lru_cache(maxsize=256)
def _color_from_str(value: str) -> RGB:
    text = COLORS.get(value, value)
    if text.startswith("#") and len(text) == 7:
        try:
            return (int(text[1:3], 16), int(text[3:5], 16), int(text[5:7], 16))
        except ValueError:
            pass
    return (255, 255, 255)


def color_rgb(value: str | tuple[int, ...]) -> RGB:
    """Resolve a palette name, hex string, or RGB tuple to an RGB tuple."""
    if isinstance(value, str):
        return _color_from_str(value)
    return int(value[0]), int(value[1]), int(value[2])


def mix_rgb(c1: RGB, c2: RGB, t: float) -> RGB:
    return (
        int(round(c1[0] + (c2[0] - c1[0]) * t)),
        int(round(c1[1] + (c2[1] - c1[1]) * t)),
        int(round(c1[2] + (c2[2] - c1[2]) * t)),
    )


def scale_rgb(color: RGB, factor: float) -> RGB:
    return (
        max(0, min(255, int(round(color[0] * factor)))),
        max(0, min(255, int(round(color[1] * factor)))),
        max(0, min(255, int(round(color[2] * factor)))),
    )


@lru_cache(maxsize=128)
def get_font(size: int, family: str = "display", bold: bool = True) -> pygame.font.Font:
    """Return a cached system font with sensible cross-platform fallbacks."""
    if not pygame.font.get_init():
        pygame.font.init()
    if family == "display":
        names = "bahnschrift,segoeui,trebuchetms,arial"
    elif family == "mono":
        names = "consolas,couriernew,dejavusansmono"
    else:
        names = "segoeui,arial"
    return pygame.font.SysFont(names, int(size), bold=bold)


_TEXT_CACHE: dict[tuple[object, ...], pygame.Surface] = {}
_HALO_CACHE: dict[tuple[object, ...], tuple[pygame.Surface, int]] = {}


def _cached_text(text: str, font: pygame.font.Font, rgb: RGB) -> pygame.Surface:
    key = ("text", text, id(font), rgb)
    cached = _TEXT_CACHE.get(key)
    if cached is None:
        if len(_TEXT_CACHE) > 500:
            _TEXT_CACHE.clear()
        cached = font.render(text, True, rgb)
        _TEXT_CACHE[key] = cached
    return cached


def _cached_halo(
    text: str, font: pygame.font.Font, rgb: RGB, radius: int
) -> tuple[pygame.Surface, int]:
    key = ("halo", text, id(font), rgb, radius)
    cached = _HALO_CACHE.get(key)
    if cached is not None:
        return cached
    if len(_HALO_CACHE) > 160:
        _HALO_CACHE.clear()

    width, height = font.size(text)
    pad = radius + 2
    halo = pygame.Surface((width + pad * 2, height + pad * 2), pygame.SRCALPHA)
    halo.fill((0, 0, 0, 0))
    base_ring = font.render(text, True, rgb)
    rings = ((radius, 135), (max(1, radius // 2), 95))
    steps = 12
    for ring_radius, ring_alpha in rings:
        ring = base_ring.copy()
        ring.set_alpha(ring_alpha)
        for index in range(steps):
            angle = 2.0 * math.pi * index / steps
            dx = int(round(math.cos(angle) * ring_radius))
            dy = int(round(math.sin(angle) * ring_radius))
            halo.blit(ring, (pad + dx, pad + dy))
    cached = (halo, pad)
    _HALO_CACHE[key] = cached
    return cached


def draw_text(
    surface: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    color: str | RGB,
    pos: tuple[float, float],
    anchor: str = "center",
    glow: str | RGB | None = None,
    glow_radius: int = 2,
    alpha: int = 255,
) -> pygame.Rect:
    """Draw cached text with an optional cached halo and return its rect."""
    rgb = color_rgb(color)
    alpha = max(0, min(255, int(alpha)))
    main = _cached_text(text, font, rgb)
    rect = main.get_rect()
    setattr(rect, anchor, (int(round(pos[0])), int(round(pos[1]))))
    if alpha <= 0:
        return rect

    if glow is not None and glow_radius > 0:
        halo, pad = _cached_halo(text, font, color_rgb(glow), int(glow_radius))
        halo.set_alpha(alpha)
        surface.blit(halo, (rect.x - pad, rect.y - pad))

    main.set_alpha(alpha)
    surface.blit(main, rect)
    return rect


# ---------------------------------------------------------------------------
# Additive glow sprites
# ---------------------------------------------------------------------------
_GLOW_CACHE: dict[tuple[RGB, int, float], pygame.Surface] = {}


def get_glow(color: str | RGB, radius: int, intensity: float = 1.0) -> pygame.Surface:
    """Black-backed radial additive sprite suitable for ``BLEND_RGB_ADD``."""
    rgb = color_rgb(color)
    radius = max(2, int(radius))
    intensity = round(float(intensity), 2)
    key = (rgb, radius, intensity)
    cached = _GLOW_CACHE.get(key)
    if cached is not None:
        return cached

    size = radius * 2 + 2
    surface = pygame.Surface((size, size))
    surface.fill((0, 0, 0))
    center = (radius + 1, radius + 1)
    for ring_radius in range(radius, 0, -1):
        t = ring_radius / float(radius)
        factor = ((1.0 - t) ** 2.2) * intensity
        color = (
            min(255, int(rgb[0] * factor)),
            min(255, int(rgb[1] * factor)),
            min(255, int(rgb[2] * factor)),
        )
        if color != (0, 0, 0):
            pygame.draw.circle(surface, color, center, ring_radius)
    _GLOW_CACHE[key] = surface
    return surface


def blit_glow(
    surface: pygame.Surface,
    x: float,
    y: float,
    color: str | RGB,
    radius: int,
    intensity: float = 1.0,
) -> None:
    sprite = get_glow(color, radius, intensity)
    surface.blit(
        sprite,
        (int(round(x)) - radius - 1, int(round(y)) - radius - 1),
        special_flags=pygame.BLEND_RGB_ADD,
    )


# ---------------------------------------------------------------------------
# Entity sprites
# ---------------------------------------------------------------------------
_BRICK_CACHE: dict[tuple[str, int, int], pygame.Surface] = {}


def get_brick_surface(color: str, hp: int, max_hp: int) -> pygame.Surface:
    """Cached neon brick sprite (includes a glow margin around the brick)."""
    key = (color, int(hp), int(max_hp))
    cached = _BRICK_CACHE.get(key)
    if cached is not None:
        return cached

    rgb = color_rgb(color)
    margin = BRICK_MARGIN
    width, height = BRICK_W, BRICK_H
    surface = pygame.Surface((width + margin * 2, height + margin * 2), pygame.SRCALPHA)
    surface.fill((0, 0, 0, 0))

    # Halo layers, widest and faintest first.
    for spread, alpha in ((7, 18), (5, 34), (3, 58), (1, 92)):
        rect = pygame.Rect(
            margin - spread, margin - spread, width + spread * 2, height + spread * 2
        )
        pygame.draw.rect(surface, (*rgb, alpha), rect, border_radius=7 + spread // 2)

    # Dark tinted body, subtle top gloss, and bright neon rim.
    body = mix_rgb((9, 13, 32), rgb, 0.27)
    body_rect = pygame.Rect(margin, margin, width, height)
    pygame.draw.rect(surface, (*body, 255), body_rect, border_radius=5)
    gloss = mix_rgb(body, rgb, 0.38)
    pygame.draw.rect(surface, (*gloss, 255), (margin + 3, margin + 2, width - 6, 7), border_radius=3)
    pygame.draw.rect(surface, (*rgb, 255), body_rect, width=2, border_radius=5)
    pygame.draw.line(
        surface,
        (*mix_rgb(rgb, (255, 255, 255), 0.62), 255),
        (margin + 7, margin + 4),
        (margin + width - 8, margin + 4),
        1,
    )

    # Hit-point pips for tough bricks.
    if max_hp > 1:
        spacing = 9
        start_x = margin + width / 2.0 - (max_hp - 1) * spacing / 2.0
        pip_y = margin + height - 6
        for index in range(max_hp):
            cx = int(round(start_x + index * spacing))
            if index < hp:
                pip_color = mix_rgb(rgb, (255, 255, 255), 0.85)
                radius = 2
            else:
                pip_color = mix_rgb(body, rgb, 0.3)
                radius = 2
            pygame.draw.circle(surface, (*pip_color, 255), (cx, pip_y), radius)

    _BRICK_CACHE[key] = surface
    return surface


_PADDLE_CACHE: dict[tuple[int, int, str], pygame.Surface] = {}


def get_paddle_surface(width: int, height: int, color: str = "cyan") -> pygame.Surface:
    """Cached neon paddle sprite with a glowing rounded capsule body."""
    key = (int(width), int(height), color)
    cached = _PADDLE_CACHE.get(key)
    if cached is not None:
        return cached

    rgb = color_rgb(color)
    margin = PADDLE_MARGIN
    width, height = int(width), int(height)
    surface = pygame.Surface((width + margin * 2, height + margin * 2), pygame.SRCALPHA)
    surface.fill((0, 0, 0, 0))

    for spread, alpha in ((9, 18), (6, 34), (4, 58), (2, 90)):
        rect = pygame.Rect(
            margin - spread, margin - spread, width + spread * 2, height + spread * 2
        )
        pygame.draw.rect(surface, (*rgb, alpha), rect, border_radius=height // 2 + spread)

    body_rect = pygame.Rect(margin, margin, width, height)
    body = mix_rgb((8, 16, 36), rgb, 0.5)
    pygame.draw.rect(surface, (*body, 255), body_rect, border_radius=height // 2)
    pygame.draw.rect(surface, (*rgb, 255), body_rect, width=2, border_radius=height // 2)
    core_rect = pygame.Rect(margin + 7, margin + 4, width - 14, height - 8)
    core = mix_rgb(rgb, (255, 255, 255), 0.68)
    pygame.draw.rect(surface, (*core, 255), core_rect, border_radius=max(2, (height - 8) // 2))
    pygame.draw.circle(surface, (255, 255, 255, 235), (margin + 12, margin + height // 2), 2)

    _PADDLE_CACHE[key] = surface
    return surface


_POWERUP_CACHE: dict[str, pygame.Surface] = {}


def get_powerup_surface(kind: str) -> pygame.Surface:
    """Cached glowing capsule sprite with a procedural icon per power-up."""
    cached = _POWERUP_CACHE.get(kind)
    if cached is not None:
        return cached

    info = POWERUP_INFO[kind]
    rgb = color_rgb(info["color"])
    margin = POWERUP_MARGIN
    size = POWERUP_SIZE
    surface = pygame.Surface((size + margin * 2, size + margin * 2), pygame.SRCALPHA)
    surface.fill((0, 0, 0, 0))

    for spread, alpha in ((10, 18), (7, 34), (5, 54), (3, 78), (1, 110)):
        rect = pygame.Rect(margin - spread, margin - spread, size + spread * 2, size + spread * 2)
        pygame.draw.rect(surface, (*rgb, alpha), rect, border_radius=9 + spread // 2)

    body_rect = pygame.Rect(margin, margin, size, size)
    body = mix_rgb((8, 12, 30), rgb, 0.24)
    pygame.draw.rect(surface, (*body, 255), body_rect, border_radius=8)
    pygame.draw.rect(surface, (*rgb, 255), body_rect, width=2, border_radius=8)
    pygame.draw.rect(
        surface,
        (*mix_rgb(body, rgb, 0.45), 255),
        pygame.Rect(margin + 4, margin + 4, size - 8, 5),
        border_radius=2,
    )

    cx = margin + size / 2.0
    cy = margin + size / 2.0
    icon = mix_rgb(rgb, (255, 255, 255), 0.62)

    if kind == "wide":
        pygame.draw.line(surface, (*icon, 255), (cx - 8, cy), (cx + 8, cy), 2)
        left_arrow = [(cx - 9, cy), (cx - 5, cy - 4), (cx - 5, cy + 4)]
        right_arrow = [(cx + 9, cy), (cx + 5, cy - 4), (cx + 5, cy + 4)]
        pygame.draw.polygon(surface, (*icon, 255), left_arrow)
        pygame.draw.polygon(surface, (*icon, 255), right_arrow)
    elif kind == "slow":
        pygame.draw.circle(surface, (*icon, 255), (int(round(cx)), int(round(cy))), 7, 2)
        pygame.draw.line(surface, (*icon, 255), (cx, cy), (cx, cy - 4), 2)
        pygame.draw.line(surface, (*icon, 255), (cx, cy), (cx + 3, cy + 2), 2)
        pygame.draw.circle(surface, (*icon, 255), (int(round(cx)), int(round(cy))), 1)
    elif kind == "multi":
        for dx, dy in ((-4.5, -3.5), (4.5, -3.5), (0.0, 4.5)):
            pygame.draw.circle(
                surface, (*icon, 255), (int(round(cx + dx)), int(round(cy + dy))), 3
            )
    elif kind == "life":
        pygame.draw.rect(surface, (*icon, 255), pygame.Rect(round(cx - 2), round(cy - 7), 4, 14))
        pygame.draw.rect(surface, (*icon, 255), pygame.Rect(round(cx - 7), round(cy - 2), 14, 4))

    _POWERUP_CACHE[kind] = surface
    return surface


# ---------------------------------------------------------------------------
# Panels, background, overlays
# ---------------------------------------------------------------------------
_PANEL_CACHE: dict[tuple[int, int, RGB, int, int, int], pygame.Surface] = {}


def get_panel_surface(
    width: int,
    height: int,
    border_color: str | RGB = "cyan",
    fill_alpha: int = 190,
    border_alpha: int = 170,
    radius: int = 16,
) -> pygame.Surface:
    rgb = color_rgb(border_color)
    key = (int(width), int(height), rgb, int(fill_alpha), int(border_alpha), int(radius))
    cached = _PANEL_CACHE.get(key)
    if cached is not None:
        return cached

    surface = pygame.Surface((int(width), int(height)), pygame.SRCALPHA)
    surface.fill((0, 0, 0, 0))
    fill = (6, 10, 26, int(fill_alpha))
    rect = pygame.Rect(0, 0, int(width) - 1, int(height) - 1)
    pygame.draw.rect(surface, fill, rect, border_radius=int(radius))
    pygame.draw.rect(
        surface, (*mix_rgb(rgb, (10, 16, 40), 0.25), int(border_alpha)), rect, width=2, border_radius=int(radius)
    )
    # Subtle top highlight line.
    highlight = mix_rgb(rgb, (255, 255, 255), 0.35)
    pygame.draw.line(
        surface,
        (*highlight, int(min(255, border_alpha * 0.7))),
        (radius + 6, 2),
        (int(width) - radius - 7, 2),
        1,
    )
    _PANEL_CACHE[key] = surface
    return surface


def draw_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    border_color: str | RGB = "cyan",
    fill_alpha: int = 190,
    border_alpha: int = 170,
    radius: int = 16,
) -> None:
    panel = get_panel_surface(rect.width, rect.height, border_color, fill_alpha, border_alpha, radius)
    surface.blit(panel, rect.topleft)


def _draw_glow_walls(surface: pygame.Surface) -> None:
    rgb = color_rgb("cyan")
    layers = ((14, 0.10), (10, 0.18), (6, 0.36), (3, 0.66), (1, 1.0))
    corners = ((ARENA_LEFT, ARENA_TOP), (ARENA_RIGHT, ARENA_TOP))
    for width, factor in layers:
        color = scale_rgb(rgb, factor)
        pygame.draw.line(surface, color, (ARENA_LEFT, ARENA_TOP), (ARENA_LEFT, HEIGHT), width)
        pygame.draw.line(surface, color, (ARENA_RIGHT, ARENA_TOP), (ARENA_RIGHT, HEIGHT), width)
        pygame.draw.line(surface, color, (ARENA_LEFT, ARENA_TOP), (ARENA_RIGHT, ARENA_TOP), width)
        if width >= 3:
            radius = width // 2
            for cx, cy in corners:
                pygame.draw.circle(surface, color, (cx, cy), radius)


def build_background() -> pygame.Surface:
    """Create the static neon grid arena background once."""
    surface = pygame.Surface((WIDTH, HEIGHT))
    top = (4, 6, 17)
    bottom = (13, 11, 37)
    for y in range(HEIGHT):
        t = y / float(HEIGHT - 1)
        pygame.draw.line(surface, mix_rgb(top, bottom, t**0.9), (0, y), (WIDTH, y))

    # Soft color washes.
    blit_glow(surface, WIDTH * 0.78, 150, "magenta", 250, 0.09)
    blit_glow(surface, 170, 580, "cyan", 230, 0.08)
    blit_glow(surface, WIDTH * 0.48, 360, "blue", 300, 0.05)

    # HUD strip.
    for y in range(HUD_HEIGHT - 1):
        t = y / float(max(1, HUD_HEIGHT - 2))
        pygame.draw.line(surface, mix_rgb((5, 8, 21), (9, 12, 32), t), (0, y), (WIDTH, y))
    pygame.draw.line(surface, (20, 34, 64), (0, HUD_HEIGHT - 2), (WIDTH, HUD_HEIGHT - 2), 1)
    pygame.draw.line(surface, (10, 17, 38), (0, HUD_HEIGHT - 1), (WIDTH, HUD_HEIGHT - 1), 1)

    # Deterministic starfield inside the arena.
    rng = random.Random(7734)
    for _ in range(95):
        x = rng.randint(ARENA_LEFT + 8, ARENA_RIGHT - 8)
        y = rng.randint(ARENA_TOP + 14, HEIGHT - 8)
        brightness = rng.uniform(0.25, 1.0)
        star = mix_rgb((14, 22, 46), (140, 168, 225), brightness)
        radius = 2 if brightness > 0.9 else 1
        pygame.draw.circle(surface, star, (x, y), radius)

    # Neon grid inside the playfield (48px columns, 48px rows).
    minor = (15, 26, 49)
    major = (23, 42, 77)
    step = 48
    column = 1
    x = ARENA_LEFT + step
    while x < ARENA_RIGHT:
        pygame.draw.line(surface, major if column % 4 == 0 else minor, (x, ARENA_TOP + 1), (x, HEIGHT - 1), 1)
        x += step
        column += 1
    row = 1
    y = ARENA_TOP + step
    while y < HEIGHT:
        pygame.draw.line(surface, major if row % 4 == 0 else minor, (ARENA_LEFT + 1, y), (ARENA_RIGHT - 1, y), 1)
        y += step
        row += 1

    _draw_glow_walls(surface)
    return surface


def build_scanlines() -> pygame.Surface:
    """Create the transparent CRT scanline + edge vignette overlay."""
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 0))
    for y in range(0, HEIGHT, 3):
        pygame.draw.line(overlay, (0, 0, 0, 26), (0, y), (WIDTH, y), 1)
    edge = 52
    for index in range(edge):
        alpha = int(70 * ((edge - index) / float(edge)) ** 2.2)
        if alpha <= 0:
            continue
        # Simple strips drawn as translucent lines around all four edges.
        pygame.draw.line(overlay, (0, 0, 0, alpha), (index, 0), (index, HEIGHT))
        pygame.draw.line(overlay, (0, 0, 0, alpha), (WIDTH - 1 - index, 0), (WIDTH - 1 - index, HEIGHT))
        pygame.draw.line(overlay, (0, 0, 0, alpha), (0, index), (WIDTH, index))
        pygame.draw.line(overlay, (0, 0, 0, alpha), (0, HEIGHT - 1 - index), (WIDTH, HEIGHT - 1 - index))
    return overlay


def make_app_icon() -> pygame.Surface:
    """Small 32x32 window icon with a glowing ball and magenta paddle."""
    icon = pygame.Surface((32, 32), pygame.SRCALPHA)
    icon.fill((5, 8, 22, 255))
    cyan = color_rgb("cyan")
    mag = color_rgb("magenta")
    for radius, alpha in ((13, 28), (10, 48), (7, 90)):
        pygame.draw.circle(icon, (*cyan, alpha), (16, 12), radius)
    pygame.draw.circle(icon, (*cyan, 255), (16, 12), 5)
    pygame.draw.circle(icon, (255, 255, 255, 255), (14, 10), 1)
    pygame.draw.rect(icon, (*mag, 255), pygame.Rect(6, 23, 20, 4), border_radius=2)
    return icon
