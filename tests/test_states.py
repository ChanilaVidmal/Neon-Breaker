"""Input handling, menu flows, and pause behavior."""

from __future__ import annotations

import pygame
import pytest

from conftest import click_event, key_event, motion_event
from neon_breaker.config import (
    ARENA_LEFT,
    ARENA_RIGHT,
    BALL_RADIUS,
    BANNER_DURATION,
    PADDLE_EXPANDED_WIDTH,
    PADDLE_WIDTH,
    STARTING_LIVES,
    TOAST_DURATION,
    State,
)
from neon_breaker.entities import FloatingText, Particle, PowerUp
from neon_breaker.levels import build_level


class FakeKeys:
    def __init__(self, pressed: set[int]) -> None:
        self.pressed = pressed

    def __getitem__(self, key: int) -> bool:
        return key in self.pressed


def test_mute_toggle_toast_and_quit(game):
    assert game.audio.muted is False
    game.handle_event(key_event(pygame.K_m))
    assert game.audio.muted is True
    assert game.toast == "SOUND MUTED"
    assert game.toast_timer == pytest.approx(TOAST_DURATION)
    assert game.state == State.TITLE

    for _ in range(100):
        game.update(1.0 / 60.0)
    assert game.toast_timer == 0.0

    game.handle_event(key_event(pygame.K_m))
    assert game.audio.muted is False
    assert game.toast == "SOUND ON"
    assert game.toast_timer > 0.0
    assert game.state == State.TITLE

    game.handle_event(pygame.event.Event(pygame.QUIT))
    assert game.running is False


@pytest.mark.parametrize("key", [pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE])
def test_title_keys_start_a_fresh_game(game, key):
    game.handle_event(key_event(key))
    assert game.state == State.PLAYING
    assert game.score == 0 and game.lives == STARTING_LIVES and game.level == 1
    assert (game.combo, game.best_combo) == (0, 0)
    assert len(game.bricks) == 40 and game.bricks_left == 40
    assert len(game.balls) == 1
    ball = game.balls[0]
    assert ball.stuck
    assert ball.x == pytest.approx(game.paddle.x)
    assert ball.y == pytest.approx(game.paddle.y - BALL_RADIUS - 2.0)
    assert game.banner_timer == pytest.approx(BANNER_DURATION)
    assert game.effects == {"wide": 0.0, "slow": 0.0}
    assert game.state_time == 0.0


def test_title_click_starts_game(game):
    game.handle_event(click_event())
    assert game.state == State.PLAYING
    assert len(game.balls) == 1 and game.balls[0].stuck


def test_escape_quits_from_title(game):
    game.handle_event(key_event(pygame.K_ESCAPE))
    assert game.running is False
    assert game.state == State.TITLE


def test_start_new_game_clears_previous_run_state(started):
    game = started
    game.score = 1234
    game.lives = 1
    game.level = 4
    game.combo = 7
    game.best_combo = 8
    game.effects = {"wide": 5.0, "slow": 4.0}
    game.paddle.set_width(PADDLE_EXPANDED_WIDTH)
    game.paddle.vx = 300.0
    game.powerups = [PowerUp(x=300.0, y=300.0, kind="wide")]
    game.floaters = [FloatingText(x=300.0, y=300.0, text="+100", color=(255, 255, 255))]
    game.particles = [Particle(x=300.0, y=300.0, vx=0.0, vy=0.0, life=1.0, max_life=1.0, size=2.0, color=(255, 255, 255))]
    game.entry_active = True
    game.saved_rank = 2
    game.saved_initials = "ACE"
    game.initials = "AC"
    game.use_mouse = True
    game.mouse_x = 100.0
    game.add_shake(6.0, 0.5)
    game.banner_timer = 0.0
    game.bricks = build_level(4)
    game.state = State.GAME_OVER

    game.start_new_game()
    assert game.state == State.PLAYING and game.state_time == 0.0
    assert game.score == 0 and game.lives == STARTING_LIVES and game.level == 1
    assert game.combo == 0 and game.best_combo == 0
    assert game.effects == {"wide": 0.0, "slow": 0.0}
    assert game.paddle.width == PADDLE_WIDTH and game.paddle.x == pytest.approx(480.0)
    assert game.paddle.vx == 0.0
    assert game.use_mouse is False and game.mouse_x == pytest.approx(480.0)
    assert game.powerups == [] and game.floaters == [] and game.particles == []
    assert game.bricks_left == len(build_level(1)) == 40
    assert len(game.balls) == 1 and game.balls[0].stuck
    assert game.entry_active is False and game.saved_rank is None and game.saved_initials == ""
    assert game.initials == ""
    assert game.shake_time == 0.0
    assert game.banner_timer == pytest.approx(BANNER_DURATION)


