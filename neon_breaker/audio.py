"""Procedurally synthesized sound effects and a looping synth track.

Everything is generated from pure Python math at startup, so the project needs
no audio asset files.  If the mixer cannot initialize (for example on a
headless machine) the manager degrades to a silent no-op.
"""

from __future__ import annotations

import math
import random
from array import array

import pygame

TWO_PI = 2.0 * math.pi
MUSIC_VOLUME = 0.38

SFX_NAMES = (
    "paddle",
    "wall",
    "brick",
    "tough",
    "break",
    "powerup",
    "life",
    "lose",
    "level",
    "game_over",
    "ui",
    "launch",
    "highscore",
)

# Per-effect playback gain so short pings do not overpower the music and breaks.
SFX_GAIN: dict[str, float] = {
    "paddle": 0.55,
    "wall": 0.38,
    "brick": 0.6,
    "tough": 0.65,
    "break": 0.82,
    "powerup": 0.9,
    "life": 0.9,
    "lose": 0.85,
    "level": 0.9,
    "game_over": 0.85,
    "ui": 0.45,
    "launch": 0.6,
    "highscore": 0.9,
}


# ---------------------------------------------------------------------------
# Oscillators and envelopes
# ---------------------------------------------------------------------------
def _wave(waveform: str, phase: float) -> float:
    if waveform == "sine":
        return math.sin(phase)
    if waveform == "triangle":
        return (2.0 / math.pi) * math.asin(math.sin(phase))
    if waveform == "square":
        return 1.0 if math.sin(phase) >= 0.0 else -1.0
    if waveform == "saw":
        return 2.0 * ((phase / TWO_PI) % 1.0) - 1.0
    return math.sin(phase)


def synth_tone(
    freq_start: float,
    freq_end: float,
    duration: float,
    sample_rate: int,
    waveform: str = "sine",
    volume: float = 0.5,
    attack: float = 0.004,
    release: float = 0.03,
    decay: float = 0.0,
) -> list[float]:
    """Generate one enveloped tone with an exponential frequency glide."""
    if duration <= 0.0 or sample_rate <= 0:
        return []
    count = max(1, int(round(duration * sample_rate)))
    start = max(1.0, float(freq_start))
    end = max(1.0, float(freq_end))
    ratio = end / start
    attack = max(0.0, min(attack, duration * 0.5))
    release = max(0.0, min(release, duration * 0.5))
    phase = 0.0
    samples = [0.0] * count

    for index in range(count):
        t = index / sample_rate
        progress = index / (count - 1) if count > 1 else 1.0
        freq = start * (ratio**progress) if ratio != 1.0 else start
        envelope = 1.0
        if attack > 0.0 and t < attack:
            envelope *= t / attack
        remaining = duration - t
        if release > 0.0 and remaining < release:
            envelope *= max(0.0, remaining / release)
        if decay > 0.0:
            envelope *= math.exp(-decay * t)
        phase = (phase + TWO_PI * freq / sample_rate) % TWO_PI
        samples[index] = _wave(waveform, phase) * envelope * volume
    return samples


def synth_noise(
    duration: float,
    sample_rate: int,
    volume: float = 0.4,
    decay: float = 35.0,
    seed: int = 1,
    attack: float = 0.001,
) -> list[float]:
    """Generate a deterministic, enveloped white-noise burst."""
    if duration <= 0.0 or sample_rate <= 0:
        return []
    count = max(1, int(round(duration * sample_rate)))
    rng = random.Random(seed)
    attack = max(0.0001, min(attack, duration * 0.5))
    samples = [0.0] * count
    for index in range(count):
        t = index / sample_rate
        envelope = min(1.0, t / attack) * math.exp(-decay * t)
        samples[index] = (rng.random() * 2.0 - 1.0) * envelope * volume
    return samples


def _mix_into(
    target: list[float], source: list[float], start_index: int = 0, gain: float = 1.0
) -> None:
    start = max(0, start_index)
    end = min(len(target), start + len(source))
    for index in range(start, end):
        target[index] += source[index - start] * gain


