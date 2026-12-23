"""Settings persistence, validation, and data path tests."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pytest

from neon_breaker import paths
from neon_breaker.settings import Settings


def test_defaults_for_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing" / "settings.json"
    settings = Settings.load(missing)
    assert settings == Settings()
    assert settings.music_volume == 1.0
    assert settings.sfx_volume == 1.0
    assert settings.muted is False
    assert settings.fullscreen is False
    assert settings.screen_shake is True
    assert settings.last_mode == "standard"
    assert not missing.exists()


def test_default_path_is_used_for_load_and_save(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    target = tmp_path / "settings.json"
    monkeypatch.setattr(paths, "settings_path", lambda: target)

    assert Settings.load() == Settings()
    assert not target.exists()

    settings = Settings(music_volume=0.6, sfx_volume=0.4, muted=True, last_mode="casual")
    assert settings.save() is True
    assert Settings.load() == settings


def test_save_and_load_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "settings.json"
    original = Settings(
        music_volume=0.35,
        sfx_volume=0.8,
        muted=True,
        fullscreen=True,
        screen_shake=False,
        last_mode="hard",
    )
    assert original.save(path) is True

    text = path.read_text(encoding="utf-8")
    assert text.endswith("\n")
    assert text == json.dumps(original.to_dict(), indent=2) + "\n"
    assert Settings.load(path) == original
    assert Settings.load(str(path)) == original
    # No leftover temporary file after the atomic replace.
    assert sorted(item.name for item in path.parent.iterdir()) == ["settings.json"]


def test_to_dict_contains_all_fields() -> None:
    settings = Settings(
        music_volume=0.5,
        sfx_volume=0.25,
        muted=True,
        fullscreen=True,
        screen_shake=False,
        last_mode="casual",
    )
    assert settings.to_dict() == {
        "music_volume": 0.5,
        "sfx_volume": 0.25,
        "muted": True,
        "fullscreen": True,
        "screen_shake": False,
        "last_mode": "casual",
    }


@pytest.mark.parametrize(
    "payload",
    [
        "{ definitely not json",
        "",
        "null",
        "[]",
        '"standard"',
        "42",
        "true",
        '[{"music_volume": 0.2}]',
    ],
)
def test_corrupt_or_non_dict_file_falls_back_to_defaults(
    tmp_path: Path, payload: str
) -> None:
    path = tmp_path / "settings.json"
    path.write_text(payload, encoding="utf-8")
    assert Settings.load(path) == Settings()


def test_directory_path_loads_defaults(tmp_path: Path) -> None:
    # Reading a directory raises OSError, which load treats as unreadable.
    assert Settings.load(tmp_path) == Settings()


def test_unknown_keys_are_ignored(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps(
            {
                "music_volume": 0.4,
                "last_mode": "casual",
                "mystery_option": True,
                "another": {"nested": 1},
            }
        ),
        encoding="utf-8",
    )
    loaded = Settings.load(path)
    assert loaded == Settings(music_volume=0.4, last_mode="casual")
    assert not hasattr(loaded, "mystery_option")


def test_bad_fields_fall_back_individually(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps(
            {
                "music_volume": 0.25,
                "sfx_volume": "loud",
                "muted": "yes",
                "fullscreen": 1,
                "screen_shake": 0,
                "last_mode": "nightmare",
            }
        ),
        encoding="utf-8",
    )
    loaded = Settings.load(path)
    assert loaded.music_volume == 0.25
    assert loaded.sfx_volume == 1.0
    assert loaded.muted is False
    assert loaded.fullscreen is False
    assert loaded.screen_shake is True
    assert loaded.last_mode == "standard"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (-0.5, 0.0),
        (-100, 0.0),
        (0.0, 0.0),
        (0.42, 0.42),
        (1, 1.0),
        (1.0, 1.0),
        (2.5, 1.0),
        (999, 1.0),
    ],
)
def test_volumes_are_coerced_to_float_and_clamped(raw: float, expected: float) -> None:
    settings = Settings(music_volume=raw, sfx_volume=raw)
    assert settings.music_volume == expected
    assert settings.sfx_volume == expected
    assert type(settings.music_volume) is float
    assert type(settings.sfx_volume) is float


def test_numeric_string_volumes_are_coerced() -> None:
    settings = Settings(music_volume="0.5", sfx_volume="2")  # type: ignore[arg-type]
    assert settings.music_volume == 0.5
    assert settings.sfx_volume == 1.0
    assert type(settings.music_volume) is float


@pytest.mark.parametrize(
    ("field", "bad_value"),
    [
        ("music_volume", "loud"),
        ("music_volume", None),
        ("music_volume", []),
        ("music_volume", {}),
        ("music_volume", False),
        ("music_volume", True),
        ("music_volume", 10**400),
        ("sfx_volume", False),
        ("sfx_volume", True),
        ("sfx_volume", "very loud"),
    ],
)
def test_invalid_volume_types_fall_back_to_default(
    field: str, bad_value: object
) -> None:
    settings = Settings(**{field: bad_value})  # type: ignore[arg-type]
    assert getattr(settings, field) == 1.0


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_volumes_fall_back_to_default(bad: float) -> None:
    settings = Settings(music_volume=bad, sfx_volume=bad)
    assert settings.music_volume == 1.0
    assert settings.sfx_volume == 1.0
    assert math.isfinite(settings.music_volume)
    assert math.isfinite(settings.sfx_volume)


def test_non_finite_values_in_file_fall_back_to_default(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(
        '{"music_volume": NaN, "sfx_volume": Infinity}', encoding="utf-8"
    )
    loaded = Settings.load(path)
    assert loaded.music_volume == 1.0
    assert loaded.sfx_volume == 1.0


@pytest.mark.parametrize(
    ("field", "bad_value", "expected"),
    [
        ("muted", "yes", False),
        ("muted", 1, False),
        ("muted", 0, False),
        ("muted", None, False),
        ("fullscreen", "true", False),
        ("fullscreen", 1, False),
        ("fullscreen", [], False),
        ("screen_shake", 0, True),
        ("screen_shake", "false", True),
        ("screen_shake", None, True),
    ],
)
def test_non_bool_flags_fall_back_to_field_default(
    field: str, bad_value: object, expected: bool
) -> None:
    settings = Settings(**{field: bad_value})  # type: ignore[arg-type]
    assert getattr(settings, field) is expected


def test_bool_flags_are_preserved() -> None:
    settings = Settings(muted=True, fullscreen=True, screen_shake=False)
    assert settings.muted is True
    assert settings.fullscreen is True
    assert settings.screen_shake is False


@pytest.mark.parametrize("mode", ["casual", "standard", "hard"])
def test_valid_modes_are_preserved(mode: str) -> None:
    assert Settings(last_mode=mode).last_mode == mode


@pytest.mark.parametrize("bad", ["", "insane", "HARD", " standard", None, 3, ["hard"]])
def test_invalid_last_mode_falls_back_to_standard(bad: object) -> None:
    assert Settings(last_mode=bad).last_mode == "standard"  # type: ignore[arg-type]


def test_toggle_mute_flips_and_returns_state() -> None:
    settings = Settings()
    assert settings.muted is False
    assert settings.toggle_mute() is True
    assert settings.muted is True
    assert settings.toggle_mute() is False
    assert settings.muted is False

    muted = Settings(muted=True)
    assert muted.toggle_mute() is False
    assert muted.muted is False


def test_save_returns_false_for_directory_path(tmp_path: Path) -> None:
    target = tmp_path / "settings.json"
    target.mkdir()
    settings = Settings(music_volume=0.3)
    assert settings.save(target) is False
    assert target.is_dir()
    assert not (tmp_path / "settings.json.tmp").exists()


def test_app_dir_and_data_paths_for_source_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(sys, "frozen", raising=False)
    root = Path(__file__).resolve().parents[1]
    assert paths.app_dir() == root
    assert paths.data_path("example.json") == root / "example.json"
    assert paths.scores_path() == root / "highscores.json"
    assert paths.settings_path() == root / "settings.json"


def test_frozen_false_still_uses_project_root(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "NeonBreaker.exe"))
    assert paths.app_dir() == Path(__file__).resolve().parents[1]


def test_data_paths_for_frozen_build_sit_next_to_executable(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "NeonBreaker.exe"))
    assert paths.app_dir() == tmp_path
    assert paths.data_path("example.json") == tmp_path / "example.json"
    assert paths.scores_path() == tmp_path / "highscores.json"
    assert paths.settings_path() == tmp_path / "settings.json"