def test_launch_pause_resume_restart_and_title_from_pause(started, screen):
    game = started
    ball = game.balls[0]
    assert ball.stuck

    game.handle_event(key_event(pygame.K_SPACE))
    assert not ball.stuck
    assert ball.vy < 0.0 and ball.vx != 0.0
    assert ball.speed == pytest.approx(430.0)
    # A second launch key while the ball is free does nothing.
    velocity = (ball.vx, ball.vy)
    game.handle_event(key_event(pygame.K_SPACE))
    assert (ball.vx, ball.vy) == velocity

    for _ in range(5):
        game.update(1.0 / 60.0)
    assert game.state == State.PLAYING

    frozen = (ball.x, ball.y)
    game.handle_event(key_event(pygame.K_p))
    assert game.state == State.PAUSED and game.state_time == 0.0
    for _ in range(25):
        game.update(0.05)
    assert game.state == State.PAUSED
    assert (ball.x, ball.y) == frozen

    # Inputs that should not act while paused.
    game.handle_event(key_event(pygame.K_SPACE))
    game.handle_event(click_event())
    game.handle_event(motion_event(300))
    assert game.state == State.PAUSED
    assert (ball.x, ball.y) == frozen

    # M still toggles sound while paused without resuming.
    game.handle_event(key_event(pygame.K_m))
    assert game.audio.muted is True and game.state == State.PAUSED
    game.handle_event(key_event(pygame.K_m))
    assert game.audio.muted is False

    game.draw(screen)  # PAUSED overlay renders without error

    game.handle_event(key_event(pygame.K_ESCAPE))
    assert game.state == State.PLAYING and game.state_time == 0.0
    before = (ball.x, ball.y)
    game.update(1.0 / 60.0)
    assert (ball.x, ball.y) != before

    # R from pause starts a fresh run.
    game.score = 777
    game.handle_event(key_event(pygame.K_p))
    assert game.state == State.PAUSED
    game.handle_event(key_event(pygame.K_r))
    assert game.state == State.PLAYING
    assert game.score == 0 and game.level == 1 and game.lives == STARTING_LIVES
    assert len(game.balls) == 1 and game.balls[0].stuck
    assert game.state_time == 0.0

    # T from pause returns to a clean title screen.
    game.handle_event(key_event(pygame.K_ESCAPE))
    assert game.state == State.PAUSED
    game.handle_event(key_event(pygame.K_t))
    assert game.state == State.TITLE
    assert game.balls == [] and game.bricks == [] and game.powerups == []
    assert game.state_time == 0.0


def test_resume_via_p_and_level_clear_skip_inputs(started):
    game = started
    game.pause_game()
    assert game.state == State.PAUSED
    game.handle_event(key_event(pygame.K_p))
    assert game.state == State.PLAYING

    # Space skips the level-clear card.
    game._complete_level()
    assert game.state == State.LEVEL_CLEAR
    assert game.last_clear_bonus == 500 + 100 * STARTING_LIVES
    game.handle_event(key_event(pygame.K_SPACE))
    assert game.state == State.PLAYING and game.level == 2
    assert game.bricks_left == len(build_level(2)) == 50

    # Enter and mouse click also skip it; a click on pause is ignored.
    game._complete_level()
    assert game.state == State.LEVEL_CLEAR
    game.handle_event(key_event(pygame.K_RETURN))
    assert game.state == State.PLAYING and game.level == 3

    game._complete_level()
    game.handle_event(click_event())
    assert game.state == State.PLAYING and game.level == 4

    game.pause_game()
    game.handle_event(click_event())
    assert game.state == State.PAUSED


