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

# Part I — Star pitch: pentatonic quantization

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
  pitch. Since written, this stopped being purely hypothetical — see
  §7-11 below, where the moon voice got its own multi-round tuning
  pass covering exactly this kind of question.

---

# Part II — Moon voice: detuning and the register-independent beat problem

Same spirit as Part I, different mechanism entirely: this is chorus/
detuning (a timbre decision — how many voices, how far apart, how
static), not scale quantization. Written up in the order it was
actually discovered, including two attempts that didn't fully work,
because the reasoning for *why* they fell short is exactly what led to
the fix that did.

## 7. The "electronic" problem wasn't about pitch placement

The moon voice was a single bare sine plus one phase-locked octave
overtone — reported as "buzzing," "electronic." First hypothesis:
wrong register (140-280Hz is close to where AC hum/motor drones live).
Ruled out in two steps:

- **FFT analysis of the isolated signal**: exactly two clean spectral
  peaks (fundamental + the intended quiet octave), no distortion
  products from the `tanh` limiter or anything else. The complaint
  wasn't synthesis-side impurity.
- **Direct A/B, same waveform, register shifted up** (140-280Hz vs.
  300-600Hz): "its definitely not the pitch yet, its the
  electronic-ness."

That result reframes the actual problem: a perfectly static, perfectly
phase-locked, harmonically-simple two-partial tone is close to the
literal definition of a synthesizer test signal, regardless of which
register it sits in. Purity and stasis are the tell, not pitch.

## 8. Chorus, and why fixed Hz rather than cents

**The fix directionally**: 2-3 slightly detuned copies of the
fundamental+overtone instead of one. This is the standard mechanism
for turning "tone" into "presence" — the beating between
near-identical, slightly-offset pitches is what makes a choir or a
string section read as more than one instrument, versus a single
voice's mathematical purity.

**Getting the detune amount right took two more rounds**, each driven
by specific, diagnosable feedback rather than guessing:

- **Attempt 1 — static ±7 cents.** Feedback: "too oscillatory...
  almost braying." Diagnosed by computing the actual beat frequency
  (the audible pulse rate produced when two close-but-different
  frequencies drift in and out of phase): **0.6-2.3Hz** depending on
  register — slow enough for the ear to lock onto as a distinct,
  regular pulse (essentially tremolo at too slow a rate) rather than
  fuse into thickness. And because the detune was *static* — the same
  fixed offset held forever — that pulse never varied, reading as
  mechanical rather than organic. Real chorus/ensemble effects
  specifically avoid this by never letting the detune sit still.
