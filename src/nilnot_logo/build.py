"""Asset build orchestration."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .animation import animated_splash_svg
from .concepts import DEFAULT_CONCEPT, LogoConcept
from .config import BrandConfig, DEFAULT_CONFIG, DEFAULT_OUTPUT_DIR
from .logo import static_logo_svg
from .preview import preview_html


__all__ = [
    "AssetSpec",
    "ASSET_SPECS",
    "PREVIEW_VARIANT",
    "build_assets",
    "variant_names",
]


Renderer = Callable[[BrandConfig, LogoConcept], str]


@dataclass(frozen=True)
class AssetSpec:
    """A generated asset target."""

    variant: str
    filename: str
    render: Renderer


def _primary(config: BrandConfig, concept: LogoConcept) -> str:
    return static_logo_svg(config, concept=concept)


def _mono(config: BrandConfig, concept: LogoConcept) -> str:
    return static_logo_svg(config, monochrome=True, concept=concept)


def _mark_only(config: BrandConfig, concept: LogoConcept) -> str:
    return static_logo_svg(config, mark_only=True, concept=concept)


def _splash(config: BrandConfig, concept: LogoConcept) -> str:
    return animated_splash_svg(config, concept=concept)


ASSET_SPECS: tuple[AssetSpec, ...] = (
    AssetSpec("primary", "logo_primary.svg", _primary),
    AssetSpec("mono", "logo_mono.svg", _mono),
    AssetSpec("mark-only", "mark_only.svg", _mark_only),
    AssetSpec("splash", "splash_animated.svg", _splash),
)
PREVIEW_VARIANT = "preview"


def variant_names() -> tuple[str, ...]:
    """Return all supported build variant names."""
    return tuple(spec.variant for spec in ASSET_SPECS) + (PREVIEW_VARIANT,)


def _selected_asset_specs(variants: tuple[str, ...] | None) -> tuple[AssetSpec, ...]:
    if variants is None:
        return ASSET_SPECS
    known = set(variant_names())
    unknown = set(variants).difference(known)
    if unknown:
        unknown_text = ", ".join(sorted(unknown))
        known_text = ", ".join(variant_names())
        raise ValueError(f"unknown variant(s): {unknown_text}; known variants: {known_text}")
    return tuple(spec for spec in ASSET_SPECS if spec.variant in set(variants))


def build_assets(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    *,
    variants: tuple[str, ...] | None = None,
    config: BrandConfig = DEFAULT_CONFIG,
) -> tuple[Path, ...]:
    """Generate selected assets and return their output paths."""
    selected_variants = set(variant_names() if variants is None else variants)
    specs = _selected_asset_specs(variants)

    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for spec in specs:
        rendered = spec.render(config, DEFAULT_CONCEPT)
        path = output_dir / spec.filename
        path.write_text(rendered, encoding="utf-8")
        written.append(path)

    if PREVIEW_VARIANT in selected_variants:
        path = output_dir / "preview.html"
        path.write_text(preview_html(), encoding="utf-8")
        written.append(path)

    return tuple(written)
