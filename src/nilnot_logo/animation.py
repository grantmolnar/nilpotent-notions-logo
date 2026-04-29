"""Signal-trace splash animation for Nilpotent Notions.

The splash treats the NN monogram as a live oscilloscope-style signal:

    1. an axis line reveals; a glowing head-dot draws the prefix wave
       along the axis;
    2. the head-dot rounds the corner and scribes the NN sawtooth at
       exactly the speed at which the trace draws -- they share one
       duration and matching path lengths, so the dot stays glued to
       the leading edge of the trace from start to finish;
    3. the head-dot parks at the top of the second N and cross-fades
       out over the same window in which the static NN strokes
       cross-fade in -- visually the violet dot dissolves into the
       silver second N -- and the wordmark fades in below.

The module is structured top-down. The public entry point is
``animated_splash_svg``; everything else is a private helper that
operates at one level of abstraction:

* ``SignalPaths`` and ``_signal_paths`` derive geometry from a concept;
* ``SignalTiming`` and ``_signal_timing`` derive timings from geometry;
* the ``_*_element(s)`` helpers each emit one purpose-specific group of
  SVG nodes;
* the ``_*_styles`` helpers each emit one purpose-specific CSS block.
"""

from __future__ import annotations

from dataclasses import dataclass

from .concepts import DEFAULT_CONCEPT, LogoConcept
from .config import BrandConfig, DEFAULT_CONFIG
from .geometry import Point, distance, path_data
from .logo import (
    render_mark_children,
    render_wordmark_children,
    segment,
    static_styles,
)
from .svg import element, group, svg_document


# --------------------------------------------------------------------------- #
# Geometry
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class SignalPaths:
    """Point sequences for the trace and the moving-dot motion.

    ``prefix`` is the EKG-style approach trace; ``mark`` is the NN sawtooth
    that the trace resolves into. ``motion`` is the (invisible) path the
    moving head-dot follows. By construction ``motion`` equals the visible
    ``prefix + mark`` polyline -- the dot doesn't travel past the mark, so
    it lands at the *top of the second N* and fades there rather than
    rolling out to a separate floating terminal dot.
    """

    prefix: tuple[Point, ...]
    mark: tuple[Point, ...]
    motion: tuple[Point, ...]


def _polyline_length(points: tuple[Point, ...]) -> float:
    """Return the total Euclidean length of a polyline."""
    if len(points) < 2:
        return 0.0
    return sum(distance(points[i], points[i + 1]) for i in range(len(points) - 1))


def _horizontal_paced_segments(
    points: tuple[Point, ...],
    horizontal_speed: float,
    vertical_blip_seconds: float,
) -> tuple[list[float], list[float], float]:
    """Compute per-vertex (cumulative time, cumulative arc-length, total
    duration) for constant-horizontal-speed pacing of a left-to-right
    polyline.

    Used both by the dot's ``animateMotion`` (the combined motion path)
    and by the trace draw (prefix and mark separately) so the two
    animations stay in lockstep frame-by-frame.

    Pacing rule: a non-vertical segment (Δx > 0.5 device units) takes
    time = Δx / horizontal_speed -- so the dot's rightward velocity is
    exactly ``horizontal_speed`` throughout. A "vertical" segment
    (Δx ≈ 0) takes a fixed ``vertical_blip_seconds``: SVG requires
    strictly-increasing keyTimes so this can't be zero, and rendering
    the vertical as a one-or-two-frame oscilloscope spike rather than
    a teleport is actually the right cinema interpretation -- a real
    EKG draws an instantaneous voltage change as a near-vertical line
    in essentially one frame.

    The 0.5-unit threshold tolerates floating-point drift in the
    polyline coordinates without misclassifying a near-vertical
    segment as a sloped one.
    """
    n = len(points)
    if n < 2:
        return [0.0], [0.0], 0.0

    cum_t = [0.0]
    cum_s = [0.0]
    for i in range(n - 1):
        dx = points[i + 1].x - points[i].x
        ds = distance(points[i], points[i + 1])
        seg_t = (dx / horizontal_speed) if dx > 0.5 else vertical_blip_seconds
        cum_t.append(cum_t[-1] + seg_t)
        cum_s.append(cum_s[-1] + ds)
    return cum_t, cum_s, cum_t[-1]


