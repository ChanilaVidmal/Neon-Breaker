Neon Breaker
============

A neon brick-breaker arcade game built with Python and pygame.

Run NeonBreaker.exe to play. No install or Python setup is needed.


Controls
--------
Move paddle: Mouse, A / D, or Left / Right arrows
Launch ball: Space or left click
Pause: P or Esc
Settings: S (from title or pause)
Fullscreen: F11
Restart while paused: R
Back to title while paused: T
Mute: M

Gamepad: left stick or D-pad moves, A launches and confirms,
Start pauses, and B goes back.


How to play
-----------
Clear every brick to finish a level. You start with 3 lives.

Hitting bricks without touching the paddle builds a combo, up to x8.
Touching the paddle or losing a ball resets it.

Gold bricks take 2 hits and silver bricks take 3. The dots on a brick
show how many hits are left.

Catch falling capsules for power-ups:
  Wide paddle: 184 px wide for 12 seconds
  Slow motion: 68% ball speed for 12 seconds
  Multiball: adds two balls, up to six
  Extra life: adds one life, up to five

There are five levels. After that they loop with tougher bricks and
faster balls. Finishing a level gives 500 x level plus 100 for each
life you have left.

Scores are saved to highscores.json in the same folder as the exe.
Settings are saved to settings.json in the same folder. The title
screen reloads the scores when you return to it.

If audio cannot start, the game still runs without sound. Press M to
toggle the mute setting.


Links
-----
Support: https://ko-fi.com/chanilavidmal
Source:  https://github.com/ChanilaVidmal/Neon-Breaker
Releases: https://github.com/ChanilaVidmal/Neon-Breaker/releases


License
-------
MIT License. Copyright (c) 2026 Chanila Vidmal Wijayasundara.

See the LICENSE file included with this release for the full text.
