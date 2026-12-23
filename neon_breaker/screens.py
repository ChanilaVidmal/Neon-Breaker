"""Menu and overlay screens for Neon Breaker."""

from __future__ import annotations

import math

import pygame

from . import art
from .config import (
    INITIALS_LENGTH,
    LEVEL_CLEAR_DELAY,
    MAX_COMBO_MULTIPLIER,
    VERSION,
    WIDTH,
)
from .levels import level_name
from .modes import MODE_ORDER, mode_rules

SETTING_ROWS = ("music", "sfx", "sound", "fullscreen", "shake")
SETTING_LABELS = {
    "music": "MUSIC VOLUME",
    "sfx": "SFX VOLUME",
    "sound": "SOUND",
    "fullscreen": "FULLSCREEN",
    "shake": "SCREEN SHAKE",
}
MODE_TAB_WIDTH = 140
MODE_TAB_HEIGHT = 32
MODE_TAB_GAP = 12
MODE_TAB_Y = 290
MODE_TAB_COLORS = {"casual": "lime", "standard": "cyan", "hard": "pink"}


def mode_tab_rects() -> list[tuple[str, pygame.Rect]]:
    """Return ``(mode, rect)`` for the three difficulty tabs on the title screen."""
    total = len(MODE_ORDER) * MODE_TAB_WIDTH + (len(MODE_ORDER) - 1) * MODE_TAB_GAP
    start_x = (WIDTH - total) // 2
    return [
        (
            mode,
            pygame.Rect(
                start_x + index * (MODE_TAB_WIDTH + MODE_TAB_GAP),
                MODE_TAB_Y,
                MODE_TAB_WIDTH,
                MODE_TAB_HEIGHT,
            ),
        )
        for index, mode in enumerate(MODE_ORDER)
    ]


