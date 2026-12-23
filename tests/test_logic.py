"""Gameplay rules: layouts, movement, collisions, scoring, power-ups, life loss."""

from __future__ import annotations

import math
from dataclasses import replace

import pygame
import pytest

from conftest import key_event
from neon_breaker.config import (
    ARENA_LEFT,
    ARENA_RIGHT,
    ARENA_TOP,
    BALL_BASE_SPEED,
    BALL_RADIUS,
    BALL_SPEED_CAP,
    BRICK_COLS,
    BRICK_H,
    BRICK_TYPES,
    BRICK_W,
    EFFECT_DURATION,
    HEIGHT,
    LEVEL_CLEAR_DELAY,
    MAX_BALLS,
    MAX_COMBO_MULTIPLIER,
    MAX_LEVEL_ROWS,
    MAX_LIVES,
    PADDLE_EXPANDED_WIDTH,
    PADDLE_HEIGHT,
    PADDLE_SPEED,
    PADDLE_WIDTH,
    PADDLE_Y,
    POWERUP_WEIGHTS,
    SLOW_FACTOR,
    STARTING_LIVES,
    State,
    ball_speed_for_level,
)
from neon_breaker.entities import Ball, Brick, Paddle, PowerUp
from neon_breaker.levels import LAYOUTS, build_level, level_name
from neon_breaker.modes import mode_rules


def make_brick(
    x: int,
    y: int,
    *,
    color: str = "cyan",
    hp: int = 1,
    max_hp: int | None = None,
    points: int = 50,
    kind: str = "c",
    row: int = 0,
    col: int = 0,
) -> Brick:
    return Brick(
        rect=pygame.Rect(x, y, BRICK_W, BRICK_H),
        row=row,
        col=col,
        hp=hp,
        max_hp=hp if max_hp is None else max_hp,
        color=color,
        points=points,
        kind=kind,
    )


def collide_from_below(game, ball: Ball, brick: Brick) -> Brick | None:
    """Place ``ball`` overlapping the brick's bottom edge moving upward, then collide."""
    ball.x = float(brick.rect.centerx)
    ball.y = brick.rect.bottom + ball.radius - 1.0
    ball.vx = 0.0
    ball.vy = -430.0
    ball.stuck = False
    return game._collide_bricks(ball)


def patch_powerup_chance(monkeypatch, chance: float) -> None:
    rules = replace(mode_rules("standard"), powerup_chance=chance)
    monkeypatch.setattr("neon_breaker.game.mode_rules", lambda _mode: rules)


def force_game_over(game, score: int, level: int = 2, best_combo: int = 3) -> None:
    game.state = State.PLAYING
    game.score = score
    game.level = level
    game.best_combo = best_combo
    game.lives = 1
    game.entry_active = False
    game.saved_rank = None
    game.saved_initials = ""
    game.balls = [Ball(x=400, y=HEIGHT + 60, vx=0, vy=200, stuck=False)]
    game.update(1.0 / 60.0)


class FakeKeys:
    def __init__(self, pressed: set[int]) -> None:
        self.pressed = pressed

    def __getitem__(self, key: int) -> bool:
        return key in self.pressed


# ---------------------------------------------------------------------------
# Levels and pacing
# ---------------------------------------------------------------------------
def test_layouts_are_well_formed_and_clearable():
    for layout in LAYOUTS:
        rows = layout["rows"]
        assert isinstance(rows, list)
        assert 1 <= len(rows) <= MAX_LEVEL_ROWS
        assert all(len(row) == BRICK_COLS for row in rows)
        assert all(ch == "." or ch in BRICK_TYPES for row in rows for ch in row)
        assert any(ch in BRICK_TYPES for row in rows for ch in row)

    expected_counts = [40, 50, 58, 56, 52, 50, 52, 48, 58, 46]
    assert [len(build_level(level)) for level in range(1, 11)] == expected_counts
    assert len(LAYOUTS) == 10

    for level in range(1, 16):
        bricks = build_level(level)
        assert len({(brick.row, brick.col) for brick in bricks}) == len(bricks)
        for brick in bricks:
            assert ARENA_LEFT < brick.rect.left < brick.rect.right < ARENA_RIGHT
            assert ARENA_TOP < brick.rect.top < brick.rect.bottom < PADDLE_Y
            assert brick.alive and brick.hp == brick.max_hp >= 1
            assert brick.points > 0
            assert brick.color == BRICK_TYPES[brick.kind]["color"]


