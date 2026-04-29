from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = REPO_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nilnot_logo.build import build_assets, variant_names
from nilnot_logo.cli import main


class BuildAndCliTests(unittest.TestCase):
    def test_variant_names_are_stable(self) -> None:
        self.assertEqual(
            variant_names(),
            ("primary", "mono", "mark-only", "splash", "preview"),
        )

    def test_build_selected_variant(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            written = build_assets(output_dir, variants=("mark-only",))
            self.assertEqual(written, (output_dir / "mark_only.svg",))
            self.assertTrue((output_dir / "mark_only.svg").exists())
            self.assertFalse((output_dir / "logo_primary.svg").exists())

    def test_build_default_writes_all_variants(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            written = build_assets(output_dir)
            expected = {
                output_dir / "logo_primary.svg",
                output_dir / "logo_mono.svg",
                output_dir / "mark_only.svg",
                output_dir / "splash_animated.svg",
                output_dir / "preview.html",
            }
            self.assertEqual(set(written), expected)
            for path in expected:
                self.assertTrue(path.exists())

    def test_build_default_writes_no_prefixed_files(self) -> None:
        """Single-concept builds should never produce prefixed filenames
        like ``lattice_muse_*`` or ``vanishing_operator_*``.
        """
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            build_assets(output_dir)
            for path in output_dir.iterdir():
                self.assertFalse(
                    path.name.startswith("lattice_muse_"),
                    f"unexpected prefixed file: {path.name}",
                )
                self.assertFalse(
                    path.name.startswith("vanishing_operator_"),
                    f"unexpected prefixed file: {path.name}",
                )
                self.assertFalse(
                    path.name.startswith("null_glyph_"),
                    f"unexpected prefixed file: {path.name}",
                )

    def test_build_rejects_unknown_variant(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                build_assets(Path(tmp), variants=("unknown",))

    def test_cli_build_writes_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            exit_code = main(["build", "--output-dir", tmp, "--variant", "preview"])
            self.assertEqual(exit_code, 0)
            self.assertTrue((Path(tmp) / "preview.html").exists())

    def test_cli_default_builds_all(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            exit_code = main(["build", "--output-dir", tmp, "--all"])
            self.assertEqual(exit_code, 0)
            for filename in (
                "logo_primary.svg",
                "logo_mono.svg",
                "mark_only.svg",
                "splash_animated.svg",
                "preview.html",
            ):
                self.assertTrue((Path(tmp) / filename).exists(), f"missing {filename}")


if __name__ == "__main__":
    unittest.main()
