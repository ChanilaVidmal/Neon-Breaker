"""Settings UI, audio persistence, display flags, and gamepad input tests."""

from __future__ import annotations

import json

import pygame
import pytest

from conftest import click_event, key_event, motion_event
from neon_breaker.config import HEIGHT, PADDLE_WIDTH, WIDTH, State
from neon_breaker.game import Game, display_flags
from neon_breaker.input import (
    AXIS_DEADZONE,
    GAMEPAD_BUTTON_A,
    GAMEPAD_BUTTON_B,
    GAMEPAD_BUTTON_START,
    Gamepad,
    button_action,
    clamp_stick,
    hat_direction,
)
from neon_breaker.settings import Settings


class FakeJoystick:
    def __init__(self, hat: tuple[int, int] = (0, 0), axis: float = 0.0, hats: int = 1, axes: int = 1):
        self.hat = hat
        self.axis = axis
        self.hats = hats
        self.axes = axes

    def get_numhats(self) -> int:
        return self.hats

    def get_hat(self, index: int) -> tuple[int, int]:
        assert index == 0
        return self.hat

    def get_numaxes(self) -> int:
        return self.axes

    def get_axis(self, index: int) -> float:
        assert index == 0
        return self.axis


class FakeGamepad:
    def __init__(self, direction: int = 0) -> None:
        self.current = direction

    def direction(self) -> int:
        return self.current


def joy_button(button: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.JOYBUTTONDOWN, button=button)


def joy_hat(value: tuple[int, int]) -> pygame.event.Event:
    return pygame.event.Event(pygame.JOYHATMOTION, value=value)


def joy_axis(axis: int, value: float) -> pygame.event.Event:
    return pygame.event.Event(pygame.JOYAXISMOTION, axis=axis, value=value)


def test_input_helpers_and_gamepad_direction():
    assert button_action(GAMEPAD_BUTTON_A) == "confirm"
    assert button_action(GAMEPAD_BUTTON_B) == "back"
    assert button_action(GAMEPAD_BUTTON_START) == "pause"
    assert button_action(99) is None
    assert clamp_stick(AXIS_DEADZONE - 0.01) == 0
    assert clamp_stick(AXIS_DEADZONE + 0.01) == 1
    assert clamp_stick(-AXIS_DEADZONE - 0.01) == -1
    assert hat_direction((5, -9)) == (1, -1)
    assert hat_direction((-1, 1)) == (-1, 1)

    pad = Gamepad.__new__(Gamepad)
    pad.joystick = None
    pad.enabled = False
    assert pad.direction() == 0

    pad.joystick = FakeJoystick(axis=0.2)
    assert pad.direction() == 0
    pad.joystick = FakeJoystick(axis=0.8)
    assert pad.direction() == 1
    pad.joystick = FakeJoystick(axis=-0.8)
    assert pad.direction() == -1
    pad.joystick = FakeJoystick(hat=(1, 0), axis=-0.8)
    assert pad.direction() == 1
    pad.joystick = FakeJoystick(hat=(-1, 0), axis=0.8)
    assert pad.direction() == -1
    pad.joystick = FakeJoystick(hat=(0, 0), axis=0.9, hats=0)
    assert pad.direction() == 1
    pad.joystick = FakeJoystick(hat=(0, 0), axis=0.9, axes=0)
    assert pad.direction() == 0

    no_pad = Gamepad()
    assert no_pad.enabled is False
    assert no_pad.direction() == 0