def _signal_paths(concept: LogoConcept) -> SignalPaths:
    """Resolve a concept's prefix, mark, and dot-motion geometry."""
    prefix = concept.signal_prefix_points
    mark = concept.signal_mark_points
    if not (prefix and mark):
        # Concepts without an explicit prefix/mark split treat the whole
        # trace as the mark. Fall back to the configured trace points,
        # then to lattice + zero, so every concept renders something.
        prefix = ()
        mark = concept.signal_trace_points or (*concept.lattice_points, concept.zero_point)

    visible_trace = prefix + mark[1:] if prefix else mark
    return SignalPaths(prefix=prefix, mark=mark, motion=visible_trace)


# --------------------------------------------------------------------------- #
# Timing
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class SignalTiming:
    """Pre-computed splash timings, in seconds (and dasharray lengths).

    The timeline now has four beats:

    1. ``begin`` to ``trace_end``: the trace draws (prefix then mark) at a
       constant horizontal speed -- non-vertical segments are paced by
       Δx, "vertical" segments take a small fixed ``vertical_blip``.
       The dot's ``animateMotion`` and the prefix/mark stroke-dashoffset
       keyframes share the same per-vertex timing so they stay in
       lockstep frame-by-frame regardless of segment slope.
    2. ``trace_end`` to ``lockup_resolve_begin``: a cinematic pause of
       ``pause_duration`` seconds. The dot is parked at the top of the
       second N; the EKG glow remains visible.
    3. ``lockup_resolve_begin`` to ``settled_at``: the trace cross-fades
       out while the static lockup and the wordmark cross-fade in
       (one event, three components, all using ``fade_duration``).
    """

    begin: float
    prefix_duration: float
    mark_duration: float
    motion_duration: float       # Always equals prefix_duration + mark_duration.
    mark_begin: float
    trace_end: float             # Dot has landed; trace is fully drawn.
    prefix_fade_begin: float
    lockup_resolve_begin: float  # = trace_end + pause_duration.
    fade_duration: float         # Dot fadeout AND lockup resolve duration.
    pause_duration: float        # Beat between trace_end and lockup_resolve_begin.
    settled_at: float            # = lockup_resolve_begin + fade_duration.
    wordmark_begin: float
    prefix_dash: float
    mark_dash: float
    dot_fade_in_seconds: float   # Brief opacity ramp at the start of motion.
    # Pre-formatted SMIL strings for the dot's animateMotion: per-vertex
    # normalized keyTimes and matching keyPoints (arc-length fractions
    # along the combined motion path), so the dot's rightward velocity
    # is constant and verticals render as oscilloscope-style spikes.
    motion_key_times: str
    motion_key_points: str
    # Per-vertex (percent-of-duration, stroke-dashoffset) pairs for the
    # multi-stop drawPrefix/drawMark @keyframes. Within each polyline
    # segment x and arc-length are both linear in segment fraction, so
    # CSS linear interpolation between consecutive stops is exactly
    # right -- no easing artifacts on diagonals or verticals.
    prefix_draw_stops: tuple[tuple[float, float], ...]
    mark_draw_stops: tuple[tuple[float, float], ...]


