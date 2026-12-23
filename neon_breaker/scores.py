"""Persistent local top-five leaderboard for Neon Breaker."""

from __future__ import annotations

import json
import os
from pathlib import Path

from . import paths
from .config import INITIALS_LENGTH, LEADERBOARD_SIZE

_VALID_INITIALS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")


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
    """Return clean, sorted entries from arbitrary decoded JSON."""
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
    """Top-N score table stored in a JSON file."""

    def __init__(self, path: str | os.PathLike[str] | None = None, size: int = LEADERBOARD_SIZE) -> None:
        self.path = Path(path) if path is not None else default_scores_path()
        self.size = max(1, int(size))
        self.entries: list[dict[str, object]] = []
        self.load()

    def load(self) -> None:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            self.entries = []
            return
        self.entries = _validated_entries(raw)[: self.size]

    def save(self) -> bool:
        """Atomically write the table. Returns False on filesystem errors."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp_path = self.path.with_name(self.path.name + ".tmp")
            temp_path.write_text(
                json.dumps(self.entries, indent=2) + "\n", encoding="utf-8"
            )
            os.replace(temp_path, self.path)
            return True
        except OSError:
            return False

    @property
    def high_score(self) -> int:
        return int(self.entries[0]["score"]) if self.entries else 0  # type: ignore[arg-type]

    def qualifies(self, score: int) -> bool:
        """True when a positive score belongs in the table."""
        if score <= 0:
            return False
        if len(self.entries) < self.size:
            return True
        return score > int(self.entries[-1]["score"])  # type: ignore[arg-type]

    def add(self, initials: str, score: int, level: int) -> int | None:
        """Insert a qualifying score, persist, and return its 1-based rank."""
        score_int = int(score)
        if score_int <= 0 or not self.qualifies(score_int):
            return None

        entry: dict[str, object] = {
            "initials": normalize_initials(initials, "AAA"),
            "score": score_int,
            "level": max(1, int(level)),
        }
        self.entries.append(entry)
        self.entries.sort(key=lambda item: -int(item["score"]))  # type: ignore[arg-type]
        self.entries = self.entries[: self.size]

        rank: int | None = None
        for index, item in enumerate(self.entries):
            if item is entry:
                rank = index + 1
                break
        self.save()
        return rank
