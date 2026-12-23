"""Filesystem locations for Neon Breaker data files."""

from __future__ import annotations

import sys
from pathlib import Path


def app_dir() -> Path:
    """Directory that holds data files for source runs and packaged builds."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def data_path(filename: str) -> Path:
    """Return ``filename`` resolved inside :func:`app_dir`."""
    return app_dir() / filename


def scores_path() -> Path:
    """Path to the persistent leaderboard file."""
    return data_path("highscores.json")


def settings_path() -> Path:
    """Path to the persistent user settings file."""
    return data_path("settings.json")
