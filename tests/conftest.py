import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ASSETS = os.path.join(ROOT, "assets")


@pytest.fixture(scope="session")
def levels():
    from swarm.core.level import load_all
    return {l.number: l for l in load_all(os.path.join(ASSETS, "Levels"))}


@pytest.fixture
def make_world(levels):
    from swarm.core.sim import World

    def _make(number=1, seed=1, **kw):
        return World(levels[number], seed=seed, **kw)
    return _make