def test_gamepad_buttons_drive_title_play_pause_and_back(game):
    assert game.state == State.TITLE
    game.handle_event(joy_button(5))  # unknown button is ignored
    assert game.state == State.TITLE

    game.handle_event(joy_button(GAMEPAD_BUTTON_A))
    assert game.state == State.PLAYING
    assert game.balls[0].stuck

    game.handle_event(joy_button(GAMEPAD_BUTTON_A))
    assert not game.balls[0].stuck and game.balls[0].vy < 0.0

    game.handle_event(joy_button(GAMEPAD_BUTTON_START))
    assert game.state == State.PAUSED
    game.handle_event(joy_button(GAMEPAD_BUTTON_A))
    assert game.state == State.PLAYING

    game.handle_event(joy_button(GAMEPAD_BUTTON_START))
    assert game.state == State.PAUSED
    game.handle_event(joy_button(GAMEPAD_BUTTON_B))
    assert game.state == State.PLAYING

    game.handle_event(joy_button(GAMEPAD_BUTTON_START))
    game.handle_event(joy_button(GAMEPAD_BUTTON_START))
    assert game.state == State.PLAYING

    game.enter_title()
    game.handle_event(joy_button(GAMEPAD_BUTTON_B))
    assert game.running is False


def test_gamepad_settings_navigation_with_hat_and_stick(game):
    game.handle_event(key_event(pygame.K_s))
    assert game.settings_open and game.settings_index == 0

    game.handle_event(joy_hat((0, 1)))  # up wraps to last row
    assert game.settings_index == 4
    game.handle_event(joy_hat((0, -1)))
    assert game.settings_index == 0
    game.handle_event(joy_hat((1, 0)))  # adjust selected row
    assert game.settings.music_volume == pytest.approx(1.0)
    game.handle_event(joy_hat((-1, 0)))
    assert game.settings.music_volume == pytest.approx(0.9)

    game.handle_event(joy_axis(0, 0.8))
    assert game.settings.music_volume == pytest.approx(1.0)
    game.handle_event(joy_axis(0, 0.9))  # already tilted; no repeat
    assert game.settings.music_volume == pytest.approx(1.0)
    game.handle_event(joy_axis(0, 0.0))
    game.handle_event(joy_axis(0, -0.8))
    assert game.settings.music_volume == pytest.approx(0.9)
    game.handle_event(joy_axis(0, 0.0))

    game.handle_event(joy_axis(1, -0.8))  # stick up = previous row
    assert game.settings_index == 4
    game.handle_event(joy_axis(1, -0.9))
    assert game.settings_index == 4
    game.handle_event(joy_axis(1, 0.0))
    game.handle_event(joy_axis(1, 0.8))  # stick down = next row (wraps)
    assert game.settings_index == 0
    game.handle_event(joy_axis(2, 0.9))  # unrelated axis ignored
    assert game.settings_index == 0

    game.handle_event(joy_button(GAMEPAD_BUTTON_A))  # music up
    assert game.settings.music_volume == pytest.approx(1.0)
    game.handle_event(joy_button(GAMEPAD_BUTTON_B))  # back closes settings
    assert not game.settings_open and game.state == State.TITLE
    game._joy_axis_state[0] = 1
    game.handle_event(joy_axis(0, 0.0))
    assert game._joy_axis_state[0] == 0


def test_gamepad_moves_paddle_and_stuck_ball(started):
    game = started
    game.bricks = []
    game.gamepad = FakeGamepad(1)
    x0 = game.paddle.x

    game.update(0.05)
    assert game.use_mouse is False
    assert game.paddle.x == pytest.approx(x0 + 760.0 * 0.05)
    assert game.paddle.vx == pytest.approx(760.0)
    assert game.balls[0].x == pytest.approx(game.paddle.x)

    game.gamepad.current = 0
    x1 = game.paddle.x
    game.update(0.05)
    assert game.paddle.x == pytest.approx(x1)
    assert game.paddle.vx == 0.0

    game.gamepad.current = -1
    game.update(0.05)
    assert game.paddle.x == pytest.approx(x0)
    assert game.paddle.vx == pytest.approx(-760.0)
    assert game.balls[0].x == pytest.approx(x0)