def test_looped_levels_get_tougher_but_not_unfair():
    first_cycle = {(b.row, b.col): b for b in build_level(1)}
    second_cycle = {(b.row, b.col): b for b in build_level(11)}
    assert first_cycle.keys() == second_cycle.keys()
    assert level_name(11) == "Synth Sunrise II"

    for cell, base in first_cycle.items():
        harder = second_cycle[cell]
        assert harder.kind == base.kind
        if base.max_hp > 1:
            assert harder.max_hp == base.max_hp + 1
            assert harder.hp == harder.max_hp
        else:
            assert harder.max_hp == 1
        assert harder.points >= base.points
        assert harder.points % 10 == 0

    tough_first = next(b for b in build_level(1) if b.kind == "T")
    tough_looped = second_cycle[(tough_first.row, tough_first.col)]
    assert (tough_first.max_hp, tough_first.points) == (2, 120)
    assert (tough_looped.max_hp, tough_looped.points) == (3, 150)


def test_level_names_cover_loops():
    names = [
        level_name(level)
        for level in range(1, 11)
    ]
    assert names == [
        "Synth Sunrise",
        "Circuit Board",
        "Heart of Neon",
        "Butterfly Effect",
        "Final Fortress",
        "Chrome Garden",
        "Solar Flux",
        "Prism Maze",
        "Event Horizon",
        "Titan Core",
    ]
    assert level_name(11) == "Synth Sunrise II"
    assert level_name(16) == "Chrome Garden II"
    assert level_name(20) == "Titan Core II"
    assert level_name(21) == "Synth Sunrise III"
    assert level_name(0) == "Synth Sunrise"


def test_ball_speed_scales_with_level_and_caps():
    assert ball_speed_for_level(1) == pytest.approx(BALL_BASE_SPEED)
    assert ball_speed_for_level(2) == pytest.approx(462.0)
    assert ball_speed_for_level(5) == pytest.approx(558.0)
    assert ball_speed_for_level(6) == pytest.approx(590.0)
    assert ball_speed_for_level(10) == pytest.approx(610.0)
    assert ball_speed_for_level(99) == pytest.approx(610.0)
    speeds = [ball_speed_for_level(level) for level in range(1, 12)]
    assert speeds == sorted(speeds)
    assert max(speeds) <= 610.0


# ---------------------------------------------------------------------------
# Entities and collision helpers
# ---------------------------------------------------------------------------
def test_paddle_movement_clamping_and_resize():
    paddle = Paddle()
    assert (paddle.x, paddle.y, paddle.width, paddle.height) == (480, PADDLE_Y, PADDLE_WIDTH, PADDLE_HEIGHT)

    paddle.move(1, 0.1)
    assert paddle.x == pytest.approx(556.0)
    assert paddle.vx == pytest.approx(PADDLE_SPEED)
    paddle.move(-1, 0.05)
    assert paddle.x == pytest.approx(518.0)
    assert paddle.vx == pytest.approx(-PADDLE_SPEED)

    paddle.move(1, 10.0)
    assert paddle.x == pytest.approx(ARENA_RIGHT - PADDLE_WIDTH / 2.0)
    paddle.move(1, 0.1)  # pushing against the wall yields no velocity
    assert paddle.x == pytest.approx(ARENA_RIGHT - PADDLE_WIDTH / 2.0)
    assert paddle.vx == 0.0
    paddle.move(0, 0.1)
    assert paddle.vx == 0.0

    paddle.move_to(-500)
    assert paddle.x == pytest.approx(ARENA_LEFT + PADDLE_WIDTH / 2.0)
    paddle.move_to(5000)
    assert paddle.x == pytest.approx(ARENA_RIGHT - PADDLE_WIDTH / 2.0)

    paddle.set_width(PADDLE_EXPANDED_WIDTH)
    assert paddle.width == PADDLE_EXPANDED_WIDTH
    assert paddle.x == pytest.approx(ARENA_RIGHT - PADDLE_EXPANDED_WIDTH / 2.0)

    paddle.reset()
    assert (paddle.x, paddle.width, paddle.vx) == (480.0, float(PADDLE_WIDTH), 0.0)


