# PSYCHOACOUSTICS.md — the reasoning behind STELLAR AUDIO's pitch choices

`SCIENCE.md` documents where the *numbers* come from (darkness,
limiting magnitude, cloud perceptual shaping, moon phase). This
documents something adjacent but different: once a number reaches
`listen/osc_to_sound.py`'s `AudioEngine`, why does it get turned into
*this* sound rather than some other one? The constants in
`LISTEN.md`'s sonic-parameters table are mostly ear-tuned and
un-derived — this is the one piece with an actual rationale behind it,
worth writing down before it's forgotten.

---

## 1. The problem: random pitch, random dissonance

The star-twinkle generator originally picked each grain's frequency
uniform-random across 350–900Hz, with zero relationship between one
grain and the next. That's fine when grains rarely overlap — a solo
tone can't clash with anything. It stops being fine exactly where the
project's own design already concentrates activity: a pristine, dense
sky spawns several overlapping grains at once (see `LISTEN.md`'s
cooldown/`MAX_GRAINS` scaling), and unrelated random frequencies
sounding together routinely produce audible dissonance — the sharp,
"wrong note" clash of a minor second or a tritone landing between two
simultaneous tones.

## 2. Why a pentatonic scale specifically

A **major pentatonic** scale is the ordinary 7-note major scale with
two degrees removed — the 4th and the 7th. Those two are exactly the
ones responsible for the sharpest clashes in tonal music: the 7th sits
a half-step from the octave (strong "leading tone" pull), and the 4th
is a half-step from the 3rd and a tritone from the 7th (the classic
dissonant interval). Remove both, and *every* remaining pairwise
combination among the other five degrees is a third, fourth, fifth, or
sixth — none of which read as "wrong," even picked at random.

