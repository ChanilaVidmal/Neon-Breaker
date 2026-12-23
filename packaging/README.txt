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

On the title screen, change difficulty with A / D, Left / Right, a
gamepad D-pad, or by clicking a mode tab.

Gamepad: left stick or D-pad moves, A launches and confirms,
Start pauses, and B goes back.


Difficulty modes
----------------
Each mode keeps its own top-five Hall of Fame.

             Casual    Standard    Hard
Lives           4          3         2
Paddle       144 px     124 px    108 px
Wide paddle  204 px     184 px    160 px
Ball speed   390 px/s   430 px/s  470 px/s
Per level    +26 px/s   +32 px/s  +36 px/s
Speed cap    550 px/s   610 px/s  660 px/s
Power-up     24%        20%       18%

Maximum lives is 5 in every mode. The last selected mode is remembered.


How to play
-----------
Clear every brick to finish a level.

Hitting bricks without touching the paddle builds a combo, up to x8.
Touching the paddle or losing a ball resets it.

Gold bricks take 2 hits and silver bricks take 3. The dots on a brick
show how many hits are left.

Catch falling capsules for power-ups:
  Wide paddle: wider paddle for 12 seconds
  Slow motion: 68% ball speed for 12 seconds
  Multiball: adds two balls, up to six
  Extra life: adds one life, up to five

There are ten levels. After the tenth they loop with tougher bricks
and faster balls. Finishing a level gives 500 x level plus 100 for
each life you have left.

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
