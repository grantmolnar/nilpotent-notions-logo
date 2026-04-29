# Nilpotent Notions Logo

Deterministic Python source for the Nilpotent Notions LLC identity system.

A small asset-generation repo, not a general animation framework. The source of truth is Python code that emits SVG assets. The generated SVGs are suitable for design review and can be exported to PNG, WebM/MP4, sprite sheets, or engine-native animations after the fact.

## What it produces

The default concept (**Lattice Muse**) is a sawtooth-double-`N` monogram in a silver-violet palette. The wordmark `Nilpotent Notions LLC` sits centered under the `NN`, and a small violet dot marks the top of the second `N` -- the head-dot's landing point in the splash animation, persisted as a static dot in the static logo.

**The animated splash** treats the monogram as a live oscilloscope-style signal: an axis line reveals; a glowing head-dot draws a brief EKG prefix wave, then scribes the `NN` sawtooth at exactly the speed at which the trace draws. When the dot reaches the top of the second `N` it parks there and cross-fades out as the static lockup cross-fades in -- so visually the violet dot dissolves into a static violet dot at the same position. The wordmark fades in below.

**The static logo and the resolved splash share their lockup rendering** -- same NN paths, same terminal dot, same underline geometry -- so they cannot drift apart by accident. (`tests/test_concepts.py::test_static_and_splash_lockup_render_identical_dot_and_nn` enforces this at test time.)

## Building

The repo has no runtime dependencies. From the repo root:

```bash
make build
# or
PYTHONPATH=src python -S -m nilnot_logo build --all
```

This writes:

- `assets/generated/logo_primary.svg`   -- single-line wordmark lockup
- `assets/generated/logo_mono.svg`      -- monochrome version (strokes desaturated; violet anchor dot preserved)
- `assets/generated/mark_only.svg`      -- NN mark without wordmark
- `assets/generated/splash_animated.svg` -- the signal-trace splash
- `assets/generated/preview.html`       -- a preview page that pulls them all in

To build a subset:

```bash
PYTHONPATH=src python -S -m nilnot_logo build --variant primary --variant splash
```

Available variants: `primary`, `mono`, `mark-only`, `splash`, `preview`.

## Poetry

```bash
poetry install --with dev
poetry run nilnot-logo build --all
poetry run python -m unittest discover -s tests
```

Or via the make targets: `make poetry-install`, `make poetry-test`, `make poetry-build`, `make poetry-all`.

A `poetry.lock` is not committed because the core package has no runtime dependencies; running `poetry lock` locally will produce one if you want it under version control.

## Repository layout

```text
src/nilnot_logo/
  animation.py   # signal-trace splash SVG (top-down: paths -> timing -> elements -> CSS)
  build.py       # asset orchestration
  cli.py         # command-line interface
  concepts.py    # logo geometry (LogoConcept dataclass + LATTICE_MUSE)
  config.py      # design constants (canvas, palette, stroke widths, fonts)
  export.py      # optional CairoSVG seam for PNG export
  geometry.py    # small Point/path helpers
  logo.py        # static mark and wordmark composition
  preview.py     # HTML preview page
  render.py      # backward-compat re-exports
  svg.py         # low-level SVG serialization
scripts/
  build_assets.py          # convenience wrapper around `nilnot-logo build --all`
  synth_splash_audio.py    # synthesize splash audio at the timing-derived length
  render_splash_frames.py  # render splash SVG to a PNG frame sequence (Playwright)
```

## Design knobs

Global parameters live in `src/nilnot_logo/config.py`: canvas size, palette, stroke widths, fonts, fitted-wordmark size bounds, and the splash timing knobs (`signal_horizontal_speed_units_per_second`, `signal_vertical_blip_seconds`, `signal_pause_after_trace_seconds`, `signal_begin_seconds`). Concept geometry (NN vertex positions, wordmark lockup box, underline coordinates, splash trace points) lives in `src/nilnot_logo/concepts.py`.

The wordmark fitting in `logo.py` uses a width estimator and a bisection solve to pick a font size that fits within the lockup width without forcing `textLength` (which would make browsers stretch glyphs to fill a fixed slot, distorting whichever font actually loads).

## Tests

```bash
make test
# or
PYTHONPATH=src python -S -m unittest discover -s tests
```

The tests check deterministic rendering, SVG validity, the static/splash anti-drift invariant, the wordmark fitting contract, and CLI behavior.

## PNG export (static assets)

The static SVGs render natively in any browser; if you need PNG fallbacks, install the optional CairoSVG seam:

```bash
python -m pip install '.[export]'
python -m cairosvg assets/generated/logo_primary.svg -o assets/generated/logo_primary.png
```

## Video pipeline (animated splash → MP4)

The splash MP4 is built in three stages, all driven from `make video`:

```bash
make video
```

That target runs, in order:

1. **Audio synthesis** — `scripts/synth_splash_audio.py` produces `assets/generated/splash_audio.wav`. The audio is keyed to the same `_signal_timing` the SVG uses, so its duration equals `settled_at + LINGER_SECONDS` (currently ≈ 3.42 s) and it can never drift out of sync with the visual. The default Makefile target uses `--palette warm`; pass `--palette {lab,cosmic,bright,open,anchor,warm,glass,wood,choir}` to swap timbre.
2. **Frame rendering** — `scripts/render_splash_frames.py` opens the splash SVG in headless Chromium and steps its animation clock (`pauseAnimations` + `setCurrentTime`, plus the Web Animations API for the CSS keyframes) one tick at a time, screenshotting each frame. The default duration is read from the same timing source as the audio, so the frame count matches the WAV length to the millisecond. Output: `assets/generated/frames/frame_%04d.png` at 60 fps and 1280×720 by default; `--fps`, `--width`, `--height`, `--duration` are all overridable.
3. **Mux with FFmpeg** — combines the frame sequence and the WAV into `assets/generated/splash.mp4` (`libx264` + `aac`, `-shortest` so the video ends with the audio).

### Dependencies for `make video`

The core package has no runtime dependencies, but the three video stages each rely on external tooling. Install everything in one go before the first `make video`:

```bash
# Python deps for audio synthesis (NumPy/SciPy) and frame rendering (Playwright)
pip install numpy scipy playwright

# Headless browser binary for frame rendering
playwright install chromium

# System binary for the mux step (use your platform's package manager)
# Debian/Ubuntu/WSL: sudo apt install ffmpeg
# macOS:             brew install ffmpeg
# Windows:           choco install ffmpeg   (or download from ffmpeg.org)
```

If you use Poetry, the Python deps are bundled as the `video` optional group:

```bash
poetry install --with video
poetry run playwright install chromium
```

Each stage prints a clear install hint if its deps are missing, so a fresh-box failure tells you what to do next instead of bare `ModuleNotFoundError`.

### Iterating on a single stage

The individual stages are also exposed as Makefile targets:

```bash
make audio    # just splash_audio.wav
make frames   # just frames/frame_%04d.png (depends on `make build`)
make video    # full pipeline (depends on `audio` and `frames`)
```

Running the underlying scripts directly is also fine — every flag has a sensible default keyed to the in-repo timing, so `python scripts/render_splash_frames.py` with no arguments produces exactly what `make frames` produces.

The `frames/` directory, `*.wav`, `*.mp4`, and PNG fallbacks are all `.gitignore`d — they're treated as derived artifacts, regenerable from the SVG and audio sources at any time.
