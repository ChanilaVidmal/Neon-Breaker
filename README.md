# Neon Breaker

A neon brick-breaker arcade game built with Python and pygame.

[![Ko-fi](https://img.shields.io/badge/Ko--fi-Support%20the%20project-ff5f5f)](https://ko-fi.com/chanilavidmal)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

![Title screen](screenshots/title.png)

![Gameplay](screenshots/gameplay.png)

All of the art, sound effects, and the looping music track are made in code at runtime. There are no image or audio files to load.

## Download

Windows users can grab the latest build from the [Releases page](https://github.com/ChanilaVidmal/Neon-Breaker/releases/latest).

1. Download the latest `NeonBreaker-...-windows-x64.zip` from the Releases page.
2. Unzip it and run `NeonBreaker.exe`.

The exe is not code-signed, so Windows SmartScreen may warn you the first time. Choose "More info" and then "Run anyway" if you trust the download.

Scores are saved to `highscores.json` in the same folder as the exe. Each difficulty mode has its own top-five board.

## Run from source

Tested with Python 3.13.7 and pygame 2.6.1.

On Windows:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

On macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

To run the tests, install the dev requirements instead:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
```

## Controls

| Where | Input | Action |
| --- | --- | --- |
| Anywhere | `M` | Toggle sound (while typing initials, `M` types the letter M) |
| Anywhere | `F11` | Toggle fullscreen |
| Title | `A` / `D` or Left / Right, or click a tab | Change difficulty mode |
| Title | `Enter`, `Space`, or left click | Start a run |
| Title | `S` | Open settings |
| Title | `Esc` | Quit |
| Playing | Mouse, `A` / `D`, or Left / Right | Move the paddle |
| Playing | `Space` or left click | Launch the ball |
| Playing | `P` or `Esc` | Pause |
| Paused | `P` or `Esc` | Resume |
| Paused | `S` | Open settings |
| Paused | `R` | Restart the run |
| Paused | `T` | Back to the title screen |
| Settings | Up / Down, Left / Right, Enter | Select a row, change a value, toggle |
| Settings | `Esc` or `S` | Save and go back |
| Gamepad | Left stick / D-pad, `A`, `B`, `Start` | Move, confirm/launch, back, pause |
| Level clear | `Space`, `Enter`, or left click | Continue (the game also moves on after 2.8 seconds) |
| Typing initials | `A` to `Z`, `0` to `9` | Enter initials; the third character saves the score |
| Typing initials | `Backspace` / `Esc` | Delete a character / skip saving |
| Game over | `Enter`, `Space`, or left click | Play again |
| Game over | `Esc` or `T` | Back to the title screen |

## Settings

Open Settings with `S` from the title screen or while paused. Changes apply immediately and are saved to `settings.json` beside `highscores.json`.

- Music volume and SFX volume, in 10% steps
- Sound on or muted
- Fullscreen on or off (also toggled with `F11`)
- Screen shake on or off

The last selected difficulty mode is remembered too.

A connected gamepad works automatically: left stick or D-pad moves the paddle and switches mode on the title screen, `A` launches and confirms, `Start` pauses, and `B` goes back.

## Difficulty modes

Pick Casual, Standard, or Hard on the title screen. Each mode keeps its own Hall of Fame, and the mode is locked in once a run starts.

| Setting | Casual | Standard | Hard |
| --- | --- | --- | --- |
| Starting lives | 4 | 3 | 2 |
| Maximum lives | 5 | 5 | 5 |
| Paddle width | 144 px | 124 px | 108 px |
| Wide paddle width | 204 px | 184 px | 160 px |
| Starting ball speed | 390 px/s | 430 px/s | 470 px/s |
| Speed gained per level | 26 px/s | 32 px/s | 36 px/s |
| Speed cap | 550 px/s | 610 px/s | 660 px/s |
| Power-up drop chance | 24% | 20% | 18% |

![Casual difficulty](screenshots/gameplay_casual.png)

![Hard difficulty](screenshots/gameplay_hard.png)

## How it plays

On Standard you start with 3 lives. Clear every brick to finish a level.

The ball bounces off the paddle at an angle based on where it lands. Center hits go mostly straight up and edge hits go out to the side. Moving the paddle when you hit the ball adds a little extra spin to the bounce.

Hitting bricks without touching the paddle builds a combo. The first brick in a chain is worth x1, the next x2, and so on up to x8. Touching the paddle or losing a ball resets the chain. Wall bounces do not.

Gold bricks have 2 HP and silver bricks have 3 HP. Small dots on the brick show how many hits are left. You get half the brick's value for a hit that does not break it, and the full value when it breaks.

Finishing a level gives a bonus of 500 x level plus 100 for each life you still have.

On Standard, ball speed starts at 430 px/s. It goes up by 32 px/s each level and stops at 610 px/s. After the tenth layout the levels loop, with tougher gold and silver bricks and more points per brick. The table above shows the speed and drop-rate values for the other modes.

### Power-ups

Broken bricks have a chance to drop a power-up, except for the last brick in a level. The chance depends on the mode: 24% on Casual, 20% on Standard, and 18% on Hard. Catch it with the paddle to activate it.

- Wide paddle: makes the paddle 184 px wide for 12 seconds.
- Slow motion: slows all balls to 68% speed for 12 seconds.
- Multiball: adds two balls, up to a total of six. If you already have six balls, it gives 250 points instead.
- Extra life: adds a life, up to five. If you already have five lives, it gives 500 points instead.

Catching a timed power-up again resets its timer. Losing a life clears active effects and falling power-ups.

### Levels

1. Synth Sunrise (40 bricks)
2. Circuit Board (50 bricks)
3. Heart of Neon (58 bricks)
4. Butterfly Effect (56 bricks)
5. Final Fortress (52 bricks)
6. Chrome Garden (50 bricks)
7. Solar Flux (52 bricks)
8. Prism Maze (48 bricks)
9. Event Horizon (58 bricks)
10. Titan Core (46 bricks)

After level 10, the layouts repeat with extra tough-brick health and 25% more brick points per loop.

## Building a Windows exe

PyInstaller 6.22.3 is only needed for builds. Install `requirements-build.txt` and run the build script:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe packaging\build_windows.py
```

It creates `dist/NeonBreaker.exe` and `dist/NeonBreaker-v<version>-windows-x64.zip`. The zip contains the exe, a short `README.txt`, and the MIT `LICENSE`. Packaged builds save scores beside the exe.

Pushing a `v*` tag runs `.github/workflows/release.yml`. The workflow checks that the tag matches `neon_breaker/version.py`, runs Ruff and pytest, builds the zip, smoke-tests the exe with dummy drivers, creates `SHA256SUMS.txt`, uploads the workflow artifact, and attaches the zip and checksum file to the GitHub Release.

CI runs the same lint, dependency, and test checks on Ubuntu and Windows for every push to `main` and every pull request. Dependabot checks GitHub Actions and Python requirements monthly.

## Tests

The test suite runs without opening a window. It uses SDL's dummy video and audio drivers.

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
```

It covers collisions, scoring and combos, power-ups, life loss, all 10 levels, difficulty modes, per-mode leaderboards with legacy migration, settings, audio generation, menus, and a short bot-played session. GitHub Actions runs the same checks on Ubuntu and Windows for every push and pull request.

## Screenshots

The screenshots in `screenshots/` are rendered straight from the game:

```powershell
.\.venv\Scripts\python.exe packaging\capture_screens.py
```

That writes `title.png`, `title_casual.png`, `title_hard.png`, `settings.png`, `gameplay.png`, `gameplay_casual.png`, `gameplay_hard.png`, `level_clear.png`, `highscore_entry.png`, `game_over.png`, and `paused.png`. The exe icon is generated with `packaging/make_icon.py`.

## Support

If you enjoy the game, you can support it on [Ko-fi](https://ko-fi.com/chanilavidmal).

## License

Neon Breaker is released under the [MIT License](LICENSE).

Copyright (c) 2026 Chanila Vidmal Wijayasundara.

## Project layout

```text
.
├── .github/
│   ├── FUNDING.yml         # Ko-fi sponsor link
│   ├── dependabot.yml      # monthly Actions and pip updates
│   └── workflows/
│       ├── ci.yml          # lint and tests on push and pull request
│       └── release.yml     # tests, builds, and publishes on v* tags
├── LICENSE                 # MIT License
├── main.py                 # starts the game
├── neon_breaker/
│   ├── config.py           # constants, colors, brick types
│   ├── entities.py         # paddle, ball, brick, power-up, particles
│   ├── physics.py          # circle/rectangle collision helpers
│   ├── levels.py           # ten brick layouts and loop scaling
│   ├── modes.py            # Casual, Standard, and Hard rules
│   ├── paths.py            # data file locations
│   ├── input.py            # gamepad detection and mappings
│   ├── scores.py           # leaderboard file handling
│   ├── settings.py         # persisted user settings
│   ├── version.py          # game version
│   ├── audio.py            # sound effects and music
│   ├── art.py              # sprites, background, text drawing
│   ├── render.py           # world, HUD, and effects drawing
│   ├── screens.py          # title, pause, and overlay screens
│   └── game.py             # state machine, rules, update loop
├── packaging/
│   ├── build_windows.py    # PyInstaller build and release zip
│   ├── capture_screens.py  # renders the screenshot images
│   ├── make_icon.py        # creates neon_breaker.ico
│   ├── neon_breaker.ico    # Windows application icon
│   ├── README.txt          # readme bundled in the release zip
│   └── smoke_exe.py        # headless exe smoke test for release builds
├── tests/
├── screenshots/
├── requirements.txt        # pygame
├── requirements-dev.txt    # pygame, pytest, ruff
├── requirements-build.txt  # pygame and PyInstaller
├── ruff.toml
└── README.md
```

## Notes

- Scores are saved to `highscores.json` in the project folder when running from source. Each difficulty mode has its own top-five board. Older single-board files load into Standard and are saved in the new format on the next high score. Settings are saved to `settings.json`. Both files are ignored by git.
- If audio fails to start, the game runs without sound. The `M` key still toggles the mute setting.
- The logical window is 960x720 at 60 FPS, scaled to fit fullscreen or resized windows.