def _signal_timing(config: BrandConfig, paths: SignalPaths) -> SignalTiming:
    """Pace the animation at constant horizontal speed.

    Time advances horizontally at ``signal_horizontal_speed_units_per_second``
    -- like a real oscilloscope sweep -- which means non-vertical segments
    take Δx / h_speed and "vertical" (Δx ≈ 0) segments take a small fixed
    ``signal_vertical_blip_seconds`` and render as a single-frame
    oscilloscope-style spike.

    The dot's ``animateMotion`` and the prefix/mark stroke-dashoffset
    keyframes are all derived from the same per-vertex (cum_t, cum_s)
    schedule produced by :func:`_horizontal_paced_segments`, so the
    head-dot stays glued to the leading edge of the trace frame-by-frame
    even though the segments have wildly different slopes.
    """
    h_speed = config.signal_horizontal_speed_units_per_second
    v_blip = config.signal_vertical_blip_seconds

    # Per-vertex schedules for the trace draw on each path.
    if paths.prefix:
        prefix_cum_t, prefix_cum_s, prefix_duration = _horizontal_paced_segments(
            paths.prefix, h_speed, v_blip,
        )
    else:
        prefix_cum_t, prefix_cum_s, prefix_duration = [0.0], [0.0], 0.0

    mark_cum_t, mark_cum_s, mark_duration = _horizontal_paced_segments(
        paths.mark, h_speed, v_blip,
    )

    # Per-vertex schedule for the dot's combined motion path. Computed
    # independently (rather than concatenating prefix and mark schedules)
    # so it stays robust to any future tweaks to the ``paths.motion``
    # definition; with the current ``prefix + mark[1:]`` layout the two
    # are equivalent up to the shared boundary vertex.
    motion_cum_t, motion_cum_s, motion_duration = _horizontal_paced_segments(
        paths.motion, h_speed, v_blip,
    )
    motion_duration = max(motion_duration, 1e-3)

    begin = config.signal_begin_seconds
    mark_begin = begin + prefix_duration
    trace_end = begin + motion_duration

    # Cinematic pause: a beat between trace_end and the lockup beginning
    # to crystallize. The dot is parked at the top of the second N during
    # this window; the EKG glow remains visible. The pause also extends
    # the dot's opacity tween so it stays solidly visible for the eye to
    # register the completed signal trace.
    pause_duration = config.signal_pause_after_trace_seconds

    # Cross-fade: as the dot fades out, the static lockup fades in. Both
    # finish together, so the violet head-dot at (775, 355) visually
    # "becomes" the silver second N. The wordmark fades in concurrently
    # with the cross-fade -- starts at lockup_resolve_begin, ends at
    # settled_at, using the same ease-out curve as the lockup. The whole
    # "settling into form" reads as a single motion rather than two
    # sequential events.
    fade_duration = 0.55
    lockup_resolve_begin = trace_end + pause_duration
    settled_at = lockup_resolve_begin + fade_duration

    # Prefix EKG, mark trace, and wordmark all kick off at the same
    # moment -- the cross-fade's leading edge -- so the trace's
    # departure and the lockup's arrival are one event.
    prefix_fade_begin = lockup_resolve_begin
    wordmark_begin = lockup_resolve_begin

    # Dasharrays exactly equal polyline lengths so the dashoffset values
    # we compute below match the dasharray modulus used by the renderer.
    prefix_length = _polyline_length(paths.prefix)
    mark_length = _polyline_length(paths.mark)
    prefix_dash = max(prefix_length, 1.0)
    mark_dash = max(mark_length, 1.0)

    # Multi-stop @keyframes data: at fraction t_i of the duration, the
    # stroke-dashoffset is dash - cum_s_i (the arc length already drawn).
    # CSS linear interpolation between consecutive stops is exactly right
    # here -- within one polyline segment, both x and arc-length are
    # linear in segment fraction, so dashoffset is linear in t.
    def _draw_stops(
        cum_t: list[float], cum_s: list[float], duration: float, dash: float,
    ) -> tuple[tuple[float, float], ...]:
        if duration <= 0 or len(cum_t) < 2:
            return ((0.0, dash), (100.0, 0.0))
        arc = cum_s[-1] if cum_s[-1] > 0 else 1.0
        return tuple(
            (
                100.0 * t / duration,
                dash * (1.0 - s / arc),
            )
            for t, s in zip(cum_t, cum_s)
        )

    prefix_draw_stops = _draw_stops(
        prefix_cum_t, prefix_cum_s, prefix_duration, prefix_dash,
    )
    mark_draw_stops = _draw_stops(
        mark_cum_t, mark_cum_s, mark_duration, mark_dash,
    )

    # animateMotion keyTimes/keyPoints -- normalized to [0, 1] over the
    # combined motion duration and total arc length, joined with ";".
    motion_arc = motion_cum_s[-1] if motion_cum_s[-1] > 0 else 1.0
    motion_key_times = ";".join(
        f"{t / motion_duration:.4f}" for t in motion_cum_t
    )
    motion_key_points = ";".join(
        f"{s / motion_arc:.4f}" for s in motion_cum_s
    )

    return SignalTiming(
        begin=begin,
        prefix_duration=prefix_duration,
        mark_duration=mark_duration,
        motion_duration=motion_duration,
        mark_begin=mark_begin,
        trace_end=trace_end,
        prefix_fade_begin=prefix_fade_begin,
        lockup_resolve_begin=lockup_resolve_begin,
        fade_duration=fade_duration,
        pause_duration=pause_duration,
        settled_at=settled_at,
        wordmark_begin=wordmark_begin,
        prefix_dash=prefix_dash,
        mark_dash=mark_dash,
        dot_fade_in_seconds=0.06,
        motion_key_times=motion_key_times,
        motion_key_points=motion_key_points,
        prefix_draw_stops=prefix_draw_stops,
        mark_draw_stops=mark_draw_stops,
    )


