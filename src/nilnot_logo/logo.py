"""Static logo rendering for Nilpotent Notions."""

from __future__ import annotations

from dataclasses import dataclass
from html import escape

from .concepts import DEFAULT_CONCEPT, LogoConcept
from .config import BrandConfig, DEFAULT_CONFIG, Palette
from .svg import element, group, svg_document


@dataclass(frozen=True)
class WordmarkLine:
    """Resolved geometry for one wordmark line."""

    text: str
    x: float
    y: float
    font_size: float
    letter_spacing: float
    text_length: float


def circle(cx: float, cy: float, radius: float, fill: str, class_name: str | None = None) -> str:
    """Return a circle SVG element."""
    return element(
        "circle",
        cx=f"{cx:.3f}",
        cy=f"{cy:.3f}",
        r=f"{radius:.3f}",
        fill=fill,
        class_=class_name,
    )


def segment(x1: float, y1: float, x2: float, y2: float, class_name: str) -> str:
    """Return a line segment SVG element."""
    return element(
        "line",
        x1=f"{x1:.3f}",
        y1=f"{y1:.3f}",
        x2=f"{x2:.3f}",
        y2=f"{y2:.3f}",
        class_=class_name,
    )


def static_styles(config: BrandConfig, palette: Palette) -> str:
    """Return CSS used by the static SVG variants.

    ``palette`` should be the *resolved* palette: pass
    ``config.palette.monochromatic()`` for monochrome renders.

    The terminal dot is the one exception to the mono treatment:
    even in mono, it keeps its original violet color
    (``config.palette.secondary``) as a single chromatic anchor.
    Without this, mono would collapse the dot to the same color as
    the strokes and the visual anchor would vanish -- the dot would
    still be present but indistinguishable from the NN.
    """
    return f"""
    .nn-stroke {{
        fill: none;
        stroke: {palette.foreground};
        stroke-width: {config.stroke_width:.3f};
        stroke-linecap: round;
        stroke-linejoin: round;
    }}
    .nn-underline {{
        fill: none;
        stroke: {palette.underline};
        stroke-width: {config.underline_stroke_width:.3f};
        stroke-linecap: round;
        opacity: 0.98;
    }}
    .nn-accent-stroke {{
        fill: none;
        stroke: {palette.accent};
        stroke-width: {config.accent_stroke_width:.3f};
        stroke-linecap: round;
        stroke-linejoin: round;
        opacity: 0.90;
    }}
    .nn-zero {{ fill: {config.palette.secondary}; }}
    .nn-guide {{ fill: {palette.muted}; opacity: 0.26; }}
    .nn-node {{ fill: {palette.accent}; opacity: 0.92; }}
    .wordmark {{
        fill: {palette.secondary};
        font-family: {config.font_stack};
        font-weight: 540;
    }}
    """


def _glyph_width_factor(character: str) -> float:
    if character == " ":
        return 0.34
    if character in {"I", "i", "l", "t"}:
        return 0.34
    if character.isupper():
        return 0.67
    if character.islower():
        return 0.56
    return 0.45


def _estimate_text_width(text: str, font_size: float, letter_spacing: float) -> float:
    if not text:
        return 0.0
    glyphs = sum(_glyph_width_factor(character) * font_size for character in text)
    spacing = max(len(text) - 1, 0) * letter_spacing
    return glyphs + spacing


def _solve_font_size_bisection(
    text: str,
    *,
    max_width: float,
    min_size: float,
    max_size: float,
    letter_spacing: float,
) -> float:
    """Fit a font size using a monotone width estimate and bisection."""
    low = min_size
    high = max_size
    for _ in range(30):
        mid = 0.5 * (low + high)
        width = _estimate_text_width(text, mid, letter_spacing)
        if width <= max_width:
            low = mid
        else:
            high = mid
    return round(low, 2)


