"""Persistent local top-five leaderboards for Neon Breaker."""

from __future__ import annotations

import json
import os
from pathlib import Path

from . import paths
from .config import INITIALS_LENGTH, LEADERBOARD_SIZE
from .modes import DEFAULT_MODE, MODE_ORDER, normalize_mode

_VALID_INITIALS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
SCORES_VERSION = 2


def default_scores_path() -> Path:
    """Where highscores.json lives for source runs and packaged builds."""
    return paths.scores_path()


DEFAULT_SCORES_PATH = default_scores_path()


def sanitize_initials(initials: str) -> str:
    """Uppercase, strip invalid characters, and cap at three characters."""
    cleaned = "".join(ch for ch in str(initials).upper() if ch in _VALID_INITIALS)
    return cleaned[:INITIALS_LENGTH]


def normalize_initials(initials: str, fallback: str = "") -> str:
    """Return exactly three valid characters, right-padding with ``A``.

    Returns ``fallback`` (which may be empty) when nothing valid remains.
    """
    cleaned = sanitize_initials(initials)
    if not cleaned:
        return fallback
    return cleaned.ljust(INITIALS_LENGTH, "A")


def _validated_entries(raw: object) -> list[dict[str, object]]:
    """Return clean, sorted entries from an arbitrary decoded JSON value."""
    if not isinstance(raw, list):
        return []

    cleaned: list[dict[str, object]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        initials = normalize_initials(str(item.get("initials", "")))
        if not initials:
            continue
        score = item.get("score")
        level = item.get("level", 1)
        if isinstance(score, bool) or isinstance(level, bool):
            continue
        if not isinstance(score, (int, float)) or not isinstance(level, (int, float)):
            continue
        score_int = int(score)
        level_int = int(level)
        if score_int <= 0 or level_int < 1:
            continue
        cleaned.append({"initials": initials, "score": score_int, "level": level_int})

    cleaned.sort(key=lambda entry: -int(entry["score"]))  # type: ignore[arg-type]
    return cleaned


class Leaderboard:
    """Top-N score tables per difficulty mode stored in a JSON file."""

    def __init__(
        self, path: str | os.PathLike[str] | None = None, size: int = LEADERBOARD_SIZE
    ) -> None:
        self.path = Path(path) if path is not None else default_scores_path()
        self.size = max(1, int(size))
        self.boards: dict[str, list[dict[str, object]]] = {
            mode: [] for mode in MODE_ORDER
        }
        self.load()

    @property
    def entries(self) -> list[dict[str, object]]:
        """Standard-mode board, kept as a convenience alias."""
        return self.boards[DEFAULT_MODE]

    def entries_for(self, mode: object = DEFAULT_MODE) -> list[dict[str, object]]:
        return self.boards[normalize_mode(mode)]

    def load(self) -> None:
        empty: dict[str, list[dict[str, object]]] = {mode: [] for mode in MODE_ORDER}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            self.boards = empty
            return

        if isinstance(raw, list):
            # Version 1 stored a bare list for the single standard mode.
            empty[DEFAULT_MODE] = _validated_entries(raw)[: self.size]
            self.boards = empty
            return

        boards_raw = raw.get("boards") if isinstance(raw, dict) else None
        if isinstance(boards_raw, dict):
            for mode in MODE_ORDER:
                empty[mode] = _validated_entries(boards_raw.get(mode))[: self.size]
        self.boards = empty

    def save(self) -> bool:
        """Atomically write all boards. Returns False on filesystem errors."""
        payload = {"version": SCORES_VERSION, "boards": self.boards}
        temp_path = self.path.with_name(self.path.name + ".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            os.replace(temp_path, self.path)
            return True
        except OSError:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
            return False

    @property
    def high_score(self) -> int:
        return self.high_score_for(DEFAULT_MODE)

    def high_score_for(self, mode: object = DEFAULT_MODE) -> int:
        entries = self.entries_for(mode)
        return int(entries[0]["score"]) if entries else 0  # type: ignore[arg-type]

    def qualifies(self, score: int, mode: object = DEFAULT_MODE) -> bool:
        """True when a positive score belongs in that mode's table."""
        if score <= 0:
            return False
        entries = self.entries_for(mode)
        if len(entries) < self.size:
            return True
        return score > int(entries[-1]["score"])  # type: ignore[arg-type]

    def add(
        self,
        initials: str,
        score: int,
        level: int,
        mode: object = DEFAULT_MODE,
    ) -> int | None:
        """Insert a qualifying score into one mode, persist, and return its rank."""
        mode_key = normalize_mode(mode)
        score_int = int(score)
        if score_int <= 0 or not self.qualifies(score_int, mode_key):
            return None

        entries = self.boards[mode_key]
        entry: dict[str, object] = {
            "initials": normalize_initials(initials, "AAA"),
            "score": score_int,
            "level": max(1, int(level)),
        }
        entries.append(entry)
        entries.sort(key=lambda item: -int(item["score"]))  # type: ignore[arg-type]
        del entries[self.size :]

        rank: int | None = None
        for index, item in enumerate(entries):
            if item is entry:
                rank = index + 1
                break
        self.save()
        return rank
