"""Persistent user settings for Neon Breaker."""

from __future__ import annotations

import json
import math
import os
from collections.abc import Mapping
from dataclasses import dataclass, fields
from pathlib import Path

from . import paths

VALID_MODES = frozenset({"casual", "standard", "hard"})
DEFAULT_VOLUME = 1.0
DEFAULT_MODE = "standard"


def _normalize_volume(value: object) -> float:
    """Return a finite float in [0.0, 1.0], or the default for bad input."""
    if isinstance(value, bool):
        return DEFAULT_VOLUME
    try:
        volume = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        return DEFAULT_VOLUME
    if not math.isfinite(volume):
        return DEFAULT_VOLUME
    return min(1.0, max(0.0, volume))


def _normalize_bool(value: object, default: bool) -> bool:
    """Return ``value`` when it is a real bool, otherwise ``default``."""
    return value if isinstance(value, bool) else default


def _normalize_mode(value: object) -> str:
    """Return a supported game mode, falling back to the standard mode."""
    if isinstance(value, str) and value in VALID_MODES:
        return value
    return DEFAULT_MODE


@dataclass
class Settings:
    """Player preferences stored in ``settings.json``."""

    music_volume: float = 1.0
    sfx_volume: float = 1.0
    muted: bool = False
    fullscreen: bool = False
    screen_shake: bool = True
    last_mode: str = "standard"

    def __post_init__(self) -> None:
        self.music_volume = _normalize_volume(self.music_volume)
        self.sfx_volume = _normalize_volume(self.sfx_volume)
        self.muted = _normalize_bool(self.muted, False)
        self.fullscreen = _normalize_bool(self.fullscreen, False)
        self.screen_shake = _normalize_bool(self.screen_shake, True)
        self.last_mode = _normalize_mode(self.last_mode)

    @classmethod
    def from_dict(cls, data: object) -> Settings:
        """Build settings from decoded JSON, ignoring unknown and bad fields."""
        if not isinstance(data, Mapping):
            return cls()
        known = {field.name for field in fields(cls)}
        values = {key: value for key, value in data.items() if key in known}
        return cls(**values)  # type: ignore[arg-type]

    @classmethod
    def load(cls, path: str | os.PathLike[str] | None = None) -> Settings:
        """Load settings from disk, returning defaults when the file is unusable."""
        target = Path(path) if path is not None else paths.settings_path()
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return cls()
        return cls.from_dict(raw)

    def to_dict(self) -> dict[str, object]:
        """Return the settings as a JSON-serializable mapping."""
        return {
            "music_volume": self.music_volume,
            "sfx_volume": self.sfx_volume,
            "muted": self.muted,
            "fullscreen": self.fullscreen,
            "screen_shake": self.screen_shake,
            "last_mode": self.last_mode,
        }

    def save(self, path: str | os.PathLike[str] | None = None) -> bool:
        """Atomically write the settings. Returns False on filesystem errors."""
        target = Path(path) if path is not None else paths.settings_path()
        temp_path = target.with_name(target.name + ".tmp")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            temp_path.write_text(
                json.dumps(self.to_dict(), indent=2) + "\n", encoding="utf-8"
            )
            os.replace(temp_path, target)
            return True
        except OSError:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
            return False

    def toggle_mute(self) -> bool:
        """Flip the mute flag and return the new state."""
        self.muted = not self.muted
        return self.muted