# --------------------------------------------------------------------------- #
# SVG element builders -- each emits one purpose-specific group of nodes.
# --------------------------------------------------------------------------- #


def _background_rect(config: BrandConfig) -> str:
    """Return the full-canvas background rectangle."""
    return element(
        "rect",
        x="0",
        y="0",
        width=str(config.canvas_width),
        height=str(config.canvas_height),
        class_="bg",
    )


def _axis_lines(concept: LogoConcept, paths: SignalPaths) -> list[str]:
    """Return the prefix-axis and core-axis line elements (or empty).

    The core axis spans ``[underline_left, underline_right]`` -- the
    same range as the static logo's underline. The splash's axis IS
    the underline at the same width and color; rendering it as
    ``axis-core`` rather than ``nn-underline`` only differs in the
    opacity-reveal animation, not in any static appearance.
    """
    if not concept.has_underline:
        return []

    elements: list[str] = []
    if paths.prefix:
        elements.append(
            segment(
                paths.prefix[0].x, concept.underline_y,
                concept.underline_left, concept.underline_y,
                "axis-fade",
            )
        )
    elements.append(
        segment(
            concept.underline_left, concept.underline_y,
            concept.underline_right, concept.underline_y,
            "axis-core",
        )
    )
    return elements


def _trace_strokes(paths: SignalPaths) -> list[str]:
    """Return the visible glow + core stroke elements for prefix and mark."""
    strokes: list[str] = []
    if paths.prefix:
        prefix_d = path_data(paths.prefix)
        strokes.append(element("path", d=prefix_d, class_="signal-prefix-glow"))
        strokes.append(element("path", d=prefix_d, class_="signal-prefix-trace"))
    mark_d = path_data(paths.mark)
    strokes.append(element("path", d=mark_d, class_="signal-mark-glow"))
    strokes.append(element("path", d=mark_d, class_="signal-mark-trace"))
    return strokes


def _motion_path(paths: SignalPaths) -> str:
    """Return the invisible <path> the moving dot follows.

    Equal to the visible prefix+mark trace -- the dot lands at the top of
    the second N (the last mark vertex) and fades there.
    """
    return element(
        "path",
        id="signal-motion-path",
        d=path_data(paths.motion),
        fill="none",
        stroke="none",
    )


def _moving_dot(config: BrandConfig, timing: SignalTiming) -> str:
    """Return the moving head-dot circle with separate motion and fadeout.

    Motion runs for ``motion_duration`` at constant horizontal speed --
    ``calcMode="linear"`` with explicit ``keyTimes``/``keyPoints`` derived
    from the polyline's per-vertex (x-fraction, arc-fraction) schedule.
    Within each polyline segment x and arc-length are both linear in
    segment fraction, so linear interpolation between consecutive
    keyframes produces exactly constant rightward velocity (and renders
    Δx ≈ 0 verticals as a single-frame oscilloscope spike).

    A separate opacity tween fades the dot in at the start of motion,
    holds it visible through ``motion_duration + pause_duration`` (the
    cinematic beat), and then fades it out over ``fade_duration`` --
    exactly the window during which the static lockup fades in.
    Visually the violet dot dissolves into the silver second N rather
    than rolling out to a separate position.
    """
    motion_dur = f"{timing.motion_duration:.4f}s"
    motion_begin = f"{timing.begin:.2f}s"

    # Opacity tween spans motion + pause + fade so the dot stays solidly
    # visible for the cinematic beat between trace_end and the cross-fade.
    opacity_dur = (
        timing.motion_duration + timing.pause_duration + timing.fade_duration
    )
    fade_in_t = timing.dot_fade_in_seconds / opacity_dur
    visible_until_t = (
        timing.motion_duration + timing.pause_duration
    ) / opacity_dur

    return (
        f'<circle cx="0" cy="0" r="{config.signal_dot_radius:.2f}" class="signal-head">'
        f'<animate attributeName="opacity" values="0;1;1;0" '
        f'keyTimes="0;{fade_in_t:.4f};{visible_until_t:.4f};1" '
        f'dur="{opacity_dur:.2f}s" begin="{motion_begin}" fill="freeze" />'
        f'<animateMotion dur="{motion_dur}" begin="{motion_begin}" fill="freeze" '
        f'calcMode="linear" '
        f'keyTimes="{timing.motion_key_times}" '
        f'keyPoints="{timing.motion_key_points}">'
        f'<mpath href="#signal-motion-path" />'
        f'</animateMotion>'
        f'</circle>'
    )


