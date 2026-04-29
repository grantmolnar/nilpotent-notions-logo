.PHONY: build test clean preview audio frames video

build:
	PYTHONPATH=src python -S -m nilnot_logo build --all

test:
	PYTHONPATH=src python -S -m unittest discover -s tests

clean:
	find . -type d -name '__pycache__' -prune -exec rm -rf {} +
	find . -type f -name '*.pyc' -delete
	rm -rf .pytest_cache .mypy_cache .ruff_cache
	rm -rf assets/generated/frames
	rm -f assets/generated/splash.mp4 assets/generated/splash_audio.wav

preview: build
	python -S -m webbrowser assets/generated/preview.html

# Synthesize the splash audio (warm palette) at the timing-derived length.
audio:
	PYTHONPATH=src python scripts/synth_splash_audio.py \
		assets/generated/splash_audio.wav --palette warm

# Render the splash SVG to a PNG frame sequence at 60fps.
# Requires Playwright + Chromium (see README "Video pipeline").
frames: build
	PYTHONPATH=src python scripts/render_splash_frames.py

# Combine frames + audio into a synced MP4. Depends on `audio` and
# `frames`; the ffmpeg invocation is the only step not encapsulated
# in a Python script.
video: audio frames
	ffmpeg -y -framerate 60 \
		-i assets/generated/frames/frame_%04d.png \
		-i assets/generated/splash_audio.wav \
		-c:v libx264 -pix_fmt yuv420p -c:a aac -b:a 192k -shortest \
		assets/generated/splash.mp4


.PHONY: poetry-install poetry-build poetry-test poetry-all
poetry-install:
	poetry install --with dev

poetry-build:
	poetry run nilnot-logo build --all

poetry-test:
	poetry run python -m unittest discover -s tests

poetry-all: poetry-test poetry-build
