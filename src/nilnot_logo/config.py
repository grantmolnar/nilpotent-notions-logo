"""Configuration objects for the Nilpotent Notions identity generator."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Palette:
    """Color palette for one identity rendering."""

    background: str = "#0B0C16"
    foreground: str = "#D9D7EE"
    accent: str = "#A89EFF"
    secondary: str = "#7D72D6"
    underline: str = "#A7A9B8"
    muted: str = "#958DBB"

    def monochromatic(self) -> Palette:
        """Return a palette where every accent color collapses to ``foreground``.

        ``background`` is left alone -- monochrome renders still need a
        distinct canvas color.
        """
        fg = self.foreground
        return Palette(
            background=self.background,
            foreground=fg,
            accent=fg,
            secondary=fg,
            underline=fg,
            muted=fg,
        )


@dataclass(frozen=True)
class BrandConfig:
    """Design constants used by the static and animated renderers."""

    canvas_width: int = 1600
    canvas_height: int = 900
    palette: Palette = Palette()
    stroke_width: float = 36.0
    underline_stroke_width: float = 8.0
    wordmark: str = "Nilpotent Notions LLC"
    font_stack: str = "Inter, Avenir Next, Avenir, Helvetica, Arial, sans-serif"
    wordmark_max_size: float = 32.0
    wordmark_min_size: float = 16.0
    wordmark_letter_spacing: float = 0.4
    include_terminal_dot: bool = True
    terminal_dot_radius: float = 10.0
    signal_stroke_width: float = 6.0
    signal_dot_radius: float = 10.0
    # The dot moves at a fixed rightward (horizontal) speed -- a real
    # oscilloscope/EKG sweep advances the time axis uniformly regardless
    # of the signal's vertical excursion. Default ~90% of the previous
    # constant-arc-length speed of 967 u/s, picked to match the feel of
    # the current splash on its purely-horizontal opening segment while
    # being slightly less hurried.
    signal_horizontal_speed_units_per_second: float = 870.0
    # Each Δx ≈ 0 ("vertical") segment is allocated this much time. SVG
    # requires strictly-increasing keyTimes so this can't be zero, and
    # we want vertical strokes to render as a one-or-two-frame spike at
    # 60 fps rather than a teleport, so 0.005s ≈ 0.3 frame is the floor.
    signal_vertical_blip_seconds: float = 0.005
    # Cinematic beat between the trace finishing and the lockup beginning
    # to crystallize. The dot is parked at the top of the second N during
    # this window; the EKG glow remains visible.
    signal_pause_after_trace_seconds: float = 0.20
    signal_begin_seconds: float = 0.15

    @property
    def view_box(self) -> str:
        """Return the SVG viewBox corresponding to the configured canvas."""
        return f"0 0 {self.canvas_width} {self.canvas_height}"

    @property
    def accent_stroke_width(self) -> float:
        """Return the stroke width for accent NN strokes.

        It scales with ``stroke_width`` but has a small absolute floor so
        the accent stroke stays legible if the main stroke shrinks.
        """
        return max(self.stroke_width * 0.34, 8.0)


DEFAULT_CONFIG = BrandConfig()
DEFAULT_OUTPUT_DIR = Path("assets/generated")
