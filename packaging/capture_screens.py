"""Render representative screenshots of Neon Breaker without opening a window.

Usage:
    .venv\\Scripts\\python.exe packaging\\capture_screens.py
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from neon_breaker.config import HEIGHT, WIDTH, State  # noqa: E402
from neon_breaker.entities import Ball, FloatingText, PowerUp  # noqa: E402
from neon_breaker.game import Game  # noqa: E402
from neon_breaker.levels import build_level  # noqa: E402

DEMO_SCORES = {
    "casual": [
        ("ACE", 31400, 10),
        ("LOU", 22750, 9),
        ("KAI", 16320, 7),
        ("RIO", 11480, 6),
        ("MIA", 7250, 5),
    ],
    "standard": [
        ("ACE", 24800, 5),
        ("ZED", 18650, 4),
        ("KAI", 12340, 3),
        ("RIO", 9350, 2),
        ("MIA", 6120, 2),
    ],
    "hard": [
        ("VEX", 42600, 10),
        ("ZED", 29850, 9),
        ("NYX", 21340, 8),
        ("KAI", 15720, 6),
        ("ORB", 9980, 5),
    ],
}

DEAD_CELLS_LEVEL2 = {
    (0, 0),
    (0, 1),
    (0, 2),
    (1, 3),
    (2, 4),
    (2, 5),
    (2, 7),
    (3, 2),
    (3, 9),
    (4, 10),
    (5, 1),
    (5, 6),
    (5, 7),
    (6, 2),
}
DAMAGED_CELLS_LEVEL2 = {(2, 6), (2, 9), (4, 0), (5, 4)}


def stage_gameplay(
    game: Game,
    *,
    mode: str = "standard",
    level: int = 2,
    score: int = 12850,
    combo: int = 4,
    best_combo: int = 5,
    wide: float = 7.4,
    slow: float = 5.2,
) -> None:
    """Set up a visually rich mid-run snapshot using real game objects."""
    game.mode = mode
    game.start_new_game()
    game.banner_timer = 0.0
    game.level = level
    game.bricks = build_level(level)
    game.score = score
    game.combo = combo
    game.best_combo = max(best_combo, combo)

    game.paddle.move_to(432)
    game.paddle.set_width(game.rules.paddle_expanded_width)
    game.effects["wide"] = wide
    game.effects["slow"] = slow

    if level == 2:
        for brick in game.bricks:
            cell = (brick.row, brick.col)
            if cell in DEAD_CELLS_LEVEL2:
                brick.alive = False
            elif cell in DAMAGED_CELLS_LEVEL2 and brick.max_hp > 1:
                brick.hp = brick.max_hp - 1
    else:
        for index, brick in enumerate(game.bricks):
            if index % 6 == 2 or index % 13 == 0:
                brick.alive = False
            elif brick.max_hp > 1 and index % 5 == 3:
                brick.hp = max(1, brick.max_hp - 1)

    game.balls = [
        Ball(312, 470, -150, -392, stuck=False),
        Ball(632, 420, 205, -345, stuck=False),
        Ball(486, 566, 96, 408, stuck=False),
    ]
    for ball in game.balls:
        for step in range(8, 0, -1):
            ball.trail.append((ball.x - ball.vx * 0.012 * step, ball.y - ball.vy * 0.012 * step))

    game.powerups = [PowerUp(556, 508, "multi"), PowerUp(250, 590, "life")]
    game.floaters.append(
        FloatingText(
            x=430,
            y=410,
            text="+680",
            color=(255, 232, 130),
            life=0.9,
            max_life=0.9,
            vy=-40.0,
            size=20,
        )
    )
    game._spawn_sparks(486, 352, "cyan", count=10, speed=190.0)
    game._spawn_sparks(672, 320, "gold", count=8, speed=170.0)

    for _ in range(4):
        game.update(1.0 / 60.0)


def capture(game: Game, screen: pygame.Surface, out_dir: Path, name: str) -> None:
    game.draw(screen)
    path = out_dir / name
    pygame.image.save(screen, str(path))
    print(f"wrote {path} ({screen.get_width()}x{screen.get_height()})")


def click_key(keycode: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, key=keycode, unicode="", mod=0)


def main() -> None:
    out_dir = ROOT / "screenshots"
    out_dir.mkdir(exist_ok=True)

    pygame.mixer.pre_init(44100, -16, 1, 512)
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Neon Breaker - screenshot capture")

    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            scores_path = Path(temp_dir) / "scores.json"
            game = Game(
                screen=screen,
                scores_path=scores_path,
                settings_path=Path(temp_dir) / "settings.json",
                audio_enabled=False,
                seed=7,
            )

            for mode, rows in DEMO_SCORES.items():
                for initials, score, level in rows:
                    game.leaderboard.add(initials, score, level, mode)
            game.enter_title()

            for _ in range(30):
                game.update(1.0 / 60.0)
            capture(game, screen, out_dir, "title.png")

            game.open_settings()
            game.handle_event(click_key(pygame.K_DOWN))
            game.handle_event(click_key(pygame.K_LEFT))
            for _ in range(4):
                game.update(1.0 / 60.0)
            capture(game, screen, out_dir, "settings.png")
            game.close_settings()
            assert not game.settings_open

            for mode, filename in (("casual", "title_casual.png"), ("hard", "title_hard.png")):
                game.set_mode(mode)
                for _ in range(18):
                    game.update(1.0 / 60.0)
                capture(game, screen, out_dir, filename)
            game.set_mode("standard")

            stage_gameplay(
                game,
                mode="casual",
                level=7,
                score=18450,
                combo=3,
                best_combo=5,
                wide=8.1,
                slow=5.6,
            )
            assert game.state == State.PLAYING and game.lives == 4
            capture(game, screen, out_dir, "gameplay_casual.png")

            stage_gameplay(
                game,
                mode="hard",
                level=10,
                score=28750,
                combo=6,
                best_combo=7,
                wide=6.2,
                slow=4.4,
            )
            assert game.state == State.PLAYING and game.lives == 2
            capture(game, screen, out_dir, "gameplay_hard.png")

            stage_gameplay(game)
            assert game.state == State.PLAYING
            capture(game, screen, out_dir, "gameplay.png")

            game._complete_level()
            assert game.state == State.LEVEL_CLEAR
            for _ in range(24):
                game.update(1.0 / 60.0)
            capture(game, screen, out_dir, "level_clear.png")

            # High-score initials entry, then the saved leaderboard.
            game.mode = "standard"
            game.start_new_game()
            game.score = 18340
            game.level = 4
            game.best_combo = 7
            game.lives = 1
            game.balls = []
            game._lose_life()
            assert game.state == State.GAME_OVER and game.entry_active
            for _ in range(20):
                game.update(1.0 / 60.0)
            capture(game, screen, out_dir, "highscore_entry.png")

            for char in "ace":
                event = pygame.event.Event(pygame.KEYDOWN, key=ord(char), unicode=char, mod=0)
                game.handle_event(event)
            assert not game.entry_active and game.saved_rank == 3
            for _ in range(20):
                game.update(1.0 / 60.0)
            capture(game, screen, out_dir, "game_over.png")

            stage_gameplay(game)
            game.pause_game()
            for _ in range(12):
                game.update(1.0 / 60.0)
            capture(game, screen, out_dir, "paused.png")
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
