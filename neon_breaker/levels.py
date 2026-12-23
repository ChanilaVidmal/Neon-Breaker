"""Hand-crafted brick layouts and level construction."""

from __future__ import annotations

import pygame

from .config import (
    BRICK_GAP,
    BRICK_H,
    BRICK_LEFT,
    BRICK_ROW_STEP,
    BRICK_TOP,
    BRICK_TYPES,
    BRICK_W,
)
from .entities import Brick

LAYOUTS: list[dict[str, object]] = [
    {
        "name": "Synth Sunrise",
        "rows": [
            "....cccc....",
            "..cccccccc..",
            ".mmmmmmmmmm.",
            "..yyyyyyyy..",
            "...TTTTTT...",
            "....oooo....",
        ],
    },
    {
        "name": "Circuit Board",
        "rows": [
            "llll....llll",
            "l..l.ll.l..l",
            ".cc.TTTT.cc.",
            "..pppppppp..",
            "..oooooooo..",
            ".yy.yyyy.yy.",
            "....bbbb....",
        ],
    },
    {
        "name": "Heart of Neon",
        "rows": [
            "..mm....mm..",
            ".mmmm..mmmm.",
            "mmmmmmmmmmmm",
            "mmmmmmmmmmmm",
            ".mmmmTTmmmm.",
            "..mmmmmmmm..",
            "....mmmm....",
        ],
    },
    {
        "name": "Butterfly Effect",
        "rows": [
            "yy..yyyy..yy",
            ".yy.yyyy.yy.",
            "..cccccccc..",
            ".lll.HH.lll.",
            "..pppppppp..",
            ".pp.pppp.pp.",
            "bbbb....bbbb",
        ],
    },
    {
        "name": "Final Fortress",
        "rows": [
            "TTTT....TTTT",
            "T..T.HH.T..T",
            "oooo.bb.oooo",
            ".cccccccccc.",
            "..yyyyyyyy..",
            ".HH......HH.",
            "...pppppp...",
        ],
    },
    {
        "name": "Chrome Garden",
        "rows": [
            "..cc.cc.cc..",
            ".llll..llll.",
            "ll.yyyyyy.ll",
            "pp..THHT..pp",
            "..bbbbbbbb..",
            "...oooooo...",
            "....mmmm....",
        ],
    },
    {
        "name": "Solar Flux",
        "rows": [
            "...yyyyyy...",
            ".yy.oooo.yy.",
            "yy..TTTT..yy",
            "oo.T.HH.T.oo",
            "yy..TTTT..yy",
            ".yy.oooo.yy.",
            "...yyyyyy...",
        ],
    },
    {
        "name": "Prism Maze",
        "rows": [
            "cc.mm..mm.cc",
            "c..mm..mm..c",
            "..ppp..ppp..",
            "yy..HHHH..yy",
            "..ppp..ppp..",
            "c..mm..mm..c",
            "cc.mm..mm.cc",
        ],
    },
    {
        "name": "Event Horizon",
        "rows": [
            "llllllllllll",
            "l..........l",
            "l.oooooooo.l",
            "l.oTTHHTTo.l",
            "l.oooooooo.l",
            "l..........l",
            "llllllllllll",
        ],
    },
    {
        "name": "Titan Core",
        "rows": [
            "HH........HH",
            ".HH.TTTT.HH.",
            "..TT.HH.TT..",
            "oo.TTHHTT.oo",
            "..TT.HH.TT..",
            ".HH.TTTT.HH.",
            "TT........TT",
        ],
    },
]

_ROMAN = {1: "", 2: " II", 3: " III", 4: " IV"}


def level_name(level: int) -> str:
    """Display name for a 1-based level, including loop suffixes."""
    level = max(1, int(level))
    index = (level - 1) % len(LAYOUTS)
    cycle = (level - 1) // len(LAYOUTS)
    base = str(LAYOUTS[index]["name"])
    if cycle == 0:
        return base
    return base + _ROMAN.get(cycle + 1, f" +{cycle}")


def build_level(level: int) -> list[Brick]:
    """Build the brick list for a 1-based level.

    After the five hand-crafted layouts, levels loop and gain tougher,
    more valuable bricks plus faster balls.
    """
    level = max(1, int(level))
    index = (level - 1) % len(LAYOUTS)
    cycle = (level - 1) // len(LAYOUTS)
    rows = LAYOUTS[index]["rows"]
    assert isinstance(rows, list)

    bricks: list[Brick] = []
    for row_index, row in enumerate(rows):
        for col_index, char in enumerate(row):
            if char not in BRICK_TYPES:
                continue
            spec = BRICK_TYPES[char]
            base_hp = int(spec["hp"])  # type: ignore[arg-type]
            if base_hp > 1:
                hp = min(base_hp + cycle, 6)
            else:
                hp = base_hp
            base_points = int(spec["points"])  # type: ignore[arg-type]
            points = base_points if cycle == 0 else int(round(base_points * (1.0 + 0.25 * cycle) / 10.0) * 10)
            rect = pygame.Rect(
                BRICK_LEFT + col_index * (BRICK_W + BRICK_GAP),
                BRICK_TOP + row_index * BRICK_ROW_STEP,
                BRICK_W,
                BRICK_H,
            )
            bricks.append(
                Brick(
                    rect=rect,
                    row=row_index,
                    col=col_index,
                    hp=hp,
                    max_hp=hp,
                    color=str(spec["color"]),
                    points=points,
                    kind=char,
                )
            )
    return bricks