def test_ball_speed_helpers_keep_direction():
    ball = Ball(x=100, y=100, vx=0, vy=-430, stuck=False)
    assert ball.speed == pytest.approx(430.0)
    ball.set_speed(215.0)
    assert ball.vx == pytest.approx(0.0)
    assert ball.vy == pytest.approx(-215.0)
    assert ball.speed == pytest.approx(215.0)

    ball.launch(math.radians(30.0), 400.0)
    assert ball.stuck is False
    assert ball.vx == pytest.approx(200.0)
    assert ball.vy == pytest.approx(-400.0 * math.cos(math.radians(30.0)))
    assert ball.trail == []


def test_wall_bounces_on_all_three_walls_and_enforces_angles(started):
    game = started
    left = Ball(x=ARENA_LEFT + 4.0, y=300.0, vx=-300.0, vy=-200.0, stuck=False)
    assert game._collide_walls(left) is True
    assert left.x == pytest.approx(ARENA_LEFT + BALL_RADIUS)
    assert left.vx == pytest.approx(300.0)
    assert left.vy == pytest.approx(-200.0)

    right = Ball(x=ARENA_RIGHT - 4.0, y=300.0, vx=400.0, vy=100.0, stuck=False)
    assert game._collide_walls(right) is True
    assert right.x == pytest.approx(ARENA_RIGHT - BALL_RADIUS)
    assert right.vx == pytest.approx(-400.0)
    assert right.vy == pytest.approx(100.0)

    top = Ball(x=400.0, y=ARENA_TOP + 4.0, vx=20.0, vy=-300.0, stuck=False)
    assert game._collide_walls(top) is True
    assert top.y == pytest.approx(ARENA_TOP + BALL_RADIUS)
    assert top.vy == pytest.approx(300.0)

    # A nearly horizontal ball gets a vertical nudge after hitting a wall.
    flat = Ball(x=ARENA_TOP + 4.0, y=ARENA_TOP + 4.0, vx=500.0, vy=-40.0, stuck=False)
    original_speed = flat.speed
    assert game._collide_walls(flat) is True
    assert flat.vy >= 0.24 * flat.speed - 1e-9
    assert flat.vx > 0.0
    assert flat.speed == pytest.approx(original_speed)

    # No wall contact: no reflection and no events.
    inside = Ball(x=400.0, y=300.0, vx=10.0, vy=10.0, stuck=False)
    assert game._collide_walls(inside) is False
    assert (inside.vx, inside.vy) == (10.0, 10.0)


def test_enforce_angle_enforces_vertical_floor_and_speed_cap(started):
    game = started

    ball = Ball(x=400, y=300, vx=400.0, vy=-10.0, stuck=False)
    game._enforce_angle(ball)
    assert abs(ball.vy) >= 0.24 * ball.speed - 1e-9
    assert ball.vy < 0.0 and ball.vx > 0.0
    assert ball.speed == pytest.approx(math.hypot(400.0, 10.0))

    down = Ball(x=400, y=300, vx=-400.0, vy=10.0, stuck=False)
    game._enforce_angle(down)
    assert down.vy > 0.0 and down.vx < 0.0
    assert abs(down.vy) >= 0.24 * down.speed - 1e-9

    exact = Ball(x=400, y=300, vx=400.0, vy=0.0, stuck=False)
    game._enforce_angle(exact)
    assert exact.vy < 0.0 and exact.vx > 0.0
    assert exact.speed == pytest.approx(400.0)

    fast = Ball(x=400, y=300, vx=600.0, vy=-800.0, stuck=False)
    game._enforce_angle(fast)
    assert fast.speed == pytest.approx(BALL_SPEED_CAP)
    assert fast.vx > 0.0 and fast.vy < 0.0