def test_title_settings_open_adjust_and_persist(game, screen):
    game.handle_event(key_event(pygame.K_s))
    assert game.settings_open and game.state == State.TITLE
    assert game.settings_return_state == State.TITLE
    game.draw(screen)

    # Music volume steps by 10 percent and clamps at the ends.
    game.handle_event(key_event(pygame.K_RIGHT))
    assert game.settings.music_volume == pytest.approx(1.0)
    game.handle_event(key_event(pygame.K_LEFT))
    assert game.settings.music_volume == pytest.approx(0.9)
    assert game.audio.music_channel is None  # audio disabled in tests

    # Move to SFX and change it, then wrap selection around.
    game.handle_event(key_event(pygame.K_DOWN))
    assert game.settings_index == 1
    game.handle_event(key_event(pygame.K_a))
    assert game.settings.sfx_volume == pytest.approx(0.9)
    game.handle_event(key_event(pygame.K_w))
    assert game.settings_index == 0
    game.handle_event(key_event(pygame.K_w))
    assert game.settings_index == len(("music", "sfx", "sound", "fullscreen", "shake")) - 1

    # Shake off, then sound toggle.
    game.handle_event(key_event(pygame.K_RETURN))
    assert game.settings.screen_shake is False
    game.add_shake(5.0, 0.5)
    assert game.shake_time == 0.0
    game.handle_event(key_event(pygame.K_UP))
    assert game.settings_index == 3
    game.handle_event(key_event(pygame.K_SPACE))
    assert game.settings.fullscreen is True
    game.handle_event(key_event(pygame.K_F11))  # F11 works inside settings
    assert game.settings.fullscreen is False
    game.handle_event(key_event(pygame.K_UP))
    assert game.settings_index == 2
    game.handle_event(key_event(pygame.K_RETURN))
    assert game.settings.muted is True
    assert game.audio.muted is True

    saved = json.loads(game.settings_path.read_text(encoding="utf-8"))
    assert saved["music_volume"] == pytest.approx(0.9)
    assert saved["sfx_volume"] == pytest.approx(0.9)
    assert saved["muted"] is True
    assert saved["screen_shake"] is False
    assert saved["fullscreen"] is False

    game.handle_event(key_event(pygame.K_ESCAPE))
    assert not game.settings_open and game.state == State.TITLE
    assert game.audio.muted is True


def test_settings_persist_across_game_instances(game, screen):
    game.handle_event(key_event(pygame.K_s))
    game.handle_event(key_event(pygame.K_LEFT))  # music 0.9
    game.handle_event(key_event(pygame.K_DOWN))
    game.handle_event(key_event(pygame.K_LEFT))  # sfx 0.9
    game.handle_event(key_event(pygame.K_DOWN))
    game.handle_event(key_event(pygame.K_RETURN))  # mute on
    game.handle_event(key_event(pygame.K_DOWN))
    game.handle_event(key_event(pygame.K_RETURN))  # fullscreen on
    game.handle_event(key_event(pygame.K_DOWN))
    game.handle_event(key_event(pygame.K_RETURN))  # shake off
    game.handle_event(key_event(pygame.K_s))
    assert not game.settings_open

    reloaded = Game(
        screen=screen,
        scores_path=game.leaderboard.path,
        settings_path=game.settings_path,
        audio_enabled=False,
        seed=99,
    )
    assert reloaded.settings.music_volume == pytest.approx(0.9)
    assert reloaded.settings.sfx_volume == pytest.approx(0.9)
    assert reloaded.settings.muted is True
    assert reloaded.settings.fullscreen is True
    assert reloaded.settings.screen_shake is False
    assert reloaded.audio.muted is True
    reloaded.add_shake(4.0, 0.5)
    assert reloaded.shake_time == 0.0


def test_mute_key_persists_immediately(game, screen):
    game.handle_event(key_event(pygame.K_m))
    assert game.settings.muted is True
    assert game.audio.muted is True
    assert game.toast == "SOUND MUTED"
    data = json.loads(game.settings_path.read_text(encoding="utf-8"))
    assert data["muted"] is True

    reloaded = Game(
        screen=screen,
        scores_path=game.leaderboard.path,
        settings_path=game.settings_path,
        audio_enabled=False,
        seed=5,
    )
    assert reloaded.audio.muted is True
    assert reloaded.settings.muted is True
    reloaded.handle_event(key_event(pygame.K_m))
    assert reloaded.audio.muted is False
    assert reloaded.toast == "SOUND ON"
    assert Settings.load(game.settings_path).muted is False


