"""Difficulty modes, per-mode leaderboards, and the extra level set."""

from __future__ import annotations

import json
import random

import pygame
import pytest

from conftest import click_event, key_event
from neon_breaker.config import (
    ARENA_LEFT,
    ARENA_RIGHT,
    BALL_RADIUS,
    HEIGHT,
    MAX_LIVES,
    PADDLE_EXPANDED_WIDTH,
    PADDLE_WIDTH,
    STARTING_LIVES,
    State,
)
from neon_breaker.entities import Ball
from neon_breaker.game import Game
from neon_breaker.levels import build_level
from neon_breaker.modes import (
    DEFAULT_MODE,
    MODE_ORDER,
    MODES,
    mode_rules,
    mode_speed_for_level,
    normalize_mode,
)
from neon_breaker.screens import mode_tab_rects
from neon_breaker.settings import Settings


def key(keycode: int, text: str = "") -> pygame.event.Event:
    return key_event(keycode, text)


def force_game_over(game: Game, score: int, level: int = 2, best_combo: int = 2) -> None:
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


# ---------------------------------------------------------------------------
# Mode rules
# ---------------------------------------------------------------------------
def test_mode_table_and_standard_matches_existing_defaults():
    assert MODE_ORDER == ("casual", "standard", "hard")
    assert DEFAULT_MODE == "standard"
    assert set(MODES) == set(MODE_ORDER)
    assert normalize_mode("casual") == "casual"
    assert normalize_mode("HARD") == "standard"
    assert normalize_mode(None) == "standard"
    assert normalize_mode("unknown") == "standard"
    assert mode_rules("hard").label == "HARD"
    assert mode_rules("nonsense").key == "standard"

    standard = MODES["standard"]
    assert standard.label == "STANDARD"
    assert standard.starting_lives == STARTING_LIVES == 3
    assert standard.max_lives == MAX_LIVES == 5
    assert standard.paddle_width == PADDLE_WIDTH == 124
    assert standard.paddle_expanded_width == PADDLE_EXPANDED_WIDTH == 184
    assert standard.ball_base_speed == 430.0
    assert standard.ball_speed_step == 32.0
    assert standard.ball_max_base_speed == 610.0
    assert standard.powerup_chance == pytest.approx(0.20)


def test_mode_tuning_values_are_distinct():
    casual = MODES["casual"]
    hard = MODES["hard"]
    assert (casual.starting_lives, casual.max_lives) == (4, 5)
    assert (casual.paddle_width, casual.paddle_expanded_width) == (144, 204)
    assert (casual.ball_base_speed, casual.ball_speed_step, casual.ball_max_base_speed) == (
        390.0,
        26.0,
        550.0,
    )
    assert casual.powerup_chance == pytest.approx(0.24)

    assert (hard.starting_lives, hard.max_lives) == (2, 5)
    assert (hard.paddle_width, hard.paddle_expanded_width) == (108, 160)
    assert (hard.ball_base_speed, hard.ball_speed_step, hard.ball_max_base_speed) == (
        470.0,
        36.0,
        660.0,
    )
    assert hard.powerup_chance == pytest.approx(0.18)


@pytest.mark.parametrize("mode", MODE_ORDER)
def test_speed_scales_by_mode_and_caps(mode):
    rules = mode_rules(mode)
    assert mode_speed_for_level(1, mode) == pytest.approx(rules.ball_base_speed)
    assert mode_speed_for_level(2, mode) == pytest.approx(rules.ball_base_speed + rules.ball_speed_step)
    assert mode_speed_for_level(3, mode) == pytest.approx(
        rules.ball_base_speed + 2 * rules.ball_speed_step
    )
    assert mode_speed_for_level(99, mode) == pytest.approx(rules.ball_max_base_speed)
    assert mode_speed_for_level(0, mode) == pytest.approx(rules.ball_base_speed)
    speeds = [mode_speed_for_level(level, mode) for level in range(1, 30)]
    assert speeds == sorted(speeds)
    assert max(speeds) == pytest.approx(rules.ball_max_base_speed)
    assert rules.ball_max_base_speed <= 660.0


# ---------------------------------------------------------------------------
# Starting and running a mode
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("mode", MODE_ORDER)
def test_start_new_game_applies_mode_rules(game, mode):
    rules = mode_rules(mode)
    if mode != DEFAULT_MODE:
        assert game.set_mode(mode) is True
    assert game.mode == mode
    assert game.rules == rules

    game.start_new_game()
    assert game.mode == mode
    assert game.lives == rules.starting_lives
    assert game.paddle.width == rules.paddle_width
    assert game.current_ball_speed() == pytest.approx(rules.ball_base_speed)
    assert game.state == State.PLAYING
    assert game.balls[0].stuck

    # Wide paddle uses the mode's expanded width and expires back to its base width.
    game._apply_powerup("wide")
    assert game.paddle.width == rules.paddle_expanded_width
    game.effects["wide"] = 0.01
    game.update(0.02)
    assert game.paddle.width == rules.paddle_width

    # Extra life stops at the mode's maximum.
    game.lives = rules.max_lives
    game.score = 0
    game._apply_powerup("life")
    assert game.lives == rules.max_lives
    assert game.score == 500