def _place(
    target: list[float], source: list[float], start_time: float, sample_rate: int, gain: float = 1.0
) -> None:
    _mix_into(target, source, int(round(start_time * sample_rate)), gain)


def _normalize(samples: list[float], peak: float = 0.82) -> list[float]:
    if not samples:
        return samples
    highest = max(abs(value) for value in samples)
    if highest <= 1e-9:
        return samples
    gain = peak / highest
    return [value * gain for value in samples]


def _midi(note: float) -> float:
    return 440.0 * (2.0 ** ((note - 69.0) / 12.0))


def _sequence(
    notes: list[tuple[float, float, float, str, float]],
    sample_rate: int,
    decay: float = 4.0,
) -> list[float]:
    """Concatenate ``(freq_start, freq_end, duration, waveform, volume)`` notes."""
    output: list[float] = []
    for freq_start, freq_end, duration, waveform, volume in notes:
        output.extend(
            synth_tone(
                freq_start,
                freq_end,
                duration,
                sample_rate,
                waveform=waveform,
                volume=volume,
                attack=0.004,
                release=min(0.035, duration * 0.35),
                decay=decay,
            )
        )
    return output


# ---------------------------------------------------------------------------
# Sound effect bank
# ---------------------------------------------------------------------------
def build_sfx(sample_rate: int) -> dict[str, list[float]]:
    """Synthesize every sound effect once."""
    sfx: dict[str, list[float]] = {}

    sfx["paddle"] = _normalize(
        synth_tone(300.0, 430.0, 0.075, sample_rate, "triangle", 0.6, decay=14.0)
    )
    sfx["wall"] = _normalize(
        synth_tone(540.0, 500.0, 0.04, sample_rate, "sine", 0.6, decay=24.0)
    )

    brick = synth_tone(660.0, 760.0, 0.06, sample_rate, "square", 0.28, decay=22.0)
    _mix_into(brick, synth_tone(990.0, 1120.0, 0.05, sample_rate, "triangle", 0.22, decay=26.0))
    sfx["brick"] = _normalize(brick)

    tough = synth_tone(300.0, 230.0, 0.085, sample_rate, "square", 0.32, decay=16.0)
    _mix_into(tough, synth_noise(0.06, sample_rate, 0.25, decay=50.0, seed=3))
    sfx["tough"] = _normalize(tough)

    brick_break = synth_tone(820.0, 1380.0, 0.11, sample_rate, "triangle", 0.55, decay=16.0)
    _mix_into(brick_break, synth_tone(1640.0, 2080.0, 0.10, sample_rate, "sine", 0.2, decay=24.0))
    _mix_into(brick_break, synth_noise(0.08, sample_rate, 0.3, decay=45.0, seed=9))
    sfx["break"] = _normalize(brick_break)

    sfx["powerup"] = _normalize(
        _sequence(
            [
                (659.25, 659.25, 0.055, "triangle", 0.5),
                (880.0, 880.0, 0.055, "triangle", 0.5),
                (1108.73, 1108.73, 0.055, "triangle", 0.5),
                (1318.51, 1318.51, 0.11, "triangle", 0.55),
            ],
            sample_rate,
            decay=3.0,
        )
    )
    sfx["life"] = _normalize(
        _sequence(
            [
                (523.25, 523.25, 0.07, "sine", 0.55),
                (783.99, 783.99, 0.07, "sine", 0.55),
                (1046.5, 1046.5, 0.07, "sine", 0.55),
                (1318.51, 1318.51, 0.07, "sine", 0.55),
                (1567.98, 1567.98, 0.18, "sine", 0.6),
            ],
            sample_rate,
            decay=3.0,
        )
    )

    lose = synth_tone(380.0, 85.0, 0.44, sample_rate, "saw", 0.3, decay=3.5)
    _mix_into(lose, synth_tone(190.0, 60.0, 0.44, sample_rate, "triangle", 0.3, decay=3.0))
    sfx["lose"] = _normalize(lose)

    sfx["level"] = _normalize(
        _sequence(
            [
                (523.25, 523.25, 0.085, "triangle", 0.5),
                (659.25, 659.25, 0.085, "triangle", 0.5),
                (783.99, 783.99, 0.085, "triangle", 0.5),
                (1046.5, 1046.5, 0.085, "triangle", 0.5),
                (1318.51, 1318.51, 0.085, "triangle", 0.5),
                (1567.98, 1760.0, 0.24, "triangle", 0.55),
            ],
            sample_rate,
            decay=2.5,
        )
    )
    sfx["highscore"] = _normalize(
        _sequence(
            [
                (783.99, 783.99, 0.08, "square", 0.24),
                (1046.5, 1046.5, 0.08, "square", 0.24),
                (1318.51, 1318.51, 0.08, "square", 0.24),
                (1567.98, 1567.98, 0.08, "square", 0.24),
                (2093.0, 2093.0, 0.22, "triangle", 0.5),
            ],
            sample_rate,
            decay=3.0,
        )
    )

    game_over: list[float] = []
    for freq, duration in (
        (392.0, 0.16),
        (329.63, 0.16),
        (261.63, 0.18),
        (196.0, 0.22),
        (130.81, 0.34),
    ):
        game_over.extend(
            synth_tone(freq, freq * 0.97, duration, sample_rate, "saw", 0.3, decay=2.5)
        )
    sfx["game_over"] = _normalize(game_over)

    sfx["ui"] = _normalize(
        synth_tone(880.0, 990.0, 0.04, sample_rate, "square", 0.25, decay=25.0)
    )
    sfx["launch"] = _normalize(
        synth_tone(420.0, 880.0, 0.085, sample_rate, "triangle", 0.5, decay=12.0)
    )
    return sfx