# ---------------------------------------------------------------------------
# Paddle and brick collisions
# ---------------------------------------------------------------------------
def test_paddle_bounce_steers_by_hit_position_and_resets_combo(started):
    game = started
    game.bricks = []
    game.paddle.move_to(480.0)
    game.particles.clear()

    def bounce(offset: float) -> Ball:
        ball = Ball(
            x=game.paddle.x + offset,
            y=game.paddle.rect.top - BALL_RADIUS + 2.0,
            vx=0.0,
            vy=300.0,
            stuck=False,
        )
        game._step_ball(ball, 1.0 / 60.0)
        return ball

    game.combo = 5
    right = bounce(31.0)
    assert right.vy < 0.0 and right.vx > 0.0
    assert right.speed == pytest.approx(ball_speed_for_level(1))
    assert game.combo == 0
    assert right.y < game.paddle.rect.top - BALL_RADIUS

    game.combo = 5
    left = bounce(-31.0)
    assert left.vy < 0.0 and left.vx < 0.0
    assert left.speed == pytest.approx(ball_speed_for_level(1))
    assert game.combo == 0

    game.combo = 5
    center = bounce(0.0)
    assert center.vy == pytest.approx(-ball_speed_for_level(1))
    assert abs(center.vx) < 1e-9
    assert game.combo == 0
    assert len(game.particles) > 0

    # An overlapping ball that is already moving upward is not bounced again.
    game.combo = 4
    rising = Ball(
        x=game.paddle.x,
        y=game.paddle.rect.top - BALL_RADIUS + 2.0,
        vx=0.0,
        vy=-300.0,
        stuck=False,
    )
    game._step_ball(rising, 1.0 / 60.0)
    assert rising.vy == pytest.approx(-300.0)
    assert game.combo == 4


def test_paddle_english_is_limited_to_keep_ball_moving_upward(started):
    game = started
    game.bricks = []
    game.paddle.move_to(480.0)
    game.paddle.vx = 2000.0  # deliberately extreme to exercise the clamp
    ball = Ball(
        x=game.paddle.x + game.paddle.width / 2.0,
        y=game.paddle.rect.top - BALL_RADIUS + 2.0,
        vx=0.0,
        vy=300.0,
        stuck=False,
    )
    game._step_ball(ball, 1.0 / 60.0)
    game.paddle.vx = 0.0

    expected_vy = -0.35 * ball_speed_for_level(1)
    expected_vx = math.sqrt(ball_speed_for_level(1) ** 2 - expected_vy**2)
    assert ball.vy == pytest.approx(expected_vy)
    assert ball.vx == pytest.approx(expected_vx)
    assert ball.vy < 0.0
    assert ball.speed == pytest.approx(ball_speed_for_level(1))


def test_brick_hits_score_combo_and_destruction(started, monkeypatch):
    game = started
    patch_powerup_chance(monkeypatch, 0.0)
    tough = make_brick(300, 200, color="gold", hp=2, points=120, kind="T", row=2, col=3)
    dummy = make_brick(500, 200, color="cyan", hp=1, points=50, kind="c", row=2, col=6)
    game.bricks = [tough, dummy]
    game.combo = 0
    game.best_combo = 0
    game.score = 0
    game.powerups.clear()
    game.floaters.clear()
    game.particles.clear()

    ball = Ball(x=0, y=0, vx=0, vy=-430, stuck=False)
    hit = collide_from_below(game, ball, tough)
    assert hit is tough
    assert tough.hp == 1 and tough.alive
    assert ball.vy == pytest.approx(430.0) and ball.vx == pytest.approx(0.0)
    assert (game.combo, game.best_combo, game.score) == (1, 1, 60)
    assert game.floaters[-1].text == "+60"
    assert len(game.particles) > 0
    assert game.state == State.PLAYING

    hit = collide_from_below(game, ball, tough)
    assert hit is tough
    assert tough.hp == 0 and not tough.alive
    assert (game.combo, game.best_combo, game.score) == (2, 2, 300)  # 60 + 120 * 2
    assert game.floaters[-1].text == "+240"
    assert game.bricks_left == 1
    assert game.powerups == []
    assert game.state == State.PLAYING

    # Destroyed bricks are ignored by later collision checks.
    assert collide_from_below(game, ball, tough) is None
    assert game.score == 300