def test_last_mode_is_restored_on_new_game_instance(screen, tmp_path):
    scores_file = tmp_path / "scores.json"
    settings_file = tmp_path / "settings.json"
    for mode in ("casual", "hard"):
        Settings(last_mode=mode).save(settings_file)
        instance = Game(
            screen=screen,
            scores_path=scores_file,
            settings_path=settings_file,
            audio_enabled=False,
            seed=7,
        )
        assert instance.mode == mode
        instance.start_new_game()
        rules = mode_rules(mode)
        assert instance.lives == rules.starting_lives
        assert instance.paddle.width == rules.paddle_width
        assert instance.current_ball_speed() == pytest.approx(rules.ball_base_speed)
        assert instance.balls[0].stuck


def test_level_speed_progresses_differently_by_mode(started):
    game = started
    expected_step = {"casual": 26.0, "standard": 32.0, "hard": 36.0}
    for mode, step in expected_step.items():
        game.mode = mode
        game.level = 1
        base = game.current_ball_speed()
        game.level = 4
        assert game.current_ball_speed() == pytest.approx(base + 3 * step)
        game.effects["slow"] = 5.0
        assert game.current_ball_speed() == pytest.approx((base + 3 * step) * 0.68)
        game.effects["slow"] = 0.0


def test_powerup_drop_chance_comes_from_mode(started):
    class FixedRandom(random.Random):
        def random(self) -> float:
            return 0.21

    from neon_breaker.entities import Brick

    def make_brick(x: int) -> Brick:
        return Brick(
            rect=pygame.Rect(x, 200, 66, 26),
            row=0,
            col=0,
            hp=1,
            max_hp=1,
            color="cyan",
            points=50,
            kind="c",
        )

    for mode, should_drop in (("casual", True), ("standard", False), ("hard", False)):
        game = started
        game.mode = mode
        game.rng = FixedRandom(1)
        brick = make_brick(300)
        dummy = make_brick(500)
        game.bricks = [brick, dummy]
        game.powerups.clear()
        game.floaters.clear()
        game.particles.clear()
        game.score = 0
        game.combo = 0
        game._hit_brick(brick, brick.center)
        assert len(game.powerups) == (1 if should_drop else 0), mode
        assert game.state == State.PLAYING


@pytest.mark.parametrize("mode", MODE_ORDER)
def test_losing_a_life_uses_mode_paddle_width_and_keeps_mode(started, mode):
    game = started
    game.mode = mode
    game.start_new_game()
    rules = mode_rules(mode)
    starting = rules.starting_lives
    game.paddle.set_width(rules.paddle_expanded_width)
    game.effects = {"wide": 4.0, "slow": 3.0}
    game.balls = [Ball(x=300, y=HEIGHT + 50, vx=0, vy=200, stuck=False)]
    if starting == 1:
        game.lives = 2
    game.update(1.0 / 60.0)
    assert game.mode == mode
    assert game.lives == (2 if starting == 1 else starting) - 1
    assert game.paddle.width == rules.paddle_width
    assert game.effects == {"wide": 0.0, "slow": 0.0}
    assert game.balls[0].stuck
    assert game.balls[0].y == pytest.approx(game.paddle.y - BALL_RADIUS - 2.0)


def test_all_modes_start_with_expected_lives_and_fit_arena(game):
    for mode in MODE_ORDER:
        game.mode = mode
        game.start_new_game()
        rules = mode_rules(mode)
        assert game.lives == rules.starting_lives
        half = game.paddle.width / 2.0
        assert ARENA_LEFT + half <= game.paddle.x <= ARENA_RIGHT - half
        assert 1 <= game.lives <= MAX_LIVES


# ---------------------------------------------------------------------------
# Mode selection flow
# ---------------------------------------------------------------------------
def test_title_mode_cycles_with_keyboard_and_saves(game):
    assert game.mode == "standard"
    game.handle_event(key(pygame.K_a, "a"))
    assert game.mode == "casual"
    game.handle_event(key(pygame.K_LEFT))
    assert game.mode == "hard"
    game.handle_event(key(pygame.K_d, "d"))
    assert game.mode == "casual"
    game.handle_event(key(pygame.K_RIGHT))
    assert game.mode == "standard"
    game.handle_event(key(pygame.K_d, "d"))
    assert game.mode == "hard"
    assert Settings.load(game.settings_path).last_mode == "hard"
    saved = json.loads(game.settings_path.read_text(encoding="utf-8"))
    assert saved["last_mode"] == "hard"
    assert game.state == State.TITLE


