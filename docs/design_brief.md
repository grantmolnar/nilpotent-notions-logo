# Design Brief: Nilpotent Notions Logo

Nilpotent Notions is a mathematical game and music studio. The identity is minimal, precise, slightly mysterious, and usable both as a studio splash and as a small static mark.

## Core metaphor

The central visual metaphor is nilpotence: repeated application of a structure-preserving transformation eventually collapses the visible state to zero. The animation makes that mathematical meaning legible without placing equations in the public mark.

## Design goals

- Evocative rather than explanatory.
- Mathematical without displaying equations in the final mark.
- Legible at icon size.
- Comfortable on dark game-opening backgrounds.
- Reproducible from source with deterministic generated assets.

## The mark: Lattice Muse

A double-`N` sawtooth monogram in a silver-violet palette. The two `N`s share their inner stroke, forming a continuous zigzag that can be read either as a typographic monogram or as a single oscilloscope trace.

A small violet dot sits at the top of the rightmost `N` -- the landing point of the head-dot in the splash animation, persisted as a static element so the static logo and the resolved splash agree exactly.

The wordmark `Nilpotent Notions LLC` is centered under the `NN`, with a horizontal underline at the same width and centered position. Both static and animated states share their lockup rendering.

## The animation

The splash treats the monogram as a live oscilloscope-style signal:

1. An axis line reveals; a glowing head-dot draws a brief EKG-style prefix wave along the axis.
2. The head-dot rounds the corner and scribes the `NN` sawtooth at exactly the speed at which the trace draws -- the dot stays glued to the leading edge of the trace.
3. The dot parks at the top of the second `N` and cross-fades out as the static lockup cross-fades in. The violet head-dot dissolves into a static violet dot at the same position.
4. The wordmark fades in below.

## Visual language

- Near-black blue background (`#0B0C16`) for splash use.
- Bone-white silver foreground (`#D9D7EE`) for the `NN` mark.
- Muted violet (`#7D72D6`) for the wordmark and the terminal dot.
- Cool accent violet (`#A89EFF`) for the signal trace.
- Dark silver (`#A7A9B8`) for the underline / oscilloscope axis.
- Geometric sans-serif wordmark with browser/system font fallback.

## Open design questions

- Whether the final public mark should include the wordmark or use the icon alone.
- Whether to commission or draw a custom wordmark after the geometry stabilizes.
- Whether the animation should stay silent or be paired with a short audio sting.
