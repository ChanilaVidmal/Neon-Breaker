"""Generate the Windows application icon for Neon Breaker.

Usage:
    .venv\\Scripts\\python.exe packaging\\make_icon.py
"""

from __future__ import annotations

import io
import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from neon_breaker.art import color_rgb, mix_rgb  # noqa: E402

ICON_SIZES = (256, 64, 48, 32, 16)
MASTER_SIZE = 256


def _draw_master_icon(size: int = 1024) -> pygame.Surface:
    """Draw the icon at a high resolution so downscaled frames are smooth."""
    scale = size / 256.0
    canvas = pygame.Surface((size, size), pygame.SRCALPHA)
    canvas.fill((0, 0, 0, 0))

    def px(value: float) -> int:
        return int(round(value * scale))

    def draw_circle(color: tuple[int, int, int], center: tuple[float, float], radius: float) -> None:
        pygame.draw.circle(canvas, color, (px(center[0]), px(center[1])), max(1, px(radius)))

    cyan = color_rgb("cyan")
    magenta = color_rgb("magenta")
    dark = (5, 8, 22)

    body = pygame.Rect(px(6), px(6), size - px(12), size - px(12))
    pygame.draw.rect(canvas, (*dark, 255), body, border_radius=px(52))
    pygame.draw.rect(canvas, (22, 40, 74, 255), body, width=max(2, px(4)), border_radius=px(52))

    # Ball glow fades into the dark background.
    ball_center = (128.0, 101.0)
    for radius in range(92, 0, -1):
        strength = (1.0 - radius / 92.0) ** 2.0 * 0.58
        color = mix_rgb(dark, cyan, strength)
        pygame.draw.circle(
            canvas,
            (*color, 255),
            (px(ball_center[0]), px(ball_center[1])),
            max(1, px(radius)),
        )

    draw_circle(cyan, ball_center, 34.0)
    draw_circle(mix_rgb(cyan, (255, 255, 255), 0.72), ball_center, 24.0)
    draw_circle((255, 255, 255), (117.0, 90.0), 8.5)
    draw_circle(mix_rgb(cyan, (255, 255, 255), 0.85), (138.0, 111.0), 4.5)

    # Paddle with a soft magenta glow.
    paddle_body = pygame.Rect(px(50), px(195), px(156), px(24))
    for spread, strength in ((15, 0.16), (10, 0.3), (6, 0.5)):
        halo = paddle_body.inflate(px(spread * 2), px(spread * 2))
        halo_color = mix_rgb(dark, magenta, strength)
        pygame.draw.rect(canvas, (*halo_color, 255), halo, border_radius=halo.height // 2)
    pygame.draw.rect(
        canvas, (*mix_rgb(dark, magenta, 0.8), 255), paddle_body, border_radius=paddle_body.height // 2
    )
    pygame.draw.rect(
        canvas,
        (*magenta, 255),
        paddle_body,
        width=max(2, px(3)),
        border_radius=paddle_body.height // 2,
    )
    core = paddle_body.inflate(-px(24), -px(14))
    pygame.draw.rect(
        canvas,
        (*mix_rgb(magenta, (255, 255, 255), 0.72), 255),
        core,
        border_radius=max(1, core.height // 2),
    )
    return canvas


def _png_bytes(surface: pygame.Surface) -> bytes:
    buffer = io.BytesIO()
    pygame.image.save(surface, buffer, "icon.png")
    return buffer.getvalue()


def build_ico() -> bytes:
    """Return an ICO file containing PNG images at several resolutions."""
    if not pygame.get_init():
        pygame.init()
    high_res = _draw_master_icon(1024)
    master = pygame.transform.smoothscale(high_res, (MASTER_SIZE, MASTER_SIZE))
    frames: list[tuple[int, bytes]] = []
    for size in ICON_SIZES:
        frame = master if size == MASTER_SIZE else pygame.transform.smoothscale(master, (size, size))
        frames.append((size, _png_bytes(frame)))

    header = struct.pack("<HHH", 0, 1, len(frames))
    directory = bytearray()
    payload = bytearray()
    offset = len(header) + 16 * len(frames)
    for size, data in frames:
        width_byte = 0 if size >= 256 else size
        height_byte = 0 if size >= 256 else size
        directory += struct.pack(
            "<BBBBHHII", width_byte, height_byte, 0, 0, 1, 32, len(data), offset + len(payload)
        )
        payload += data
    return header + bytes(directory) + bytes(payload)


def main() -> None:
    output = Path(__file__).resolve().parent / "neon_breaker.ico"
    if len(sys.argv) > 1:
        output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(build_ico())
    print(f"wrote {output}")
    pygame.quit()


if __name__ == "__main__":
    main()