# ---------------------------------------------------------------------------
# Music loop
# ---------------------------------------------------------------------------
def build_music(sample_rate: int) -> list[float]:
    """Create a four-bar, 108 BPM synthwave loop (Am - F - C - G)."""
    tempo = 108.0
    beat = 60.0 / tempo
    bar = 4.0 * beat
    bars = 4
    total = int(round(bars * bar * sample_rate))
    track = [0.0] * total

    # (bass root MIDI, four chord tones in MIDI)
    progression = [
        (45, (57, 60, 64, 69)),  # Am
        (41, (53, 57, 60, 65)),  # F
        (48, (60, 64, 67, 72)),  # C
        (43, (55, 59, 62, 67)),  # G
    ]
    bass_steps = (0, 0, 12, 0, 0, 0, 12, 7)
    arp_pattern = (0, 1, 2, 3, 2, 1, 2, 3, 0, 1, 2, 3, 2, 3, 2, 1)

    eighth = beat / 2.0
    sixteenth = beat / 4.0

    for bar_index, (bass_root, chord) in enumerate(progression):
        bar_start = bar_index * bar

        # Driving eighth-note bass: saw body plus a triangle sub layer.
        for step, semitones in enumerate(bass_steps):
            start_time = bar_start + step * eighth
            freq = _midi(bass_root + semitones)
            note_len = eighth * 0.88
            saw = synth_tone(freq, freq, note_len, sample_rate, "saw", 0.2, 0.006, 0.04, 5.5)
            tri = synth_tone(freq, freq, note_len, sample_rate, "triangle", 0.12, 0.005, 0.04, 4.0)
            _place(track, saw, start_time, sample_rate)
            _place(track, tri, start_time, sample_rate)

        # Sixteenth-note triangle arpeggio one octave above the chord voicing.
        arp_notes = [_midi(note + 12) for note in chord]
        for step, note_index in enumerate(arp_pattern):
            start_time = bar_start + step * sixteenth
            freq = arp_notes[note_index]
            note_len = sixteenth * 0.82
            arp = synth_tone(freq, freq, note_len, sample_rate, "triangle", 0.085, 0.004, 0.025, 9.0)
            _place(track, arp, start_time, sample_rate)

    # Soft four-on-the-floor kick and offbeat hats.
    for beat_index in range(bars * 4):
        beat_start = beat_index * beat
        kick = synth_tone(150.0, 45.0, 0.14, sample_rate, "sine", 0.28, 0.001, 0.04, 10.0)
        _place(track, kick, beat_start, sample_rate)
        hat = synth_noise(0.045, sample_rate, 0.05, decay=80.0, seed=100 + beat_index)
        _place(track, hat, beat_start + beat * 0.5, sample_rate)

    return _normalize(track, 0.78)