def test_combo_multiplier_caps_at_eight(started):
    game = started
    keep = make_brick(760, 200, color="cyan", hp=1, points=10, kind="c")
    targets = [
        make_brick(100, 200, color="cyan", hp=1, points=100, kind="c", col=0),
        make_brick(200, 200, color="cyan", hp=1, points=100, kind="c", col=1),
        make_brick(300, 200, color="cyan", hp=1, points=100, kind="c", col=2),
    ]
    game.bricks = targets + [keep]
    game.combo = 7
    game.best_combo = 7
    game.score = 0
    ball = Ball(x=0, y=0, vx=0, vy=-430, stuck=False)

    collide_from_below(game, ball, targets[0])  # combo 8 => x8
    assert game.combo == 8 and game.score == 800
    assert game.floaters[-1].text == "+800"

    collide_from_below(game, ball, targets[1])  # combo 9 still x8
    assert game.combo == 9 and game.best_combo == 9
    assert game.score == 1600
    assert game.floaters[-1].text == "+800"
    assert MAX_COMBO_MULTIPLIER == 8


def test_powerup_drop_and_no_drop_on_final_brick(started, monkeypatch):
    game = started
    patch_powerup_chance(monkeypatch, 1.0)
    first = make_brick(300, 200, color="cyan", hp=1, points=50, kind="c")
    last = make_brick(500, 200, color="yellow", hp=1, points=70, kind="y")
    game.bricks = [first, last]
    game.combo = 0
    game.score = 0
    game.powerups.clear()
    ball = Ball(x=0, y=0, vx=0, vy=-430, stuck=False)

    hit = collide_from_below(game, ball, first)
    assert hit is first
    assert len(game.powerups) == 1
    dropped = game.powerups[0]
    assert dropped.kind in POWERUP_WEIGHTS
    assert dropped.x == pytest.approx(first.center[0])
    assert dropped.y == pytest.approx(first.center[1])
    assert game.state == State.PLAYING

    hit = collide_from_below(game, ball, last)
    assert hit is last
    assert game.state == State.LEVEL_CLEAR
    # No extra drop for the final brick: combo x2 on 70 points, plus the clear bonus.
    assert game.score == 50 + 70 * 2 + (500 + 100 * STARTING_LIVES)
    assert len(game.powerups) == 1
    assert game.powerups[0] is dropped


def test_powerup_weights_sum_to_hundred_and_kinds_match_info():
    assert sum(POWERUP_WEIGHTS.values()) == 100
    assert set(POWERUP_WEIGHTS) == {"wide", "slow", "multi", "life"}


# ---------------------------------------------------------------------------
# Power-ups
# ---------------------------------------------------------------------------
def test_multiball_spreads_angles_and_respects_cap(started):
    game = started
    source = Ball(x=400, y=500, vx=100, vy=-300, stuck=False)
    game.balls = [source]
    game.score = 0

    game._apply_powerup("multi")
    assert len(game.balls) == 3
    assert game.balls[0] is source
    new_balls = game.balls[1:]
    assert all(not ball.stuck and ball.vy < 0.0 for ball in new_balls)
    assert all(ball.speed == pytest.approx(430.0) for ball in new_balls)
    assert new_balls[0].vx < 0.0 < new_balls[1].vx
    assert game.floaters[-1].text == "MULTIBALL"

    game._apply_powerup("multi")
    assert len(game.balls) == 5
    game._apply_powerup("multi")
    assert len(game.balls) == MAX_BALLS

    game.score = 0
    game.floaters.clear()
    game._apply_powerup("multi")  # no slots left: converted to bonus points
    assert len(game.balls) == MAX_BALLS
    assert game.score == 250
    assert game.floaters[-1].text == "MULTIBALL MAX +250"


