"""Procedural audio synthesis and AudioManager behavior (headless mixer)."""

from __future__ import annotations

import math
from array import array

import pygame
import pytest

from neon_breaker.audio import (
    MUSIC_VOLUME,
    SFX_GAIN,
    SFX_NAMES,
    AudioManager,
    _to_buffer,
    build_music,
    build_sfx,
    synth_noise,
    synth_tone,
)

SAMPLE_RATE = 44100


@pytest.fixture(scope="module")
def sfx_bank():
    return build_sfx(SAMPLE_RATE)


@pytest.fixture(scope="module")
def music_track():
    return build_music(SAMPLE_RATE)


@pytest.fixture(scope="module")
def manager():
    instance = AudioManager(enabled=True)
    yield instance
    if instance.music_channel is not None:
        instance.music_channel.stop()


def _zero_crossings(samples: list[float]) -> int:
    return sum(
        1
        for first, second in zip(samples, samples[1:])
        if (first < 0.0 <= second) or (first >= 0.0 > second)
    )


def test_synth_tone_length_envelope_and_glide():
    tone = synth_tone(440.0, 880.0, 0.2, SAMPLE_RATE, "sine", 0.5, attack=0.0, release=0.0)
    assert len(tone) == int(0.2 * SAMPLE_RATE)
    assert max(abs(value) for value in tone) == pytest.approx(0.5, abs=1e-3)
    quarter = len(tone) // 4
    assert _zero_crossings(tone[-quarter:]) > _zero_crossings(tone[:quarter]) * 1.5

    enveloped = synth_tone(440.0, 440.0, 0.1, SAMPLE_RATE, "sine", 0.5, attack=0.01, release=0.02)
    assert abs(enveloped[0]) < 1e-6
    assert abs(enveloped[-1]) < 1e-3
    assert max(abs(value) for value in enveloped) <= 0.5 + 1e-9
    assert synth_tone(440, 440, 0.0, SAMPLE_RATE) == []


@pytest.mark.parametrize("waveform", ["sine", "triangle", "square", "saw"])
def test_waveforms_are_bounded(waveform):
    samples = synth_tone(440.0, 440.0, 0.05, SAMPLE_RATE, waveform, 0.5)
    assert len(samples) == int(0.05 * SAMPLE_RATE)
    peak = max(abs(value) for value in samples)
    assert 0.2 < peak <= 0.5 + 1e-9
    assert all(math.isfinite(value) for value in samples)


def test_noise_is_deterministic_and_enveloped():
    first = synth_noise(0.05, SAMPLE_RATE, 0.4, decay=30.0, seed=7)
    again = synth_noise(0.05, SAMPLE_RATE, 0.4, decay=30.0, seed=7)
    other = synth_noise(0.05, SAMPLE_RATE, 0.4, decay=30.0, seed=8)
    assert first == again
    assert first != other
    assert max(abs(value) for value in first) <= 0.4 + 1e-9
    assert abs(first[0]) < 1e-6
    assert max(abs(value) for value in first[:200]) > max(abs(value) for value in first[-200:])


def test_to_buffer_packs_mono_and_stereo_little_endian_16_bit():
    mono = _to_buffer([0.0, 0.5, 1.0, -1.0, 2.5, -2.5], 1)
    assert len(mono) == 6 * 2
    assert list(array("h", mono)) == [0, 16383, 32767, -32767, 32767, -32767]

    stereo = _to_buffer([0.0, 1.0, -1.0], 2)
    assert len(stereo) == 3 * 4
    assert list(array("h", stereo)) == [0, 0, 32767, 32767, -32767, -32767]


def test_sfx_bank_has_every_sound_normalized_and_nonempty(sfx_bank):
    assert set(sfx_bank) == set(SFX_NAMES) == set(SFX_GAIN)
    assert all(0.0 < gain <= 1.0 for gain in SFX_GAIN.values())
    for name in SFX_NAMES:
        samples = sfx_bank[name]
        assert len(samples) > 100, name
        assert all(math.isfinite(value) for value in samples), name
        assert max(abs(value) for value in samples) == pytest.approx(0.82, abs=1e-3), name


