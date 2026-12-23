"""Game state, rules, and drawing for Neon Breaker."""

from __future__ import annotations

import math
import random
from pathlib import Path

import pygame

from . import art, paths
from .audio import AudioManager
from .config import (
    ARENA_LEFT,
    ARENA_RIGHT,
    ARENA_TOP,
    BALL_RADIUS,
    BALL_SPEED_CAP,
    BANNER_DURATION,
    BRICK_H,
    BRICK_W,
    EFFECT_DURATION,
    FPS,
    HEIGHT,
    INITIALS_LENGTH,
    LAUNCH_ANGLE_DEG,
    LEVEL_CLEAR_DELAY,
    MAX_BALLS,
    MAX_BOUNCE_ANGLE_DEG,
    MAX_COMBO_MULTIPLIER,
    MIN_VERTICAL_FACTOR,
    MULTIBALL_MAX_ANGLE_DEG,
    MULTIBALL_OFFSETS,
    PADDLE_ENGLISH,
    POWERUP_INFO,
    POWERUP_SIZE,
    POWERUP_WEIGHTS,
    SLOW_FACTOR,
    TITLE,
    TOAST_DURATION,
    TRAIL_LENGTH,
    VERSION,
    WIDTH,
    State,
    ball_speed_for_level,
)
from .entities import Ball, Brick, FloatingText, Paddle, Particle, PowerUp
from .input import Gamepad, button_action, clamp_stick, hat_direction
from .levels import build_level
from .modes import MODE_ORDER, ModeRules, mode_rules, normalize_mode
from .physics import circle_rect_collision
from .render import RenderMixin
from .scores import Leaderboard, sanitize_initials
from .screens import SETTING_ROWS, ScreensMixin, mode_tab_rects
from .settings import Settings

MAX_DT = 0.05
MAX_SUBSTEP = 4.0
LOSS_MARGIN = 24.0
MAX_PARTICLES = 650
INITIALS_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
CONFETTI_COLORS = ("cyan", "magenta", "yellow", "lime", "purple", "orange")


def display_flags(fullscreen: bool) -> int:
    """Return the SDL display flags for windowed or fullscreen play.

    SDL cannot combine RESIZABLE with FULLSCREEN while using a scaled
    renderer, so the two modes use separate flag sets.
    """
    if fullscreen:
        return pygame.SCALED | pygame.FULLSCREEN
    return pygame.SCALED | pygame.RESIZABLE