def test_multiball_from_downward_ball_under_slow_effect(started):
    game = started
    game.effects["slow"] = 5.0
    slow_speed = game.current_ball_speed()
    assert slow_speed == pytest.approx(BALL_BASE_SPEED * SLOW_FACTOR)

    source = Ball(x=400, y=500, vx=-100, vy=400, stuck=False)
    source.set_speed(slow_speed)
    game.balls = [source]
    game._apply_powerup("multi")
    assert len(game.balls) == 3
    new_balls = game.balls[1:]
    assert all(ball.vy < 0.0 for ball in new_balls)  # copies always launch upward
    assert all(ball.speed == pytest.approx(slow_speed) for ball in new_balls)
    assert new_balls[0].vx < 0.0 < new_balls[1].vx


def test_wide_and_slow_apply_then_expire(started):
    game = started
    game.bricks = []
    game.paddle.move_to(480.0)
    moving = Ball(x=120, y=500, vx=0.0, vy=430.0, stuck=False)
    game.balls = [moving]

    game._apply_powerup("wide")
    assert game.effects["wide"] == pytest.approx(EFFECT_DURATION)
    assert game.paddle.width == PADDLE_EXPANDED_WIDTH
    assert game.floaters[-1].text == "WIDE PADDLE"

    game._apply_powerup("slow")
    assert game.effects["slow"] == pytest.approx(EFFECT_DURATION)
    assert game.current_ball_speed() == pytest.approx(BALL_BASE_SPEED * SLOW_FACTOR)
    assert moving.speed == pytest.approx(BALL_BASE_SPEED * SLOW_FACTOR)
    assert game.floaters[-1].text == "SLOW MOTION"

    game.effects["wide"] = 0.01
    game.effects["slow"] = 0.50
    game.update(0.02)
    assert game.effects["wide"] == 0.0
    assert game.paddle.width == PADDLE_WIDTH
    assert game.effects["slow"] == pytest.approx(0.48)
    assert moving.speed == pytest.approx(BALL_BASE_SPEED * SLOW_FACTOR)

    game.effects["slow"] = 0.01
    game.update(0.02)
    assert game.effects["slow"] == 0.0
    assert game.current_ball_speed() == pytest.approx(BALL_BASE_SPEED)
    assert moving.speed == pytest.approx(BALL_BASE_SPEED)
    assert game.lives == STARTING_LIVES


def test_extra_life_powerup_increments_and_caps(started):
    game = started
    game.lives = 3
    game.score = 0
    game._apply_powerup("life")
    assert game.lives == 4 and game.floaters[-1].text == "+1 LIFE"
    game._apply_powerup("life")
    assert game.lives == 5 and game.floaters[-1].text == "+1 LIFE"
    game._apply_powerup("life")
    assert game.lives == MAX_LIVES
    assert game.score == 500
    assert game.floaters[-1].text == "MAX LIVES +500"


def test_powerup_pickup_and_missed_powerup(started):
    game = started
    game.bricks = []
    game.balls = [Ball(x=game.paddle.x, y=game.paddle.y - BALL_RADIUS - 2.0, stuck=True)]
    game.paddle.move_to(480.0)
    game.effects = {"wide": 0.0, "slow": 0.0}
    game.paddle.set_width(PADDLE_WIDTH)

    caught = PowerUp(x=game.paddle.x, y=game.paddle.rect.top - 12.0, kind="wide")
    game.powerups = [caught]
    game.update(1.0 / 60.0)
    assert game.powerups == []
    assert game.paddle.width == PADDLE_EXPANDED_WIDTH
    assert game.effects["wide"] > EFFECT_DURATION - 0.1
    assert game.floaters[-1].text == "WIDE PADDLE"

    missed = PowerUp(x=100.0, y=HEIGHT + 40.0, kind="life")
    game.powerups = [missed]
    game.lives = 3
    game.update(1.0 / 60.0)
    assert game.powerups == []
    assert game.lives == 3


