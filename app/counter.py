"""Centroid-based crossing counter with hysteresis to prevent jitter counts."""


class LineCounter:
    def __init__(self, dead_band=12):
        self.dead_band = dead_band
        self.sides = {}
        self.total = 0
        self.positive = 0
        self.negative = 0

    def reset(self):
        self.sides.clear()
        self.total = self.positive = self.negative = 0

    def update(self, track_id, coordinate, line):
        delta = coordinate - line
        side = 1 if delta > self.dead_band else (-1 if delta < -self.dead_band else 0)
        if side == 0:
            return None
        previous = self.sides.get(track_id)
        self.sides[track_id] = side
        if previous is None or previous == side:
            return None
        self.total += 1
        if side > previous:
            self.positive += 1
            return "positive"
        self.negative += 1
        return "negative"
