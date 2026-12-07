# SOUND_DESIGN.md — the reasoning behind STELLAR AUDIO's sounds

`SCIENCE.md` documents where the *numbers* come from (darkness,
limiting magnitude, cloud perceptual shaping, moon phase). This
documents something adjacent but different: once a number reaches
`listen/osc_to_sound.py`'s `AudioEngine`, why does it become *this*
sound rather than some other one — and how each sound was actually
heard on the way there. It deliberately mixes theory (consonance,
critical bands, pitch memory) with listening judgments ("less like a
bee, more like an orca"), because most of these choices were
converged on by ear, with the theory explaining why the ear was right
— or catching where it was being misled.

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
voice actually starts reacting to waxing/waning (Part III).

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

---

# Part III — The moon's direction: waxing and waning

Part II gave the moon a voice that reads as a presence rather than a
test tone. Part III is the next question — can that voice tell you
which way the moon is going — and how the answer has been shifting
as each attempt was heard.

## 12. The problem: one hearing, nothing to compare against

A sighted person can tell waxing from waning — lit on the right and
growing toward full, or lit on the left and shrinking (Northern
Hemisphere) — though even that's subtle: a "D" shape *looks* like
"decreasing" and means the opposite, which is why an old Latin saying
calls the moon a liar. By ear, it's harder still. The moon changes too
slowly to hear changing, and a listener hears one night at a time, so
any static difference ("waxing sounds slightly brighter") depends on a
comparison with something that isn't there. Whatever carries
direction has to be a self-contained *gesture* whose shape says
"growing" or "shrinking" on its own.

The voice already spends its main dimension, pitch, on illumination.
How much that pitch can tell a listener is itself limited: without
absolute pitch, people sort isolated tones into only about 5–7
categories (absolute-identification research, Pollack, 1950s), though
memory for the pitch of *familiar* sounds is real and finer than
expected — non-musicians sing familiar songs within a semitone or two
of the original key (Levitin, 1994). The moon spans an octave, roughly
five semitones per new→half→full step, so a regular listener could
plausibly learn coarse phases; nobody hears 70% versus 80%. (References
recalled, not re-checked against the texts.)

## 13. Bending the moon: drift, ornament, swell

The obvious first try was the most literal: let the pitch glide up
slowly when waxing, down when waning — waxing *is* illumination
rising. Heard at half moon, it raised the question that reframed the
whole approach:
*how could you tell 70% illumination from either side if the pitch
has drifted?* A waxing moon sliding up passes through pitches that
belong to other nights. Direction and illumination were fighting over
the same dimension.

The fix was musical: an *ornament*. The moon rests on its true pitch
and every few seconds leans briefly up (waxing) or down (waning), then
returns home — the way an ear hears a melody's structural note
beneath its decoration. Heard at half moon and then across waxing
crescent, waxing gibbous, waning gibbous and waning crescent, it did
its job: the resting pitch still said *where*, the lean said *which
way*. But it didn't sound like the moon anymore — "a little rubbery."
**"The gesture works from a sonification aspect, but in my mind it is
killing some aspect of the moon."**

A third try left pitch alone and shaped loudness instead: a slow swell
with a quick fall (growing) against a quick rise and slow fade, like a
bell ringing out (fading). Measuring it turned up something about the
voice itself — the chorus beating that made the moon sound alive
(§8) already swings its loudness by roughly twice the swell's depth.
The moon already breathes; a loudness gesture has to be heard through
that breathing, and it still bends the voice to say something extra.

## 14. Leave the moon alone

That's the thread running through all three. The moon's character was
hard-won — coaxed over many rounds from a test tone, through "almost
braying," to "less like a bee, more like an orca" — and every cue that bends it to carry a second meaning spends
some of that character. So the direction now is to stop manipulating
the base moon at all and let a *separate*, sparse channel overlay it:
one voice, one job. For that overlay to belong to the moon rather than
read as a new object in the sky, it should sit at a consonant interval
that follows the moon's pitch, and in a register and timbre clear of
both the moon (up to ~560Hz with its overtone) and the stars
(350–900Hz). Everything stays mono for now — a loose preference for
preserving mono over stereo, so nothing leans on spatial cues.

## 15. Landmarks, not a ruler

Separate from direction: can a listener tell *which* phase it is? One
idea was a faint tone at the new-moon pitch for the moon to be heard
against — the mapping makes half moon a perfect fifth above it and
full moon an octave, intervals far easier to recognize than pitches
heard alone. But two sines too close together beat (below ~15Hz
apart) or sound rough (within about one critical band, ~40Hz here),
so the reference would only read cleanly above roughly a third
illumination — and it's a continuous extra voice. A well-known song
that opens on a fifth was briefly floated as a teaching hook and
dropped: it's a song about a *star*, and borrowing star material for
the moon doesn't sit right astronomically.

The favored direction instead: short motifs for **new and full moon
only**. They're exact points, and they carry far higher perceptual
status for sighted people than anything in between — nobody remarks
on a 70% gibbous, everyone notices a full moon. Marking only the
landmarks mirrors how the moon is actually experienced, and gives the
"new moon as calendar event" idea (§10) a shape. Built and heard —
see §17.

## 16. A faint third: major for waxing, minor for waning

Of the overlay shapes on the table (a companion tone that moves, a
short rising/falling figure, a faint major or minor third), the
figure was set aside on purpose — **"I'd preserve note figure for New
Moon and Full Moon motifs"** — and the third went first. It borrows
the oldest musical code for light and dark: a major third reads
bright, a minor third darker, which also echoes the bright and dark
fortnights of the lunar month (*shukla* and *krishna paksha*). The
interval follows the moon: it sits two octaves and a third above
whatever pitch the moon is on (×5 for major, ×4.8 for minor), high
enough to stay clear of the moon and its overtone and, for most of
the month, above the stars. At exactly new and full the moon has no
direction to tell, so the third falls silent for the nights the moon
*looks* new or full (about a day and a half either side) — **"New moon
doesn't have this, nor does full moon, so thats good"** — leaving
those nights free for the landmark motifs.

The first hearing, a steady third held at half moon, settled the
information question straight away but not the listening one: **"I
like it but its not super pleasant to listen to."** A constant extra
tone is a lot to ask of an ear for a whole night. Letting it breathe —
fading in, holding, fading out, then a stretch of silence — fixed the
presence problem, and the direction read cleanly: **"I can tell which
ones waxing (#1) and waning (#2) that's great work."** What was left was
character: **"too distinct and not mellow or ethereal enough."**

The theory explains why. A near-pure tone around 1kHz is, almost
literally, what a test tone is, and the moon's chorus — tuned in fixed
Hz to make a 140–280Hz voice breathe — is a vanishingly small detune
two octaves up, so the overlay came out glassy and exact. Two
remedies seemed obvious, and measurement corrected both before
anything reached the ear. Spreading the voices a few cents apart, like
a synth pad, didn't make the tone smoother — detuned sines always beat;
a wider spread just beats faster. A reverb, the classic sound of
distance, didn't remove the slow waver either (it averages over a
fraction of a second; the waver is slower than that), and a naively
built one quietly colored individual pitches, so the major and minor
thirds came out at different loudnesses — a cue that would have
carried direction by accident. Flattening the reverb's response and
using it wet-only fixed that. Together, the shimmer's quick beating
and the reverb's smearing turned the overlay from a pinpoint into a
haze: **"Very atmospheric."**

The rest was level and pacing, taken in small steps downward, with
each breath made shorter and the silences longer, until: **"I love
it!"** It sits well below the moon and isn't easy to catch in the full
mix — which is intended: **"I also want it not super easy to listen
to,"** and with stars and clouds on, **"it isn't easy but I don't
mind it."** One open caution, in the user's own words: **"I hope its
not because I have better sensitivity since I've been working on
this."** Trained ears do hear faint cues more readily, so it's worth
hearing once through fresh ears before the demo; the level is one
number if it needs to come up.

## 17. Landmarks: a magical full moon, a grungy new moon

The landmark motifs took the note figure that had been held back for
them: short figures that play only on the nights the moon *looks* new
or full — the same ±1.5-day windows where the thirds fall silent, so
the two never overlap — once soon after the window opens and then
every fifteen seconds. Both are built on one note: full moon's pitch
is exactly an octave above new moon's, so the two motifs share the
moon's own pitch class, up in the register the thirds leave free.

Planning them surfaced a piece of astronomy that reshaped the design.
A new moon is never in the night sky — it sits between us and the Sun,
rising and setting with it, its lit face turned away. Followed
strictly, the new-moon motif would almost never play at night. But
§10's reasoning already pointed the other way: new moon matters less
as a light level than as the start of the lunar month, often the most
significant night of the cycle. So both motifs mark the *calendar*,
not the horizon, and play whether or not the moon is up — **"I think
your idea of having the motif nonetheless is extraordinary."** (The
same holds by day: STELLAR AUDIO can run in daylight too — **"you'll
have to pretend sun doesn't exist."**)

The first sketch was plain: three clean notes rising for full moon, a
fifth falling for new. Heard over the real moon, the full-moon figure
already worked but had an unwanted familiarity — **"Full moon is
already good, like a fairy tale washing machine"** — and the request
was to make full moon **"more magical"** and new moon **"more
grungy."** An appliance chime is clean near-pure tones in an evenly
ticking arpeggio; the magic came from undoing exactly that. The notes
now unfold rather than tick (each gap a little longer than the last),
each one shimmers with the same few-cents spread as the thirds — so it
belongs to the same family — with a faint sparkle an octave above, and
is heard mostly through the reverb. New moon went the other way: an
octave lower, a rich saw-like tone driven into saturation, two copies
roughening against each other, a gritty attack, darkened, and drier —
closer, less ethereal. Grit up near 1–2kHz would just have been
shrill; it needed the lower octave to sound grungy. **"I like it!!"**

In the full mix, every fifteen seconds: **"I think its good. A bit
fully populated now, and I'll have to adjust once planets come about
but that's a different battle."**