# ---------------------------------------------------------------------------
# Lives, levels, game over
# ---------------------------------------------------------------------------
def test_losing_one_of_two_balls_does_not_cost_a_life(started):
    game = started
    game.lives = 3
    game.balls = [
        Ball(x=200, y=HEIGHT + 40, vx=0, vy=200, stuck=False),
        Ball(x=800, y=500, vx=0, vy=-200, stuck=False),
    ]
    game.update(1.0 / 60.0)
    assert game.lives == 3
    assert game.state == State.PLAYING
    assert len(game.balls) == 1
    assert game.balls[0].x == pytest.approx(800.0)
    assert game.balls[0].y < 500.0


def test_losing_all_balls_costs_a_life_and_resets_effects(started):
    game = started
    game.lives = 3
    game.score = 150
    game.combo = 4
    game.best_combo = 6
    game.effects = {"wide": 5.0, "slow": 4.0}
    game.paddle.move_to(420.0)
    game.paddle.set_width(PADDLE_EXPANDED_WIDTH)
    game.paddle.vx = 300.0
    game.powerups = [PowerUp(x=300.0, y=300.0, kind="wide")]
    game.floaters.clear()
    game.particles.clear()
    game.balls = [
        Ball(x=200, y=HEIGHT + 40, vx=0, vy=200, stuck=False),
        Ball(x=700, y=HEIGHT + 50, vx=0, vy=200, stuck=False),
    ]

    game.update(1.0 / 60.0)
    assert game.state == State.PLAYING
    assert game.lives == 2
    assert game.combo == 0 and game.best_combo == 6
    assert game.score == 150
    assert game.effects == {"wide": 0.0, "slow": 0.0}
    assert game.paddle.width == PADDLE_WIDTH
    assert game.powerups == []
    assert len(game.balls) == 1
    ball = game.balls[0]
    assert ball.stuck
    assert ball.x == pytest.approx(game.paddle.x)
    assert ball.y == pytest.approx(game.paddle.y - BALL_RADIUS - 2.0)
    assert len(game.particles) > 0


def test_last_life_triggers_game_over_and_zero_score_does_not_qualify(started):
    game = started
    game.score = 0
    game.lives = 1
    game.balls = [Ball(x=300, y=HEIGHT + 40, vx=0, vy=200, stuck=False)]
    game.update(1.0 / 60.0)
    assert game.state == State.GAME_OVER
    assert game.lives == 0
    assert game.balls == []
    assert game.entry_active is False


def test_clearing_last_brick_completes_level_then_auto_advances(started):
    game = started
    game.level = 1
    game.score = 0
    game.lives = 3
    game.combo = 3
    game.best_combo = 5
    last = make_brick(300, 200, color="cyan", hp=1, points=50, kind="c")
    game.bricks = [last]
    game.powerups.clear()
    game.floaters.clear()
    game.particles.clear()
    ball = Ball(
        x=float(last.rect.centerx),
        y=last.rect.bottom + BALL_RADIUS - 1.0,
        vx=0.0,
        vy=-430.0,
        stuck=False,
    )
    game.balls = [ball]
    game.state = State.PLAYING

    game.update(1.0 / 60.0)
    # Hit: combo 3 -> 4 (x4) on 50 points = 200; bonus = 500 * 1 + 100 * 3 = 800.
    assert game.state == State.LEVEL_CLEAR
    assert game.level == 1
    assert game.score == 1000
    assert game.last_clear_bonus == 800
    assert game.combo == 0 and game.best_combo == 5
    assert game.bricks_left == 0
    assert game.state_time == 0.0
    assert len(game.particles) > 0

    frozen = (ball.x, ball.y)
    game.update(1.0 / 60.0)
    assert game.state == State.LEVEL_CLEAR
    assert (ball.x, ball.y) == frozen
    assert game.state_time == pytest.approx(1.0 / 60.0)

    for _ in range(int(math.ceil(LEVEL_CLEAR_DELAY * 60)) + 5):
        game.update(1.0 / 60.0)

    assert game.state == State.PLAYING
    assert game.level == 2
    assert game.score == 1000 and game.lives == 3
    assert game.bricks_left == len(build_level(2)) == 50
    assert game.effects == {"wide": 0.0, "slow": 0.0}
    assert game.combo == 0 and game.best_combo == 5
    assert game.paddle.width == PADDLE_WIDTH
    assert len(game.balls) == 1
    assert game.balls[0].stuck
    assert game.balls[0].x == pytest.approx(game.paddle.x)


