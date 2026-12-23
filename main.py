"""Entry point for Neon Breaker.

Run from the project root with the project virtual environment:

    .venv\\Scripts\\python.exe main.py
"""

from __future__ import annotations

import os

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from neon_breaker import art  # noqa: E402
from neon_breaker.config import TITLE, VERSION  # noqa: E402
from neon_breaker.game import Game  # noqa: E402


def main() -> None:
    """Initialize pygame, open the window, and run the arcade loop."""
    pygame.mixer.pre_init(44100, -16, 1, 512)
    pygame.init()
    try:
        game = Game()
        pygame.display.set_caption(f"{TITLE}  v{VERSION}")
        try:
            pygame.display.set_icon(art.make_app_icon())
        except pygame.error:
            pass
        game.run()
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