- **Attempt 2 — smaller (±3c) + slow drift.** Helped ("somewhere in
  between"), but surfaced a second, separate problem: full moon
  specifically was reported "less ok" than new/half. Computed why:
  cents are a *ratio*, so the same cents value produces a beat that
  **scales with the base frequency** — measured **0.73Hz at 140Hz
  (new moon) vs. 1.46Hz at 280Hz (full moon)**, exactly double. Full
  moon sitting an octave above new moon meant it was structurally
  twice as wobbly under any cents-based scheme, not an inconsistent
  ear.
- **Attempt 3 (landed) — fixed Hz offsets, not cents.** `±0.4Hz` base
  offset per side voice, `±0.2Hz` further slow drift on independent
  `11s`/`13s` periods (so the two sides' beats never lock into one
  repeating pattern) — keeps the beat rate **constant regardless of
  register** (`0.8Hz` steady-state, `~1.2Hz` worst-case, everywhere in
  140-280Hz). Confirmed: full moon's wobble dropped to "very slight,"
  consistent with new/half. Direct reaction to the overall chorus
  direction: **"less like a bee, more like an orca."**

## 9. The detuned voices needed their own gain correction

Detuned (near-unison, not unison) voices don't reinforce as strongly
as fully coherent ones — that partial cancellation *is* what produces
the beating in the first place, so it's inherent to the effect, not a
flaw to eliminate. But it meant a naive weight-sum normalization left
the chorused candidate measurably quieter than an equivalent single
voice (~39% down, measured) — an unfair A/B, since "sounds thinner"
would really have meant "is quieter," not an actual timbre difference.
Fixed by numerically converging a gain correction (ratio of measured
RMS, 6 iterations) to `1.6674×`, restoring exact loudness parity.
Verified this generalized beyond the single condition it was derived
from — held within ~4% (below a perceptible difference) independently
checked at three static illumination points.

## 10. The new-moon floor: earned quiet, not earned silence

Same "earned, not decorative" spirit as Part I's density-quantization
work (§4), but arrived at through direct iterative listening rather
than settled in the abstract beforehand. The original `0.10` amplitude
floor gave new moon real, audible presence even at illumination=0,
reported across multiple sessions as "can't hear it, or barely."

Two philosophically different resolutions were genuinely on the table:
lean fully into realism (a real new moon reflects almost no light —
push the floor toward near-silence, matching the original "new moon
should earn almost nothing" language from `v1_redesign.md`'s Feature
3b plan), or prioritize "always at least perceptible" over strict
astronomical accuracy. Landed deliberately in between, via small
increments (`0.10 → 0.14 → 0.18 → 0.22 → 0.26`, `+0.04` steps — small
enough to avoid the overcorrection risk an earlier, unrelated
moon-volume change had already run into once, per that entry in
`CHANGELOG.md`) rather than picked a priori, stopping once new moon
read as appropriately present without erasing the contrast against
full moon entirely (still ~65% of full moon's loudness at `0.26`, down
from ~39% at the original floor — compressed, not flattened).

**Why not just silence, though — the fuller reasoning, surfaced across
a couple of follow-up conversations:**
- **Structural precedent already in this codebase**: the cloud noise
  bed's own `0.03` floor exists for the identical "never fully silent"
  reason (see its code comment). Total silence is ambiguous — new
  moon? below horizon? muted? the whole system stalled? — while a
  faint, present tone confirms the app is alive and tracking a real,
  known state. Same principle behind this session's `⚠ STALE`
  indicator: absence of signal is not itself information.
- **A real astronomical nudge in the same direction**: a new moon
  isn't perfectly dark even in reality — earthshine (sunlight
  reflected off Earth, faintly lighting the moon's dark side, "the old
  moon in the new moon's arms") gives it a little real presence. A
  hard zero would arguably be *less* astronomically honest than a
  soft floor, not more.
- **The deeper one — translation, not transcription.** New moon isn't
  only a light level; it carries real cultural/calendrical weight —
  many lunar and lunisolar calendars (Islamic, Hebrew, Chinese, others)
  mark the start of the month at new moon, historically the trigger
  for sighting-based observances, planting, and tide schedules.
  Culturally it's often the *most* significant night of the cycle, the
  photometric inverse of its own brightness ranking. A purely
  illumination-linear mapping translates the light faithfully but
  discards that significance entirely — and a sonification project has
  both the license and the responsibility to choose what gets
  emphasized, not just transcribe the measurement. The floor increase
  above is a first, modest move in that direction, not a resolution of
  it: new moon is still a quieter point on the *same continuous curve*
  every other phase sits on, not yet a distinct marker/event the way
  its cultural role would suggest. That's real, separate, larger
  design work — deliberately not scoped or started here.

Then re-verified somewhere the isolated tests couldn't show: the
`tanh` limiter is a **shared, final-mix-stage** effect (moon + cloud
noise + star grains all summed together, then limited once — not
per-voice), so a floor tuned with clouds/stars muted might behave
differently once they're actually sharing that limiter. Re-tested with
real cloud noise and real star grains playing simultaneously (the
actual `AudioEngine` class, not reimplemented) — RMS held within ~3%
of the isolated numbers at a representative moderate cloud/star level,
confirming the floor choice generalizes rather than assuming it would.

*Update:* still under-audible at `0.26` on further listening — raised
again to `0.30`. Reasoning unchanged from above; see `CHANGELOG.md` for
that round's specifics.

## 11. Why the demo's moon phase became a static cycle, not a sweep

`demo_sender.py`'s moon illumination originally swept continuously via
a sine wave — for the same reason most of this project's demo
oscillators exist, "so there's something to hear moving." That became
a genuine confound once actually tuning the voice's *timbre*: "the
speed of frequency increasing isn't a feature of my application and is
messing with my head" — the pitch-glide rate itself was competing for
attention with the actual thing being judged (chorus/detune
character), an unrelated variable moving at the same time.

Replaced with a static hold through 4 real lunar phases — New, First
Quarter, Full, Last Quarter — 20s each, repeating: a genuine
simplified lunar cycle, not an arbitrary 4-step loop, so each phase
can be judged purely on its own with nothing else shifting underneath
it. Side benefit: real phase *names* now feed
`sky_model.moon_phase_info()` (the same function `Main.py`/
`stargazer.py` use) for `/moon/phase_index` and `/moon/waxing`, rather
than placeholder numbers — useful groundwork for whenever the moon
voice actually starts reacting to waxing/waning (still open, see
`v1_redesign.md`'s Feature 3b, Layer 2).

Building this surfaced a real, separate, pre-existing bug:
`moon_phase_info()`'s waxing/waning check was substring-based
(`"WAXING" in key`), which silently mislabeled `FIRST_QUARTER` as
non-waxing — that string doesn't literally contain "WAXING" despite
being the exact midpoint of the waxing half of the cycle. Fixed to be
index-based instead (see `SCIENCE.md` §5). Not demo-only: `Main.py`/
`stargazer.py` call this exact function, so real first-quarter moons
were mislabeled before this fix too.

See `CHANGELOG.md` for the dated entries and every verification run
behind the numbers above.
