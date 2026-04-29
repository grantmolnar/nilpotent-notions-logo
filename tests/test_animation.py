from __future__ import annotations

import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = REPO_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nilnot_logo.animation import animated_splash_svg


class AnimationTests(unittest.TestCase):
    def test_splash_is_valid_xml(self) -> None:
        ET.fromstring(animated_splash_svg())

    def test_splash_contains_motion_axis_and_no_grid(self) -> None:
        svg = animated_splash_svg()
        self.assertIn("animateMotion", svg)
        self.assertIn("signal-motion-path", svg)
        self.assertIn("axis-core", svg)
        self.assertIn("@keyframes drawMark", svg)
        self.assertNotIn('class="grid"', svg)

    def test_splash_uses_transient_head_dot(self) -> None:
        svg = animated_splash_svg()
        # The dot fades in quickly, holds visible until it parks at the
        # top of the second N, then fades out while the static lockup
        # cross-fades in. keyTimes are computed from motion+fade
        # durations rather than hardcoded.
        self.assertIn('values="0;1;1;0"', svg)
        match = re.search(r'keyTimes="0;([\d.]+);([\d.]+);1"', svg)
        self.assertIsNotNone(match, "expected dynamically-computed keyTimes")
        fade_in_t, visible_until_t = float(match.group(1)), float(match.group(2))
        # Fade-in is fast (a few percent of the opacity tween).
        self.assertLess(fade_in_t, 0.10)
        # Dot is visible for the majority of its opacity tween. The opacity
        # tween now spans motion + pause + fade, where the cinematic pause
        # holds the dot solidly visible at the landing point before the
        # cross-fade begins. visible_until_t is approximately
        # (motion + pause) / (motion + pause + fade), so for
        # motion ≈ 0.72, pause = 0.20, fade = 0.55 the value is ~0.63.
        self.assertGreater(visible_until_t, 0.55)
        # And of course the keyTimes are monotonic.
        self.assertLess(fade_in_t, visible_until_t)

    def test_splash_contains_no_javascript(self) -> None:
        svg = animated_splash_svg().lower()
        self.assertNotIn("<script", svg)
        self.assertNotIn("javascript:", svg)

    def test_splash_is_deterministic(self) -> None:
        self.assertEqual(animated_splash_svg(), animated_splash_svg())

    def test_splash_uses_brand_palette_markers(self) -> None:
        svg = animated_splash_svg()
        # Head-dot radius and key brand-palette markers.
        self.assertIn('r="10.00"', svg)
        self.assertIn('stroke: #A7A9B8;', svg)
        self.assertIn('fill: #7D72D6;', svg)

    def test_visible_mark_trace_ends_at_nn_not_terminal_dot(self) -> None:
        """The visible NN trace should end at the last NN vertex (775, 355),
        not extend through to the terminal dot at (850, 355).
        """
        svg = animated_splash_svg()
        match = re.search(r'<path d="([^"]*)" class="signal-mark-trace" />', svg)
        self.assertIsNotNone(match, "signal-mark-trace path not found")
        mark_d = match.group(1)
        self.assertTrue(mark_d.rstrip().endswith("L 775.000 355.000"))
        self.assertNotIn("850.000", mark_d)

    def test_motion_path_ends_at_top_of_second_n(self) -> None:
        """The dot motion path should end at the last NN vertex (775, 355),
        the top of the second N. The dot parks there and cross-fades out
        with the lockup -- it does NOT continue to the floating terminal
        dot's column at x=850.
        """
        svg = animated_splash_svg()
        match = re.search(
            r'<path id="signal-motion-path" d="([^"]*)"', svg,
        )
        self.assertIsNotNone(match, "signal-motion-path not found")
        motion_d = match.group(1)
        self.assertTrue(motion_d.rstrip().endswith("L 775.000 355.000"))
        # No coordinates from the (now-omitted) terminal-dot column.
        self.assertNotIn("850.000", motion_d)

    def test_splash_includes_terminal_dot_at_top_of_second_n(self) -> None:
        """The splash's resolved lockup contains a terminal dot at the
        head-dot's landing point (775, 355), the top of the second N.
        The moving violet head-dot dissolves INTO this static dot.
        Static logo and splash agree on this dot's position by sharing
        ``render_mark_children``.
        """
        svg = animated_splash_svg()
        self.assertIn('cx="775.000" cy="355.000"', svg)
        # And there's no leftover floating-dot column at x=850.
        self.assertNotIn('cx="850.000"', svg)

    def test_splash_axis_extends_symmetrically_around_nn_center(self) -> None:
        """The axis-core spans [430, 800] -- symmetric about the NN's
        visual center at x=615. The static underline must agree.
        """
        svg = animated_splash_svg()
        match = re.search(
            r'<line[^>]*class="axis-core"[^>]*x1="([\d.]+)"[^>]*x2="([\d.]+)"',
            svg,
        )
        if match is None:
            match = re.search(
                r'<line[^>]*x1="([\d.]+)"[^>]*x2="([\d.]+)"[^>]*class="axis-core"',
                svg,
            )
        self.assertIsNotNone(match, "axis-core line not found")
        x1, x2 = float(match.group(1)), float(match.group(2))
        self.assertAlmostEqual(x1, 430.0, places=2)
        self.assertAlmostEqual(x2, 800.0, places=2)
        self.assertAlmostEqual((x1 + x2) / 2, 615.0, places=2)

    def test_trace_dasharray_matches_path_length(self) -> None:
        """Dasharray must equal polyline length so the trace draw rate
        equals the dot motion rate. A mismatch (the previous 1.05x
        margin) made the dot drift visibly ahead of or behind the trace
        depending on browser sub-frame scheduling.
        """
        svg = animated_splash_svg()
        # Mark polyline: 3 vertical segments of 210 + 2 diagonals of
        # sqrt(160^2 + 210^2) each. Total = 3*210 + 2*264.0076... = ~1158.02
        expected_mark_len = 3 * 210.0 + 2 * (160.0**2 + 210.0**2) ** 0.5
        match = re.search(
            r'\.signal-mark-glow,\s*\.signal-mark-trace\s*\{[^}]*stroke-dasharray:\s*([\d.]+);',
            svg,
        )
        self.assertIsNotNone(match, "mark dasharray not found")
        self.assertAlmostEqual(float(match.group(1)), expected_mark_len, places=1)


if __name__ == "__main__":
    unittest.main()
