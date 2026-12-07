# Astral Age — One Minute of Star Magic

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/rahmad-yusdian/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/rahmad-yusdian/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

Entry for the [make.fun bounty "Astral Age Sprint: One Minute of Star Magic"](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c).

A 30-second vertical pilot for an 80s New Age space-magic fantasy series,
made entirely by `make_video.py` — every pixel and every sound is generated
procedurally in code. No borrowed footage, art, music, logos, or characters.

## The film

A hooded traveller stands on a chrome ridge beneath a nebula sky, sigil
burning above the staff. Across eight shots the pilot visits chrome
geometry, a giant rotating sigil over crystal spires, a glowing portal, an
aurora, a ringed-planet eclipse, and a starburst the traveller reaches for —
and ends where it began, with the traveller again, orb aloft, under the
title **ASTRAL AGE**.

## Files

- `video.mp4` — the pilot: 720x1280 vertical, 30.000 s, H.264 + AAC.
- `keyframes.jpg` — the sheet of 8 stills, made from `video.mp4` with the
  exact commands in the competition rules (1004x886, 4x2 tile).
- `make_video.py` — the program that made the video. Run it to regenerate
  `video.mp4` deterministically (fixed seed; two runs are byte-identical):
  `MAKEFUN_OUTPUT_DIR=/tmp/out python3 make_video.py`
- `main.py` — the make.fun entry point (stdlib only): copies `keyframes.jpg`
  to `$MAKEFUN_OUTPUT_DIR/entry.png` and prints the path.

## How it is made

- Visuals: numpy + PIL. Seeded nebula gradients (blurred colour blobs),
  scattered stars with twinkle, chrome polygons with a brushed-metal
  gradient, vector-drawn glowing sigils, a banded ringed planet, crystal
  spires, aurora bands, and a recurring hooded-traveller silhouette drawn
  from shapes. Each shot slowly zooms; sigils and chrome rotate.
- Audio: numpy-written WAV. Four slow synth-pad chords (Am9 – Fmaj7 –
  Cmaj7 – Em7) from detuned sines with a low drone and a quiet pentatonic
  sparkle arpeggio, muxed as AAC.

## Requirements

Python 3.12+, Pillow, numpy, and ffmpeg on PATH. Runtime is about 50 s.

## License

MIT — see `LICENSE`.