def fitted_wordmark_line(
    config: BrandConfig,
    concept: LogoConcept,
) -> WordmarkLine:
    """Return the fitted single-line wordmark under the mark."""
    text = config.wordmark
    letter_spacing = config.wordmark_letter_spacing
    font_size = _solve_font_size_bisection(
        text,
        max_width=concept.lockup_width,
        min_size=config.wordmark_min_size,
        max_size=config.wordmark_max_size,
        letter_spacing=letter_spacing,
    )
    return WordmarkLine(
        text=text,
        x=concept.lockup_center_x,
        y=concept.wordmark_top_y,
        font_size=font_size,
        letter_spacing=letter_spacing,
        # Estimated natural rendered width at the chosen font size. Used
        # internally for layout reasoning and tests; intentionally NOT
        # written to ``textLength`` on the SVG, because that would force
        # browsers to stretch glyphs/spacing to a fixed slot, distorting
        # the natural appearance of whatever font actually loads.
        text_length=round(_estimate_text_width(text, font_size, letter_spacing), 2),
    )


def render_mark_children(
    config: BrandConfig,
    concept: LogoConcept,
    *,
    monochrome: bool = False,
    include_terminal_dot: bool | None = None,
    include_underline: bool = True,
) -> list[str]:
    """Return SVG elements for the selected static mark."""
    palette = config.palette.monochromatic() if monochrome else config.palette
    accent_class = "nn-stroke" if monochrome else "nn-accent-stroke"

    children: list[str] = []
    if include_underline and concept.has_underline:
        children.append(segment(
            concept.underline_left, concept.underline_y,
            concept.underline_right, concept.underline_y,
            "nn-underline",
        ))

    children.extend(element("path", d=path, class_="nn-stroke") for path in concept.main_paths)
    children.extend(element("path", d=path, class_=accent_class) for path in concept.accent_paths)

    if not monochrome:
        children.extend(circle(point.x, point.y, 4.8, palette.muted, "nn-guide") for point in concept.guide_points)
        children.extend(circle(point.x, point.y, 6.4, palette.accent, "nn-node") for point in concept.node_points)

    show_dot = config.include_terminal_dot if include_terminal_dot is None else include_terminal_dot
    if show_dot and concept.terminal_dot is not None:
        children.append(circle(
            concept.terminal_dot.x, concept.terminal_dot.y,
            config.terminal_dot_radius, palette.secondary, "nn-zero",
        ))

    return children


def render_wordmark_children(
    config: BrandConfig,
    concept: LogoConcept,
    *,
    class_name: str = "wordmark",
) -> list[str]:
    """Return the SVG ``<text>`` element for the single-line wordmark.

    Returned as a one-element list for symmetry with the mark-children
    builders, which lets callers extend their child lists uniformly.

    The wordmark is rendered at its natural width with
    ``text-anchor="middle"`` centering on ``concept.lockup_center_x``.
    We deliberately do NOT emit ``textLength``/``lengthAdjust`` on the
    ``<text>`` element: those would force browsers to stretch or squish
    the chosen font into a fixed slot (``lockup_width``), producing
    artificial inter-letter spacing whenever the actual loaded font's
    natural width disagrees with the slot width. Centering is preserved
    by ``text-anchor`` regardless of font fallback; rhythm is preserved
    by ``letter-spacing``.
    """
    line = fitted_wordmark_line(config, concept)
    return [
        element(
            "text",
            escape(line.text),
            x=f"{line.x:.2f}",
            y=f"{line.y:.2f}",
            text_anchor="middle",
            class_=class_name,
            font_size=f"{line.font_size:.2f}",
            letter_spacing=f"{line.letter_spacing:.2f}",
        )
    ]


def static_logo_svg(
    config: BrandConfig = DEFAULT_CONFIG,
    *,
    monochrome: bool = False,
    mark_only: bool = False,
    concept: LogoConcept = DEFAULT_CONCEPT,
) -> str:
    """Render the static logo as SVG."""
    palette = config.palette.monochromatic() if monochrome else config.palette

    children = render_mark_children(config, concept, monochrome=monochrome)
    if not mark_only:
        children.extend(render_wordmark_children(config, concept))

    body = group(children, id=f"nilpotent-notions-logo-{concept.slug}")
    return svg_document(
        config.canvas_width,
        config.canvas_height,
        config.view_box,
        body,
        static_styles(config, palette),
        title=f"Nilpotent Notions logo — {concept.title}",
        description=concept.description,
    )
