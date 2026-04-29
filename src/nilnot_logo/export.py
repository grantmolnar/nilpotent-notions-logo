"""Optional export helpers for raster/video workflows.

The core repo does not depend on CairoSVG, Pillow, or FFmpeg. These helpers make
that policy explicit while giving a narrow future seam for PNG/video export.
"""

from __future__ import annotations

from pathlib import Path


def export_svg_to_png(svg_path: Path, png_path: Path) -> None:
    """Export an SVG to PNG using CairoSVG if it is installed.

    Raises:
        RuntimeError: If CairoSVG is not installed.
    """
    try:
        import cairosvg  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover - depends on optional package state
        raise RuntimeError("PNG export requires the optional 'export' dependencies") from exc

    cairosvg.svg2png(url=str(svg_path), write_to=str(png_path))