def test_pause_settings_open_close_and_input_blocking(started, screen):
    game = started
    game.handle_event(key_event(pygame.K_SPACE))
    for _ in range(4):
        game.update(1.0 / 60.0)
    game.handle_event(key_event(pygame.K_p))
    assert game.state == State.PAUSED

    game.handle_event(key_event(pygame.K_s))
    assert game.settings_open and game.state == State.PAUSED
    assert game.settings_return_state == State.PAUSED

    # Gameplay and pause shortcuts do not leak through the settings overlay.
    ball = game.balls[0]
    before = (ball.x, ball.y)
    game.handle_event(key_event(pygame.K_SPACE))  # adjusts setting instead
    game.handle_event(key_event(pygame.K_p))
    game.handle_event(key_event(pygame.K_r))
    game.handle_event(key_event(pygame.K_ESCAPE))  # first Esc closes settings
    assert not game.settings_open and game.state == State.PAUSED
    game.update(0.05)
    assert (ball.x, ball.y) == before

    # Mouse motion and clicks are ignored while settings is open.
    game.handle_event(key_event(pygame.K_s))
    x_before = game.paddle.x
    game.handle_event(motion_event(100))
    game.handle_event(click_event())
    assert game.settings_open
    assert game.paddle.x == pytest.approx(x_before)
    game.draw(screen)
    game.handle_event(key_event(pygame.K_s))
    assert not game.settings_open and game.state == State.PAUSED

    game.handle_event(key_event(pygame.K_p))
    assert game.state == State.PLAYING


def test_f11_fullscreen_toggle_and_toast(game):
    game.handle_event(key_event(pygame.K_F11))
    assert game.settings.fullscreen is True
    assert game.toast == "FULLSCREEN ON"
    assert Settings.load(game.settings_path).fullscreen is True
    game.handle_event(key_event(pygame.K_F11))
    assert game.settings.fullscreen is False
    assert game.toast == "FULLSCREEN OFF"
    assert Settings.load(game.settings_path).fullscreen is False

    # F11 is ignored as an initial character when typing initials.
    game.start_new_game()
    game.score = 500
    game.level = 1
    game.lives = 1
    game.balls = []
    game._lose_life()
    assert game.state == State.GAME_OVER and game.entry_active
    game.handle_event(key_event(pygame.K_F11))
    assert game.settings.fullscreen is True
    assert game.initials == ""


def test_managed_display_flags_follow_fullscreen_setting(monkeypatch, tmp_path, screen):
    calls: list[tuple[tuple[int, int], int]] = []

    def fake_set_mode(size: tuple[int, int], flags: int = 0, *args, **kwargs):
        calls.append((size, flags))
        return screen

    monkeypatch.setattr(pygame.display, "set_mode", fake_set_mode)
    settings_file = tmp_path / "settings.json"
    game = Game(
        screen=None,
        scores_path=tmp_path / "scores.json",
        settings_path=settings_file,
        audio_enabled=False,
        seed=3,
    )
    windowed_flags = display_flags(False)
    fullscreen_flags = display_flags(True)
    assert windowed_flags == pygame.SCALED | pygame.RESIZABLE
    assert fullscreen_flags == pygame.SCALED | pygame.FULLSCREEN
    assert not fullscreen_flags & pygame.RESIZABLE
    assert game.managed_display is True
    assert calls[0] == ((WIDTH, HEIGHT), windowed_flags)

    game.toggle_fullscreen()
    assert calls[-1] == ((WIDTH, HEIGHT), fullscreen_flags)
    assert Settings.load(settings_file).fullscreen is True

    game.toggle_fullscreen()
    assert calls[-1] == ((WIDTH, HEIGHT), windowed_flags)
    assert Settings.load(settings_file).fullscreen is False

    # A saved fullscreen preference is applied on startup.
    Settings(fullscreen=True).save(settings_file)
    calls.clear()
    Game(
        screen=None,
        scores_path=tmp_path / "scores.json",
        settings_path=settings_file,
        audio_enabled=False,
        seed=3,
    )
    assert calls[0] == ((WIDTH, HEIGHT), fullscreen_flags)