def test_music_loop_length_level_and_loop_boundaries(music_track):
    expected_length = int(round(16 * (60.0 / 108.0) * SAMPLE_RATE))
    assert len(music_track) == expected_length == 392000
    assert all(math.isfinite(value) for value in music_track)
    peak = max(abs(value) for value in music_track)
    assert peak == pytest.approx(0.78, abs=2e-3)
    rms = math.sqrt(sum(value * value for value in music_track) / len(music_track))
    assert 0.03 < rms < 0.5
    assert abs(music_track[0]) < 0.25
    assert abs(music_track[-1]) < 0.01


def test_manager_initializes_sounds_and_music(manager):
    assert pygame.mixer.get_init() is not None
    assert manager.enabled is True
    assert manager.muted is False
    assert set(SFX_NAMES).issubset(manager.sounds)
    assert "music" in manager.sounds
    assert manager.sounds["music"].get_length() == pytest.approx(392000 / 44100, abs=0.02)
    assert manager.music_channel is not None
    assert manager.music_channel.get_busy() is True
    assert float(manager.music_channel.get_volume()) == pytest.approx(MUSIC_VOLUME, abs=0.02)

    for name in SFX_NAMES:
        manager.play(name)
    manager.play("does_not_exist")

    assert manager.toggle_mute() is True
    assert manager.muted is True
    assert float(manager.music_channel.get_volume()) == pytest.approx(0.0, abs=1e-3)
    manager.play("ui")  # silent while muted
    assert manager.toggle_mute() is False
    assert float(manager.music_channel.get_volume()) == pytest.approx(MUSIC_VOLUME, abs=0.02)


def test_manager_volume_controls(manager):
    manager.set_volumes(music=0.5, sfx=0.4)
    assert float(manager.music_channel.get_volume()) == pytest.approx(MUSIC_VOLUME * 0.5, abs=0.02)
    manager.play("break")
    assert manager.sounds["break"].get_volume() == pytest.approx(SFX_GAIN["break"] * 0.4, abs=0.02)

    manager.set_muted(True)
    assert float(manager.music_channel.get_volume()) == pytest.approx(0.0, abs=1e-3)
    manager.play("break")
    assert manager.sounds["break"].get_volume() == pytest.approx(SFX_GAIN["break"] * 0.4, abs=0.02)

    manager.set_muted(False)
    assert float(manager.music_channel.get_volume()) == pytest.approx(MUSIC_VOLUME * 0.5, abs=0.02)
    manager.set_volumes(music=1.0, sfx=1.0)
    assert float(manager.music_channel.get_volume()) == pytest.approx(MUSIC_VOLUME, abs=0.02)
    manager.play("break")
    assert manager.sounds["break"].get_volume() == pytest.approx(SFX_GAIN["break"], abs=0.02)

    manager.set_volumes(sfx=0.0)
    manager.play("ui")  # zero SFX gain skips playback without error
    manager.set_volumes(music=0.0, sfx=1.0)
    assert float(manager.music_channel.get_volume()) == pytest.approx(0.0, abs=1e-3)
    manager.set_volumes(music=1.0, sfx=1.0)
    manager.set_muted(False)


def test_disabled_manager_volume_controls_are_safe():
    audio = AudioManager(enabled=False)
    audio.set_volumes(music=0.5, sfx=0.25)
    assert audio.music_volume == pytest.approx(0.5)
    assert audio.sfx_volume == pytest.approx(0.25)
    assert audio.set_muted(True) is True
    assert audio.muted is True
    assert audio.set_muted(False) is False
    audio.set_volumes(music=5.0, sfx=-2.0)
    assert audio.music_volume == 1.0
    assert audio.sfx_volume == 0.0


def test_disabled_manager_is_a_silent_noop():
    audio = AudioManager(enabled=False)
    assert audio.enabled is False
    assert audio.sounds == {}
    assert audio.music_channel is None
    audio.play("ui")
    assert audio.toggle_mute() is True
    audio.play("ui")
    assert audio.toggle_mute() is False


def test_audio_initialization_failure_degrades_silently(monkeypatch):
    def boom(_sample_rate: int):
        raise ValueError("simulated synthesis failure")

    monkeypatch.setattr("neon_breaker.audio.build_sfx", boom)
    audio = AudioManager(enabled=True)
    assert audio.enabled is False
    assert audio.sounds == {}
    assert audio.music_channel is None
    audio.play("ui")
    assert audio.toggle_mute() is True
    assert audio.muted is True