def _to_buffer(samples: list[float], channels: int) -> bytes:
    """Pack mono float samples as signed 16-bit PCM for the active mixer."""
    pcm = array("h")
    append = pcm.append
    for value in samples:
        if value > 1.0:
            value = 1.0
        elif value < -1.0:
            value = -1.0
        integer = int(value * 32767.0)
        append(integer)
        if channels == 2:
            append(integer)
    return pcm.tobytes()


class AudioManager:
    """Holds the synthesized sound bank and a dedicated looping music channel."""

    def __init__(self, enabled: bool = True, start_music: bool = True) -> None:
        self.enabled = False
        self.muted = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.music_channel: pygame.mixer.Channel | None = None
        self.music_volume = 1.0
        self.sfx_volume = 1.0
        if not enabled:
            return
        self._init_audio(start_music)

    def _init_audio(self, start_music: bool) -> None:
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(frequency=44100, size=-16, channels=1, buffer=512)
            info = pygame.mixer.get_init()
            if info is None:
                return
            freq, size, channels = info
            if size != -16 or channels not in (1, 2):
                return

            sfx = build_sfx(int(freq))
            music = build_music(int(freq))
            self.sounds = {}
            for name, samples in sfx.items():
                sound = pygame.mixer.Sound(buffer=_to_buffer(samples, int(channels)))
                sound.set_volume(SFX_GAIN.get(name, 1.0) * self.sfx_volume)
                self.sounds[name] = sound
            self.sounds["music"] = pygame.mixer.Sound(
                buffer=_to_buffer(music, int(channels))
            )
            pygame.mixer.set_num_channels(16)
            pygame.mixer.set_reserved(1)
            self.enabled = True
            if start_music:
                self.start_music()
        except (pygame.error, ValueError, OSError):
            self.enabled = False
            self.sounds = {}
            self.music_channel = None

    def start_music(self) -> bool:
        """Start (or restart) the looping synth track on reserved channel 0."""
        if not self.enabled or "music" not in self.sounds:
            return False
        try:
            channel = pygame.mixer.Channel(0)
            channel.play(self.sounds["music"], loops=-1)
            channel.set_volume(self._music_channel_level())
            self.music_channel = channel
            return True
        except pygame.error:
            self.music_channel = None
            return False

    def _music_channel_level(self) -> float:
        return 0.0 if self.muted else MUSIC_VOLUME * self.music_volume

    def play(self, name: str) -> None:
        """Play a named effect; silently ignore unknown names or mute."""
        if not self.enabled or self.muted:
            return
        sound = self.sounds.get(name)
        if sound is None:
            return
        gain = SFX_GAIN.get(name, 1.0) * self.sfx_volume
        if gain <= 0.0:
            return
        try:
            sound.set_volume(gain)
            sound.play()
        except pygame.error:
            pass

    def _sync_music_volume(self) -> None:
        if self.music_channel is None:
            return
        try:
            self.music_channel.set_volume(self._music_channel_level())
        except pygame.error:
            pass

    def set_volumes(self, music: float | None = None, sfx: float | None = None) -> None:
        """Set music and SFX volume multipliers in the range 0.0 to 1.0."""
        if music is not None:
            self.music_volume = max(0.0, min(1.0, float(music)))
        if sfx is not None:
            self.sfx_volume = max(0.0, min(1.0, float(sfx)))
        self._sync_music_volume()

    def set_muted(self, muted: bool) -> bool:
        """Set the mute state and return it."""
        self.muted = bool(muted)
        self._sync_music_volume()
        return self.muted

    def toggle_mute(self) -> bool:
        """Flip mute and return the new muted state."""
        return self.set_muted(not self.muted)
