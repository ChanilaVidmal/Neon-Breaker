"""Pure collision helper tests."""

from __future__ import annotations

import math

import pygame
import pytest

from neon_breaker.physics import circle_rect_collision, reflect_velocity


def test_no_collision():
    rect = pygame.Rect(100, 100, 60, 20)
    assert circle_rect_collision(50, 50, 8, rect) is None
    assert circle_rect_collision(100 + 30, 100 + 10, 8, rect) is not None
    # Just too far from the top edge: gap is 8.1px for radius 8.
    assert circle_rect_collision(130, 100 - 8.1, 8, rect) is None


@pytest.mark.parametrize(
    ("cx", "cy", "expected_normal"),
    [
        (130, 94, (0.0, -1.0)),  # top
        (130, 126, (0.0, 1.0)),  # bottom
        (94, 110, (-1.0, 0.0)),  # left
        (166, 110, (1.0, 0.0)),  # right
    ],
)
def test_edge_normals_and_penetration(cx, cy, expected_normal):
    rect = pygame.Rect(100, 100, 60, 20)
    hit = circle_rect_collision(cx, cy, 8, rect)
    assert hit is not None
    nx, ny, penetration = hit
    assert nx == pytest.approx(expected_normal[0])
    assert ny == pytest.approx(expected_normal[1])
    assert penetration == pytest.approx(2.0)


def test_corner_collision_has_diagonal_normal():
    rect = pygame.Rect(100, 100, 60, 20)
    cx, cy = 165.0, 125.0  # 5px past the bottom-right corner in both axes
    hit = circle_rect_collision(cx, cy, 8.0, rect)
    assert hit is not None
    nx, ny, penetration = hit
    distance = math.hypot(5.0, 5.0)
    assert nx == pytest.approx(5.0 / distance)
    assert ny == pytest.approx(5.0 / distance)
    assert penetration == pytest.approx(8.0 - distance)
    assert nx * nx + ny * ny == pytest.approx(1.0)


def test_center_inside_rectangle_uses_nearest_edge():
    rect = pygame.Rect(100, 100, 60, 20)
    hit = circle_rect_collision(130, 103, 8, rect)  # 3px below the top edge
    assert hit is not None
    nx, ny, penetration = hit
    assert (nx, ny) == (0.0, -1.0)
    assert penetration == pytest.approx(3.0 + 8.0)

    hit = circle_rect_collision(157, 110, 8, rect)  # 3px inside the right edge
    assert hit is not None
    nx, ny, penetration = hit
    assert (nx, ny) == (1.0, 0.0)
    assert penetration == pytest.approx(3.0 + 8.0)


def test_reflect_velocity_only_when_moving_into_surface():
    # Moving down into a top-facing normal points up afterwards.
    assert reflect_velocity(25.0, 200.0, 0.0, -1.0) == pytest.approx((25.0, -200.0))
    # Moving up into a bottom-facing normal points down afterwards.
    assert reflect_velocity(0.0, -180.0, 0.0, 1.0) == pytest.approx((0.0, 180.0))
    # Already moving away: unchanged.
    assert reflect_velocity(10.0, -80.0, 0.0, -1.0) == (10.0, -80.0)
    # Normal is assumed to be unit length.
    assert reflect_velocity(300.0, 40.0, -1.0, 0.0) == (-300.0, 40.0)
