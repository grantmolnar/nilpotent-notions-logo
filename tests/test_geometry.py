from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = REPO_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nilnot_logo.geometry import Point, distance, path_data


class GeometryTests(unittest.TestCase):
    def test_lerp_midpoint(self) -> None:
        self.assertEqual(Point(0, 0).lerp(Point(10, 20), 0.5), Point(5, 10))

    def test_distance(self) -> None:
        self.assertAlmostEqual(distance(Point(0, 0), Point(3, 4)), 5.0)

    def test_path_data_rejects_empty_sequence(self) -> None:
        with self.assertRaises(ValueError):
            path_data(())

    def test_path_data_uses_svg_move_and_line_commands(self) -> None:
        self.assertEqual(path_data((Point(1, 2), Point(3, 4))), "M 1.000 2.000 L 3.000 4.000")


if __name__ == "__main__":
    unittest.main()
