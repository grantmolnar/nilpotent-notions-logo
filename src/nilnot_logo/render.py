"""Backward-compatible rendering imports.

New code should import from ``nilnot_logo.logo``, ``nilnot_logo.animation``,
``nilnot_logo.concepts``, or ``nilnot_logo.preview`` directly.
"""

from __future__ import annotations

from .animation import animated_splash_svg
from .concepts import DEFAULT_CONCEPT, LogoConcept
from .logo import static_logo_svg
from .preview import preview_html

__all__ = [
    "DEFAULT_CONCEPT",
    "LogoConcept",
    "animated_splash_svg",
    "preview_html",
    "static_logo_svg",
]
