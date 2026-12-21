from swarm.core.spatial import SpatialHash


class P:
    def __init__(self, x, y):
        self.x, self.y = x, y


def test_encuentra_vecinos():
    g = SpatialHash(1000, 1000, 100).build([P(50, 50), P(500, 500)])
    near = list(g.query(60, 60, 50))
    assert len(near) == 1 and near[0].x == 50


def test_cruza_el_borde_del_mundo():
    a = P(995, 995)
    g = SpatialHash(1000, 1000, 100).build([a])
    assert a in list(g.query(5, 5, 30))