def test_title_mode_tabs_click_to_select_and_click_elsewhere_starts(game):
    tabs = dict(mode_tab_rects())
    assert set(tabs) == set(MODE_ORDER)
    assert tabs["casual"].x < tabs["standard"].x < tabs["hard"].x

    hard_center = tabs["hard"].center
    game.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=hard_center))
    assert game.mode == "hard" and game.state == State.TITLE
    # Clicking the already-selected tab keeps the title visible.
    game.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=hard_center))
    assert game.mode == "hard" and game.state == State.TITLE

    casual_center = tabs["casual"].center
    game.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=casual_center))
    assert game.mode == "casual" and game.state == State.TITLE

    # Clicking outside the tabs still starts the game.
    game.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(480, 380)))
    assert game.state == State.PLAYING
    assert game.mode == "casual"
    assert game.lives == mode_rules("casual").starting_lives


def test_mode_cannot_change_outside_title(started):
    game = started
    assert game.mode == "standard"
    game.handle_event(key(pygame.K_a, "a"))  # moves/uses keyboard in play
    assert game.mode == "standard"
    assert game.set_mode("hard") is False
    assert game.cycle_mode(1) is False
    game.pause_game()
    assert game.set_mode("hard") is False
    assert game.cycle_mode(-1) is False
    game.handle_event(key(pygame.K_a, "a"))
    assert game.mode == "standard"
    game.resume_game()
    assert game.mode == "standard"
    game.enter_title()
    assert game.mode == "standard"
    assert game.set_mode("hard") is True
    assert game.mode == "hard"


def test_settings_overlay_blocks_mode_switching(game):
    game.handle_event(key(pygame.K_s))
    assert game.settings_open
    game.handle_event(key(pygame.K_a, "a"))
    game.handle_event(key(pygame.K_d, "d"))
    assert game.mode == "standard"
    game.handle_event(key(pygame.K_ESCAPE))
    assert not game.settings_open
    game.handle_event(key(pygame.K_d, "d"))
    assert game.mode == "hard"


def test_gamepad_cycles_modes_on_title(game):
    game.handle_event(pygame.event.Event(pygame.JOYHATMOTION, value=(1, 0)))
    assert game.mode == "hard"
    game.handle_event(pygame.event.Event(pygame.JOYHATMOTION, value=(-1, 0)))
    assert game.mode == "standard"
    game.handle_event(pygame.event.Event(pygame.JOYAXISMOTION, axis=0, value=-0.8))
    assert game.mode == "casual"
    game.handle_event(pygame.event.Event(pygame.JOYAXISMOTION, axis=0, value=-0.9))
    assert game.mode == "casual"
    game.handle_event(pygame.event.Event(pygame.JOYAXISMOTION, axis=0, value=0.0))
    game.handle_event(pygame.event.Event(pygame.JOYBUTTONDOWN, button=0))
    assert game.state == State.PLAYING and game.mode == "casual"


def test_restart_and_level_advance_keep_mode(game):
    assert game.set_mode("hard") is True
    game.start_new_game()
    rules = mode_rules("hard")
    assert game.lives == rules.starting_lives
    game.level = 1
    game.score = 100
    game._complete_level()
    game.advance_level()
    assert game.mode == "hard"
    assert game.lives == rules.starting_lives
    assert game.paddle.width == rules.paddle_width
    assert game.current_ball_speed() == pytest.approx(mode_speed_for_level(2, "hard"))
    game.pause_game()
    game.handle_event(key(pygame.K_r))
    assert game.state == State.PLAYING and game.mode == "hard"
    assert game.lives == rules.starting_lives
    assert game.score == 0