class Game(RenderMixin, ScreensMixin):
    """Owns all Neon Breaker state and draws every screen."""

    def __init__(
        self,
        screen: pygame.Surface | None = None,
        *,
        scores_path: str | Path | None = None,
        settings_path: str | Path | None = None,
        audio_enabled: bool = True,
        seed: int | None = None,
        gamepad: Gamepad | None = None,
    ) -> None:
        if not pygame.get_init():
            pygame.init()
        if not pygame.font.get_init():
            pygame.font.init()

        self.managed_display = screen is None
        self.settings_path = (
            Path(settings_path) if settings_path is not None else paths.settings_path()
        )
        self.settings = Settings.load(self.settings_path)
        self.mode = normalize_mode(self.settings.last_mode)
        self.screen: pygame.Surface
        if screen is None:
            self._apply_display_mode()
        else:
            self.screen = screen

        self.canvas = pygame.Surface((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.rng = random.Random(seed)

        self.leaderboard = Leaderboard(
            scores_path if scores_path is not None else paths.scores_path()
        )
        self.audio = AudioManager(enabled=audio_enabled)
        self._apply_audio_settings()
        self.gamepad = gamepad if gamepad is not None else Gamepad()
        self._joy_axis_state: dict[int, int] = {0: 0, 1: 0}
        self.settings_open = False
        self.settings_return_state = State.TITLE
        self.settings_index = 0
        self.background = art.build_background()
        self.scanlines = art.build_scanlines()
        self._dim_surfaces: dict[int, pygame.Surface] = {}
        for alpha in (125, 160, 175):
            dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            dim.fill((2, 4, 14, alpha))
            self._dim_surfaces[alpha] = dim

        self.running = True
        self.time = 0.0
        self.state = State.TITLE
        self.state_time = 0.0
        self.toast = ""
        self.toast_timer = 0.0

        # World state (populated by start_new_game / level transitions).
        self.paddle = Paddle()
        self.balls: list[Ball] = []
        self.bricks: list[Brick] = []
        self.powerups: list[PowerUp] = []
        self.particles: list[Particle] = []
        self.floaters: list[FloatingText] = []
        self.score = 0
        self.lives = self.rules.starting_lives
        self.level = 1
        self.combo = 0
        self.best_combo = 0
        self.effects: dict[str, float] = {"wide": 0.0, "slow": 0.0}
        self.use_mouse = False
        self.mouse_x = WIDTH / 2.0
        self.shake_time = 0.0
        self.shake_duration = 0.0
        self.shake_strength = 0.0
        self.banner_timer = 0.0
        self.last_clear_bonus = 0
        self.next_serve_dir = 1
        self.entry_active = False
        self.initials = ""
        self.saved_rank: int | None = None
        self.saved_initials = ""

        self.enter_title(reload_scores=False)

    def _set_display_mode(self, flags: int) -> pygame.Surface:
        try:
            return pygame.display.set_mode((WIDTH, HEIGHT), flags)
        except pygame.error:
            # SDL's scaled renderer on Windows can fail when leaving fullscreen.
            # Recreating the display subsystem fixes the next set_mode call.
            pygame.display.quit()
            pygame.display.init()
            return pygame.display.set_mode((WIDTH, HEIGHT), flags)

    def _apply_display_mode(self) -> None:
        if not self.managed_display:
            return
        flags = display_flags(self.settings.fullscreen)
        try:
            self.screen = self._set_display_mode(flags)
        except pygame.error:
            if self.settings.fullscreen:
                # Fullscreen can fail on machines without a usable display mode.
                self.settings.fullscreen = False
                self._save_settings()
                if hasattr(self, "toast"):
                    self._show_toast("FULLSCREEN UNAVAILABLE")
                self.screen = self._set_display_mode(display_flags(False))
            else:
                self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self._apply_window_identity()

    def _apply_window_identity(self) -> None:
        try:
            pygame.display.set_caption(f"{TITLE}  v{VERSION}")
            pygame.display.set_icon(art.make_app_icon())
        except pygame.error:
            pass

    def _apply_audio_settings(self) -> None:
        self.audio.set_volumes(self.settings.music_volume, self.settings.sfx_volume)
        self.audio.set_muted(self.settings.muted)

    def _save_settings(self) -> bool:
        return self.settings.save(self.settings_path)

    @property
    def rules(self) -> ModeRules:
        return mode_rules(self.mode)

    # ------------------------------------------------------------------
    # State transitions
    # ------------------------------------------------------------------
    def enter_title(self, reload_scores: bool = True) -> None:
        self.state = State.TITLE
        self.state_time = 0.0
        self.balls = []
        self.bricks = []
        self.powerups = []
        self.particles = []
        self.floaters = []
        self.paddle.reset(self.rules.paddle_width)
        self.effects = {"wide": 0.0, "slow": 0.0}
        self.shake_time = 0.0
        self.shake_duration = 0.0
        self.shake_strength = 0.0
        self.banner_timer = 0.0
        self.entry_active = False
        self.initials = ""
        self.saved_rank = None
        self.saved_initials = ""
        self.settings_open = False
        if reload_scores:
            self.leaderboard.load()

    def start_new_game(self) -> None:
        self.score = 0
        self.lives = self.rules.starting_lives
        self.level = 1
        self.combo = 0
        self.best_combo = 0
        self.effects = {"wide": 0.0, "slow": 0.0}
        self.paddle.reset(self.rules.paddle_width)
        self.powerups = []
        self.particles = []
        self.floaters = []
        self.bricks = build_level(self.level)
        self.use_mouse = False
        self.mouse_x = self.paddle.x
        self.shake_time = 0.0
        self.shake_duration = 0.0
        self.shake_strength = 0.0
        self.banner_timer = BANNER_DURATION
        self.last_clear_bonus = 0
        self.next_serve_dir = -1 if self.rng.random() < 0.5 else 1
        self.entry_active = False
        self.initials = ""
        self.saved_rank = None
        self.saved_initials = ""
        self.settings_open = False
        self._spawn_stuck_ball()
        self.state = State.PLAYING
        self.state_time = 0.0
        self.audio.play("ui")

    def pause_game(self) -> None:
        if self.state != State.PLAYING:
            return
        self.state = State.PAUSED
        self.state_time = 0.0
        self.paddle.vx = 0.0
        self.audio.play("ui")

    def resume_game(self) -> None:
        if self.state != State.PAUSED:
            return
        self.state = State.PLAYING
        self.state_time = 0.0
        self.audio.play("ui")

    def _spawn_stuck_ball(self) -> None:
        ball = Ball(
            x=self.paddle.x,
            y=self.paddle.y - BALL_RADIUS - 2.0,
            stuck=True,
        )
        self.balls = [ball]

    def _launch_stuck_balls(self) -> bool:
        stuck = [ball for ball in self.balls if ball.stuck]
        if not stuck:
            return False
        speed = self.current_ball_speed()
        angle = math.radians(LAUNCH_ANGLE_DEG * self.next_serve_dir)
        for ball in stuck:
            ball.x = self.paddle.x
            ball.y = self.paddle.y - ball.radius - 2.0
            ball.launch(angle, speed)
        self.next_serve_dir *= -1
        self.audio.play("launch")
        return True

    def advance_level(self) -> None:
        if self.state != State.LEVEL_CLEAR:
            return
        self.level += 1
        self.effects = {"wide": 0.0, "slow": 0.0}
        self.paddle.set_width(self.rules.paddle_width)
        self.paddle.vx = 0.0
        self.powerups = []
        self.particles = []
        self.floaters = []
        self.combo = 0
        self.bricks = build_level(self.level)
        self._spawn_stuck_ball()
        self.banner_timer = BANNER_DURATION
        self.state = State.PLAYING
        self.state_time = 0.0
        self.audio.play("ui")

    # ------------------------------------------------------------------
    # Input handling
    # ------------------------------------------------------------------
    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.KEYDOWN:
            self._handle_keydown(event)
        elif event.type == pygame.MOUSEMOTION:
            if self.settings_open:
                return
            if self.state == State.PLAYING:
                self.use_mouse = True
                self.mouse_x = float(event.pos[0])
                self.paddle.move_to(self.mouse_x)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if not self.settings_open:
                self._handle_click(event.pos)
        elif event.type == pygame.JOYBUTTONDOWN:
            self._handle_joy_button(event.button)
        elif event.type == pygame.JOYHATMOTION:
            self._handle_joy_hat(event.value)
        elif event.type == pygame.JOYAXISMOTION:
            self._handle_joy_axis(event.axis, event.value)

    def _handle_joy_button(self, button: int) -> None:
        action = button_action(button)
        if action == "confirm":
            self._gamepad_confirm()
        elif action == "back":
            self._gamepad_back()
        elif action == "pause":
            self._gamepad_pause()

    def _handle_joy_hat(self, value: tuple[int, int]) -> None:
        x, y = hat_direction(value)
        if x or y:
            self._handle_joy_direction(x, y)

    def _handle_joy_axis(self, axis: int, value: float) -> None:
        if axis not in (0, 1):
            return
        direction = clamp_stick(value)
        previous = self._joy_axis_state.get(axis, 0)
        self._joy_axis_state[axis] = direction
        if direction == 0 or direction == previous:
            return
        if axis == 0:
            self._handle_joy_direction(direction, 0)
        else:
            self._handle_joy_direction(0, -direction)

    def _handle_joy_direction(self, dx: int, dy: int) -> None:
        if self.settings_open:
            if dy:
                self._move_settings_selection(-dy)
            elif dx:
                self._adjust_setting(dx)
        elif self.state == State.TITLE:
            if dx:
                self.cycle_mode(dx)
        elif self.state == State.GAME_OVER and not self.entry_active:
            pass

    def _gamepad_confirm(self) -> None:
        if self.settings_open:
            self._adjust_setting(1)
        elif self.state == State.TITLE:
            self.start_new_game()
        elif self.state == State.PLAYING:
            self._launch_stuck_balls()
        elif self.state == State.PAUSED:
            self.resume_game()
        elif self.state == State.LEVEL_CLEAR:
            self.advance_level()
        elif self.state == State.GAME_OVER and not self.entry_active:
            self.start_new_game()

    def _gamepad_back(self) -> None:
        if self.settings_open:
            self.close_settings()
        elif self.state == State.TITLE:
            self.running = False
        elif self.state == State.PAUSED:
            self.resume_game()
        elif self.state == State.GAME_OVER:
            if self.entry_active:
                self.entry_active = False
                self.audio.play("ui")
            else:
                self.enter_title()

    def _gamepad_pause(self) -> None:
        if self.settings_open:
            self.close_settings()
        elif self.state == State.PLAYING:
            self.pause_game()
        elif self.state == State.PAUSED:
            self.resume_game()

    def _handle_keydown(self, event: pygame.event.Event) -> None:
        if event.key == pygame.K_F11:
            self.toggle_fullscreen()
            return
        if self.settings_open:
            self._handle_settings_key(event)
            return
        if self.state == State.GAME_OVER and self.entry_active:
            self._handle_initials_key(event)
            return

        if event.key == pygame.K_m:
            self.toggle_mute()
            return

        if self.state == State.TITLE:
            if event.key in (pygame.K_a, pygame.K_LEFT):
                self.cycle_mode(-1)
            elif event.key in (pygame.K_d, pygame.K_RIGHT):
                self.cycle_mode(1)
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.start_new_game()
            elif event.key == pygame.K_s:
                self.open_settings()
            elif event.key == pygame.K_ESCAPE:
                self.running = False
        elif self.state == State.PLAYING:
            if event.key in (pygame.K_a, pygame.K_d, pygame.K_LEFT, pygame.K_RIGHT):
                self.use_mouse = False
            elif event.key == pygame.K_SPACE:
                self._launch_stuck_balls()
            elif event.key in (pygame.K_p, pygame.K_ESCAPE):
                self.pause_game()
        elif self.state == State.PAUSED:
            if event.key in (pygame.K_p, pygame.K_ESCAPE):
                self.resume_game()
            elif event.key == pygame.K_r:
                self.start_new_game()
            elif event.key == pygame.K_t:
                self.enter_title()
            elif event.key == pygame.K_s:
                self.open_settings()
        elif self.state == State.LEVEL_CLEAR:
            if event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
                self.advance_level()
        elif self.state == State.GAME_OVER:
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.start_new_game()
            elif event.key in (pygame.K_ESCAPE, pygame.K_t):
                self.enter_title()

    def set_mode(self, mode: object) -> bool:
        if self.state != State.TITLE or self.settings_open:
            return False
        normalized = normalize_mode(mode)
        if normalized == self.mode:
            return False
        self.mode = normalized
        self.settings.last_mode = normalized
        self._save_settings()
        self.paddle.reset(self.rules.paddle_width)
        self.audio.play("ui")
        return True

    def cycle_mode(self, direction: int) -> bool:
        if self.state != State.TITLE or self.settings_open or direction == 0:
            return False
        index = (MODE_ORDER.index(self.mode) + (1 if direction > 0 else -1)) % len(MODE_ORDER)
        return self.set_mode(MODE_ORDER[index])

    def open_settings(self) -> None:
        if self.settings_open or self.state not in (State.TITLE, State.PAUSED):
            return
        self.settings_open = True
        self.settings_return_state = self.state
        self.settings_index = 0
        self.audio.play("ui")

    def close_settings(self) -> None:
        if not self.settings_open:
            return
        self.settings_open = False
        self._save_settings()
        self.state = self.settings_return_state
        self.state_time = 0.0
        self.audio.play("ui")

    def _handle_settings_key(self, event: pygame.event.Event) -> None:
        if event.key in (pygame.K_ESCAPE, pygame.K_s):
            self.close_settings()
        elif event.key in (pygame.K_UP, pygame.K_w):
            self._move_settings_selection(-1)
        elif event.key == pygame.K_DOWN:
            self._move_settings_selection(1)
        elif event.key in (pygame.K_LEFT, pygame.K_a):
            self._adjust_setting(-1)
        elif event.key in (
            pygame.K_RIGHT,
            pygame.K_d,
            pygame.K_RETURN,
            pygame.K_KP_ENTER,
            pygame.K_SPACE,
        ):
            self._adjust_setting(1)
        elif event.key == pygame.K_m:
            self._set_muted(not self.settings.muted)
            self.audio.play("ui")

    def _move_settings_selection(self, delta: int) -> None:
        if delta == 0:
            return
        self.settings_index = (self.settings_index + delta) % len(SETTING_ROWS)
        self.audio.play("ui")

    def _adjust_setting(self, direction: int) -> None:
        if direction == 0:
            return
        key = SETTING_ROWS[self.settings_index]
        if key in ("music", "sfx"):
            attr = "music_volume" if key == "music" else "sfx_volume"
            percent = int(round(getattr(self.settings, attr) * 100.0))
            updated = max(0, min(100, percent + direction * 10))
            setattr(self.settings, attr, updated / 100.0)
            self._apply_audio_settings()
            self._save_settings()
            self.audio.play("ui")
        elif key == "sound":
            self._set_muted(not self.settings.muted)
            self.audio.play("ui")
        elif key == "fullscreen":
            self.toggle_fullscreen(show_toast=False)
            self.audio.play("ui")
        elif key == "shake":
            self.settings.screen_shake = not self.settings.screen_shake
            if not self.settings.screen_shake:
                self.shake_time = 0.0
                self.shake_strength = 0.0
            self._save_settings()
            self.audio.play("ui")

    def _handle_initials_key(self, event: pygame.event.Event) -> None:
        if event.key == pygame.K_ESCAPE:
            self.entry_active = False
            self.audio.play("ui")
            return
        if event.key == pygame.K_BACKSPACE:
            if self.initials:
                self.initials = self.initials[:-1]
                self.audio.play("ui")
            return
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            if len(self.initials) == INITIALS_LENGTH:
                self._submit_score()
            return
        if event.mod & (pygame.KMOD_CTRL | pygame.KMOD_ALT | pygame.KMOD_META):
            return
        char = (getattr(event, "unicode", "") or "").upper()
        if (
            len(char) == 1
            and char in INITIALS_CHARS
            and len(self.initials) < INITIALS_LENGTH
        ):
            self.initials += char
            self.audio.play("ui")
            if len(self.initials) == INITIALS_LENGTH:
                self._submit_score()

    def _handle_click(self, pos: tuple[int, int] | None = None) -> None:
        if self.state == State.TITLE:
            if pos is not None:
                for tab_mode, rect in mode_tab_rects():
                    if rect.collidepoint(pos):
                        self.set_mode(tab_mode)
                        return
            self.start_new_game()
        elif self.state == State.PLAYING:
            self._launch_stuck_balls()
        elif self.state == State.LEVEL_CLEAR:
            self.advance_level()
        elif self.state == State.GAME_OVER and not self.entry_active:
            self.start_new_game()

    def _submit_score(self) -> None:
        if not self.entry_active:
            return
        clean = sanitize_initials(self.initials)
        if len(clean) != INITIALS_LENGTH:
            return
        rank = self.leaderboard.add(clean, self.score, self.level, self.mode)
        self.entry_active = False
        self.saved_rank = rank
        self.saved_initials = clean
        self.initials = clean
        if rank is not None:
            self.audio.play("highscore")

    def _set_muted(self, muted: bool) -> bool:
        muted = bool(muted)
        self.audio.set_muted(muted)
        self.settings.muted = muted
        self._save_settings()
        return muted

    def toggle_mute(self) -> bool:
        muted = self._set_muted(not self.settings.muted)
        self._show_toast("SOUND MUTED" if muted else "SOUND ON")
        return muted

    def toggle_fullscreen(self, show_toast: bool = True) -> bool:
        previous = self.settings.fullscreen
        self.settings.fullscreen = not previous
        self._apply_display_mode()
        self._save_settings()
        if show_toast:
            if self.settings.fullscreen:
                self._show_toast("FULLSCREEN ON")
            elif previous or not self.managed_display:
                self._show_toast("FULLSCREEN OFF")
        return self.settings.fullscreen

    def _show_toast(self, text: str) -> None:
        self.toast = text
        self.toast_timer = TOAST_DURATION

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update(self, dt: float) -> None:
        dt = max(0.0, min(float(dt), MAX_DT))
        self.time += dt
        self.state_time += dt
        if self.toast_timer > 0.0:
            self.toast_timer = max(0.0, self.toast_timer - dt)

        if self.state == State.PLAYING:
            self._update_playing(dt)
        elif self.state == State.LEVEL_CLEAR:
            self._update_visual_effects(dt)
            if self.state_time >= LEVEL_CLEAR_DELAY:
                self.advance_level()
        elif self.state == State.GAME_OVER:
            self._update_visual_effects(dt)

    @property
    def bricks_left(self) -> int:
        return sum(1 for brick in self.bricks if brick.alive)

    def current_ball_speed(self) -> float:
        speed = ball_speed_for_level(self.level, self.mode)
        if self.effects["slow"] > 0.0:
            speed *= SLOW_FACTOR
        return speed

    def _apply_speed_to_balls(self) -> None:
        speed = self.current_ball_speed()
        for ball in self.balls:
            if not ball.stuck:
                ball.set_speed(speed)

    def _update_playing(self, dt: float) -> None:
        self.banner_timer = max(0.0, self.banner_timer - dt)

        # Timed power-up expiry.
        if self.effects["wide"] > 0.0:
            self.effects["wide"] = max(0.0, self.effects["wide"] - dt)
            if self.effects["wide"] == 0.0:
                self.paddle.set_width(self.rules.paddle_width)
        if self.effects["slow"] > 0.0:
            self.effects["slow"] = max(0.0, self.effects["slow"] - dt)
            if self.effects["slow"] == 0.0:
                self._apply_speed_to_balls()

        # Paddle controls: keyboard, gamepad, or direct mouse targeting.
        keys = pygame.key.get_pressed()
        left = bool(keys[pygame.K_a] or keys[pygame.K_LEFT])
        right = bool(keys[pygame.K_d] or keys[pygame.K_RIGHT])
        gamepad_direction = self.gamepad.direction()
        if left != right:
            direction = (1 if right else 0) - (1 if left else 0)
        elif gamepad_direction != 0:
            direction = 1 if gamepad_direction > 0 else -1
        else:
            direction = 0

        if direction != 0:
            self.use_mouse = False
            self.paddle.move(direction, dt)
        elif self.use_mouse:
            self.paddle.move_to(self.mouse_x)
        else:
            self.paddle.move(0, dt)

        # Stuck balls ride the paddle.
        for ball in self.balls:
            if ball.stuck:
                ball.x = self.paddle.x
                ball.y = self.paddle.y - ball.radius - 2.0
                ball.vx = 0.0
                ball.vy = 0.0
                ball.trail.clear()

        # Move every free ball.
        for ball in list(self.balls):
            if ball.stuck:
                continue
            self._step_ball(ball, dt)
            if self.state != State.PLAYING:
                break
            if ball.y - ball.radius > HEIGHT + LOSS_MARGIN:
                self.balls.remove(ball)
                self._spawn_lost_ball_sparks(ball.x)
        if self.state != State.PLAYING:
            self._update_visual_effects(dt)
            return

        if not self.balls:
            self._lose_life()
        if self.state != State.PLAYING:
            self._update_visual_effects(dt)
            return

        self._update_powerups(dt)
        self._update_visual_effects(dt)

    def _update_powerups(self, dt: float) -> None:
        for item in list(self.powerups):
            item.update(dt)
            if item.rect.colliderect(self.paddle.rect):
                self.powerups.remove(item)
                self._apply_powerup(item.kind)
            elif item.y - POWERUP_SIZE > HEIGHT:
                self.powerups.remove(item)

    def _update_visual_effects(self, dt: float) -> None:
        if self.shake_time > 0.0:
            self.shake_time = max(0.0, self.shake_time - dt)
            if self.shake_time == 0.0:
                self.shake_strength = 0.0

        for particle in self.particles:
            particle.update(dt)
        if self.particles:
            self.particles = [particle for particle in self.particles if particle.alive]

        for floater in self.floaters:
            floater.update(dt)
        if self.floaters:
            self.floaters = [floater for floater in self.floaters if floater.alive]

        for brick in self.bricks:
            if brick.alive and brick.flash > 0.0:
                brick.flash = max(0.0, brick.flash - dt * 5.0)

    # ------------------------------------------------------------------
    # Ball physics
    # ------------------------------------------------------------------
    def _enforce_angle(self, ball: Ball) -> None:
        """Keep speeds capped and prevent near-horizontal stalls."""
        speed = ball.speed
        if speed <= 1e-9:
            return
        if speed > BALL_SPEED_CAP:
            ball.set_speed(BALL_SPEED_CAP)
            speed = BALL_SPEED_CAP
        min_vy = MIN_VERTICAL_FACTOR * speed
        if abs(ball.vy) < min_vy:
            sign_y = -1.0 if ball.vy <= 0.0 else 1.0
            ball.vy = sign_y * min_vy
            remaining = math.sqrt(max(0.0, speed * speed - ball.vy * ball.vy))
            sign_x = 1.0 if ball.vx >= 0.0 else -1.0
            ball.vx = sign_x * remaining

    def _step_ball(self, ball: Ball, dt: float) -> None:
        speed = ball.speed
        if speed <= 1e-9 or dt <= 0.0:
            return
        steps = max(1, int(math.ceil(speed * dt / MAX_SUBSTEP)))
        sub_dt = dt / steps

        for _ in range(steps):
            ball.x += ball.vx * sub_dt
            ball.y += ball.vy * sub_dt
            self._collide_walls(ball)
            self._collide_paddle(ball)
            self._collide_bricks(ball)
            if self.state != State.PLAYING:
                return
            if ball.y - ball.radius > HEIGHT + LOSS_MARGIN:
                return

        ball.trail.append((ball.x, ball.y))
        if len(ball.trail) > TRAIL_LENGTH:
            del ball.trail[:-TRAIL_LENGTH]

    def _collide_walls(self, ball: Ball) -> bool:
        hit_x = False
        hit_y = False
        if ball.x - ball.radius < ARENA_LEFT:
            ball.x = ARENA_LEFT + ball.radius
            if ball.vx < 0.0:
                ball.vx = -ball.vx
                hit_x = True
        elif ball.x + ball.radius > ARENA_RIGHT:
            ball.x = ARENA_RIGHT - ball.radius
            if ball.vx > 0.0:
                ball.vx = -ball.vx
                hit_x = True
        if ball.y - ball.radius < ARENA_TOP:
            ball.y = ARENA_TOP + ball.radius
            if ball.vy < 0.0:
                ball.vy = -ball.vy
                hit_y = True
        if not (hit_x or hit_y):
            return False

        self._enforce_angle(ball)
        self.audio.play("wall")
        if hit_x:
            wall_x = ARENA_LEFT if ball.x < WIDTH / 2.0 else ARENA_RIGHT
            self._spawn_sparks(wall_x, ball.y, "cyan", count=3, speed=130.0)
        if hit_y:
            self._spawn_sparks(ball.x, ARENA_TOP, "cyan", count=3, speed=130.0)
        return True

    def _collide_paddle(self, ball: Ball) -> bool:
        if ball.vy <= 0.0:
            return False
        rect = self.paddle.rect
        hit = circle_rect_collision(ball.x, ball.y, ball.radius, rect)
        if hit is None:
            return False

        ball.y = rect.top - ball.radius - 0.05
        speed = self.current_ball_speed()
        relative = (ball.x - self.paddle.x) / (self.paddle.width / 2.0)
        relative = max(-1.0, min(1.0, relative))
        angle = math.radians(relative * MAX_BOUNCE_ANGLE_DEG)
        vx = math.sin(angle) * speed + self.paddle.vx * PADDLE_ENGLISH
        vy = -math.cos(angle) * speed

        length = math.hypot(vx, vy)
        if length <= 1e-9:
            vx, vy = 0.0, -speed
        else:
            vx = vx / length * speed
            vy = vy / length * speed

        # Guarantee a healthy upward component even with heavy english.
        minimum_up = -0.35 * speed
        if vy > minimum_up:
            vy = minimum_up
            side = 1.0 if vx >= 0.0 else -1.0
            vx = side * math.sqrt(max(0.0, speed * speed - vy * vy))

        ball.vx = vx
        ball.vy = vy
        self.combo = 0
        self.audio.play("paddle")
        self._spawn_sparks(ball.x, rect.top, "cyan", count=5, speed=150.0)
        self.add_shake(1.5, 0.07)
        return True

    def _collide_bricks(self, ball: Ball) -> Brick | None:
        radius = ball.radius
        for brick in self.bricks:
            if not brick.alive:
                continue
            rect = brick.rect
            if (
                ball.x + radius < rect.left
                or ball.x - radius > rect.right
                or ball.y + radius < rect.top
                or ball.y - radius > rect.bottom
            ):
                continue

            hit = circle_rect_collision(ball.x, ball.y, radius, rect)
            if hit is None:
                continue
            nx, ny, penetration = hit
            ball.x += nx * (penetration + 0.02)
            ball.y += ny * (penetration + 0.02)

            dot = ball.vx * nx + ball.vy * ny
            if dot >= 0.0:
                # Already moving away from this brick; separate without damage.
                continue

            ball.vx -= 2.0 * dot * nx
            ball.vy -= 2.0 * dot * ny
            self._enforce_angle(ball)
            self._hit_brick(brick, (ball.x, ball.y))
            return brick
        return None

    def _hit_brick(self, brick: Brick, hit_pos: tuple[float, float]) -> None:
        brick.hp -= 1
        brick.flash = 1.0
        self.combo += 1
        self.best_combo = max(self.best_combo, self.combo)
        multiplier = min(self.combo, MAX_COMBO_MULTIPLIER)

        destroyed = brick.hp <= 0
        base_points = brick.points if destroyed else max(1, brick.points // 2)
        awarded = base_points * multiplier
        self.score += awarded

        rgb = art.color_rgb(brick.color)
        text_color = art.mix_rgb(rgb, (255, 255, 255), 0.4)
        center_x, center_y = brick.center
        self.floaters.append(
            FloatingText(
                x=center_x,
                y=center_y - 2.0,
                text=f"+{awarded}",
                color=text_color,
                life=0.9,
                max_life=0.9,
                vy=-56.0,
                size=16 if awarded < 1000 else 20,
            )
        )

        if destroyed:
            brick.alive = False
            remaining = self.bricks_left
            self._spawn_brick_shards(brick)
            self.audio.play("break")
            self.add_shake(3.2 if brick.max_hp > 1 else 2.0, 0.15)
            if remaining > 0 and self.rng.random() < self.rules.powerup_chance:
                self._spawn_powerup(center_x, center_y)
            if remaining == 0:
                self._complete_level()
        else:
            self.audio.play("tough")
            self._spawn_sparks(hit_pos[0], hit_pos[1], brick.color, count=6, speed=180.0)
            self.add_shake(2.0, 0.1)

    # ------------------------------------------------------------------
    # Power-ups
    # ------------------------------------------------------------------
    def _spawn_powerup(self, x: float, y: float) -> None:
        kinds = list(POWERUP_WEIGHTS.keys())
        weights = [POWERUP_WEIGHTS[kind] for kind in kinds]
        kind = self.rng.choices(kinds, weights=weights, k=1)[0]
        self.powerups.append(PowerUp(x=x, y=y, kind=kind))

    def _apply_powerup(self, kind: str) -> None:
        info = POWERUP_INFO.get(kind, {"color": "white", "label": kind.upper()})
        color = info["color"]
        label = info["label"]

        if kind == "wide":
            self.effects["wide"] = EFFECT_DURATION
            self.paddle.set_width(self.rules.paddle_expanded_width)
            self.audio.play("powerup")
        elif kind == "slow":
            self.effects["slow"] = EFFECT_DURATION
            self._apply_speed_to_balls()
            self.audio.play("powerup")
        elif kind == "multi":
            created = self._spawn_multiball()
            if created == 0:
                self.score += 250
                label = "MULTIBALL MAX +250"
            self.audio.play("powerup")
        elif kind == "life":
            if self.lives < self.rules.max_lives:
                self.lives += 1
                label = "+1 LIFE"
            else:
                self.score += 500
                label = "MAX LIVES +500"
            self.audio.play("life")
        else:
            self.audio.play("powerup")

        text_x = max(96.0, min(float(WIDTH - 96), float(self.paddle.x)))
        self.floaters.append(
            FloatingText(
                x=text_x,
                y=self.paddle.y - 30.0,
                text=label,
                color=art.color_rgb(color),
                life=1.15,
                max_life=1.15,
                vy=-44.0,
                size=20,
            )
        )
        self._spawn_sparks(self.paddle.x, self.paddle.y - 8.0, color, count=8, speed=210.0)

    def _spawn_multiball(self) -> int:
        source = next(
            (ball for ball in self.balls if not ball.stuck and ball.speed > 1e-6), None
        )
        if source is None:
            return 0
        slots = min(2, MAX_BALLS - len(self.balls))
        if slots <= 0:
            return 0

        speed = self.current_ball_speed()
        base_angle = math.atan2(source.vx, abs(source.vy))
        limit = math.radians(MULTIBALL_MAX_ANGLE_DEG)
        created = 0
        for offset_deg in list(MULTIBALL_OFFSETS)[:slots]:
            angle = base_angle + math.radians(offset_deg)
            angle = max(-limit, min(limit, angle))
            new_ball = Ball(x=source.x, y=source.y, stuck=False)
            new_ball.vx = math.sin(angle) * speed
            new_ball.vy = -math.cos(angle) * speed
            self.balls.append(new_ball)
            created += 1
        return created

    # ------------------------------------------------------------------
    # Scoring, lives, and game over
    # ------------------------------------------------------------------
    def _complete_level(self) -> None:
        if self.state != State.PLAYING:
            return
        bonus = 500 * self.level + 100 * self.lives
        self.last_clear_bonus = bonus
        self.score += bonus
        self.state = State.LEVEL_CLEAR
        self.state_time = 0.0
        self.paddle.vx = 0.0
        self.combo = 0
        self.audio.play("level")
        self.add_shake(5.0, 0.35)
        self._spawn_confetti()

    def _lose_life(self) -> None:
        if self.state != State.PLAYING:
            return
        self.lives -= 1
        self.combo = 0
        self.audio.play("lose")
        self.add_shake(7.0, 0.35)
        if self.lives <= 0:
            self.lives = 0
            self._game_over()
            return

        self.powerups = []
        self.effects = {"wide": 0.0, "slow": 0.0}
        self.paddle.set_width(self.rules.paddle_width)
        self.paddle.vx = 0.0
        self._spawn_stuck_ball()

    def _game_over(self) -> None:
        self.state = State.GAME_OVER
        self.state_time = 0.0
        self.paddle.vx = 0.0
        self.audio.play("game_over")
        self.entry_active = self.leaderboard.qualifies(self.score, self.mode)
        self.initials = ""
        self.saved_rank = None
        self.saved_initials = ""

    # ------------------------------------------------------------------
    # Effects helpers
    # ------------------------------------------------------------------
    def _add_particle(self, particle: Particle) -> None:
        self.particles.append(particle)
        if len(self.particles) > MAX_PARTICLES:
            del self.particles[: len(self.particles) - MAX_PARTICLES]

    def _spawn_brick_shards(self, brick: Brick) -> None:
        rgb = art.color_rgb(brick.color)
        center_x, center_y = brick.center
        count = 8 + (brick.max_hp - 1) * 3
        for _ in range(count):
            angle = self.rng.uniform(0.0, math.tau)
            speed = self.rng.uniform(70.0, 260.0)
            life = self.rng.uniform(0.35, 0.75)
            color = art.mix_rgb(rgb, (255, 255, 255), self.rng.uniform(0.0, 0.35))
            self._add_particle(
                Particle(
                    x=center_x + self.rng.uniform(-BRICK_W * 0.32, BRICK_W * 0.32),
                    y=center_y + self.rng.uniform(-BRICK_H * 0.22, BRICK_H * 0.22),
                    vx=math.cos(angle) * speed,
                    vy=math.sin(angle) * speed - 50.0,
                    life=life,
                    max_life=life,
                    size=self.rng.uniform(2.4, 4.6),
                    color=color,
                    gravity=520.0,
                    drag=0.4,
                    shape="shard",
                )
            )
        for _ in range(4):
            angle = self.rng.uniform(0.0, math.tau)
            speed = self.rng.uniform(160.0, 320.0)
            life = self.rng.uniform(0.18, 0.3)
            self._add_particle(
                Particle(
                    x=center_x,
                    y=center_y,
                    vx=math.cos(angle) * speed,
                    vy=math.sin(angle) * speed,
                    life=life,
                    max_life=life,
                    size=2.0,
                    color=art.mix_rgb(rgb, (255, 255, 255), 0.65),
                    gravity=160.0,
                    drag=1.2,
                    shape="circle",
                )
            )

    def _spawn_sparks(
        self, x: float, y: float, color: str | tuple[int, int, int], count: int, speed: float
    ) -> None:
        rgb = art.color_rgb(color)
        for _ in range(count):
            angle = self.rng.uniform(0.0, math.tau)
            velocity = self.rng.uniform(speed * 0.35, speed)
            life = self.rng.uniform(0.18, 0.36)
            self._add_particle(
                Particle(
                    x=x,
                    y=y,
                    vx=math.cos(angle) * velocity,
                    vy=math.sin(angle) * velocity,
                    life=life,
                    max_life=life,
                    size=self.rng.uniform(1.5, 2.7),
                    color=art.mix_rgb(rgb, (255, 255, 255), 0.35),
                    gravity=160.0,
                    drag=1.4,
                    shape="circle",
                )
            )

    def _spawn_lost_ball_sparks(self, x: float) -> None:
        px = max(float(ARENA_LEFT + 10), min(float(ARENA_RIGHT - 10), float(x)))
        self._spawn_sparks(px, float(HEIGHT - 10), "pink", count=10, speed=210.0)

    def _spawn_confetti(self) -> None:
        palette = [art.color_rgb(name) for name in CONFETTI_COLORS]
        for _ in range(72):
            life = self.rng.uniform(1.1, 2.0)
            self._add_particle(
                Particle(
                    x=self.rng.uniform(ARENA_LEFT + 24, ARENA_RIGHT - 24),
                    y=self.rng.uniform(ARENA_TOP + 12, 310.0),
                    vx=self.rng.uniform(-130.0, 130.0),
                    vy=self.rng.uniform(-230.0, 20.0),
                    life=life,
                    max_life=life,
                    size=self.rng.uniform(3.0, 5.8),
                    color=palette[self.rng.randrange(len(palette))],
                    gravity=470.0,
                    drag=0.35,
                    shape="shard",
                )
            )

    def add_shake(self, strength: float, duration: float) -> None:
        if duration <= 0.0 or not self.settings.screen_shake:
            return
        if self.shake_time <= 0.0 or strength >= self.shake_strength:
            self.shake_strength = strength
            self.shake_duration = duration
            self.shake_time = duration

    def _shake_offset(self) -> tuple[int, int]:
        if (
            not self.settings.screen_shake
            or self.shake_time <= 0.0
            or self.shake_duration <= 0.0
        ):
            return 0, 0
        amplitude = self.shake_strength * (self.shake_time / self.shake_duration)
        dx = int(round(math.sin(self.time * 113.0) * amplitude))
        dy = int(round(math.cos(self.time * 97.0) * amplitude))
        return dx, dy

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------
    def run(self) -> None:
        self.running = True
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            for event in pygame.event.get():
                self.handle_event(event)
            self.update(dt)
            self.draw()
            pygame.display.flip()
