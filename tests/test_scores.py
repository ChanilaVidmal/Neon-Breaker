"""Leaderboard persistence and validation tests."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from neon_breaker.scores import (
    Leaderboard,
    default_scores_path,
    normalize_initials,
    sanitize_initials,
)


def test_default_scores_path_source_run(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    expected = Path(__file__).resolve().parents[1] / "highscores.json"
    assert default_scores_path() == expected


def test_default_scores_path_frozen_build_sits_next_to_exe(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "NeonBreaker.exe"))
    assert default_scores_path() == tmp_path / "highscores.json"


def test_leaderboard_uses_default_path_when_none(monkeypatch, tmp_path):
    expected = tmp_path / "custom" / "highscores.json"
    monkeypatch.setattr("neon_breaker.scores.default_scores_path", lambda: expected)
    board = Leaderboard()
    assert board.path == expected
    assert board.entries == []


def test_sanitize_initials_filters_and_truncates():
    assert sanitize_initials("ace") == "ACE"
    assert sanitize_initials(" a!b c9xyz ") == "ABC"
    assert sanitize_initials("xy") == "XY"
    assert sanitize_initials("!!!") == ""
    assert sanitize_initials("12345") == "123"


def test_normalize_initials_pads_to_three():
    assert normalize_initials("a") == "AAA"
    assert normalize_initials("xy") == "XYA"
    assert normalize_initials("ace") == "ACE"
    assert normalize_initials("a!c") == "ACA"
    assert normalize_initials("!!!") == ""
    assert normalize_initials("!!!", fallback="ZZZ") == "ZZZ"


def test_empty_leaderboard_qualification(tmp_path):
    board = Leaderboard(tmp_path / "scores.json")
    assert board.entries == []
    assert board.high_score == 0
    assert not board.qualifies(0)
    assert not board.qualifies(-50)
    assert board.qualifies(1)
    assert board.add("ace", 0, 1) is None
    assert not (tmp_path / "scores.json").exists()


def test_add_sorts_persists_and_reloads(tmp_path):
    path = tmp_path / "nested" / "scores.json"
    board = Leaderboard(path)
    assert board.add("ace", 100, 1) == 1
    assert board.add("zed", 300, 2) == 1
    assert board.add("kai", 200, 3) == 2

    assert board.entries == [
        {"initials": "ZED", "score": 300, "level": 2},
        {"initials": "KAI", "score": 200, "level": 3},
        {"initials": "ACE", "score": 100, "level": 1},
    ]
    assert board.high_score == 300
    # No leftover temporary file after the atomic replace.
    assert sorted(item.name for item in path.parent.iterdir()) == ["scores.json"]

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved == board.entries

    reloaded = Leaderboard(path)
    assert reloaded.entries == board.entries
    assert reloaded.high_score == 300


def test_short_initials_are_padded_and_survive_reload(tmp_path):
    path = tmp_path / "scores.json"
    board = Leaderboard(path)
    assert board.add("a", 50, 2) == 1
    assert board.add("xy", 75, 3) == 1
    assert [entry["initials"] for entry in board.entries] == ["XYA", "AAA"]
    reloaded = Leaderboard(path)
    assert reloaded.entries == board.entries


def test_leaderboard_caps_at_five_and_rejects_low_or_tied_scores(tmp_path):
    path = tmp_path / "scores.json"
    board = Leaderboard(path)
    for name, score in (("aaa", 100), ("bbb", 200), ("ccc", 300), ("ddd", 400), ("eee", 500)):
        assert board.add(name, score, 1) is not None
    assert len(board.entries) == 5
    snapshot = json.loads(path.read_text(encoding="utf-8"))

    assert board.qualifies(500)
    assert board.qualifies(101)
    assert not board.qualifies(100)  # ties with the lowest score do not qualify
    assert board.add("low", 50, 9) is None
    assert board.add("tie", 100, 9) is None
    assert json.loads(path.read_text(encoding="utf-8")) == snapshot

    assert board.add("six", 250, 4) == 4
    assert len(board.entries) == 5
    assert [entry["score"] for entry in board.entries] == [500, 400, 300, 250, 200]
    assert board.entries[3] == {"initials": "SIX", "score": 250, "level": 4}
    assert Leaderboard(path).entries == board.entries


def test_corrupt_file_falls_back_and_recovers(tmp_path):
    path = tmp_path / "scores.json"
    path.write_text("{ definitely not json", encoding="utf-8")
    board = Leaderboard(path)
    assert board.entries == []

    path.write_text('{"entries": "wrong shape"}', encoding="utf-8")
    assert Leaderboard(path).entries == []

    path.write_text("null", encoding="utf-8")
    assert Leaderboard(path).entries == []

    assert board.add("ace", 1234, 2) == 1
    assert Leaderboard(path).entries == [{"initials": "ACE", "score": 1234, "level": 2}]


def test_load_filters_invalid_rows_and_repairs_legacy_initials(tmp_path):
    path = tmp_path / "scores.json"
    raw = [
        {"initials": "a", "score": 120, "level": 2},
        {"initials": "bob", "score": 70, "level": 1},
        {"initials": "bad", "score": -10, "level": 1},
        {"initials": "bad", "score": True, "level": 1},
        {"initials": "bad", "score": 50, "level": 0},
        {"initials": "cat", "score": 90, "level": 2},
        {"initials": "!!!", "score": 900, "level": 1},
        {"initials": "eve", "score": "999", "level": 1},
        {"initials": "max", "score": 80, "level": 1},
        {"initials": "top", "score": 999, "level": 2},
        {"initials": "cut", "score": 60, "level": 1},
        "junk",
        42,
        None,
    ]
    path.write_text(json.dumps(raw), encoding="utf-8")
    board = Leaderboard(path)
    assert board.entries == [
        {"initials": "TOP", "score": 999, "level": 2},
        {"initials": "AAA", "score": 120, "level": 2},
        {"initials": "CAT", "score": 90, "level": 2},
        {"initials": "MAX", "score": 80, "level": 1},
        {"initials": "BOB", "score": 70, "level": 1},
    ]


def test_unwritable_destination_degrades_gracefully(tmp_path):
    # Use a directory as the target path so both reading and replacing fail.
    board = Leaderboard(tmp_path)
    assert board.entries == []
    assert board.add("ace", 500, 2) == 1
    assert board.entries == [{"initials": "ACE", "score": 500, "level": 2}]
    assert board.qualifies(100)
