"""Render the animated splash SVG to a PNG frame sequence.

Uses Playwright + headless Chromium to step the SVG's internal animation
clock (via ``setCurrentTime`` + ``pauseAnimations``) and screenshot each
frame deterministically. The total duration defaults to the synthesized
audio's duration (``settled_at`` from :mod:`nilnot_logo.animation`,
plus ``LINGER_SECONDS`` from ``scripts/synth_splash_audio.py``) so the
rendered frame sequence and the audio always have matching length.

Usage::

    python scripts/render_splash_frames.py
    python scripts/render_splash_frames.py --fps 30 --width 1920 --height 1080
    python scripts/render_splash_frames.py --duration 4.0 \\
        --svg assets/generated/splash_animated.svg \\
        --output-dir assets/generated/frames

Requirements (optional, not part of the core package)::

    pip install playwright
    playwright install chromium
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
SCRIPTS_DIR = REPO_ROOT / "scripts"


def _default_duration_seconds() -> float:
    """Return the audio's total duration (settled_at + LINGER_SECONDS).

    Imports lazily so the script's ``--help`` works even without the
    package being importable, and so that a user passing an explicit
    ``--duration`` doesn't pay the import cost.
    """
    sys.path.insert(0, str(SRC_DIR))
    sys.path.insert(0, str(SCRIPTS_DIR))
    from nilnot_logo.animation import _signal_paths, _signal_timing
    from nilnot_logo.concepts import DEFAULT_CONCEPT
    from nilnot_logo.config import DEFAULT_CONFIG
    from synth_splash_audio import LINGER_SECONDS  # type: ignore[import-not-found]

    paths = _signal_paths(DEFAULT_CONCEPT)
    timing = _signal_timing(DEFAULT_CONFIG, paths)
    return timing.settled_at + LINGER_SECONDS


_HTML_TEMPLATE = """<!doctype html><html><head>
<style>
html, body {{ margin: 0; padding: 0; background: #0B0C16; }}
#root svg {{ width: {width}px; height: auto; display: block; }}
</style>
</head>
<body>
<div id="root">{svg}</div>
<script>
function freezeAt(t) {{
  const svg = document.querySelector('svg');
  // SMIL clock (animateMotion, axis reveal, etc.).
  svg.pauseAnimations();
  svg.setCurrentTime(t);
  // CSS Web Animations API (stroke-dashoffset draws, opacity fades).
  for (const el of svg.querySelectorAll('*')) {{
    for (const anim of el.getAnimations()) {{
      anim.pause();
      anim.currentTime = t * 1000;
    }}
  }}
}}
</script>
</body>
</html>
"""


def render_frames(
    svg_path: Path,
    output_dir: Path,
    fps: int,
    duration: float,
    width: int,
    height: int,
) -> int:
    """Render ``svg_path`` to ``output_dir/frame_NNNN.png`` at ``fps``.

    Removes any existing ``frame_*.png`` files in the output directory
    first so partial prior runs don't contaminate the sequence.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:  # pragma: no cover -- import-time guard
        raise SystemExit(
            "playwright is required for frame rendering.\n"
            "Install with:\n"
            "    pip install playwright\n"
            "    playwright install chromium"
        ) from exc

    svg = svg_path.read_text()
    output_dir.mkdir(parents=True, exist_ok=True)
    for f in output_dir.glob("frame_*.png"):
        f.unlink()

    html_path = output_dir / ".render.html"
    html_path.write_text(_HTML_TEMPLATE.format(width=width, svg=svg))

    n_frames = int(duration * fps)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height})
        page.goto(html_path.resolve().as_uri())
        page.wait_for_selector("svg", state="attached")
        for i in range(n_frames):
            t = i / fps
            page.evaluate(f"freezeAt({t})")
            # Brief settle so the engine commits the new clock position
            # before the screenshot captures it. 8 ms is empirically
            # enough on this machine without being slow.
            page.wait_for_timeout(8)
            page.screenshot(
                path=str(output_dir / f"frame_{i:04d}.png"),
                clip={"x": 0, "y": 0, "width": width, "height": height},
            )
        browser.close()

    html_path.unlink()
    return n_frames


def main() -> None:
    default_svg = REPO_ROOT / "assets" / "generated" / "splash_animated.svg"
    default_out = REPO_ROOT / "assets" / "generated" / "frames"

    parser = argparse.ArgumentParser(
        description="Render the splash SVG to a PNG frame sequence."
    )
    parser.add_argument("--svg", type=Path, default=default_svg,
                        help=f"input SVG (default: {default_svg.relative_to(REPO_ROOT)})")
    parser.add_argument("--output-dir", type=Path, default=default_out,
                        help=f"frame output directory (default: {default_out.relative_to(REPO_ROOT)})")
    parser.add_argument("--fps", type=int, default=60,
                        help="frames per second (default: 60)")
    parser.add_argument("--duration", type=float, default=None,
                        help="seconds to render (default: matches synthesized audio)")
    parser.add_argument("--width", type=int, default=1280, help="frame width in px (default: 1280)")
    parser.add_argument("--height", type=int, default=720, help="frame height in px (default: 720)")
    args = parser.parse_args()

    duration = args.duration if args.duration is not None else _default_duration_seconds()
    n = render_frames(
        args.svg, args.output_dir, args.fps, duration, args.width, args.height,
    )
    print(
        f"rendered {n} frames at {args.fps} fps ({duration:.3f}s) "
        f"-> {args.output_dir}"
    )


if __name__ == "__main__":
    main()
