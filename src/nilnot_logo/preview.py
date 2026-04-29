"""HTML preview generation."""

from __future__ import annotations

from .concepts import DEFAULT_CONCEPT


def preview_html() -> str:
    """Return an HTML page previewing the generated identity assets."""
    concept = DEFAULT_CONCEPT
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Nilpotent Notions Logo Preview</title>
  <style>
    body {{ margin: 0; background: #11131c; color: #edeaf9; font-family: Inter, Arial, sans-serif; }}
    main {{ max-width: 1280px; margin: 0 auto; padding: 32px; }}
    h1 {{ font-weight: 560; letter-spacing: 0.03em; }}
    h2 {{ margin-top: 36px; font-weight: 540; }}
    h3 {{ margin: 12px 0 0; font-size: 0.98rem; font-weight: 520; color: #c9c2ec; }}
    p {{ color: #c6bfdc; line-height: 1.45; max-width: 840px; }}
    section {{ margin: 28px 0 56px; }}
    .grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }}
    .panel {{ background: #080A12; border: 1px solid #2b2d3a; border-radius: 18px; padding: 16px; }}
    .wide {{ grid-column: 1 / -1; }}
    img, iframe {{ width: 100%; aspect-ratio: 16 / 9; border: 0; display: block; background: #080A12; }}
    code {{ color: #a89eff; }}
    @media (max-width: 820px) {{ .grid {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
<main>
  <h1>Nilpotent Notions Logo Preview</h1>
  <p>Generated deterministically from <code>src/nilnot_logo</code>. A silver-violet palette, a sawtooth NN monogram, a single-line wordmark lockup, and a signal-trace splash animation.</p>
  <section>
    <h2>{concept.title}</h2>
    <p>{concept.description}</p>
    <div class="grid">
      <div class="panel wide"><iframe src="splash_animated.svg" title="signal splash"></iframe><h3>Signal trace splash</h3></div>
      <div class="panel"><img src="logo_primary.svg" alt="primary logo" /><h3>Primary lockup</h3></div>
      <div class="panel"><img src="logo_mono.svg" alt="monochrome logo" /><h3>Monochrome</h3></div>
      <div class="panel"><img src="mark_only.svg" alt="mark only" /><h3>Mark only</h3></div>
    </div>
  </section>
</main>
</body>
</html>
"""
