"""Minimal SVG serialization utilities.

This module deliberately avoids third-party dependencies. It generates small,
readable SVG rather than attempting to be a general SVG framework.
"""

from __future__ import annotations

from html import escape
from typing import Iterable


def attrs(**kwargs: object) -> str:
    """Serialize XML attributes, skipping ``None`` values.

    Python identifiers ending in an underscore lose that underscore, allowing
    callers to use ``class_`` for the XML attribute ``class``.
    """
    items: list[str] = []
    for key, value in kwargs.items():
        if value is None:
            continue
        xml_key = key[:-1] if key.endswith("_") else key.replace("_", "-")
        items.append(f'{xml_key}="{escape(str(value), quote=True)}"')
    return " ".join(items)


def element(tag: str, content: str | None = None, **kwargs: object) -> str:
    """Return an XML element."""
    attr_text = attrs(**kwargs)
    open_tag = f"<{tag} {attr_text}>" if attr_text else f"<{tag}>"
    if content is None:
        return open_tag[:-1] + " />"
    return f"{open_tag}{content}</{tag}>"


def group(children: Iterable[str], **kwargs: object) -> str:
    """Return an SVG group element."""
    return element("g", "\n".join(children), **kwargs)


def style_block(css: str) -> str:
    """Return a CDATA-wrapped SVG style element."""
    return f"<style><![CDATA[\n{css}\n]]></style>"


def svg_document(
    width: int,
    height: int,
    view_box: str,
    body: str,
    style: str = "",
    *,
    title: str = "Nilpotent Notions logo",
    description: str = "A minimalist NN monogram resolving from a nilpotent collapse.",
) -> str:
    """Return a complete SVG document."""
    rendered_style = f"{style_block(style)}\n" if style else ""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="{escape(view_box, quote=True)}" role="img" '
        'aria-labelledby="title desc">\n'
        f'<title id="title">{escape(title)}</title>\n'
        f'<desc id="desc">{escape(description)}</desc>\n'
        f"{rendered_style}{body}\n</svg>\n"
    )