def test_game_over_initials_entry_persists_score(started, tmp_path):
    game = started
    scores_path = tmp_path / "scores.json"
    assert not scores_path.exists()
    force_game_over(game, score=500, level=2, best_combo=3)
    assert game.state == State.GAME_OVER
    assert game.lives == 0
    assert game.entry_active and game.initials == ""
    assert game.best_combo >= 3

    # While entering initials, "M" is a character, not the mute shortcut.
    game.handle_event(key_event(pygame.K_m, "m"))
    assert game.initials == "M"
    assert game.audio.muted is False

    game.handle_event(key_event(pygame.K_BACKSPACE, "\x08"))
    assert game.initials == ""

    game.handle_event(key_event(pygame.K_a, "a"))
    game.handle_event(key_event(pygame.K_EXCLAIM, "!"))  # ignored
    game.handle_event(key_event(pygame.K_c, "c"))
    assert game.initials == "AC"
    assert game.entry_active and not scores_path.exists()

    # Enter does nothing until three characters exist.
    game.handle_event(key_event(pygame.K_RETURN, "\r"))
    assert game.entry_active and not scores_path.exists()
    game._submit_score()
    assert game.entry_active and not scores_path.exists()

    # The third character auto-saves.
    game.handle_event(key_event(pygame.K_e, "e"))
    assert not game.entry_active
    assert game.saved_rank == 1
    assert game.saved_initials == "ACE" and game.initials == "ACE"
    assert game.leaderboard.entries == [{"initials": "ACE", "score": 500, "level": 2}]
    game.leaderboard.load()
    assert game.leaderboard.entries == [{"initials": "ACE", "score": 500, "level": 2}]

    import json

    assert json.loads(scores_path.read_text(encoding="utf-8")) == {
        "version": 2,
        "boards": {
            "casual": [],
            "standard": game.leaderboard.entries,
            "hard": [],
        },
    }

    # Typing is ignored now; Enter starts a fresh run.
    game.handle_event(key_event(pygame.K_a, "a"))
    assert game.state == State.GAME_OVER
    game.handle_event(key_event(pygame.K_RETURN, "\r"))
    assert game.state == State.PLAYING
    assert game.score == 0 and game.level == 1
    assert game.entry_active is False and game.saved_rank is None
    assert len(game.balls) == 1 and game.balls[0].stuck


def test_skipping_initials_entry_does_not_save(started, tmp_path):
    game = started
    scores_path = tmp_path / "scores.json"
    force_game_over(game, score=300, level=2, best_combo=1)
    assert game.entry_active
    game.handle_event(key_event(pygame.K_a, "a"))
    game.handle_event(key_event(pygame.K_ESCAPE, "\x1b"))
    assert not game.entry_active
    assert game.saved_rank is None
    assert game.leaderboard.entries == []
    assert not scores_path.exists()
    assert game.state == State.GAME_OVER

    game.handle_event(key_event(pygame.K_ESCAPE, "\x1b"))
    assert game.state == State.TITLE


def test_non_qualifying_score_skips_initials_and_click_can_restart(started, tmp_path, screen):
    game = started
    scores_path = tmp_path / "scores.json"
    for index in range(5):
        game.leaderboard.add("ace", 1000 + index * 100, 1)
    before = scores_path.read_text(encoding="utf-8")

    force_game_over(game, score=500, level=1, best_combo=1)
    assert game.state == State.GAME_OVER
    assert not game.entry_active
    assert game.saved_rank is None
    game.handle_event(key_event(pygame.K_a, "a"))
    assert game.initials == ""
    assert scores_path.read_text(encoding="utf-8") == before

    game.draw(screen)  # non-entry game over screen with the filled table
    game.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(480, 360)))
    assert game.state == State.PLAYING and game.score == 0