class ScreensMixin:
    """Title, pause, level clear, game over, settings, and initials screens."""

    def _draw_title(self, scene: pygame.Surface) -> None:
        t = self.state_time
        glows = (
            (480 + math.sin(t * 0.55) * 250, 150 + math.cos(t * 0.4) * 24, "magenta", 130, 0.55),
            (480 + math.cos(t * 0.42) * 270, 260 + math.sin(t * 0.5) * 26, "cyan", 110, 0.38),
            (480 + math.sin(t * 0.31 + 1.2) * 190, 470 + math.cos(t * 0.36) * 20, "purple", 140, 0.28),
        )
        for gx, gy, color, radius, intensity in glows:
            art.blit_glow(scene, gx, gy, color, radius, intensity)

        mono_small = art.get_font(13, "mono")

        art.draw_text(
            scene,
            f"ARCADE EDITION  //  v{VERSION}",
            mono_small,
            "cyan",
            (WIDTH / 2, 33),
            anchor="center",
        )

        title_font = art.get_font(98, "display")
        breaker_font = art.get_font(98, "display")
        art.draw_text(
            scene,
            "NEON",
            title_font,
            "white",
            (WIDTH / 2, 118),
            anchor="center",
            glow="cyan",
            glow_radius=6,
        )
        art.draw_text(
            scene,
            "BREAKER",
            breaker_font,
            "white",
            (WIDTH / 2, 201),
            anchor="center",
            glow="magenta",
            glow_radius=6,
        )

        tagline_font = art.get_font(19, "display")
        art.draw_text(
            scene,
            "BREAK THE GRID.  CHASE THE GLOW.",
            tagline_font,
            "silver",
            (WIDTH / 2, 262),
            anchor="center",
        )
        line_y = 262
        pygame.draw.line(scene, (26, 84, 108), (238, line_y), (286, line_y), 2)
        pygame.draw.line(scene, (104, 30, 78), (674, line_y), (722, line_y), 2)
        pygame.draw.circle(scene, art.color_rgb("cyan"), (296, line_y), 2)
        pygame.draw.circle(scene, art.color_rgb("magenta"), (664, line_y), 2)

        art.draw_text(
            scene,
            "DIFFICULTY",
            art.get_font(10, "mono"),
            "muted",
            (WIDTH / 2, 281),
            anchor="center",
        )
        self._draw_mode_tabs(scene)
        art.draw_text(
            scene,
            "A / D  /  ARROWS  /  D-PAD TO CHANGE MODE",
            art.get_font(10, "mono", False),
            "muted",
            (WIDTH / 2, 335),
            anchor="center",
        )

        pulse = 0.5 + 0.5 * math.sin(t * 4.2)
        prompt_font = art.get_font(24, "display")
        prompt_color = art.mix_rgb(art.color_rgb("yellow"), art.color_rgb("white"), pulse * 0.5)
        art.draw_text(
            scene,
            "PRESS ENTER OR CLICK TO START",
            prompt_font,
            prompt_color,
            (WIDTH / 2, 359),
            anchor="center",
            glow="yellow",
            glow_radius=3,
            alpha=185 + int(70 * pulse),
        )

        # Controls panel.
        left_panel = pygame.Rect(150, 400, 312, 264)
        art.draw_panel(scene, left_panel, "cyan", fill_alpha=200, border_alpha=150, radius=16)
        art.draw_text(
            scene,
            "HOW TO PLAY",
            art.get_font(14, "mono"),
            "cyan",
            (172, 424),
            anchor="midleft",
        )
        pygame.draw.line(scene, (26, 64, 90), (172, 440), (440, 440), 1)

        label_font = art.get_font(11, "mono")
        value_font = art.get_font(17, "display")
        controls = (
            ("MOVE", "A / D  /  ARROWS  /  MOUSE"),
            ("LAUNCH", "SPACE  /  LEFT CLICK"),
            ("PAUSE", "P  /  ESC"),
            ("MENU", "M MUTE  /  S SETTINGS"),
        )
        label_ys = (457, 497, 537, 576)
        for (label, value), label_y in zip(controls, label_ys):
            art.draw_text(scene, label, label_font, "cyan", (172, label_y), anchor="midleft")
            art.draw_text(scene, value, value_font, "white", (172, label_y + 18), anchor="midleft")

        tip_font = art.get_font(12, "mono", False)
        art.draw_text(
            scene, "TIP: EDGE HITS ANGLE THE BALL.", tip_font, "muted", (172, 625), anchor="midleft"
        )
        art.draw_text(
            scene, "F11: FULLSCREEN  /  GAMEPAD READY", tip_font, "muted", (172, 643), anchor="midleft"
        )

        # Leaderboard panel.
        right_panel = pygame.Rect(498, 400, 312, 264)
        art.draw_panel(scene, right_panel, "magenta", fill_alpha=200, border_alpha=150, radius=16)
        art.draw_text(
            scene,
            f"HALL OF FAME  /  {self.rules.label}",
            art.get_font(14, "mono"),
            "magenta",
            (520, 424),
            anchor="midleft",
        )
        pygame.draw.line(scene, (80, 28, 72), (520, 440), (788, 440), 1)
        self._draw_leaderboard_rows(scene, 452, 32, compact=True)

        footer_font = art.get_font(11, "mono", False)
        art.draw_text(
            scene,
            "PYGAME 2.6  /  960 x 720  /  60 FPS",
            footer_font,
            "dim",
            (WIDTH / 2, 692),
            anchor="center",
        )

    def _draw_mode_tabs(self, scene: pygame.Surface) -> None:
        font = art.get_font(14, "mono")
        for mode, rect in mode_tab_rects():
            selected = mode == self.mode
            border = MODE_TAB_COLORS.get(mode, "cyan")
            if selected:
                panel = art.get_panel_surface(
                    rect.width, rect.height, border, 230, 220, 10
                )
                scene.blit(panel, rect.topleft)
                art.draw_text(
                    scene,
                    mode_rules(mode).label,
                    font,
                    "white",
                    rect.center,
                    anchor="center",
                    glow=border,
                    glow_radius=1,
                )
            else:
                panel = art.get_panel_surface(rect.width, rect.height, "dim", 140, 120, 10)
                scene.blit(panel, rect.topleft)
                art.draw_text(
                    scene,
                    mode_rules(mode).label,
                    font,
                    "muted",
                    rect.center,
                    anchor="center",
                )

    def _rank_color(self, index: int) -> str:
        if index == 0:
            return "gold"
        if index == 1:
            return "silver"
        if index == 2:
            return "orange"
        return "muted"

    def _draw_leaderboard_rows(
        self,
        scene: pygame.Surface,
        start_y: int,
        row_height: int,
        *,
        compact: bool,
        highlight_index: int | None = None,
    ) -> None:
        entries = self.leaderboard.entries_for(self.mode)
        if not entries:
            if compact:
                art.draw_text(
                    scene,
                    "NO SCORES YET",
                    art.get_font(20, "display"),
                    "cyan",
                    (WIDTH / 2 + 174, 510),
                    anchor="center",
                    glow="cyan",
                    glow_radius=1,
                )
                art.draw_text(
                    scene,
                    "BE THE FIRST LEGEND",
                    art.get_font(12, "mono"),
                    "muted",
                    (WIDTH / 2 + 174, 540),
                    anchor="center",
                )
            else:
                art.draw_text(
                    scene,
                    "NO SCORES YET",
                    art.get_font(24, "display"),
                    "muted",
                    (WIDTH / 2, start_y + 52),
                    anchor="center",
                )
                art.draw_text(
                    scene,
                    "PLAY A ROUND TO MAKE HISTORY",
                    art.get_font(13, "mono"),
                    "dim",
                    (WIDTH / 2, start_y + 86),
                    anchor="center",
                )
            return

        rank_font = art.get_font(15, "mono") if compact else art.get_font(18, "mono")
        initials_font = art.get_font(20, "display") if compact else art.get_font(24, "display")
        score_font = art.get_font(20, "display") if compact else art.get_font(24, "display")
        level_font = art.get_font(11, "mono") if compact else art.get_font(13, "mono")

        for index, entry in enumerate(entries):
            y = start_y + index * row_height
            is_highlight = highlight_index == index
            if is_highlight and not compact:
                pill = pygame.Rect(226, y - 18, 514, 36)
                pygame.draw.rect(scene, (18, 36, 68), pill, border_radius=10)
                pygame.draw.rect(scene, (42, 120, 150), pill, width=1, border_radius=10)

            rank_color = self._rank_color(index)
            if compact:
                rank_x, initials_x, level_right, score_right = 522, 562, 704, 788
            else:
                rank_x, initials_x, level_right, score_right = 248, 302, 602, 720

            art.draw_text(
                scene, f"#{index + 1}", rank_font, rank_color, (rank_x, y), anchor="midleft"
            )
            art.draw_text(
                scene,
                str(entry["initials"]),
                initials_font,
                "white",
                (initials_x, y),
                anchor="midleft",
            )
            score_color = "white" if is_highlight else "yellow"
            score_rect = art.draw_text(
                scene,
                f"{int(entry['score']):,}",
                score_font,
                score_color,
                (score_right, y),
                anchor="midright",
                glow="yellow" if is_highlight else None,
                glow_radius=1,
            )
            level_x = min(level_right, score_rect.left - 10)
            art.draw_text(
                scene,
                f"LV {int(entry['level']):02d}",
                level_font,
                "muted",
                (level_x, y),
                anchor="midright",
            )

    def _setting_value_text(self, key: str) -> str:
        settings = self.settings
        if key == "music":
            return f"{int(round(settings.music_volume * 100))}%"
        if key == "sfx":
            return f"{int(round(settings.sfx_volume * 100))}%"
        if key == "sound":
            return "MUTED" if settings.muted else "ON"
        if key == "fullscreen":
            return "ON" if settings.fullscreen else "OFF"
        return "ON" if settings.screen_shake else "OFF"

    def _draw_settings(self, scene: pygame.Surface) -> None:
        scene.blit(self._dim_surfaces[175], (0, 0))
        panel = pygame.Rect(240, 138, 480, 444)
        art.draw_panel(scene, panel, "cyan", fill_alpha=230, border_alpha=205, radius=20)
        art.draw_text(
            scene,
            "SETTINGS",
            art.get_font(44, "display"),
            "white",
            (WIDTH / 2, 188),
            anchor="center",
            glow="cyan",
            glow_radius=4,
        )
        art.draw_text(
            scene,
            "CHANGES ARE SAVED AUTOMATICALLY",
            art.get_font(11, "mono"),
            "muted",
            (WIDTH / 2, 222),
            anchor="center",
        )

        label_font = art.get_font(19, "display")
        value_font = art.get_font(17, "mono")
        for index, key in enumerate(SETTING_ROWS):
            y = 266 + index * 43
            selected = index == self.settings_index
            if selected:
                pill = pygame.Rect(268, y - 18, 424, 36)
                pygame.draw.rect(scene, (18, 36, 68), pill, border_radius=10)
                pygame.draw.rect(scene, (42, 120, 150), pill, width=1, border_radius=10)
            label_color = "white" if selected else "muted"
            value = self._setting_value_text(key)
            if key == "sound" and self.settings.muted:
                value_color = "pink"
            elif selected:
                value_color = "cyan"
            else:
                value_color = "silver"
            art.draw_text(
                scene, SETTING_LABELS[key], label_font, label_color, (292, y), anchor="midleft"
            )
            art.draw_text(scene, value, value_font, value_color, (668, y), anchor="midright")

        pygame.draw.line(scene, (30, 58, 88), (288, 492), (672, 492), 1)
        art.draw_text(
            scene,
            "UP / DOWN  SELECT     LEFT / RIGHT  CHANGE",
            art.get_font(11, "mono"),
            "muted",
            (WIDTH / 2, 514),
            anchor="center",
        )
        art.draw_text(
            scene,
            "ENTER  TOGGLE     M  MUTE     ESC / S  BACK",
            art.get_font(11, "mono"),
            "muted",
            (WIDTH / 2, 538),
            anchor="center",
        )

    def _draw_paused(self, scene: pygame.Surface) -> None:
        scene.blit(self._dim_surfaces[160], (0, 0))
        panel = pygame.Rect(260, 200, 440, 320)
        art.draw_panel(scene, panel, "cyan", fill_alpha=228, border_alpha=200, radius=18)
        art.draw_text(
            scene,
            "PAUSED",
            art.get_font(52, "display"),
            "white",
            (WIDTH / 2, 254),
            anchor="center",
            glow="cyan",
            glow_radius=4,
        )
        art.draw_text(
            scene,
            "TAKE A BREATHER",
            art.get_font(12, "mono"),
            "muted",
            (WIDTH / 2, 288),
            anchor="center",
        )

        key_font = art.get_font(19, "display")
        value_font = art.get_font(19, "display", False)
        rows = (
            ("P / ESC", "RESUME"),
            ("S", "SETTINGS"),
            ("R", "RESTART RUN"),
            ("T", "TITLE SCREEN"),
            ("M", "SOUND ON / OFF"),
        )
        for index, (key, value) in enumerate(rows):
            y = 326 + index * 32
            art.draw_text(scene, key, key_font, "yellow", (468, y), anchor="midright")
            art.draw_text(scene, value, value_font, "white", (494, y), anchor="midleft")

        pygame.draw.line(scene, (26, 58, 86), (310, 480), (650, 480), 1)
        art.draw_text(
            scene,
            "The game is frozen while paused.",
            art.get_font(13, "display", False),
            "muted",
            (WIDTH / 2, 500),
            anchor="center",
        )

    def _draw_level_clear(self, scene: pygame.Surface) -> None:
        scene.blit(self._dim_surfaces[125], (0, 0))
        panel = pygame.Rect(200, 176, 560, 344)
        art.draw_panel(scene, panel, "magenta", fill_alpha=220, border_alpha=200, radius=18)

        art.draw_text(
            scene,
            "SECTOR CLEARED",
            art.get_font(13, "mono"),
            "cyan",
            (WIDTH / 2, 207),
            anchor="center",
        )
        art.draw_text(
            scene,
            f"LEVEL {self.level:02d} CLEAR",
            art.get_font(46, "display"),
            "white",
            (WIDTH / 2, 250),
            anchor="center",
            glow="magenta",
            glow_radius=4,
        )
        art.draw_text(
            scene,
            level_name(self.level).upper(),
            art.get_font(19, "display"),
            "yellow",
            (WIDTH / 2, 290),
            anchor="center",
        )
        pygame.draw.line(scene, (64, 34, 86), (300, 312), (660, 312), 1)
        art.draw_text(
            scene,
            f"+{self.last_clear_bonus:,} CLEAR BONUS",
            art.get_font(23, "display"),
            "yellow",
            (WIDTH / 2, 340),
            anchor="center",
            glow="gold",
            glow_radius=2,
        )
        art.draw_text(
            scene,
            f"NEXT UP  /  LEVEL {self.level + 1:02d}  /  {level_name(self.level + 1).upper()}",
            art.get_font(17, "display"),
            "white",
            (WIDTH / 2, 374),
            anchor="center",
        )

        # Auto-advance progress bar.
        bar_rect = pygame.Rect(300, 404, 360, 8)
        pygame.draw.rect(scene, (14, 22, 46), bar_rect, border_radius=4)
        pygame.draw.rect(scene, (44, 62, 104), bar_rect, width=1, border_radius=4)
        ratio = max(0.0, min(1.0, self.state_time / LEVEL_CLEAR_DELAY))
        if ratio > 0.0:
            fill_rect = pygame.Rect(300, 404, max(4, int(round(360 * ratio))), 8)
            fill_color = art.mix_rgb(art.color_rgb("cyan"), art.color_rgb("magenta"), ratio)
            pygame.draw.rect(scene, fill_color, fill_rect, border_radius=4)

        pulse = 0.5 + 0.5 * math.sin(self.time * 5.0)
        prompt_color = art.mix_rgb(art.color_rgb("white"), art.color_rgb("cyan"), pulse * 0.4)
        art.draw_text(
            scene,
            "SPACE / CLICK TO CONTINUE",
            art.get_font(17, "display"),
            prompt_color,
            (WIDTH / 2, 442),
            anchor="center",
            alpha=185 + int(70 * pulse),
        )
        art.draw_text(
            scene,
            "AUTO-ADVANCING",
            art.get_font(11, "mono", False),
            "dim",
            (WIDTH / 2, 474),
            anchor="center",
        )

    def _draw_game_over(self, scene: pygame.Surface) -> None:
        scene.blit(self._dim_surfaces[175], (0, 0))
        panel = pygame.Rect(190, 92, 580, 548)
        border = "yellow" if (self.entry_active or self.saved_rank is not None) else "magenta"
        art.draw_panel(scene, panel, border, fill_alpha=228, border_alpha=205, radius=20)

        art.draw_text(
            scene,
            "GAME OVER",
            art.get_font(52, "display"),
            "white",
            (WIDTH / 2, 146),
            anchor="center",
            glow="magenta",
            glow_radius=4,
        )
        art.draw_text(
            scene, "FINAL SCORE", art.get_font(12, "mono"), "muted", (WIDTH / 2, 188), anchor="center"
        )
        art.draw_text(
            scene,
            f"{self.score:,}",
            art.get_font(44, "display"),
            "yellow",
            (WIDTH / 2, 220),
            anchor="center",
            glow="gold",
            glow_radius=2,
        )
        art.draw_text(
            scene,
            f"{self.rules.label}  /  LEVEL {self.level:02d}  /  BEST COMBO x{min(self.best_combo, MAX_COMBO_MULTIPLIER)}",
            art.get_font(13, "mono"),
            "muted",
            (WIDTH / 2, 254),
            anchor="center",
        )

        if self.entry_active:
            self._draw_initials_entry(scene)
            return

        if self.saved_rank is not None:
            status = f"NEW HIGH SCORE  /  RANK #{self.saved_rank}"
            art.draw_text(
                scene,
                status,
                art.get_font(22, "display"),
                "yellow",
                (WIDTH / 2, 292),
                anchor="center",
                glow="gold",
                glow_radius=2,
            )
        else:
            art.draw_text(
                scene,
                "HALL OF FAME",
                art.get_font(13, "mono"),
                "cyan",
                (WIDTH / 2, 292),
                anchor="center",
            )

        highlight = None
        if self.saved_rank is not None and 1 <= self.saved_rank <= len(
            self.leaderboard.entries_for(self.mode)
        ):
            highlight = self.saved_rank - 1
        self._draw_leaderboard_rows(scene, 336, 36, compact=False, highlight_index=highlight)

        pulse = 0.5 + 0.5 * math.sin(self.time * 4.5)
        prompt_color = art.mix_rgb(art.color_rgb("yellow"), art.color_rgb("white"), pulse * 0.5)
        art.draw_text(
            scene,
            "ENTER OR CLICK TO PLAY AGAIN",
            art.get_font(22, "display"),
            prompt_color,
            (WIDTH / 2, 552),
            anchor="center",
            glow="yellow",
            glow_radius=2,
            alpha=180 + int(70 * pulse),
        )
        art.draw_text(
            scene,
            "ESC  /  TITLE SCREEN",
            art.get_font(12, "mono"),
            "muted",
            (WIDTH / 2, 588),
            anchor="center",
        )

    def _draw_initials_entry(self, scene: pygame.Surface) -> None:
        pulse = 0.5 + 0.5 * math.sin(self.time * 5.0)
        status_color = art.mix_rgb(art.color_rgb("yellow"), art.color_rgb("lime"), 0.25 + 0.35 * pulse)
        art.draw_text(
            scene,
            "NEW HIGH SCORE!",
            art.get_font(25, "display"),
            status_color,
            (WIDTH / 2, 291),
            anchor="center",
            glow="yellow",
            glow_radius=2,
        )
        art.draw_text(
            scene,
            "ENTER YOUR INITIALS",
            art.get_font(14, "mono"),
            "cyan",
            (WIDTH / 2, 324),
            anchor="center",
        )

        box_w, box_h, gap = 62, 70, 16
        start_x = WIDTH // 2 - (3 * box_w + 2 * gap) // 2
        top = 342
        active_index = len(self.initials) if len(self.initials) < INITIALS_LENGTH else -1
        blink_on = int(self.state_time * 2.5) % 2 == 0
        letter_font = art.get_font(44, "display")

        for index in range(INITIALS_LENGTH):
            rect = pygame.Rect(start_x + index * (box_w + gap), top, box_w, box_h)
            is_active = index == active_index
            panel = art.get_panel_surface(
                box_w, box_h, "cyan" if is_active else "dim", 235, 220 if is_active else 150, 10
            )
            scene.blit(panel, rect.topleft)
            char = self.initials[index] if index < len(self.initials) else ""
            if char:
                art.draw_text(
                    scene,
                    char,
                    letter_font,
                    "white",
                    rect.center,
                    anchor="center",
                    glow="cyan",
                    glow_radius=1,
                )
            elif is_active and blink_on:
                cursor = pygame.Rect(rect.centerx - 12, rect.bottom - 16, 24, 3)
                pygame.draw.rect(scene, art.color_rgb("cyan"), cursor, border_radius=2)

        art.draw_text(
            scene,
            "TYPE 3 CHARACTERS TO SAVE",
            art.get_font(12, "mono", False),
            "muted",
            (WIDTH / 2, 432),
            anchor="center",
        )
        art.draw_text(
            scene,
            "BACKSPACE TO FIX  /  ESC TO SKIP",
            art.get_font(11, "mono", False),
            "dim",
            (WIDTH / 2, 452),
            anchor="center",
        )

        pygame.draw.line(scene, (30, 50, 86), (262, 470), (698, 470), 1)
        art.draw_text(
            scene,
            "CURRENT TOP SCORES",
            art.get_font(12, "mono"),
            "cyan",
            (WIDTH / 2, 488),
            anchor="center",
        )

        entries = self.leaderboard.entries_for(self.mode)
        if not entries:
            art.draw_text(
                scene,
                "NO SCORES YET  /  YOU ARE ABOUT TO BE FIRST",
                art.get_font(13, "mono", False),
                "muted",
                (WIDTH / 2, 556),
                anchor="center",
            )
        else:
            rank_font = art.get_font(14, "mono")
            initials_font = art.get_font(18, "display")
            score_font = art.get_font(18, "display")
            level_font = art.get_font(11, "mono")
            for index, entry in enumerate(entries[:5]):
                y = 514 + index * 23
                art.draw_text(
                    scene,
                    f"#{index + 1}",
                    rank_font,
                    self._rank_color(index),
                    (320, y),
                    anchor="midleft",
                )
                art.draw_text(
                    scene,
                    str(entry["initials"]),
                    initials_font,
                    "white",
                    (362, y),
                    anchor="midleft",
                )
                score_rect = art.draw_text(
                    scene,
                    f"{int(entry['score']):,}",
                    score_font,
                    "yellow",
                    (668, y),
                    anchor="midright",
                )
                level_x = min(614, score_rect.left - 8)
                art.draw_text(
                    scene,
                    f"LV {int(entry['level']):02d}",
                    level_font,
                    "muted",
                    (level_x, y),
                    anchor="midright",
                )