# ---------------------------------------------------------------------------
# Per-mode game over and leaderboards
# ---------------------------------------------------------------------------
def test_game_over_saves_to_current_mode_board_only(game, screen):
    assert game.set_mode("casual") is True
    game.start_new_game()
    force_game_over(game, score=400, level=2, best_combo=3)
    assert game.state == State.GAME_OVER and game.entry_active
    game.handle_event(key(pygame.K_c, "c"))
    game.handle_event(key(pygame.K_a, "a"))
    game.handle_event(key(pygame.K_s, "s"))
    assert not game.entry_active
    assert game.saved_rank == 1
    game.draw(screen)
    scores_path = game.leaderboard.path

    assert game.leaderboard.entries_for("casual") == [
        {"initials": "CAS", "score": 400, "level": 2}
    ]
    assert game.leaderboard.entries_for("standard") == []
    assert game.leaderboard.entries_for("hard") == []
    saved = json.loads(scores_path.read_text(encoding="utf-8"))
    assert saved["version"] == 2
    assert saved["boards"]["casual"] == [{"initials": "CAS", "score": 400, "level": 2}]
    assert saved["boards"]["standard"] == []
    assert saved["boards"]["hard"] == []

    # Back to title, switch to Standard, and save a separate score there.
    game.handle_event(key(pygame.K_ESCAPE))
    assert game.state == State.TITLE and game.mode == "casual"
    game.handle_event(key(pygame.K_d, "d"))
    assert game.mode == "standard"
    game.draw(screen)  # title with the casual board seeded, then switched
    game.start_new_game()
    force_game_over(game, score=250, level=1, best_combo=1)
    assert game.entry_active
    for letter in "std":
        game.handle_event(key(ord(letter), letter))
    assert not game.entry_active and game.saved_rank == 1
    assert game.leaderboard.entries_for("standard") == [
        {"initials": "STD", "score": 250, "level": 1}
    ]
    assert game.leaderboard.entries_for("casual") == [
        {"initials": "CAS", "score": 400, "level": 2}
    ]
    assert game.leaderboard.entries_for("hard") == []

    # Hard has its own empty board and its own qualification.
    game.enter_title()
    game.handle_event(key(pygame.K_d, "d"))
    assert game.mode == "hard"
    game.draw(screen)
    game.start_new_game()
    force_game_over(game, score=50, level=1, best_combo=1)
    assert game.entry_active
    for letter in "hrd":
        game.handle_event(key(ord(letter), letter))
    assert game.saved_rank == 1
    assert game.leaderboard.entries_for("hard") == [
        {"initials": "HRD", "score": 50, "level": 1}
    ]
    assert [entry["initials"] for entry in game.leaderboard.entries_for("casual")] == ["CAS"]
    assert [entry["initials"] for entry in game.leaderboard.entries_for("standard")] == ["STD"]


def test_full_casual_board_does_not_block_standard_score(game, tmp_path):
    for index in range(5):
        game.leaderboard.add("top", 1000 + index * 100, 3, "casual")
    assert game.set_mode("hard") is True
    game.start_new_game()
    force_game_over(game, score=10, level=1, best_combo=1)
    assert game.entry_active  # Hard board is still empty.
    assert game.leaderboard.entries_for("hard") == []
    game.entry_active = False
    game.enter_title()
    assert game.set_mode("standard") is True
    game.start_new_game()
    force_game_over(game, score=10, level=1, best_combo=1)
    assert game.entry_active
    game.leaderboard.add("std", 10, 1, "standard")
    assert len(game.leaderboard.entries_for("standard")) == 1
    assert len(game.leaderboard.entries_for("casual")) == 5
    assert game.leaderboard.entries_for("hard") == []


def test_legacy_scores_load_into_standard_in_game(screen, tmp_path):
    scores_file = tmp_path / "scores.json"
    settings_file = tmp_path / "settings.json"
    scores_file.write_text(
        json.dumps([{"initials": "OLD", "score": 12345, "level": 4}]),
        encoding="utf-8",
    )
    game = Game(
        screen=screen,
        scores_path=scores_file,
        settings_path=settings_file,
        audio_enabled=False,
        seed=11,
    )
    assert game.leaderboard.entries_for("standard") == [
        {"initials": "OLD", "score": 12345, "level": 4}
    ]
    assert game.leaderboard.entries_for("casual") == []
    assert game.leaderboard.entries_for("hard") == []

    game.set_mode("casual")
    game.start_new_game()
    force_game_over(game, score=500, level=2, best_combo=1)
    for letter in "new":
        game.handle_event(key(ord(letter), letter))
    saved = json.loads(scores_file.read_text(encoding="utf-8"))
    assert saved["version"] == 2
    assert saved["boards"]["standard"] == [
        {"initials": "OLD", "score": 12345, "level": 4}
    ]
    assert saved["boards"]["casual"] == [{"initials": "NEW", "score": 500, "level": 2}]
    assert saved["boards"]["hard"] == []


def test_extra_levels_have_expected_brick_counts_and_loops():
    assert [len(build_level(level)) for level in range(6, 11)] == [50, 52, 48, 58, 46]
    assert len(build_level(11)) == len(build_level(1)) == 40
    first = build_level(1)
    second = build_level(11)
    tough_first = next(b for b in first if b.kind == "T")
    tough_second = next(b for b in second if b.row == tough_first.row and b.col == tough_first.col)
    assert tough_second.max_hp == tough_first.max_hp + 1


def test_mode_paddle_click_starts_correct_lives_and_draw(game, screen):
    tabs = dict(mode_tab_rects())
    game.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=tabs["casual"].center)
    )
    game.handle_event(click_event())  # click at (480, 360) is outside the tab row
    assert game.state == State.PLAYING
    assert game.mode == "casual"
    assert game.lives == 4
    assert game.paddle.width == 144
    game.draw(screen)
