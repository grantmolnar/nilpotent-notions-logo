"""Synthesize the splash audio aligned to the animation timeline.

Run:
    python scripts/synth_splash_audio.py [output.wav] [--palette {lab,cosmic,bright,open,anchor,warm,glass,wood,choir}]

All palettes share the same timing skeleton (read from
``nilnot_logo.animation``) so the audio cannot drift from the
visual; what differs across palettes is timbre and cadence.

Palettes:

    lab        Oscilloscope-style. A low equipment drone, a swept-sine
               "scope tone" that traces the dot's y-position with chorus
               warmth, and an octave-below companion that slides in at
               the landing point. No separate chime: the scope tone
               itself holds at the landing pitch and rings out through
               the linger, so there is no spectral "event" at the
               landing -- the continuous voice you've been hearing just
               stops moving.

    cosmic     Contemplative / pad direction. A sustained low chord pad
               (A2-E3-A3, "no third") swells in throughout the prefix
               and holds as a bed. The three NN peaks are marked by
               discrete soft bell plucks tuned to an ascending A minor
               arpeggio (A4, C5, E5) -- each peak gets its own distinct
               musical identity instead of a continuous swept tone. The
               third pluck rings out longest, and a sustained A minor
               triad fades in behind it through the linger.

The next three are *cadence variants of cosmic* -- same architecture
and timbre, but with different pluck/linger pitches. They isolate the
melodic content from the texture, which matters because the ascending
A minor arpeggio (A4-C5-E5) reads as sinister regardless of timbre.

    bright     A *major* arpeggio (A4-C#5-E5). Direct fix to the minor:
               same shape, brighter color.

    open       Sus4 motion (A4-D5-E5). No third at all, leaving an
               open/hymn-like quality that's neither major nor minor.

    anchor     Octaves of A (A3-A4-A5). No arpeggio shape -- each peak
               is the same pitch class, ascending only by octave. The
               audio "ascends" by intensification, not melodic motion.

    warm       Bright cadence dropped one octave (A3-C#4-E4). Same A
               major arpeggio as ``bright`` but in a less shrill
               register: fundamentals at 220-330 Hz, octave harmonics
               at 440-660 Hz (out of the ear's shrill-sensitivity band).
               Pluck 1 doubles the pad's top voice, rooting the cadence
               into the bed rather than floating above it.

The next three are *texture variants of cosmic* -- same architecture
(pad bed, 3 peak-aligned plucks, linger triad), same A minor tonality,
but a different harmonic-content recipe used uniformly across pad,
plucks, and linger. They all share the ``_cosmic_family`` synthesis
helper and only vary timbre and envelope parameters:

    glass      Bright/transparent. Odd-harmonic voices (1, 3, 5, 7) for
               metallic ringing, longer pluck decays for sustained
               shimmer, multi-tap delay for room presence. Counters
               cosmic's spookiness by being *crystalline* rather than
               *foggy*.

    wood       Warm/percussive. Rich consecutive harmonics (1..6) for
               body, fast attack and short pluck decays for a struck-
               and-resonant character -- like a marimba/Rhodes hybrid.
               Counters cosmic's spookiness by being *organic and
               physical* rather than *electronic and floating*.

    choir      Breathy/vocal. Each voice uses a formant-shaped harmonic
               spectrum approximating an "ah" vowel (peaks at F1~800 Hz,
               F2~1200 Hz, F3~2500 Hz), with a soft filtered-noise
               breath layer under the pad. Counters cosmic's spookiness
               by being *human* rather than *uninflected*.

The pitch curve for the lab palette uses a trick to make all three NN
ascents read symmetrically: the prefix-interior polyline points are
overridden to ``PEAK_Y`` so the last prefix segment descends 660 -> 330
Hz, setting up the first NN ascent as the same V-shape as the second
and third. The cosmic family doesn't need this trick -- it marks each
peak as a discrete pluck, so all three peaks are inherently symmetric.

Lingering: the audio extends ``LINGER_SECONDS`` past the visual
freeze. Suggested on-screen hold for a splash consumer is
``timing.settled_at + LINGER_SECONDS`` -- the visual is "done"
once the audio has rung to silence.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# numpy and scipy are optional dependencies for the video pipeline
# (the core SVG generation has no runtime dependencies). Keep the
# error message actionable when they're missing -- this script is
# typically the first stage of `make video` to fail on a fresh box.
try:
    import numpy as np
    from scipy.io.wavfile import write
    from scipy.ndimage import gaussian_filter1d
except ImportError as exc:  # pragma: no cover -- import-time guard
    raise SystemExit(
        "Audio synthesis requires NumPy and SciPy. Install with:\n"
        "    pip install numpy scipy\n"
        "Or, with Poetry, install the video group:\n"
        "    poetry install --with video"
    ) from exc

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = REPO_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nilnot_logo.animation import _signal_paths, _signal_timing
from nilnot_logo.concepts import LATTICE_MUSE
from nilnot_logo.config import DEFAULT_CONFIG
from nilnot_logo.geometry import Point


SAMPLE_RATE = 44_100
LINGER_SECONDS = 1.80
PITCH_SMOOTH_MS = 30.0

# Pitch mapping for the swept tone: peaks of the NN map to F_PEAK,
# valleys to F_VALLEY. Chosen as approximate octaves of E
# (E5 ~= 659.26 Hz, E4 ~= 329.63 Hz) so they align harmonically with
# the lab drone (80 Hz / 160 Hz, also approximate E pedals).
PEAK_Y = 355.0
VALLEY_Y = 565.0
F_PEAK = 660.0
F_VALLEY = 330.0


# --------------------------------------------------------------------------- #
# Envelopes
# --------------------------------------------------------------------------- #


def _adsr_envelope(
    n_samples: int,
    *,
    start: float,
    attack: float,
    sustain_until: float,
    release_until: float,
    peak: float,
) -> np.ndarray:
    """Linear ADSR-shaped envelope sampled at ``SAMPLE_RATE``."""
    env = np.zeros(n_samples)
    a_n = int(attack * SAMPLE_RATE)
    s0 = int(start * SAMPLE_RATE)
    s1 = int(sustain_until * SAMPLE_RATE)
    r1 = int(release_until * SAMPLE_RATE)
    a_end = min(s0 + a_n, s1, n_samples)
    if s0 < a_end:
        env[s0:a_end] = np.linspace(0.0, peak, a_end - s0)
    if a_end < min(s1, n_samples):
        env[a_end : min(s1, n_samples)] = peak
    if s1 < min(r1, n_samples):
        env[s1 : min(r1, n_samples)] = np.linspace(peak, 0.0, min(r1, n_samples) - s1)
    return env


def _exp_decay(n_samples: int, *, start: float, length: float, peak: float) -> np.ndarray:
    """Exponential decay envelope from ``start`` for ``length`` seconds."""
    env = np.zeros(n_samples)
    s = int(start * SAMPLE_RATE)
    n = min(int(length * SAMPLE_RATE), n_samples - s)
    if n > 0:
        env[s : s + n] = peak * np.exp(-np.linspace(0.0, 5.0, n))
    return env


def _attack_then_exp_decay(
    n_samples: int,
    *,
    start: float,
    attack: float,
    decay_length: float,
    peak: float,
) -> np.ndarray:
    """Linear attack to peak, then exponential decay."""
    env = np.zeros(n_samples)
    s0 = int(start * SAMPLE_RATE)
    a_end = min(s0 + int(attack * SAMPLE_RATE), n_samples)
    d_end = min(a_end + int(decay_length * SAMPLE_RATE), n_samples)
    if s0 < a_end:
        env[s0:a_end] = np.linspace(0.0, peak, a_end - s0)
    if a_end < d_end:
        env[a_end:d_end] = peak * np.exp(-np.linspace(0.0, 5.0, d_end - a_end))
    return env


# --------------------------------------------------------------------------- #
# Pitch curves
# --------------------------------------------------------------------------- #


def _y_to_pitch(y: float) -> float:
    """Linear y -> pitch mapping. y=PEAK_Y -> F_PEAK; y=VALLEY_Y -> F_VALLEY."""
    return F_PEAK + (y - PEAK_Y) * (F_VALLEY - F_PEAK) / (VALLEY_Y - PEAK_Y)


def _build_audio_polyline(paths) -> tuple[Point, ...]:
    """Override prefix-interior y values to make the first NN ascent V-shaped.

    Without this, the prefix's natural y-curve produces a slow rise into
    the first NN vertex, so the first ascent reads as the climax of a
    long glissando rather than as the bottom-up V the second and third
    ascents form (those are preceded by the diagonal descents 660 -> 330
    of the first and second N respectively).

    The fix: pin every prefix-interior point to ``PEAK_Y``. The prefix
    scope tone is then held at F_PEAK throughout, and the *last* prefix
    segment (interior_last -> mark_first) naturally interpolates
    PEAK_Y -> VALLEY_Y, producing the descent 660 -> 330 right before
    the first NN ascent. All three ascents become identical V-shapes.

    The very first prefix point's pitch isn't audible because the
    scope tone fades in over its first few hundred milliseconds, so
    the pinning is sonically benign at the start.
    """
    n_prefix = len(paths.prefix)
    audio_points = list(paths.motion)
    # Override interior prefix points (every prefix point except the last,
    # which equals the first mark vertex and must keep its mark-side y).
    for i in range(max(0, n_prefix - 1)):
        p = audio_points[i]
        audio_points[i] = Point(p.x, PEAK_Y)
    return tuple(audio_points)


def _polyline_pitch_curve_with_hold(
    points: tuple[Point, ...],
    *,
    t_start: float,
    t_end: float,
    hold_pitch: float,
    n_samples: int,
) -> np.ndarray:
    """Sample pitch along ``points`` over [t_start, t_end], then hold.

    Returns a frequency curve of length ``n_samples``. Inside the active
    window the curve is the polyline-interpolated y -> pitch mapping
    with each segment given an equal time slice. Outside the window
    *after* ``t_end`` the curve is held at ``hold_pitch`` (so the scope
    tone has a fundamental to ring out on during the linger). Outside
    the window *before* ``t_start`` the curve is zero.

    Then the whole curve is Gaussian-smoothed (``PITCH_SMOOTH_MS``) so
    the sharp pitch direction reversals at vertices become rounded
    peaks. Without this each vertex produces a small audible glitch
    where the rate of pitch change reverses instantly.
    """
    curve = np.zeros(n_samples)
    if len(points) < 2 or t_end <= t_start:
        return curve

    n_segments = len(points) - 1
    seg_dt = (t_end - t_start) / n_segments
    for i in range(n_segments):
        seg_start = t_start + i * seg_dt
        seg_end = seg_start + seg_dt
        s = int(seg_start * SAMPLE_RATE)
        e = int(seg_end * SAMPLE_RATE)
        if e <= s or s >= n_samples:
            continue
        e = min(e, n_samples)
        f0 = _y_to_pitch(points[i].y)
        f1 = _y_to_pitch(points[i + 1].y)
        curve[s:e] = np.linspace(f0, f1, e - s)

    # Hold past t_end so the scope tone has something to ring out on.
    s_end = int(t_end * SAMPLE_RATE)
    if s_end < n_samples:
        curve[s_end:] = hold_pitch

    sigma_samples = PITCH_SMOOTH_MS / 1000.0 * SAMPLE_RATE
    curve = gaussian_filter1d(curve, sigma=sigma_samples, mode="nearest")

    # Restore zeros before t_start so smoothing doesn't leak pitch
    # backwards into silent regions.
    s_start = int(t_start * SAMPLE_RATE)
    curve[:s_start] = 0.0
    return curve


# --------------------------------------------------------------------------- #
# Oscillators
# --------------------------------------------------------------------------- #


def _swept_sine(t: np.ndarray, freq_curve: np.ndarray) -> np.ndarray:
    """Sine wave whose instantaneous frequency follows ``freq_curve``."""
    dt = 1.0 / SAMPLE_RATE
    phase = 2.0 * np.pi * np.cumsum(freq_curve) * dt
    return np.sin(phase)


def _detuned_pair(t: np.ndarray, freq_curve: np.ndarray, *, cents: float = 3.0) -> np.ndarray:
    """Two slightly-detuned oscillators summed -- chorus warmth."""
    factor_up = 2.0 ** (cents / 1200.0)
    factor_down = 2.0 ** (-cents / 1200.0)
    return 0.5 * (
        _swept_sine(t, freq_curve * factor_up)
        + _swept_sine(t, freq_curve * factor_down)
    )


# --------------------------------------------------------------------------- #
# Texture voices for cosmic-family palettes
# --------------------------------------------------------------------------- #
#
# Each ``_<texture>_voice(freq, t)`` returns a single voice at frequency
# ``freq`` with a distinctive timbre. The three textures vary the
# harmonic content of an otherwise identical sine-additive synthesis:
#
#   glass   odd harmonics only (1, 3, 5, 7) -- bell/metallic transparency
#   wood    rich consecutive harmonics (1..6) -- warm percussive body
#   vowel   harmonics shaped by vocal formants -- breathy/human
#
# All voices are scaled by their max-amplitude sum so a peak amplitude
# of 1 in the source corresponds to roughly 1 in the output, keeping
# the per-pluck amplitude budget consistent across textures.


def _glass_voice(freq: float, t: np.ndarray) -> np.ndarray:
    """Glass timbre: fundamental + odd harmonics for transparent ringing."""
    return (
        np.sin(2 * np.pi * freq * t)
        + 0.22 * np.sin(2 * np.pi * freq * 3.0 * t)
        + 0.12 * np.sin(2 * np.pi * freq * 5.0 * t)
        + 0.05 * np.sin(2 * np.pi * freq * 7.0 * t)
    ) / 1.39


def _wood_voice(freq: float, t: np.ndarray) -> np.ndarray:
    """Wood timbre: rich consecutive harmonics for warm percussive body."""
    return (
        np.sin(2 * np.pi * freq * t)
        + 0.45 * np.sin(2 * np.pi * freq * 2.0 * t)
        + 0.30 * np.sin(2 * np.pi * freq * 3.0 * t)
        + 0.18 * np.sin(2 * np.pi * freq * 4.0 * t)
        + 0.10 * np.sin(2 * np.pi * freq * 5.0 * t)
        + 0.05 * np.sin(2 * np.pi * freq * 6.0 * t)
    ) / 2.08


_VOWEL_FORMANTS_AH = ((800.0, 280.0), (1200.0, 320.0), (2500.0, 500.0))


def _vowel_voice(freq: float, t: np.ndarray) -> np.ndarray:
    """Vowel timbre: harmonic spectrum shaped by vocal formants.

    Approximates a loose "ah" vowel by additive synthesis where each
    harmonic's amplitude is determined by its proximity to the
    formants F1 ~ 800 Hz, F2 ~ 1200 Hz, F3 ~ 2500 Hz, with a general
    rolloff for higher harmonics. Cheaper than convolutional formant
    filtering and good enough for pad/pluck use.
    """
    out = np.sin(2 * np.pi * freq * t)
    # Cap harmonic search at a sensible top frequency to avoid both
    # aliasing and pile-up of inaudibly-soft contributions.
    max_n = min(int(5500.0 / freq), 18)
    for n in range(2, max_n + 1):
        f_n = freq * n
        amp = 0.0
        for f_form, bw in _VOWEL_FORMANTS_AH:
            d = abs(f_n - f_form)
            if d < bw:
                amp += (1.0 - d / bw) * 0.55
        amp *= 1.0 / (1.0 + 0.4 * (n - 1))
        if amp > 0.01:
            out += amp * np.sin(2 * np.pi * f_n * t)
    return out / 2.5


def _multi_tap_delay(
    signal: np.ndarray, n_samples: int, taps: tuple,
) -> np.ndarray:
    """Apply a multi-tap delay to ``signal`` for spaciousness.

    ``taps`` is a sequence of ``(delay_seconds, amplitude)`` pairs.
    The output is the sum of delayed/scaled copies. Returned alone --
    callers add it back to the dry signal at their preferred ratio.

    A cheap stand-in for proper convolutional reverb. Three taps at
    ~50/130/210 ms with falling amplitudes give a decent room-ish
    feel without the cost or footprint of a real impulse response.
    """
    result = np.zeros(n_samples)
    for delay_s, amp in taps:
        d = int(delay_s * SAMPLE_RATE)
        if d < n_samples:
            delayed = np.zeros(n_samples)
            delayed[d:] = signal[: n_samples - d]
            result += delayed * amp
    return result


# --------------------------------------------------------------------------- #
# Palette: lab v3
# --------------------------------------------------------------------------- #


def synthesize_lab(timing, paths, t: np.ndarray, n_samples: int) -> np.ndarray:
    audio = np.zeros(n_samples)

    # 1. Equipment drone: 80 Hz + 160 Hz octave, swelling in over the
    #    prefix and fading during the cross-fade.
    drone_env = _adsr_envelope(
        n_samples,
        start=timing.begin,
        attack=0.30,
        sustain_until=timing.trace_end,
        release_until=timing.settled_at,
        peak=0.15,
    )
    audio += drone_env * (np.sin(2 * np.pi * 80.0 * t) + 0.55 * np.sin(2 * np.pi * 160.0 * t))

    # 2. Continuous scope tone. Pitch follows the (overridden) polyline
    #    through trace_end, then holds at F_PEAK and rings out through
    #    the linger. There is no separate "resolution event" -- the
    #    same voice that swept the trace is the one ringing out.
    audio_points = _build_audio_polyline(paths)
    pitch_curve = _polyline_pitch_curve_with_hold(
        audio_points,
        t_start=timing.begin,
        t_end=timing.trace_end,
        hold_pitch=F_PEAK,
        n_samples=n_samples,
    )
    scope_voice = _detuned_pair(t, pitch_curve, cents=3.0)

    # Envelope: linear ramp in, sustain, exponential decay through linger.
    scope_env = np.zeros(n_samples)
    s_begin = int(timing.begin * SAMPLE_RATE)
    s_attack_end = min(int((timing.begin + 0.10) * SAMPLE_RATE), n_samples)
    s_trace_end = int(timing.trace_end * SAMPLE_RATE)
    if s_begin < s_attack_end:
        scope_env[s_begin:s_attack_end] = np.linspace(0.0, 0.22, s_attack_end - s_begin)
    if s_attack_end < s_trace_end:
        scope_env[s_attack_end:s_trace_end] = 0.22
    if s_trace_end < n_samples:
        scope_env[s_trace_end:] = 0.22 * np.exp(-np.linspace(0.0, 4.0, n_samples - s_trace_end))
    audio += scope_env * scope_voice

    # 3. Octave-below companion. Same pitch_curve / 2.0 (so it follows
    #    the scope an octave down), but with an envelope that's silent
    #    until trace_end, then ramps in over 300 ms and decays through
    #    the linger. Adds body to the held tone without introducing a
    #    new spectral event at the landing.
    octave_voice = _detuned_pair(t, pitch_curve / 2.0, cents=3.0)
    octave_env = np.zeros(n_samples)
    s_oct_full = min(int((timing.trace_end + 0.30) * SAMPLE_RATE), n_samples)
    if s_trace_end < s_oct_full:
        octave_env[s_trace_end:s_oct_full] = np.linspace(0.0, 0.16, s_oct_full - s_trace_end)
    if s_oct_full < n_samples:
        octave_env[s_oct_full:] = 0.16 * np.exp(-np.linspace(0.0, 3.5, n_samples - s_oct_full))
    audio += octave_env * octave_voice

    return audio


# --------------------------------------------------------------------------- #
# Palette: cosmic
# --------------------------------------------------------------------------- #


def synthesize_cosmic(timing, paths, t: np.ndarray, n_samples: int) -> np.ndarray:
    """Cosmic / pad palette: contemplative atmosphere.

    Replaces the continuous oscilloscope tone with a sustained low chord
    pad and discrete soft bell plucks at each NN peak. The three plucks
    form an ascending A minor arpeggio (A4, C5, E5), so each peak gets
    its own distinct musical identity while the underlying pad provides
    harmonic glue. The third pluck rings out longest, naturally
    extending into the linger; a sustained A minor triad fades in
    behind it for harmonic resolution.

    Symmetric ascents are structurally guaranteed in this palette: all
    three peaks are marked the same way, so there is no asymmetry to
    fix between the first and the others.

    The prefix wave is unmarked except for the pad swelling in -- the
    cosmic feel is more "the signal is arriving from far away" than
    "the lab equipment is on."
    """
    audio = np.zeros(n_samples)

    # 1. Pad bed: A2 + E3 + A3 ("no third" power-chord-ish bed). The
    #    missing C leaves harmonic room for the plucks to define the
    #    minor color. Slow attack so the pad emerges, sustained through
    #    the trace, very slow release through the entire linger.
    pad_chord = (
        np.sin(2 * np.pi * 110.0 * t)              # A2
        + 0.70 * np.sin(2 * np.pi * 165.0 * t)     # E3 (perfect fifth)
        + 0.50 * np.sin(2 * np.pi * 220.0 * t)     # A3 (octave)
    ) / 2.20

    pad_env = _adsr_envelope(
        n_samples,
        start=timing.begin,
        attack=0.50,
        sustain_until=timing.trace_end + 0.20,
        release_until=n_samples / SAMPLE_RATE,
        peak=0.16,
    )
    audio += pad_env * pad_chord

    # 2. Three bell plucks at the NN peaks: A4, C5, E5 (ascending A minor).
    #    The peaks land at the *end* of the ascending mark segments
    #    (segments 0, 2, 4 of the mark, each mark_duration/5 long).
    seg_dur = timing.mark_duration / 5.0
    peak_times = (
        timing.mark_begin + 1 * seg_dur,
        timing.mark_begin + 3 * seg_dur,
        timing.mark_begin + 5 * seg_dur,  # = timing.trace_end
    )
    pluck_pitches = (440.00, 523.25, 659.26)  # A4, C5, E5
    pluck_decays = (0.60, 0.80, 1.60)         # third rings into the linger
    pluck_peaks = (0.20, 0.22, 0.26)          # third slightly louder for emphasis

    for time, pitch, decay, peak_amp in zip(peak_times, pluck_pitches, pluck_decays, pluck_peaks):
        # Soft pluck timbre: fundamental + clean octave only. No
        # inharmonic partials -- those are what made the v2 chime
        # brittle and high-pitched.
        pluck_voice = (
            np.sin(2 * np.pi * pitch * t)
            + 0.25 * np.sin(2 * np.pi * pitch * 2.0 * t)
        ) / 1.25
        pluck_env = _attack_then_exp_decay(
            n_samples, start=time, attack=0.012, decay_length=decay, peak=peak_amp,
        )
        audio += pluck_env * pluck_voice

    # 3. Sustained linger chord: A4 + C5 + E5 (full A minor triad)
    #    fades in 400 ms after the third pluck and decays through the
    #    rest of the audio. Reinforces the harmonic identity established
    #    by the plucks instead of introducing a new sound.
    linger_chord = (
        np.sin(2 * np.pi * 440.00 * t)              # A4
        + 0.60 * np.sin(2 * np.pi * 523.25 * t)     # C5
        + 0.45 * np.sin(2 * np.pi * 659.26 * t)     # E5
    ) / 2.05

    linger_env = np.zeros(n_samples)
    s_linger_start = int(timing.trace_end * SAMPLE_RATE)
    s_linger_full = min(int((timing.trace_end + 0.40) * SAMPLE_RATE), n_samples)
    if s_linger_start < s_linger_full:
        linger_env[s_linger_start:s_linger_full] = np.linspace(
            0.0, 0.14, s_linger_full - s_linger_start,
        )
    if s_linger_full < n_samples:
        linger_env[s_linger_full:] = 0.14 * np.exp(
            -np.linspace(0.0, 4.0, n_samples - s_linger_full),
        )
    audio += linger_env * linger_chord

    return audio


# --------------------------------------------------------------------------- #
# Cosmic cadence variants: same voice as cosmic, different note choices
# --------------------------------------------------------------------------- #
#
# These three palettes use cosmic's exact timbre (pure sine pad and
# linger, sine + 0.25 octave plucks) but vary the *note choices* of
# the plucks and the linger triad. They isolate the cadence from the
# texture so the listener can A/B/C only the melodic content.
#
# The motivating observation is that an ascending A4 -> C5 -> E5
# arpeggio in A minor reads as sinister regardless of timbre -- the
# minor third + ascending shape is structurally what creates the
# horror-film tolling feel. The three variants address it from
# different angles:
#
#   bright   A4 -> C#5 -> E5 (A major arpeggio).
#            Direct fix: same shape, major third instead of minor.
#
#   open     A4 -> D5 -> E5 (sus4 motion, no third).
#            Avoids the third entirely, leaving an open/hymn-like
#            feel that's neither major nor minor.
#
#   anchor   A3 -> A4 -> A5 (octaves of the tonic).
#            Avoids the *arpeggio shape* entirely. Each peak is the
#            same pitch class; the audio "ascends" only by octave,
#            i.e. by intensification rather than melodic motion.
#            The third pluck (A5) is the brightest and lands at the
#            visual landing point.


def _cosmic_with_pitches(
    timing, paths, t: np.ndarray, n_samples: int,
    *,
    pluck_pitches: tuple[float, float, float],
    linger_amps: tuple[float, float, float] = (1.0, 0.6, 0.45),
    pluck_attack: float = 0.012,
    pad_voice_amps: tuple[float, float, float] = (1.0, 0.70, 0.50),
) -> np.ndarray:
    """Cosmic synthesis parameterized by pluck pitches.

    Same architecture and timbre as ``synthesize_cosmic``: pure-sine
    A2-E3-A3 pad bed, sine + 0.25 octave plucks at the three NN peaks,
    pure-sine linger triad at the same pitches.

    Parameters that callers may tune:
        pluck_pitches    -- the three pluck frequencies (Hz)
        linger_amps      -- relative amplitudes of the linger triad
                            voices, normalized by sum (defaults match
                            cosmic). Pass smaller weights for high
                            voices in extreme registers (e.g. anchor).
        pluck_attack     -- pluck-envelope attack length in seconds.
                            Default 0.012 matches cosmic. Use 0.003
                            for a sharper, more percussive onset that
                            makes plucks feel more distinct without
                            increasing pitch or volume.
        pad_voice_amps   -- relative amplitudes of the pad's three
                            voices (A2, E3, A3), normalized by sum.
                            Default (1.0, 0.70, 0.50) matches cosmic.
                            When plucks pitch into the pad's range,
                            reducing the corresponding pad voice gives
                            the plucks sonic space without changing
                            their pitch or amplitude.
    """
    audio = np.zeros(n_samples)

    # 1. Pad bed: A2-E3-A3, normalized by sum of amplitudes.
    pad_freqs = (110.0, 165.0, 220.0)
    sum_pad_amps = sum(pad_voice_amps)
    pad_chord = sum(
        amp * np.sin(2 * np.pi * freq * t)
        for freq, amp in zip(pad_freqs, pad_voice_amps)
    ) / sum_pad_amps
    pad_env = _adsr_envelope(
        n_samples,
        start=timing.begin,
        attack=0.50,
        sustain_until=timing.trace_end + 0.20,
        release_until=n_samples / SAMPLE_RATE,
        peak=0.16,
    )
    audio += pad_env * pad_chord

    # 2. Three plucks at the configured pitches, cosmic's timbre.
    seg_dur = timing.mark_duration / 5.0
    peak_times = (
        timing.mark_begin + 1 * seg_dur,
        timing.mark_begin + 3 * seg_dur,
        timing.mark_begin + 5 * seg_dur,  # = timing.trace_end
    )
    pluck_decays = (0.60, 0.80, 1.60)
    pluck_peaks = (0.20, 0.22, 0.26)

    for pluck_time, pitch, decay, peak_amp in zip(peak_times, pluck_pitches, pluck_decays, pluck_peaks):
        pluck_voice = (
            np.sin(2 * np.pi * pitch * t)
            + 0.25 * np.sin(2 * np.pi * pitch * 2.0 * t)
        ) / 1.25
        pluck_env = _attack_then_exp_decay(
            n_samples, start=pluck_time, attack=pluck_attack,
            decay_length=decay, peak=peak_amp,
        )
        audio += pluck_env * pluck_voice

    # 3. Linger: pure-sine triad at the pluck pitches with configurable
    #    amplitude weights, normalized by sum-of-amps so loudness stays
    #    consistent regardless of the weight choices.
    sum_amps = sum(linger_amps)
    linger_chord = sum(
        amp * np.sin(2 * np.pi * pitch * t)
        for pitch, amp in zip(pluck_pitches, linger_amps)
    ) / sum_amps

    linger_env = np.zeros(n_samples)
    s_start = int(timing.trace_end * SAMPLE_RATE)
    s_full = min(int((timing.trace_end + 0.40) * SAMPLE_RATE), n_samples)
    if s_start < s_full:
        linger_env[s_start:s_full] = np.linspace(0.0, 0.14, s_full - s_start)
    if s_full < n_samples:
        linger_env[s_full:] = 0.14 * np.exp(
            -np.linspace(0.0, 4.0, n_samples - s_full),
        )
    audio += linger_env * linger_chord

    return audio


def synthesize_bright(timing, paths, t: np.ndarray, n_samples: int) -> np.ndarray:
    """Bright: cosmic timbre with an A *major* arpeggio (A4-C#5-E5)."""
    return _cosmic_with_pitches(
        timing, paths, t, n_samples,
        pluck_pitches=(440.00, 554.37, 659.26),  # A4, C#5, E5
    )


def synthesize_open(timing, paths, t: np.ndarray, n_samples: int) -> np.ndarray:
    """Open: cosmic timbre with sus4 motion (A4-D5-E5), no third."""
    return _cosmic_with_pitches(
        timing, paths, t, n_samples,
        pluck_pitches=(440.00, 587.33, 659.26),  # A4, D5, E5
    )


def synthesize_anchor(timing, paths, t: np.ndarray, n_samples: int) -> np.ndarray:
    """Anchor: cosmic timbre with octaves of A (A3-A4-A5).

    Each peak is the *same pitch class*, just an octave higher. There
    is no arpeggio shape -- the audio "ascends" only by intensification.
    Linger amplitudes dampen the high A5 so it doesn't dominate.
    """
    return _cosmic_with_pitches(
        timing, paths, t, n_samples,
        pluck_pitches=(220.00, 440.00, 880.00),  # A3, A4, A5
        linger_amps=(1.0, 0.55, 0.25),
    )


def synthesize_warm(timing, paths, t: np.ndarray, n_samples: int) -> np.ndarray:
    """Warm: ``bright`` cadence dropped one octave, with sharpened attacks.

    Same A major arpeggio shape as ``bright`` but pitched A3-C#4-E4
    instead of A4-C#5-E5. This moves the fundamental energy from the
    upper-mid range (440-660 Hz) into the low-mid range (220-330 Hz),
    and pushes the octave-harmonic content out of the human ear's
    "shrill" sensitivity band (was 880-1320 Hz; now 440-660 Hz, where
    bright's fundamentals were -- a register we already know reads as
    warm rather than piercing).

    Two refinements over the naive octave-down:

    1. Pluck attack is shortened from 12 ms to 3 ms. The ear reads
       a 3 ms ramp as essentially instantaneous onset, which makes
       each peak feel like a clear "strike" event. Pure temporal
       change with no consequence to pitch or volume.

    2. The pad's A3 voice (220 Hz) is dropped from 0.50 to 0.20 in
       the chord weights. Pluck 1 lands at A3, so without this the
       pluck's fundamental shares frequency with the pad's top voice
       and pluck 1's identity blurs into the bed. With the reduction
       the pluck fundamental dominates that frequency cleanly.
       Plucks 2 (C#4) and 3 (E4) already had clear sonic space.
    """
    return _cosmic_with_pitches(
        timing, paths, t, n_samples,
        pluck_pitches=(220.00, 277.18, 329.63),  # A3, C#4, E4
        pluck_attack=0.003,
        pad_voice_amps=(1.0, 0.70, 0.20),
    )


# --------------------------------------------------------------------------- #
# Cosmic-family palettes: shared synthesis helper
# --------------------------------------------------------------------------- #


def _cosmic_family(
    timing, paths, t: np.ndarray, n_samples: int,
    *,
    voice_fn,
    pluck_decays: tuple[float, float, float] = (0.60, 0.80, 1.60),
    pluck_peaks: tuple[float, float, float] = (0.20, 0.22, 0.26),
    pluck_attack: float = 0.012,
    pad_peak: float = 0.16,
    linger_peak: float = 0.14,
    linger_decay_const: float = 4.0,
    delay_taps: tuple = (),
    breath_amp: float = 0.0,
    breath_seed: int = 137,
) -> np.ndarray:
    """Render a cosmic-family palette parameterized by a voice timbre.

    The architecture is fixed: an A power-chord pad bed (A2-E3-A3) swelling
    in over the prefix, three peak-aligned plucks tuned to the ascending
    A minor arpeggio (A4, C5, E5), and a linger triad (A4+C5+E5) that
    fades in behind the third pluck and decays through the rest of the
    audio. ``voice_fn(freq, t)`` produces a single voice at ``freq``;
    its harmonic content defines the palette's *texture*.

    Optional features:
        ``delay_taps``  -- multi-tap delay applied to the plucks for
                           spaciousness/shimmer (added to the dry pluck signal)
        ``breath_amp``  -- amplitude of a low-passed white-noise layer
                           riding alongside the pad, for breathy textures
                           (deterministic via ``breath_seed``)
    """
    audio = np.zeros(n_samples)

    # 1. Pad bed: A2 + E3 + A3 (open fifth, no third)
    pad_chord = (
        voice_fn(110.0, t)
        + 0.70 * voice_fn(165.0, t)
        + 0.50 * voice_fn(220.0, t)
    ) / 2.20
    pad_env = _adsr_envelope(
        n_samples,
        start=timing.begin,
        attack=0.50,
        sustain_until=timing.trace_end + 0.20,
        release_until=n_samples / SAMPLE_RATE,
        peak=pad_peak,
    )
    audio += pad_env * pad_chord

    # Optional breath layer (low-passed noise) under the pad
    if breath_amp > 0.0:
        rng = np.random.default_rng(seed=breath_seed)
        noise = rng.normal(0.0, 1.0, n_samples)
        breath = gaussian_filter1d(noise, sigma=30.0)
        peak_b = max(float(np.abs(breath).max()), 1e-9)
        breath = breath / peak_b
        audio += pad_env * (breath_amp * breath)

    # 2. Three peak-aligned plucks: A4, C5, E5 (A minor arpeggio)
    seg_dur = timing.mark_duration / 5.0
    peak_times = (
        timing.mark_begin + 1 * seg_dur,
        timing.mark_begin + 3 * seg_dur,
        timing.mark_begin + 5 * seg_dur,  # = timing.trace_end
    )
    pluck_pitches = (440.00, 523.25, 659.26)

    pluck_signal = np.zeros(n_samples)
    for pluck_time, pitch, decay, peak_amp in zip(peak_times, pluck_pitches, pluck_decays, pluck_peaks):
        pluck_voice = voice_fn(pitch, t)
        pluck_env = _attack_then_exp_decay(
            n_samples, start=pluck_time, attack=pluck_attack,
            decay_length=decay, peak=peak_amp,
        )
        pluck_signal += pluck_env * pluck_voice

    # Optional multi-tap delay on the pluck signal for spaciousness
    if delay_taps:
        pluck_signal = pluck_signal + _multi_tap_delay(pluck_signal, n_samples, delay_taps)

    audio += pluck_signal

    # 3. Linger triad: A4 + C5 + E5
    linger_chord = (
        voice_fn(440.00, t)
        + 0.60 * voice_fn(523.25, t)
        + 0.45 * voice_fn(659.26, t)
    ) / 2.05

    linger_env = np.zeros(n_samples)
    s_start = int(timing.trace_end * SAMPLE_RATE)
    s_full = min(int((timing.trace_end + 0.40) * SAMPLE_RATE), n_samples)
    if s_start < s_full:
        linger_env[s_start:s_full] = np.linspace(0.0, linger_peak, s_full - s_start)
    if s_full < n_samples:
        linger_env[s_full:] = linger_peak * np.exp(
            -np.linspace(0.0, linger_decay_const, n_samples - s_full),
        )
    audio += linger_env * linger_chord

    return audio


# --------------------------------------------------------------------------- #
# Palette: glass (cosmic-family, bright/transparent texture)
# --------------------------------------------------------------------------- #


def synthesize_glass(timing, paths, t: np.ndarray, n_samples: int) -> np.ndarray:
    """Glass: cosmic architecture with a bright crystalline texture.

    Uses ``_glass_voice`` (fundamental + odd harmonics) for every voice,
    producing a metallic ringing quality. Slightly longer pluck decays
    than cosmic for sustained shimmer, plus multi-tap delay for room
    presence.
    """
    return _cosmic_family(
        timing, paths, t, n_samples,
        voice_fn=_glass_voice,
        pluck_decays=(0.80, 1.00, 1.80),
        pluck_peaks=(0.18, 0.20, 0.24),
        pluck_attack=0.008,
        pad_peak=0.14,
        linger_peak=0.13,
        delay_taps=((0.04, 0.22), (0.10, 0.13), (0.18, 0.07)),
    )


# --------------------------------------------------------------------------- #
# Palette: wood (cosmic-family, warm/percussive texture)
# --------------------------------------------------------------------------- #


def synthesize_wood(timing, paths, t: np.ndarray, n_samples: int) -> np.ndarray:
    """Wood: cosmic architecture with a warm percussive texture.

    Uses ``_wood_voice`` (rich consecutive harmonics 1..6) for every
    voice, producing a marimba/Rhodes-hybrid body. Faster attack and
    significantly shorter pluck decays than cosmic give it a percussive
    "struck-then-resonant" character; the linger triad still rings out
    through the lingering.
    """
    return _cosmic_family(
        timing, paths, t, n_samples,
        voice_fn=_wood_voice,
        pluck_decays=(0.32, 0.42, 0.95),
        pluck_peaks=(0.22, 0.24, 0.30),
        pluck_attack=0.005,
        pad_peak=0.15,
        linger_peak=0.14,
    )


# --------------------------------------------------------------------------- #
# Palette: choir (cosmic-family, breathy/vocal texture)
# --------------------------------------------------------------------------- #


def synthesize_choir(timing, paths, t: np.ndarray, n_samples: int) -> np.ndarray:
    """Choir: cosmic architecture with a breathy vocal texture.

    Uses ``_vowel_voice`` (formant-shaped harmonic spectrum approximating
    a loose 'ah') for every voice, plus a soft filtered-noise breath
    layer under the pad. Slower pluck attacks (~25 ms) read as vocal
    swells rather than struck plucks.
    """
    return _cosmic_family(
        timing, paths, t, n_samples,
        voice_fn=_vowel_voice,
        pluck_decays=(0.70, 0.90, 1.80),
        pluck_peaks=(0.18, 0.20, 0.26),
        pluck_attack=0.025,
        pad_peak=0.13,
        linger_peak=0.12,
        breath_amp=0.06,
    )


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #


PALETTES = {
    "lab": synthesize_lab,
    "cosmic": synthesize_cosmic,
    "bright": synthesize_bright,
    "open": synthesize_open,
    "anchor": synthesize_anchor,
    "warm": synthesize_warm,
    "glass": synthesize_glass,
    "wood": synthesize_wood,
    "choir": synthesize_choir,
}


def synthesize_splash_audio(palette: str = "lab") -> tuple[int, np.ndarray]:
    """Return (sample_rate, int16 mono samples) for the splash audio."""
    if palette not in PALETTES:
        known = ", ".join(PALETTES)
        raise ValueError(f"unknown palette: {palette}; known palettes: {known}")

    paths = _signal_paths(LATTICE_MUSE)
    timing = _signal_timing(DEFAULT_CONFIG, paths)
    duration = timing.settled_at + LINGER_SECONDS
    n_samples = int(duration * SAMPLE_RATE)
    t = np.arange(n_samples) / SAMPLE_RATE

    audio = PALETTES[palette](timing, paths, t, n_samples)

    peak = max(float(np.abs(audio).max()), 1e-9)
    audio = audio / peak * 0.85
    return SAMPLE_RATE, (audio * 32767.0).astype(np.int16)


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthesize splash audio")
    parser.add_argument("output", nargs="?", default=None,
                        help="output WAV path (default: assets/generated/splash_audio_<palette>.wav)")
    parser.add_argument("--palette", choices=tuple(PALETTES), default="lab",
                        help="audio palette to synthesize (default: lab)")
    args = parser.parse_args()

    out_path = (
        Path(args.output)
        if args.output
        else (REPO_ROOT / "assets" / "generated" / f"splash_audio_{args.palette}.wav")
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sr, samples = synthesize_splash_audio(args.palette)
    write(str(out_path), sr, samples)
    print(out_path)


if __name__ == "__main__":
    main()
