"""Nilpotent Notions identity asset generator."""

from __future__ import annotations

from .animation import animated_splash_svg
from .build import build_assets, variant_names
from .config import BrandConfig, Palette
from .logo import static_logo_svg
from .preview import preview_html

__all__ = [
    "BrandConfig",
    "Palette",
    "animated_splash_svg",
    "build_assets",
    "preview_html",
    "static_logo_svg",
    "variant_names",
]
