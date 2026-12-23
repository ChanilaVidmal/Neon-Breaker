"""Small, pure collision helpers used by the game loop and unit tests."""

from __future__ import annotations

import math

import pygame


def circle_rect_collision(
    cx: float, cy: float, radius: float, rect: pygame.Rect
) -> tuple[float, float, float] | None:
    """Return ``(normal_x, normal_y, penetration)`` if a circle hits ``rect``.

    The normal points from the rectangle toward the circle center.  When the
    center lies inside the rectangle, the nearest edge is used to build a
    sensible normal.
    """
    left = float(rect.left)
    top = float(rect.top)
    right = left + rect.width
    bottom = top + rect.height

    closest_x = min(max(cx, left), right)
    closest_y = min(max(cy, top), bottom)
    dx = cx - closest_x
    dy = cy - closest_y
    dist_sq = dx * dx + dy * dy

    if dist_sq > radius * radius:
        return None

    if dist_sq > 1e-12:
        dist = math.sqrt(dist_sq)
        return dx / dist, dy / dist, radius - dist

    # The center is inside (or exactly on an edge of) the rectangle.
    to_left = cx - left
    to_right = right - cx
    to_top = cy - top
    to_bottom = bottom - cy
    smallest = min(to_left, to_right, to_top, to_bottom)

    if smallest == to_left:
        return -1.0, 0.0, to_left + radius
    if smallest == to_right:
        return 1.0, 0.0, to_right + radius
    if smallest == to_top:
        return 0.0, -1.0, to_top + radius
    return 0.0, 1.0, to_bottom + radius


def reflect_velocity(
    vx: float, vy: float, nx: float, ny: float
) -> tuple[float, float]:
    """Reflect ``(vx, vy)`` around a unit normal when moving into the surface."""
    dot = vx * nx + vy * ny
    if dot >= 0.0:
        return vx, vy
    return vx - 2.0 * dot * nx, vy - 2.0 * dot * ny