def _final_lockup(config: BrandConfig, concept: LogoConcept) -> str:
    """Return the resolved lockup group.

    Renders the same primitives as the static logo for everything
    *except* the underline, which is rendered separately as the
    splash's ``axis-core`` (so it can fade in independently of the
    NN strokes). All other primitives -- NN strokes, terminal dot,
    wordmark -- are produced by ``render_mark_children`` and
    ``render_wordmark_children``, the same functions the static logo
    calls. Result: the splash's resolved state and the static logo
    are pixel-identical for the lockup region by construction.

    The terminal dot persists at the head-dot's landing point (top of
    the second N): visually the moving violet dot dissolves into a
    static dot at the same position rather than vanishing.
    """
    children = render_mark_children(
        config, concept,
        include_terminal_dot=True,
        include_underline=False,
    )
    children.extend(render_wordmark_children(
        config, concept,
        class_name="wordmark anim-wordmark",
    ))
    return group(children, class_="final-lockup")


# --------------------------------------------------------------------------- #
# CSS -- each helper emits one purpose-specific block.
# --------------------------------------------------------------------------- #


def _bg_styles(config: BrandConfig) -> str:
    return f".bg {{ fill: {config.palette.background}; }}"


def _axis_styles(config: BrandConfig, timing: SignalTiming) -> str:
    """Return the styles for the splash's axis line.

    The axis IS the underline -- same color, same width as the static
    logo's underline -- so the resolved splash and the static logo
    show an identical horizontal line. The only thing that distinguishes
    the splash is the *temporal* reveal (axis fades in at ``begin``,
    prefix portion fades out at ``prefix_fade_begin``).
    """
    palette = config.palette
    return f"""
    .axis-fade,
    .axis-core {{
        fill: none;
        stroke: {palette.underline};
        stroke-width: {config.underline_stroke_width:.2f};
        stroke-linecap: round;
    }}
    .axis-fade {{
        opacity: 0;
        animation:
            revealAxis 0.12s linear {timing.begin:.2f}s forwards,
            fadeAxisPrefix {timing.fade_duration:.2f}s ease-out {timing.prefix_fade_begin:.2f}s forwards;
    }}
    .axis-core {{
        opacity: 0;
        animation: revealAxis 0.12s linear {timing.begin:.2f}s forwards;
    }}
    """


def _trace_styles(config: BrandConfig, timing: SignalTiming) -> str:
    palette = config.palette
    glow_width = config.signal_stroke_width * 2.0
    core_width = config.signal_stroke_width
    return f"""
    .signal-prefix-glow,
    .signal-mark-glow,
    .signal-prefix-trace,
    .signal-mark-trace {{
        fill: none;
        stroke-linecap: round;
        stroke-linejoin: round;
    }}
    .signal-prefix-glow,
    .signal-mark-glow {{
        stroke: {palette.secondary};
        stroke-width: {glow_width:.2f};
        filter: drop-shadow(0 0 8px {palette.secondary});
    }}
    .signal-prefix-trace,
    .signal-mark-trace {{
        stroke: {palette.accent};
        stroke-width: {core_width:.2f};
    }}
    .signal-prefix-glow,
    .signal-prefix-trace {{
        opacity: 0;
        stroke-dasharray: {timing.prefix_dash:.2f};
        stroke-dashoffset: {timing.prefix_dash:.2f};
        animation:
            drawPrefix {timing.prefix_duration:.2f}s linear {timing.begin:.2f}s forwards,
            fadePrefix {timing.fade_duration:.2f}s ease-out {timing.prefix_fade_begin:.2f}s forwards;
    }}
    .signal-mark-glow,
    .signal-mark-trace {{
        opacity: 0;
        stroke-dasharray: {timing.mark_dash:.2f};
        stroke-dashoffset: {timing.mark_dash:.2f};
        animation:
            drawMark {timing.mark_duration:.2f}s linear {timing.mark_begin:.2f}s forwards,
            fadeMark {timing.fade_duration:.2f}s ease-out {timing.lockup_resolve_begin:.2f}s forwards;
    }}
    .signal-head {{
        fill: {palette.secondary};
        opacity: 0;
        filter: drop-shadow(0 0 10px {palette.secondary});
    }}
    """