This isn't specific to this project — it's the standard reason
pentatonic tunings show up in auto-harmonizing instruments (wind
chimes, kalimbas, toy/children's xylophones, singing bowls): the whole
appeal is that you cannot play a bad note on one. Borrowing that
property here means grain pitch can stay genuinely random (see §4)
without needing compositional judgement to keep it listenable.

**`STAR_PENTATONIC_SCALE`** (`listen/osc_to_sound.py`) is built
programmatically — root `350Hz`, scale degrees at `+0, +2, +4, +7, +9`
semitones, repeated up through `900Hz` (the star grains' existing
frequency ceiling) using equal-temperament ratios
(`freq = root × 2^(semitones/12)`). Currently 8 notes:

```
350.0, 392.9, 441.0, 524.4, 588.6, 700.0, 785.7, 881.9 Hz
```

The root (`350Hz`) was picked only to match the pre-existing frequency
range, not tuned to any particular real-world pitch standard (it isn't
concert pitch, isn't aligned to A440) — worth revisiting if this ever
needs to sit in tune with something else.

## 3. Why blending happens in log-frequency space

Pitch is perceived logarithmically, not linearly in Hz — the
perceptual "distance" between 350Hz and 440Hz (roughly a major third)
is much larger than the distance between 800Hz and 890Hz (a much
smaller interval), despite both being a 90Hz gap. Averaging two raw Hz
values, or measuring "nearest note" by raw Hz difference, would
therefore pick the wrong note near the top of the range and
under-weight small-but-audible differences near the bottom.
`_quantize_toward_scale()` works in `log2(freq)` space for exactly this
reason — see the equal-temperament formula in §2, which is itself
already log-spaced (semitones are equal ratios, not equal Hz steps).

## 4. Why quantization *strength* — not pitch itself — is what's earned

This is the part that came out of an actual disagreement, worth
recording honestly rather than presenting as an obvious design.

One collaborator's position: the piece should be a *sonic experience*
— beautiful, not merely translated data. The other's position: beauty
has to be *earned*, not applied uniformly — a genuinely pristine, dark,
clear night is rare, and if every night sounds equally polished, that
rarity (the actual content of the sonification) is exactly what gets
lost. Not a technical disagreement — an aesthetic/architectural one,
about what the piece is honestly allowed to claim.

The resolution: **quantization strength scales with `density`** (the
same exponential density curve — `_density_curve(darkness)` — that
already governs how many stars are audible at once), rather than being
applied as a constant:

- **Low density** (light-polluted): `strength ≈ 0` — pitch stays
  essentially unconstrained/continuous, the original raw-random
  behavior. This costs nothing audibly, because sparse, rarely-
  overlapping grains can't clash regardless of pitch — there's nothing
  there to be dissonant *with*. Nothing is artificially prettied on an
  ordinary night.
- **High density** (pristine): `strength → 1` — pitch is pulled hard
  toward the nearest pentatonic note, so the frequently-overlapping
  grains that only happen on these nights actually resolve into
  something consonant rather than clashing. Real harmonic richness,
  but only on the nights that earn it.

Each grain still independently rolls a random frequency either way —
`strength` controls how far that random draw is allowed to *pull*
toward the scale, not which specific note gets picked. A given grain
under partial `strength` (e.g. `0.5`) usually lands *near* a scale
note, not exactly on one — see the verification numbers below.

## 5. Verified behavior

Directly measured against the real `_quantize_toward_scale()`
implementation and a live `AudioEngine`, not just reasoned about:

- `strength = 0.0`: output identical to input, for 2000 random draws.
- `strength = 1.0`: 100% of 2000 random draws land exactly on a scale
  note (within floating-point tolerance), using all 8 available notes
  — confirms it's snapping, not collapsing to one fixed pitch.
- `strength = 0.5`: only 2/2000 draws land exactly on a note (as
  expected — partial pull, not binary); average log-frequency distance
  to the nearest scale note roughly halves versus unconstrained
  (`0.0481 → 0.0241`), confirming the pull is proportionate rather
  than all-or-nothing.
- End-to-end through a real `AudioEngine.render_block()` loop:
  `darkness=0.0` produced grains at e.g. `810.5Hz`, `584.7Hz` (off-scale,
  as expected); `darkness=1.0` produced grains exclusively at exact
  scale frequencies (`441.0`, `350.0`, `588.6`, `441.0`, `392.9`,
  `700.0Hz`, ...) — same variety, now constrained.

See `CHANGELOG.md` for the dated entry and what prompted this change.

## 6. Open questions — not yet explored, worth actual research before acting on

Flagging rather than asserting, since none of this has been checked
against real literature yet:

- **Should pitch *register* (not just consonance) track darkness or
  brightness?** Higher pitch is commonly associated with "brightness"
  as a cross-modal metaphor in psychoacoustics research — worth
  actually reading into that literature (search terms: "pitch
  brightness cross-modal correspondence") rather than assuming the
  metaphor holds the way it seems to intuitively.
- **General sonification design principles**, beyond this one
  pitch-specific decision — the standard reference points in that
  field are Kramer's edited volume on auditory display
  (*Auditory Display: Sonification, Audification, and Auditory
  Interfaces*, Santa Fe Institute) and Walker & Nees' theory chapter in
  *The Sonification Handbook* (Hermann, Hunt, Neuhoff, eds.) — worth
  confirming these details independently before citing them further,
  this doc is recalling them from memory, not verified against the
  actual texts.
- **Pitch range narrowing/widening with density**, as a complementary
  (not competing) idea to consonance-by-density — e.g. light-polluted
  nights draw from a tight 2–3-note cluster, pristine nights from the
  full scale. Would make pitch *variety* itself echo the "a few dim
  stars vs. a celestial ocean" contrast, on top of what's built here.
  Not implemented.
- **The moon voice's octave overtone** (`osc_to_sound.py`, added for
  small-speaker audibility — see `CHANGELOG.md`'s moon-audibility
  entries) is arguably the same *family* of decision as this one — an
  octave is the most consonant interval there is, which is exactly why
  it reads as "more of the same tone" rather than a second competing
  pitch. Worth a moment's thought on whether it should be documented
  here in more depth, or whether it's different enough (audibility, not
  consonance) to leave where it is.