def test_settings_fullscreen_row_applies_fullscreen_flags(monkeypatch, tmp_path, screen):
    calls: list[int] = []

    def fake_set_mode(size: tuple[int, int], flags: int = 0, *args, **kwargs):
        calls.append(flags)
        return screen

    monkeypatch.setattr(pygame.display, "set_mode", fake_set_mode)
    settings_file = tmp_path / "settings.json"
    game = Game(
        screen=None,
        scores_path=tmp_path / "scores.json",
        settings_path=settings_file,
        audio_enabled=False,
        seed=3,
    )
    assert calls[-1] == display_flags(False)

    game.handle_event(key_event(pygame.K_s))
    assert game.settings_open and game.settings_index == 0
    for _ in range(3):
        game.handle_event(key_event(pygame.K_DOWN))
    assert game.settings_index == 3
    game.handle_event(key_event(pygame.K_RIGHT))
    assert game.settings.fullscreen is True
    assert calls[-1] == display_flags(True)
    assert Settings.load(settings_file).fullscreen is True
    assert game.settings_open and game.state == State.TITLE

    game.handle_event(key_event(pygame.K_LEFT))
    assert game.settings.fullscreen is False
    assert calls[-1] == display_flags(False)
    assert Settings.load(settings_file).fullscreen is False


def test_fullscreen_failure_reverts_to_windowed_mode(monkeypatch, tmp_path, screen):
    calls: list[int] = []

    def fake_set_mode(size: tuple[int, int], flags: int = 0, *args, **kwargs):
        calls.append(flags)
        if flags & pygame.FULLSCREEN:
            raise pygame.error("simulated fullscreen failure")
        return screen

    monkeypatch.setattr(pygame.display, "set_mode", fake_set_mode)
    settings_file = tmp_path / "settings.json"
    Settings(fullscreen=True).save(settings_file)
    game = Game(
        screen=None,
        scores_path=tmp_path / "scores.json",
        settings_path=settings_file,
        audio_enabled=False,
        seed=3,
    )
    # The first fullscreen attempt fails, SDL is restarted, fullscreen fails
    # again, then the game falls back to the windowed scaled flags.
    assert calls == [display_flags(True), display_flags(True), display_flags(False)]
    assert game.settings.fullscreen is False
    assert Settings.load(settings_file).fullscreen is False

    calls.clear()
    game.handle_event(key_event(pygame.K_F11))
    assert calls == [display_flags(True), display_flags(True), display_flags(False)]
    assert game.settings.fullscreen is False
    assert game.toast == "FULLSCREEN UNAVAILABLE"
    assert Settings.load(settings_file).fullscreen is False


def test_screen_shake_toggle_persists_and_disables_shake(started):
    game = started
    game.settings.screen_shake = True
    assert game.settings.screen_shake is True
    game.add_shake(6.0, 0.5)
    assert game.shake_time == pytest.approx(0.5)
    assert game._shake_offset() != (0, 0)

    game.settings.screen_shake = False
    assert game._shake_offset() == (0, 0)
    game.add_shake(6.0, 0.5)
    assert game.shake_time == pytest.approx(0.5)  # existing timer untouched by add_shake no-op
    game.shake_time = 0.0
    game.add_shake(6.0, 0.5)
    assert game.shake_time == 0.0

    # Paddle width sanity after settings usage.
    assert game.paddle.width == PADDLE_WIDTH
