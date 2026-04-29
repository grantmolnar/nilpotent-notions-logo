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
from nilnot_logo.concepts import DEFAULT_CONCEPT, LATTICE_MUSE
from nilnot_logo.logo import static_logo_svg


class ConceptTests(unittest.TestCase):
    def test_default_concept_is_lattice_muse(self) -> None:
        self.assertIs(DEFAULT_CONCEPT, LATTICE_MUSE)

    def test_concept_renders_valid_static_and_animated_svg(self) -> None:
        ET.fromstring(static_logo_svg())
        ET.fromstring(animated_splash_svg())
        self.assertIn(LATTICE_MUSE.title, static_logo_svg())

    def test_lockup_geometry_centers_wordmark_on_nn(self) -> None:
        """The wordmark lockup is centered on the NN strokes' midpoint
        (x=615), not on the NN+terminal-dot complex.
        """
        c = LATTICE_MUSE
        self.assertEqual(c.lockup_center_x, 615.0)
        self.assertEqual(c.lockup_left + c.lockup_right, 2 * c.lockup_center_x)

    def test_underline_is_symmetric_about_nn_center(self) -> None:
        """The underline spans symmetrically around x=615 (NN center)."""
        c = LATTICE_MUSE
        self.assertEqual((c.underline_left + c.underline_right) / 2, c.lockup_center_x)

    def test_terminal_dot_lives_at_top_of_second_n(self) -> None:
        """The terminal dot is the head-dot's landing point: top of the
        second N at (775, 355). Static and animated logos must agree.
        """
        c = LATTICE_MUSE
        self.assertEqual((c.terminal_dot.x, c.terminal_dot.y), (775.0, 355.0))

    def test_static_and_splash_lockup_render_identical_dot_and_nn(self) -> None:
        """Anti-drift check: the static logo's NN-stroke path and the
        splash's resolved-state NN-stroke path must be byte-identical,
        and so must the terminal-dot circle. Both come from the same
        ``render_mark_children``; if anyone refactors it asymmetrically,
        this test catches the drift.
        """
        static = static_logo_svg()
        splash = animated_splash_svg()

        # The NN path from static_logo_svg.
        nn_path_re = r'<path d="([^"]*)" class="nn-stroke" />'
        static_paths = re.findall(nn_path_re, static)
        splash_paths = re.findall(nn_path_re, splash)
        self.assertTrue(static_paths, "static logo missing nn-stroke path")
        self.assertTrue(splash_paths, "splash missing nn-stroke path inside .final-lockup")
        self.assertEqual(static_paths, splash_paths)

        # The terminal dot.
        dot_re = r'<circle cx="775\.000" cy="355\.000" r="10\.000" fill="#7D72D6" class="nn-zero" />'
        self.assertRegex(static, dot_re)
        self.assertRegex(splash, dot_re)


if __name__ == "__main__":
    unittest.main()
