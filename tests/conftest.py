"""Shared pytest fixtures. Runs pygame headlessly for the whole test session."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402
import pytest  # noqa: E402

from neon_breaker.config import HEIGHT, WIDTH  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def pygame_session():
    pygame.mixer.pre_init(44100, -16, 1, 512)
    pygame.init()
    yield
    pygame.quit()


@pytest.fixture
def screen() -> pygame.Surface:
    return pygame.Surface((WIDTH, HEIGHT))


@pytest.fixture
def game(tmp_path, screen):
    from neon_breaker.game import Game

    instance = Game(
        screen=screen,
        scores_path=tmp_path / "scores.json",
        settings_path=tmp_path / "settings.json",
        audio_enabled=False,
        seed=1234,
    )
    yield instance


@pytest.fixture
def started(game):
    game.start_new_game()
    return game


def key_event(key: int, unicode: str = "", mod: int = 0) -> pygame.event.Event:
    """Build a KEYDOWN event for input tests."""
    return pygame.event.Event(pygame.KEYDOWN, key=key, unicode=unicode, mod=mod)


def click_event() -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(480, 360))


def motion_event(x: int, y: int = 500) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEMOTION, pos=(x, y), rel=(0, 0), buttons=(0, 0, 0))