def test_mouse_control_clamps_and_keyboard_takes_over(started, monkeypatch):
    game = started
    game.bricks = []
    game.paddle.move_to(480.0)

    game.handle_event(motion_event(700))
    assert game.use_mouse is True
    assert game.mouse_x == pytest.approx(700.0)
    assert game.paddle.x == pytest.approx(700.0)

    stuck = game.balls[0]
    game.update(1.0 / 60.0)
    assert stuck.stuck
    assert stuck.x == pytest.approx(700.0)
    assert stuck.y == pytest.approx(game.paddle.y - BALL_RADIUS - 2.0)

    game.handle_event(motion_event(-100))
    assert game.paddle.x == pytest.approx(ARENA_LEFT + PADDLE_WIDTH / 2.0)
    game.handle_event(key_event(pygame.K_a, "a"))
    assert game.use_mouse is False

    # Mouse motion is ignored while paused.
    game.handle_event(motion_event(600))
    assert game.use_mouse is True and game.paddle.x == pytest.approx(600.0)
    game.pause_game()
    game.handle_event(motion_event(200))
    assert game.paddle.x == pytest.approx(600.0) and game.mouse_x == pytest.approx(600.0)
    game.resume_game()

    # Keyboard input takes over from the mouse and carries the stuck ball.
    monkeypatch.setattr(pygame.key, "get_pressed", lambda: FakeKeys({pygame.K_d}))
    x_before = game.paddle.x
    game.update(0.05)
    assert game.use_mouse is False
    assert game.paddle.x == pytest.approx(x_before + 760.0 * 0.05)
    assert game.paddle.vx == pytest.approx(760.0)
    assert game.balls[0].x == pytest.approx(game.paddle.x)

    x_here = game.paddle.x
    monkeypatch.setattr(pygame.key, "get_pressed", lambda: FakeKeys({pygame.K_d, pygame.K_LEFT}))
    game.update(0.05)
    assert game.paddle.x == pytest.approx(x_here)
    assert game.paddle.vx == 0.0

    monkeypatch.setattr(pygame.key, "get_pressed", lambda: FakeKeys({pygame.K_LEFT}))
    game.update(0.05)
    assert game.paddle.x == pytest.approx(x_here - 760.0 * 0.05)
    assert game.paddle.vx == pytest.approx(-760.0)

    # Releasing the keys leaves the paddle in place.
    monkeypatch.setattr(pygame.key, "get_pressed", lambda: FakeKeys(set()))
    game.update(0.05)
    assert game.paddle.x == pytest.approx(x_here - 760.0 * 0.05)
    assert game.paddle.vx == 0.0

    # Mouse clamping on the far right; the stuck ball follows on the next update.
    game.handle_event(motion_event(5000))
    assert game.paddle.x == pytest.approx(ARENA_RIGHT - PADDLE_WIDTH / 2.0)
    game.update(1.0 / 60.0)
    assert game.balls[0].x == pytest.approx(game.paddle.x)


def test_keyboard_direction_key_releases_mouse_immediately(started):
    game = started
    game.handle_event(motion_event(600))
    assert game.use_mouse is True
    game.handle_event(key_event(pygame.K_LEFT))
    assert game.use_mouse is False
    game.handle_event(motion_event(620))
    assert game.use_mouse is True
    game.handle_event(key_event(pygame.K_d, "d"))
    assert game.use_mouse is False


def test_advance_level_is_ignored_outside_level_clear(started):
    game = started
    level = game.level
    game.advance_level()
    assert game.level == level and game.state == State.PLAYING
    game.pause_game()
    game.advance_level()
    assert game.level == level and game.state == State.PAUSED
    game.resume_game()
    game.advance_level()
    assert game.level == level and game.state == State.PLAYING


def test_non_initial_cap_guard_on_direct_submit(started):
    # Calling the submit helper directly with no active entry or short initials is a no-op.
    game = started
    game.score = 999
    game.entry_active = False
    game._submit_score()
    assert game.leaderboard.entries == []
    game.entry_active = True
    game.initials = "AB"
    game._submit_score()
    assert game.entry_active is True
    assert game.leaderboard.entries == []
    game.initials = "ab!"
    game._submit_score()
    assert game.entry_active is True
    assert game.leaderboard.entries == []
    assert game.initials == "ab!"
