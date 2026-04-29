"""Logo concept geometry for the Nilpotent Notions identity.

Currently a single concept (``LATTICE_MUSE``) is supported. The
``LogoConcept`` dataclass remains as a structural seam should an
alternate concept ever be reintroduced, but the multi-concept
generation infrastructure has been removed: there is one logo, one
splash, one set of generated assets.
"""

from __future__ import annotations

from dataclasses import dataclass

from .geometry import Point, path_data


@dataclass(frozen=True)
class LogoConcept:
    """Geometry and metadata for the logo.

    The fields cluster into three layers:

    1. **Identity**: ``slug``, ``title``, ``description``.
    2. **Static mark geometry**: ``main_paths``, ``accent_paths``,
       ``terminal_dot``, ``guide_points``, ``node_points``,
       ``lattice_points``, ``zero_point``, ``underline_*``, and the
       wordmark lockup box (``lockup_left``, ``lockup_right``,
       ``lockup_center_x``, ``wordmark_top_y``).
    3. **Animation geometry**: ``signal_prefix_points`` and
       ``signal_mark_points`` (for the splash trace and the dot's
       motion path), ``signal_trace_points`` (a fallback when prefix
       and mark are not split).

    The static logo and the resolved splash are rendered from the same
    fields here, so they cannot drift apart.
    """

    slug: str
    title: str
    description: str
    main_paths: tuple[str, ...]
    accent_paths: tuple[str, ...]
    zero_point: Point
    lattice_points: tuple[Point, ...]
    guide_points: tuple[Point, ...]
    node_points: tuple[Point, ...] = ()
    lockup_left: float = 430.0
    lockup_right: float = 870.0
    lockup_center_x: float = 650.0
    wordmark_top_y: float = 705.0
    terminal_dot: Point | None = None
    signal_trace_points: tuple[Point, ...] = ()
    signal_prefix_points: tuple[Point, ...] = ()
    signal_mark_points: tuple[Point, ...] = ()
    underline_y: float | None = None
    underline_left: float | None = None
    underline_right: float | None = None

    @property
    def lockup_width(self) -> float:
        """Return the maximum intended wordmark width under the mark."""
        return self.lockup_right - self.lockup_left

    @property
    def has_underline(self) -> bool:
        """Return True if all three underline coordinates are configured."""
        return (
            self.underline_y is not None
            and self.underline_left is not None
            and self.underline_right is not None
        )


# --------------------------------------------------------------------------- #
# Lattice Muse geometry
# --------------------------------------------------------------------------- #
#
# The NN sawtooth: x in {455, 615, 775}, y in {355, 565}, alternating.
# Visual centerline x = 615, height = 210, vertical stroke center at y = 460.
#
# The terminal dot at (775, 355) is the rightmost top-of-N vertex. The
# moving head-dot in the splash lands here; the static dot persists at
# the same point so the static logo and the resolved splash agree.
#
# The underline runs at y = 610, symmetric about x = 615 (the NN's
# visual center): left = 430, right = 800. Extension past the NN is
# 25 units on both sides, matching the round stroke caps.

LATTICE_MUSE_MARK_POINTS = (
    Point(455, 565),
    Point(455, 355),
    Point(615, 565),
    Point(615, 355),
    Point(775, 565),
    Point(775, 355),
)
LATTICE_MUSE_PREFIX_POINTS = (
    Point(160, 610),
    Point(235, 610),
    Point(282, 594),
    Point(326, 624),
    Point(365, 600),
    Point(404, 618),
    Point(432, 598),
    Point(455, 565),
)
LATTICE_MUSE_TRACE_POINTS = LATTICE_MUSE_PREFIX_POINTS + LATTICE_MUSE_MARK_POINTS[1:]
LATTICE_MUSE_MAIN_PATH = path_data(LATTICE_MUSE_MARK_POINTS)
LATTICE_MUSE_LATTICE_POINTS = (
    Point(235, 610),
    Point(326, 624),
    Point(404, 618),
    Point(455, 565),
)
LATTICE_MUSE_TERMINAL_DOT = Point(775, 355)

LATTICE_MUSE = LogoConcept(
    slug="lattice-muse",
    title="Lattice Muse",
    description="A double-N sawtooth monogram that can read as an active signal trace.",
    main_paths=(LATTICE_MUSE_MAIN_PATH,),
    accent_paths=(),
    zero_point=LATTICE_MUSE_TERMINAL_DOT,
    lattice_points=LATTICE_MUSE_LATTICE_POINTS,
    guide_points=(),
    node_points=(),
    # The wordmark is centered on the NN strokes (x in [455, 775],
    # midpoint 615). Lockup width is 408 (= 819 - 411) to fit the
    # wordmark within the mark width with comfortable breathing room.
    lockup_left=411,
    lockup_right=819,
    lockup_center_x=615.0,
    wordmark_top_y=662,
    # The terminal dot lives at the head-dot's landing point, the top
    # of the second N -- not as a separate floating element to its
    # right. This keeps the static and animated lockups identical.
    terminal_dot=LATTICE_MUSE_TERMINAL_DOT,
    signal_trace_points=LATTICE_MUSE_TRACE_POINTS,
    signal_prefix_points=LATTICE_MUSE_PREFIX_POINTS,
    signal_mark_points=LATTICE_MUSE_MARK_POINTS,
    underline_y=610,
    underline_left=430,
    # The underline is symmetric about the NN's visual center (x=615),
    # extending 25 units past the leftmost and rightmost mark x.
    underline_right=800,
)


DEFAULT_CONCEPT = LATTICE_MUSE
