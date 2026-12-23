"""World, HUD, particle, and toast rendering for Neon Breaker."""

from __future__ import annotations

import math

import pygame

from . import art
from .config import (
    ARENA_RIGHT,
    BANNER_DURATION,
    MAX_COMBO_MULTIPLIER,
    PADDLE_HEIGHT,
    POWERUP_INFO,
    POWERUP_SIZE,
    WIDTH,
    State,
)
from .levels import level_name


class RenderMixin:
    """Drawing methods mixed into :class:`neon_breaker.game.Game`."""

    def draw(self, surface: pygame.Surface | None = None) -> None:
        target = surface if surface is not None else self.screen
        scene = self.canvas
        scene.blit(self.background, (0, 0))

        if self.state == State.TITLE:
            self._draw_title(scene)
            if self.settings_open:
                self._draw_settings(scene)
        else:
            self._draw_world(scene)
            self._draw_hud(scene)
            if self.settings_open:
                self._draw_settings(scene)
            elif self.state == State.PLAYING:
                self._draw_play_prompts(scene)
            elif self.state == State.PAUSED:
                self._draw_paused(scene)
            elif self.state == State.LEVEL_CLEAR:
                self._draw_level_clear(scene)
            elif self.state == State.GAME_OVER:
                self._draw_game_over(scene)

        scene.blit(self.scanlines, (0, 0))
        if self.toast_timer > 0.0 and self.toast:
            title_toast_y = 94 if self.settings_open else 378
            self._draw_toast(scene, title_toast_y if self.state == State.TITLE else 94)

        if self.state == State.TITLE:
            target.blit(scene, (0, 0))
            return
        dx, dy = (0, 0) if self.state == State.PAUSED else self._shake_offset()
        if dx == 0 and dy == 0:
            target.blit(scene, (0, 0))
        else:
            target.fill((2, 4, 13))
            target.blit(scene, (dx, dy))

    def _draw_world(self, scene: pygame.Surface) -> None:
        # Bricks.
        for brick in self.bricks:
            if not brick.alive:
                continue
            sprite = art.get_brick_surface(brick.color, brick.hp, brick.max_hp)
            scene.blit(sprite, (brick.rect.x - art.BRICK_MARGIN, brick.rect.y - art.BRICK_MARGIN))
            if brick.flash > 0.0:
                flash = max(0.0, min(1.0, brick.flash))
                rgb = art.mix_rgb((16, 24, 48), (255, 255, 255), flash * 0.9)
                pygame.draw.rect(scene, rgb, brick.rect.inflate(-1, -1), width=2, border_radius=5)

        # Power-ups.
        for item in self.powerups:
            info = POWERUP_INFO.get(item.kind, {"color": "white", "label": ""})
            art.blit_glow(scene, item.x, item.y, info["color"], 26, 0.5)
            sprite = art.get_powerup_surface(item.kind)
            half = POWERUP_SIZE / 2.0
            scene.blit(
                sprite,
                (
                    round(item.x - half - art.POWERUP_MARGIN),
                    round(item.y - half - art.POWERUP_MARGIN),
                ),
            )

        # Paddle.
        paddle_rect = self.paddle.rect
        paddle_sprite = art.get_paddle_surface(
            int(self.paddle.width), int(PADDLE_HEIGHT), "cyan"
        )
        scene.blit(
            paddle_sprite,
            (paddle_rect.x - art.PADDLE_MARGIN, paddle_rect.y - art.PADDLE_MARGIN),
        )

        # Ball trails and balls.
        cyan = art.color_rgb("cyan")
        pale = (238, 253, 255)
        for ball in self.balls:
            total = len(ball.trail)
            for index, (tx, ty) in enumerate(ball.trail):
                strength = (index + 1) / float(max(total, 1))
                art.blit_glow(
                    scene, tx, ty, cyan, 7 + int(strength * 8), round(0.05 + 0.24 * strength, 2)
                )
            bx, by = round(ball.x), round(ball.y)
            art.blit_glow(scene, ball.x, ball.y, cyan, 34, 0.9)
            pygame.draw.circle(scene, cyan, (bx, by), round(ball.radius))
            pygame.draw.circle(scene, pale, (bx, by), max(2, round(ball.radius * 0.48)))
            pygame.draw.circle(scene, (255, 255, 255), (bx - 2, by - 2), 2)

        # Particles.
        for particle in self.particles:
            fade = particle.fade
            if fade <= 0.0:
                continue
            brightness = 0.22 + 0.78 * (fade**0.7)
            color = art.scale_rgb(particle.color, brightness)
            if particle.shape == "shard":
                width = max(1, int(round(particle.size)))
                height = max(1, int(round(particle.size * 1.35)))
                rect = pygame.Rect(
                    round(particle.x - width / 2.0),
                    round(particle.y - height / 2.0),
                    width,
                    height,
                )
                pygame.draw.rect(scene, color, rect)
            else:
                radius = max(1, int(round(particle.size * (0.45 + 0.55 * fade))))
                pygame.draw.circle(scene, color, (round(particle.x), round(particle.y)), radius)

        # Floating score / pickup callouts.
        for floater in self.floaters:
            alpha = int(255 * min(1.0, floater.fade / 0.55))
            if alpha <= 0:
                continue
            font = art.get_font(floater.size, "display")
            art.draw_text(
                scene,
                floater.text,
                font,
                floater.color,
                (floater.x, floater.y),
                anchor="center",
                alpha=alpha,
            )

    def _draw_hud(self, scene: pygame.Surface) -> None:
        label_font = art.get_font(12, "mono")
        score_font = art.get_font(30, "display")
        level_font = art.get_font(14, "mono")
        name_font = art.get_font(20, "display")

        art.draw_text(scene, "SCORE", label_font, "muted", (36, 14), anchor="midleft")
        art.draw_text(
            scene,
            f"{self.score:07d}",
            score_font,
            "yellow",
            (36, 40),
            anchor="midleft",
            glow="gold",
            glow_radius=1,
        )

        art.draw_text(
            scene,
            f"LEVEL {self.level:02d}  /  {self.rules.label}",
            level_font,
            "cyan",
            (WIDTH / 2, 15),
            anchor="center",
            glow="cyan",
            glow_radius=1,
        )
        art.draw_text(
            scene,
            level_name(self.level).upper(),
            name_font,
            "white",
            (WIDTH / 2, 41),
            anchor="center",
        )
        if self.audio.muted:
            art.draw_text(
                scene,
                "SOUND OFF",
                art.get_font(10, "mono"),
                "yellow",
                (WIDTH / 2, 59),
                anchor="center",
            )

        art.draw_text(
            scene,
            "LIVES",
            label_font,
            "muted",
            (ARENA_RIGHT - 8, 14),
            anchor="midright",
        )
        cyan = art.color_rgb("cyan")
        pale = (238, 253, 255)
        for index in range(self.lives):
            cx = ARENA_RIGHT - 18 - index * 22
            cy = 42
            art.blit_glow(scene, cx, cy, cyan, 13, 0.55)
            pygame.draw.circle(scene, cyan, (cx, cy), 6)
            pygame.draw.circle(scene, pale, (cx - 1, cy - 1), 2)

        # Active timed power-up chips (top-left of the arena).
        chip_font = art.get_font(14, "mono")
        chip_x = 44.0
        chip_y = 94
        for key, label in (("wide", "WIDE"), ("slow", "SLOW")):
            remaining = self.effects.get(key, 0.0)
            if remaining <= 0.0:
                continue
            color: object = POWERUP_INFO[key]["color"]
            rgb = art.color_rgb(color)
            if key == "slow":
                rgb = art.mix_rgb(rgb, (255, 255, 255), 0.32)
            text = f"{label} {remaining:04.1f}s"
            rect = art.draw_text(scene, text, chip_font, rgb, (chip_x, chip_y), anchor="midleft")
            chip_x = rect.right + 24.0

        # Combo callout (top-right of the arena).
        if self.combo >= 2:
            multiplier = min(self.combo, MAX_COMBO_MULTIPLIER)
            t = min(1.0, (self.combo - 2) / 6.0)
            combo_color = art.mix_rgb(art.color_rgb("yellow"), art.color_rgb("magenta"), t)
            art.draw_text(
                scene,
                f"COMBO x{multiplier}",
                art.get_font(22, "display"),
                combo_color,
                (ARENA_RIGHT - 20, 94),
                anchor="midright",
                glow="magenta",
                glow_radius=2,
            )

    def _draw_play_prompts(self, scene: pygame.Surface) -> None:
        # Level intro banner.
        if self.banner_timer > 0.0:
            elapsed = BANNER_DURATION - self.banner_timer
            fade = 1.0
            if elapsed < 0.25:
                fade = elapsed / 0.25
            elif self.banner_timer < 0.45:
                fade = self.banner_timer / 0.45
            alpha = int(240 * max(0.0, min(1.0, fade)))
            art.draw_text(
                scene,
                f"LEVEL {self.level:02d}",
                art.get_font(46, "display"),
                "white",
                (WIDTH / 2, 404),
                anchor="center",
                glow="cyan",
                glow_radius=4,
                alpha=alpha,
            )
            art.draw_text(
                scene,
                level_name(self.level).upper(),
                art.get_font(19, "display"),
                "yellow",
                (WIDTH / 2, 446),
                anchor="center",
                glow="gold",
                glow_radius=1,
                alpha=alpha,
            )
            art.draw_text(
                scene,
                "CLEAR EVERY BRICK TO ADVANCE",
                art.get_font(11, "mono", False),
                "muted",
                (WIDTH / 2, 474),
                anchor="center",
                alpha=alpha,
            )

        # Launch prompt.
        if any(ball.stuck for ball in self.balls):
            pulse = 0.5 + 0.5 * math.sin(self.time * 5.0)
            color = art.mix_rgb(art.color_rgb("muted"), art.color_rgb("cyan"), pulse)
            art.draw_text(
                scene,
                "SPACE / CLICK TO LAUNCH",
                art.get_font(21, "display"),
                color,
                (WIDTH / 2, 598),
                anchor="center",
                glow="cyan",
                glow_radius=2,
                alpha=175 + int(80 * pulse),
            )

    def _draw_toast(self, scene: pygame.Surface, center_y: int) -> None:
        alpha = 255
        if self.toast_timer < 0.3:
            alpha = int(255 * max(0.0, self.toast_timer / 0.3))
        if alpha <= 0:
            return
        font = art.get_font(13, "mono")
        width = font.size(self.toast)[0] + 32
        height = 28
        border = "yellow" if self.audio.muted else "cyan"
        panel = art.get_panel_surface(width, height, border, 230, 210, 9)
        panel.set_alpha(alpha)
        x = WIDTH // 2 - width // 2
        y = center_y - height // 2
        scene.blit(panel, (x, y))
        art.draw_text(
            scene,
            self.toast,
            font,
            "yellow" if self.audio.muted else "white",
            (WIDTH / 2, center_y),
            anchor="center",
            alpha=alpha,
        )
