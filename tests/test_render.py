from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = REPO_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nilnot_logo.render import animated_splash_svg, static_logo_svg


class RenderTests(unittest.TestCase):
    def test_static_logo_is_svg_and_contains_wordmark(self) -> None:
        svg = static_logo_svg()
        self.assertTrue(svg.startswith('<?xml version="1.0"'))
        self.assertIn("<svg", svg)
        self.assertIn("Nilpotent Notions LLC", svg)
        self.assertIn("nn-stroke", svg)
        self.assertIn("nn-underline", svg)

    def test_mark_only_excludes_wordmark(self) -> None:
        svg = static_logo_svg(mark_only=True)
        self.assertNotIn("Nilpotent Notions LLC", svg)
        self.assertIn("nn-zero", svg)

    def test_animated_splash_contains_motion_and_axis(self) -> None:
        svg = animated_splash_svg()
        self.assertIn("animateMotion", svg)
        self.assertIn("signal-motion-path", svg)
        self.assertIn("axis-core", svg)
        self.assertIn("@keyframes drawMark", svg)

    def test_mono_preserves_anchor_dot_color(self) -> None:
        svg = static_logo_svg(monochrome=True)
        self.assertIn("#D9D7EE", svg)
        self.assertIn(".nn-zero { fill: #7D72D6;", svg)
        self.assertNotIn("#A89EFF", svg)


if __name__ == "__main__":
    unittest.main()
