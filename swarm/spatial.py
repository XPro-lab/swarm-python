"""Rejilla espacial para colisiones en un mundo que da la vuelta (toroidal).

En vez de comparar cada disparo con cada enemigo (O(n·m)), cada objeto se
guarda en la celda que ocupa y solo se comparan los objetos de las celdas
vecinas.
"""
from __future__ import annotations

import math
from collections import defaultdict


class SpatialHash:
    def __init__(self, width: float, height: float, cell: float = 128):
        self.w, self.h, self.cell = width, height, cell
        self.cols = max(1, int(width // cell))
        self.rows = max(1, int(height // cell))
        self.cells: dict[tuple[int, int], list] = defaultdict(list)

    def clear(self):
        self.cells.clear()

    def _cell(self, x, y):
        return int(x // self.cell) % self.cols, int(y // self.cell) % self.rows

    def insert(self, obj):
        self.cells[self._cell(obj.x, obj.y)].append(obj)

    def build(self, objs):
        self.clear()
        for o in objs:
            self.insert(o)
        return self

    def query(self, x, y, radius):
        """Objetos de las celdas que tocan el círculo (x, y, radius). Puede incluir falsos positivos."""
        cx, cy = self._cell(x, y)
        n = int(math.ceil(radius / self.cell))
        seen = set()
        for dx in range(-n, n + 1):
            for dy in range(-n, n + 1):
                key = ((cx + dx) % self.cols, (cy + dy) % self.rows)
                if key in seen:
                    continue
                seen.add(key)
                yield from self.cells.get(key, ())
