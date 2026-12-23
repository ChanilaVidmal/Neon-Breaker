"""Headless rendering and short bot-driven playthrough smoke tests."""

from __future__ import annotations

import pygame

from conftest import key_event, motion_event
from neon_breaker.config import (
    ARENA_LEFT,
    ARENA_RIGHT,
    HEIGHT,
    MAX_LIVES,
    PADDLE_WIDTH,
    WIDTH,
    State,
)
from neon_breaker.entities import Ball


def color_count(surface: pygame.Surface) -> int:
    colors = set()
    for x in range(0, WIDTH, 20):
        for y in range(0, HEIGHT, 20):
            colors.add(surface.get_at((x, y))[:3])
    return len(colors)


def test_every_screen_renders_headlessly(game, screen):
    # Title with no scores.
    game.draw(screen)
    assert game.state == State.TITLE
    assert color_count(screen) > 40

    # Playing.
    game.handle_event(key_event(pygame.K_RETURN))
    game.handle_event(key_event(pygame.K_SPACE))
    for _ in range(8):
        game.update(1.0 / 60.0)
    game.draw(screen)
    assert color_count(screen) > 40

    # Paused.
    game.handle_event(key_event(pygame.K_p))
    assert game.state == State.PAUSED
    game.draw(screen)
    assert color_count(screen) > 40
    game.handle_event(key_event(pygame.K_ESCAPE))
    assert game.state == State.PLAYING

    # Level clear card.
    game._complete_level()
    assert game.state == State.LEVEL_CLEAR
    game.update(1.0 / 60.0)
    game.draw(screen)
    assert color_count(screen) > 40
    game.handle_event(key_event(pygame.K_SPACE))
    assert game.state == State.PLAYING and game.level == 2

    # Game over with initials entry.
    game.score = 4321
    game.level = 3
    game.best_combo = 5
    game.lives = 1
    game.balls = [Ball(x=240, y=HEIGHT + 50, vx=0, vy=200, stuck=False)]
    game.update(1.0 / 60.0)
    assert game.state == State.GAME_OVER and game.entry_active
    game.update(1.0 / 60.0)
    game.draw(screen)
    assert color_count(screen) > 40

    # Saved leaderboard view.
    for char in "ace":
        game.handle_event(key_event(ord(char), char))
    assert not game.entry_active and game.saved_rank == 1
    game.draw(screen)
    assert color_count(screen) > 40

    # Title now populated with the saved score.
    game.handle_event(key_event(pygame.K_ESCAPE))
    assert game.state == State.TITLE
    game.draw(screen)
    assert color_count(screen) > 40
    assert game.leaderboard.entries[0] == {"initials": "ACE", "score": 4321, "level": 3}


def test_bot_plays_brief_session_without_errors(game, screen):
    game.handle_event(key_event(pygame.K_RETURN))
    assert game.state == State.PLAYING

    max_score = 0
    max_bricks_destroyed = 0
    max_combo = 0
    destroyed_total = 0
    restarts = 0
    previous_bricks = game.bricks_left

    min_paddle = ARENA_LEFT + PADDLE_WIDTH / 2.0
    max_paddle = ARENA_RIGHT - PADDLE_WIDTH / 2.0

    for frame in range(300):
        if game.state == State.PLAYING:
            moving = [ball for ball in game.balls if not ball.stuck]
            if moving:
                # Chase the ball closest to falling, aiming slightly to its
                # outside so returns angle back toward the brick field.
                threat = max(moving, key=lambda ball: (ball.y, ball.vy))
                inward = max(-30.0, min(30.0, (threat.x - WIDTH / 2.0) * 0.12))
                target = max(min_paddle, min(max_paddle, threat.x + inward))
                game.handle_event(motion_event(int(round(target)), 520))
            if any(ball.stuck for ball in game.balls):
                game.handle_event(key_event(pygame.K_SPACE))
        elif game.state == State.LEVEL_CLEAR:
            game.handle_event(key_event(pygame.K_RETURN))
        elif game.state == State.GAME_OVER:
            if game.entry_active:
                for char in "bot":
                    game.handle_event(key_event(ord(char), char))
            else:
                game.handle_event(key_event(pygame.K_RETURN))
                restarts += 1

        game.update(1.0 / 60.0)

        if game.state == State.PLAYING:
            destroyed_now = sum(1 for brick in game.bricks if not brick.alive)
            if previous_bricks is not None and game.bricks_left < previous_bricks:
                destroyed_total += previous_bricks - game.bricks_left
            previous_bricks = game.bricks_left
            max_score = max(max_score, game.score)
            max_bricks_destroyed = max(max_bricks_destroyed, destroyed_now)
            max_combo = max(max_combo, game.best_combo)
        else:
            previous_bricks = None

        if frame % 3 == 0:
            game.draw(screen)

        assert game.state in tuple(State)
        assert all(ball.y < HEIGHT + 200 for ball in game.balls)
        assert 0 <= game.lives <= MAX_LIVES

    game.draw(screen)
    assert color_count(screen) > 40
    # The bot should make contact with the opening layout well within five seconds.
    assert max_score > 0
    assert max_bricks_destroyed >= 1
    assert destroyed_total >= 1
    assert max_combo >= 1
    assert game.state in tuple(State)
    assert restarts == 0  # the tracking bot should not need to spend all three lives in five seconds