def _lockup_styles(config: BrandConfig, timing: SignalTiming) -> str:
    """Return the styles that fade the resolved lockup into view.

    The NN strokes and wordmark reuse the static palette via
    :func:`static_styles`; here we only add the *temporal* rules that
    cross-fade the lockup in (synchronously with the head-dot fading
    out) and the wordmark's small slide-up.

    Group-level opacity multiplies through the SVG tree, so the wordmark
    inherits ``.final-lockup``'s fade-in *and* runs its own ``fadeWordmark``
    on top, producing the slight delayed slide-up.
    """
    return f"""
    .final-lockup {{
        opacity: 0;
        animation: resolveMark {timing.fade_duration:.2f}s ease-out {timing.lockup_resolve_begin:.2f}s forwards;
    }}
    .anim-wordmark {{
        opacity: 0;
        animation: fadeWordmark {timing.fade_duration:.2f}s ease-out {timing.wordmark_begin:.2f}s forwards;
    }}
    """


def _format_draw_keyframe(
    name: str, stops: tuple[tuple[float, float], ...],
) -> str:
    """Format a multi-stop ``@keyframes`` block draining stroke-dashoffset.

    Stops are ``(percent_of_duration, dashoffset_value)`` pairs computed
    from the polyline's per-vertex (cum_t, cum_s) schedule. CSS linear
    interpolation between consecutive stops is exactly right because
    within one polyline segment both x and arc-length are linear in
    segment fraction, so dashoffset is linear in t.
    """
    body = " ".join(
        f"{pct:.4f}% {{ stroke-dashoffset: {val:.4f}; opacity: 1; }}"
        for pct, val in stops
    )
    return f"@keyframes {name} {{ {body} }}"


def _keyframes(timing: SignalTiming) -> str:
    draw_prefix = _format_draw_keyframe("drawPrefix", timing.prefix_draw_stops)
    draw_mark = _format_draw_keyframe("drawMark", timing.mark_draw_stops)
    return f"""
    @keyframes revealAxis      {{ from {{ opacity: 0; }}    to {{ opacity: 0.98; }} }}
    {draw_prefix}
    {draw_mark}
    @keyframes fadePrefix      {{ from {{ opacity: 1; }}    to {{ opacity: 0; }} }}
    @keyframes fadeMark        {{ from {{ opacity: 1; }}    to {{ opacity: 0; }} }}
    @keyframes fadeAxisPrefix  {{ from {{ opacity: 0.98; }} to {{ opacity: 0; }} }}
    @keyframes resolveMark     {{ from {{ opacity: 0; }}    to {{ opacity: 1; }} }}
    @keyframes fadeWordmark    {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
    """


def _signal_styles(config: BrandConfig, timing: SignalTiming) -> str:
    """Compose the splash CSS from focused per-purpose blocks.

    The resolved-lockup appearance (.nn-stroke, .nn-zero, .wordmark, ...)
    is shared with the static logo via :func:`static_styles`; only the
    temporal fade-in lives in :func:`_lockup_styles`.
    """
    return "\n".join((
        _bg_styles(config),
        _axis_styles(config, timing),
        _trace_styles(config, timing),
        static_styles(config, config.palette),
        _lockup_styles(config, timing),
        _keyframes(timing),
    ))


# --------------------------------------------------------------------------- #
# Public entry point
# --------------------------------------------------------------------------- #


def animated_splash_svg(
    config: BrandConfig = DEFAULT_CONFIG,
    *,
    concept: LogoConcept = DEFAULT_CONCEPT,
) -> str:
    """Render the signal-trace splash for ``concept`` as a complete SVG.

    The head-dot follows the trace at exactly the speed at which the
    trace draws (their dasharray length and motion path length match,
    sharing one duration), so the dot stays glued to the leading edge of
    the trace from start to finish. When the trace reaches the top of
    the second N the dot parks there and cross-fades out while the
    static lockup cross-fades in -- visually the violet head-dot
    dissolves into the silver second N rather than translating to a
    separate floating-dot position.
    """
    paths = _signal_paths(concept)
    timing = _signal_timing(config, paths)

    body = "\n".join((
        _background_rect(config),
        *_axis_lines(concept, paths),
        *_trace_strokes(paths),
        _motion_path(paths),
        _moving_dot(config, timing),
        _final_lockup(config, concept),
    ))

    return svg_document(
        config.canvas_width,
        config.canvas_height,
        config.view_box,
        body,
        _signal_styles(config, timing),
        title=f"Nilpotent Notions animated splash — {concept.title} signal trace",
        description=concept.description,
    )
