"""Small geometry helpers for SVG construction."""

from __future__ import annotations

from dataclasses import dataclass
from math import hypot


@dataclass(frozen=True)
class Point:
    """A 2D point in SVG user coordinates."""

    x: float
    y: float

    def lerp(self, other: Point, t: float) -> Point:
        """Linearly interpolate from this point to ``other``.

        Values of ``t`` outside ``[0, 1]`` extrapolate.
        """
        return Point(self.x + (other.x - self.x) * t, self.y + (other.y - self.y) * t)

    def translate(self, dx: float, dy: float) -> Point:
        """Return this point translated by ``dx`` and ``dy``."""
        return Point(self.x + dx, self.y + dy)


def distance(a: Point, b: Point) -> float:
    """Return Euclidean distance between two points."""
    return hypot(a.x - b.x, a.y - b.y)


def path_data(points: tuple[Point, ...]) -> str:
    """Return SVG path data joining ``points`` by straight line segments."""
    if not points:
        raise ValueError("path_data requires at least one point")
    head, *tail = points
    pieces = [f"M {head.x:.3f} {head.y:.3f}"]
    pieces.extend(f"L {point.x:.3f} {point.y:.3f}" for point in tail)
    return " ".join(pieces)
