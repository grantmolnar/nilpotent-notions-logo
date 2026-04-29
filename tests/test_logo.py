from __future__ import annotations

import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = REPO_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nilnot_logo.concepts import DEFAULT_CONCEPT
from nilnot_logo.config import BrandConfig, Palette
from nilnot_logo.logo import fitted_wordmark_line, static_logo_svg


class LogoTests(unittest.TestCase):
    def test_static_logo_is_valid_xml_and_contains_wordmark(self) -> None:
        svg = static_logo_svg()
        ET.fromstring(svg)
        self.assertTrue(svg.startswith('<?xml version="1.0"'))
        self.assertIn("Nilpotent Notions LLC", svg)
        self.assertIn("nn-stroke", svg)
        self.assertIn("nn-underline", svg)

    def test_mark_only_excludes_wordmark(self) -> None:
        svg = static_logo_svg(mark_only=True)
        self.assertNotIn("Nilpotent Notions LLC", svg)
        self.assertIn("nn-zero", svg)
        self.assertIn("nn-underline", svg)

    def test_mono_preserves_anchor_dot_color(self) -> None:
        """In mono, strokes/wordmark/underline desaturate to foreground,
        but the terminal dot keeps its violet anchor color so the logo
        retains a single chromatic focal point.
        """
        svg = static_logo_svg(monochrome=True)
        self.assertIn("#D9D7EE", svg)              # foreground (mono strokes)
        self.assertIn(".nn-zero { fill: #7D72D6;", svg)  # anchor dot stays violet
        self.assertNotIn("#A89EFF", svg)           # accent color absent

    def test_config_changes_propagate_to_output(self) -> None:
        config = BrandConfig(palette=Palette(foreground="#FFFFFF", secondary="#7A55FF"), wordmark="TEST MARK")
        svg = static_logo_svg(config)
        self.assertIn("#FFFFFF", svg)
        self.assertIn("#7A55FF", svg)
        self.assertIn("TEST MARK", svg)

    def test_static_logo_is_deterministic(self) -> None:
        self.assertEqual(static_logo_svg(), static_logo_svg())

    def test_fitted_wordmark_natural_width_fits_within_lockup(self) -> None:
        """The wordmark's estimated natural width must fit within the lockup,
        so the rendered text never spills past the mark even though it's no
        longer forced to a fixed ``textLength``.
        """
        line = fitted_wordmark_line(BrandConfig(), DEFAULT_CONCEPT)
        self.assertLessEqual(line.text_length, DEFAULT_CONCEPT.lockup_width)
        self.assertGreater(line.text_length, 0.0)

    def test_static_logo_omits_textlength(self) -> None:
        """Wordmark must not be stretched to a fixed width; textLength would
        force browsers to distort glyph spacing to fill ``lockup_width``.
        """
        svg = static_logo_svg()
        self.assertNotIn("textLength", svg)
        self.assertNotIn("lengthAdjust", svg)

    def test_static_mark_terminal_dot_lives_at_top_of_second_n(self) -> None:
        """The terminal dot is the rightmost top-of-N vertex (775, 355) --
        the same point the splash's head-dot lands on. Static and
        animated logos agree by sharing this coordinate.
        """
        svg = static_logo_svg()
        self.assertIn('cx="775.000" cy="355.000"', svg)
        # Underline starts at x=430.
        self.assertIn('x1="430.000"', svg)
        # And ends at x=800 (symmetric about x=615, the NN center).
        self.assertIn('x2="800.000"', svg)
        # No leftover floating-dot column at x=850 anywhere.
        self.assertNotIn('850.000', svg)

    def test_default_logo_uses_distinct_underline_and_dot_colors(self) -> None:
        svg = static_logo_svg()
        self.assertIn('stroke: #A7A9B8;', svg)
        self.assertIn('.nn-zero { fill: #7D72D6; }', svg)


if __name__ == "__main__":
    unittest.main()
