"""Juega unos segundos de los 102 niveles con un piloto automático: ningún nivel debe dar error."""
import random

import pytest

from swarm.core.sim import Input, World, angle_to, ang_diff

DT = 1 / 60


def bot(w, rng):
    s = w.ship
    tgt = min(w.enemies + w.ezts + w.goodies, key=lambda e: (e.x - s.x) ** 2 + (e.y - s.y) ** 2, default=None)
    i = Input(fire=True, missile=rng.random() < 0.05, mine=rng.random() < 0.02)
    if tgt:
        d = ang_diff(s.angle, angle_to(s, tgt))
        i.left, i.right, i.thrust = d < -5, d > 5, abs(d) < 30
    return i


def test_todos_los_niveles(levels):
    for n, lv in levels.items():
        w = World(lv, seed=n)
        rng = random.Random(n)
        for _ in range(int(8 / DT)):
            w.update(DT, bot(w, rng))
            if w.state != "playing":
                break
        assert w.state in ("playing", "won", "lost")
