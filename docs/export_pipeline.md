# Export Pipeline

The source of truth is generated SVG. That keeps the repo deterministic, inspectable, and easy to version-control. PNG fallbacks and the animated splash MP4 are *derived* from the SVG plus a synthesized audio track; both are reproducible from a clean checkout via `make` targets.

## Runtime forms by use case

| Use case                          | Recommended form                          |
|-----------------------------------|-------------------------------------------|
| Menus, store assets, marketing    | Static PNG (CairoSVG)                     |
| Opening splash, social posts      | MP4/WebM (frame render + FFmpeg)          |
| Engine-native splash with control | PNG frame sequence or sprite sheet        |

For most game engines, runtime SVG animation is fragile; prefer one of the baked forms above.

## Static PNG export

```bash
python -m pip install '.[export]'
python -m cairosvg assets/generated/logo_primary.svg -o assets/generated/logo_primary.png
```

Optional. The SVGs render natively in any modern browser and in most game-engine UI layers, so PNG export is only needed for raster-only environments.

## Animated splash → MP4

Three stages, each captured in a script and tied together by a Makefile target:

```text
splash_animated.svg ─┐
                     ├─► render_splash_frames.py ─► frames/frame_%04d.png ─┐
synth_splash_audio.py ─► splash_audio.wav ─────────────────────────────────┴─► ffmpeg ─► splash.mp4
```

### Dependencies

Three layers, each needed for one stage:

```bash
# Stage 1 (audio synthesis): NumPy/SciPy
# Stage 2 (frame rendering): Playwright + bundled Chromium
pip install numpy scipy playwright
playwright install chromium

# Stage 3 (mux): system FFmpeg
sudo apt install ffmpeg     # Debian/Ubuntu/WSL
brew install ffmpeg         # macOS
choco install ffmpeg        # Windows
```

Or, with Poetry, install the Python deps via the `video` group:

```bash
poetry install --with video
poetry run playwright install chromium
# system ffmpeg still required
```

### 1. Audio synthesis

`scripts/synth_splash_audio.py` reads `_signal_timing` from `nilnot_logo.animation` and produces a WAV whose envelope inflection points (the prefix sweep, the NN strokes, the cross-fade, the linger tail) are aligned to the SVG's animation clock by construction. The total length is `settled_at + LINGER_SECONDS` (where `LINGER_SECONDS = 1.80` is the trailing pad after the lockup settles).

Palettes: `lab` (oscilloscope-style), `cosmic`, `bright`, `open`, `anchor`, `warm` (default for the splash MP4), `glass`, `wood`, `choir`. They share the timing skeleton; only timbre and cadence differ.

```bash
python scripts/synth_splash_audio.py assets/generated/splash_audio.wav --palette warm
```

### 2. Frame rendering

`scripts/render_splash_frames.py` opens the splash SVG in headless Chromium (via Playwright) and steps the animation clock deterministically:

- `svg.pauseAnimations()` + `svg.setCurrentTime(t)` covers the SMIL clock (`animateMotion`, the axis reveal).
- The Web Animations API (`element.getAnimations()` + `anim.pause()` + `anim.currentTime = t * 1000`) covers CSS keyframes (`drawPrefix`, `drawMark`, the cross-fade, the wordmark fade).

Each frame is screenshotted at the requested viewport size, so the output is byte-deterministic per machine. The default duration is computed from the same `_signal_timing` source as the audio, so the frame sequence and the WAV always have matching length.

```bash
python scripts/render_splash_frames.py            # 1280×720 @ 60fps, 205 frames
python scripts/render_splash_frames.py --fps 30   # half-rate
python scripts/render_splash_frames.py --width 1920 --height 1080  # 1080p
```

### 3. Mux with FFmpeg

```bash
ffmpeg -y -framerate 60 \
    -i assets/generated/frames/frame_%04d.png \
    -i assets/generated/splash_audio.wav \
    -c:v libx264 -pix_fmt yuv420p -c:a aac -b:a 192k -shortest \
    assets/generated/splash.mp4
```

`-shortest` ends the output when the audio ends; since both inputs are the same length by construction, this is just a safety belt.

### One command

```bash
make video
```

…runs all three stages in order. `make audio` and `make frames` produce the intermediate artifacts in isolation if you want to iterate on one stage without rebuilding the others.

## Why this design

The animation clock lives in exactly one place: `_signal_timing` in `nilnot_logo/animation.py`. Every other component derives from it.

- The SVG embeds the timing as SMIL `dur`/`begin` attributes and CSS `@keyframes` percentages.
- The audio synth imports the timing function and shapes its envelopes around `trace_end`, `lockup_resolve_begin`, `settled_at`.
- The frame renderer imports the timing function to set its default duration.

A change to `signal_horizontal_speed_units_per_second` (or `signal_pause_after_trace_seconds`, or any other timing knob) propagates through all three on the next `make video`. There is no separate authoritative timeline file to keep in sync, and the only stage that touches external tooling (FFmpeg) is purely a mux — it adds no timing of its own.
