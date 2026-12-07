# CHANGELOG

## 2026-12-06 — new/full landmark motifs

`osc_to_sound.py`: `MOON_MOTIF_*`, **enabled**. Windows reuse the
overlay's silence thresholds (<0.0253 new, >0.9747 full). First onset
2 s after entering, then every 15 s (user asked for 15 over the
proposed 30); started motifs finish. Play regardless of
`above_horizon` (user's call for new moon; same rule applied to full);
silenced by `mute_moon`. Pre-rendered at startup (+~1.46 s), grungy
noise from its own `default_rng(11)` so the stars' random stream is
untouched.

Sketches (moon via `AudioEngine`, overlay on/gated silent, clouds +
stars muted, motif added post-limiter, both RMS-matched at -26 dB over
first 1.5 s):
1. Plain bell-ish notes, root 1120 Hz; full 1120/1400/1680 rising at
   0/0.45/0.9 s, new 1680→1120 at 0/0.7 s. First render came out
   ~32 dB under the moon — raised to -26 dB before playing. Full: "like
   a fairy tale washing machine"; asked full "more magical", new "more
   grungy".
2. Full: gaps 0/0.55/1.25 s, 5-voice cents shimmer, 60 ms attack,
   2.2 s decay, octave sparkle 0.18×, wet 0.8. New: 840→560 Hz at
   0/0.8 s, 8-harmonic saw ×2 at ±7 Hz, tanh(3x), attack noise 0.15,
   1800 Hz low-pass, 1.4 s decay, wet 0.4. Centroids 1392 / 770 Hz.
   "I like it!!"

Engine: gains calibrated through the limiter (3 iterations) to
0.04391 (full) / 0.04120 (new) → -26.00 dB each; waveform correlation
with sketch 0.958 / 0.989 (limiter now applies). Disabled output
sample-identical to the previous engine at 0/50/100% with clouds +
stars. Demo-cycle onsets 2.04, 17.04, 42.05, 57.05 s; none in
quarters. New-moon motif plays below horizon; `m` → peak 0.
1.08 ms/block. Full mix (darkness 0.0209, clouds 0.25): "I think its
good. A bit fully populated now…"

## 2026-12-06 — demo clouds: two fixed levels

`demo_sender.py`: clouds alternate `0.25` / `0.5` perceptual every 30 s
(`CLOUD_LEVELS_PERCEPTUAL`, `CLOUD_HOLD_S`), printing a `[clouds]` line
on each switch. Replaces the sine drift (perceptual 0–0.755, 157 s
period, ~11 s/cycle in the unfiltered-hiss zone below 0.067).
`CLOUD_PERCEPTUAL_GAMMA` and the `math` import removed (unused).
Checked: OSC capture received 0.25 at start; schedule switches at
30/60/90 s.

## 2026-12-06 — waxing/waning overlay (faint major/minor third)

`osc_to_sound.py`: new `MOON_THIRD_*` overlay, **enabled**; handles
`/moon/waxing` (`State.moon_waxing`). Moon voice untouched — with the
overlay disabled, output is sample-identical to the previous commit
(checked every render). All candidates at half moon (210 Hz), clouds +
stars muted, rendered through `AudioEngine`, played via `paplay` with
3 s gaps; waxing/waning clips RMS-matched (≤0.06 dB).

1. Steady third, ×5 / ×4.8, moon's 3-voice fixed-Hz chorus, level
   `0.15×` moon (~-16 dB). "Not super pleasant to listen to."
2. + breathing envelope 3/2/3 s, 12 s cycle. Direction identified;
   "too distinct and not mellow or ethereal enough."
3. 5-voice cents shimmer (dry) — measured, not played: hold-segment
   envelope swing 30–47 dB vs 15 dB (heard), flutter unchanged
   (std/mean 0.42–0.50), beating faster. Swept 4 spreads; none smoother.
   Reverted.
4. Mono partitioned convolution reverb (numpy, no scipy; matches
   direct convolution to 2e-15; 1.15 ms/block = 5% real time). Raw
   noise IR: 650–1450 Hz response ripple std 5.5 dB (range ~50 dB) →
   waxing/waning 6–11 dB apart. 8× magnitude flattening → ripple std
   0.3 dB, still 4.7 dB apart due to dry/wet comb filtering → wet-only:
   ≤0.33 dB across 15–85% illumination. Flutter 0.42 → 0.40 (reverb
   too short-memory for ~1 Hz beating). Gain 0.9856 (RMS-matched to 2).
   Played; no verdict.
5. Shimmer (3, re-added) + reverb (4), then -3 dB and envelope
   4.5/1.5/4.5 s, 14 s cycle. Fast (2–12 Hz) share of waver: 4% (4)
   → 65%. Waxing/waning ≤0.07 dB. "Very atmospheric."
6. -2 dB more (no verdict), then -2 dB more with envelope
   3.5/1/3.5 s, 14 s cycle (6 s silence). "I love it!" Locked:
   `MOON_THIRD_REVERB_GAIN = 0.5757`; locked engine matches the
   approved clip within 1 LSB.

New/full silence gate (`_third_phase_gate`): silent below 0.0253 /
above 0.9747 illumination (±1.5 days at 12.19°/day elongation), full
from 0.0691 / to 0.9309 (±2.5 days), raised cosine; smoothed 5%/block.
Verified: -240 dB at 0/2/98/100%, ~-41 dB in range; half→full jump
fades to -71 dB without a click. Full mix (darkness 0.8, clouds 0.25,
seeded): overlay changes mix RMS by +0.004 dB, peak 0.83 unchanged.
User: "it isn't easy but I don't mind it."

Side finding (not changed): cloud noise is unfiltered white noise below
~6.7% perceptual cloud (kernel_len 1) — centroid 11 kHz, 82% energy
>4 kHz, vs 2.7 kHz / 14% at 0.25.

## 2026-12-06 — Main.py manual location

`Main.py` takes optional `--lat`/`--lon` (both or neither) and
`--name`, or a preset place name (`grandcanyon`, `bryce`, `boston`);
skips IP geolocation when given. Darkness for candidate
contrast sites via `estimate_darkness()`: Bryce Canyon 0.830, Grand
Canyon South Rim 0.745 (Boston 0.021). Tested `--help` and the
mismatched-flag error; no live run (user's listener was active).
Clock fix: AstronomyAPI reads `time` as site-local (reply carried
`-07:00`), but Main.py sent the machine's Eastern clock — Grand Canyon
moon altitude came back -61.56° vs Skyfield's true -38.71°. Moon
request, `/time/*` and sky color now use `site_now()` in the site's
timezone (presets carry one; IP lookup uses ip-api's `timezone`; `--tz`
for manual coordinates; unknown tz falls back to machine clock). After:
API vs Skyfield within 0.4° for all three presets.

## 2026-12-06 — PSYCHOACOUSTICS.md renamed SOUND_DESIGN.md

Docs only. References updated in current docs and `osc_to_sound.py`
comments; older entries below keep the old name.

## 2026-11-20 (2) — docs reorganized

Docs only. `TODO.md` rewritten as concise status; forward-looking
design material moved to new `DESIGN_NOTES.md`; `v1_redesign.md`
marked historical; `PSYCHOACOUSTICS.md` waxing/waning material
rewritten as narrative Part III (§12–15), intro broadened;
`listen/LISTEN.md` stale moon/venv/Bortle passages fixed;
`MAX_INTERFACE.md` no longer claims the Python listener consumes every
address; `CLAUDE.md` doc map and project values updated.

---

## 2026-11-20 — waxing/waning rounds 2–3: anchored ornament, uneven swell

No project code change. Harness as in 2026-11-19 (real `AudioEngine`,
moon only, 10s clips, 0.3s fades, 3s gaps).

**Ornament:** rest on true pitch; per 5.5s cycle 3s rest → 1s lean →
0.5s hold → 1s return, ±50 cents (via illumination), twice per clip.
- Half moon A/B/C, RMS-matched (`0.3264`): rest ~210.3Hz, lean peak
  ~216.0 / ~203.9Hz.
- Four phases, real loudness kept: waxing/waning crescent (illum 0.25,
  rest ~175.3Hz, leans ~180.0 / ~169.9) and gibbous (0.75, ~245.3Hz,
  ~252.0 / ~237.9). Gibbous ≈ +1.6dB over crescent.
- Verdict: works as a gesture, "a little rubbery."

**Uneven swell:** pitch fixed at 210Hz; amplitude via
`/time/night_depth` (night_boost path). 5s cycles — waxing 4s rise /
1s fall, waning 1s / 4s; target −4dB. RMS-matched (`0.3264`).
- Measured with envelopes divided by clip A's (the first, raw
  measurement was contaminated by chorus beating): depth ~3.6dB;
  rise (10–90%) ~2.30s waxing / ~0.62s waning; waning fall ~2.23s.
- **Finding:** the chorus beating alone swings the moon's envelope
  ~7.3dB (25ms frames) — about twice the swell depth.
- No verdict.

---

## 2026-11-19 — waxing/waning round 1: free pitch drift

No project code change. Real `osc_to_sound.AudioEngine` imported and
driven block by block; moon only (clouds/stars muted),
`above_horizon=1`, `is_night=1`, `night_depth=1.0`. Half moon (210Hz);
drift via illumination, linear in cents, 0 → ±50 cents over 10s.

- A default / B waxing / C waning, 0.3s raised-cosine fades, 3s gaps.
- RMS-matched to A (`0.3264`). Drift-via-illumination nudges amplitude
  ≤0.15dB — below JND.
- FFT (1s windows): A ~209.6 → 210.2Hz, B ~210.2 → 215.8Hz,
  C ~209.0 → 204.9Hz (expected 216.1 / 204.0).
- No verdict; led to the anchored-ornament idea.

---

## 2026-11-17 — `requirements.txt`: added `numpy`, pinned versions

`numpy` is imported directly but was only installed transitively —
now listed. All packages pinned `==` to the working `.venv` (Python
3.11), read from site-packages rather than `pip freeze` (ROS on
`PYTHONPATH` pollutes it). Dry-run install: nothing to change.

Docs the same week: planet-motif idea and altitude deferral recorded;
`LISTEN.md` star-pitch row corrected to include density-strength
pentatonic quantization.

---

## 2026-09-02 (4) — `demo_sender.py`: prints which moon phase is currently playing

Requested as a debugging/demo aid. Prints a `[moon]` line
(`illumination`, `phase_index`, `waxing`, hold time remaining) once per
phase transition — event-driven, not spammed every tick. Verified live:
correct values at all 3 checked transitions over 45s, fired exactly
once each, no repeats during a hold.

---

## 2026-09-02 (3) — moon: `MOON_AMPLITUDE_FLOOR` raised again, `0.26 → 0.30`

Follow-up after `(1)`/`(2)`: half and full moon confirmed good, but new
moon "still feels a bit inaudible, like I am struggling to hear it" —
explicitly noted as *partly* a good thing (matches new moon's real
near-invisibility), just wanted the gap closed by a small margin, not
erased.

Tested via the same throwaway-script A/B pattern as `(1)`'s original
floor climb, this time with silent gaps inserted between samples (per
direct feedback that back-to-back comparisons weren't leaving enough
time to register a difference) — new moon only, at `0.26` (current),
`0.30`, `0.34`:

```
0.26: RMS=0.2131   0.30: RMS=0.2432   0.34: RMS=0.2724
```

Landed on **`0.30`**. Separately tested whether new moon's fixed pitch
itself (independent of floor) mattered — `140Hz` (current) vs. `150Hz`
vs. `160Hz`, all at `floor=0.30`, loudness-matched (confirmed identical
RMS, pitch doesn't affect amplitude in this design) — inconclusive
enough that pitch was left at `140Hz`; only the floor changed here.

### Changed — `listen/osc_to_sound.py`

- `MOON_AMPLITUDE_FLOOR`: `0.26 → 0.30`. New moon RMS in the real
  `AudioEngine` (clouds/stars muted, isolated): `0.2131 → 0.2534`
  (matches the scratch-tested `0.30` figure). Half/full moon rise too,
  proportionally less (floor is a smaller fraction of their total
  amplitude) — half `0.2724 → 0.3039`, full `0.3277 → 0.3623`.
- Code comment trimmed to point here instead of repeating the full
  incremental-listening trail inline (per feedback that this level of
  procedural detail belongs in this file, not the code comment or
  `PSYCHOACOUSTICS.md`/`SCIENCE.md`).

Not re-verified in the full mix with real clouds/stars this round
(unlike `(1)`'s `0.26` change) — worth doing if this value gets
revisited again.

---

## 2026-09-02 (2) — moon register: tested 4 alternatives, kept 140-280Hz

Follow-up exploration after `(1)` landed the chorus/detune/floor work:
is `140–280Hz` actually the right register for the moon, independent
of the "electronic" complaint already solved by detuning? Prompted by
a genuine open question, not a bug report — what pitch range should
"read as moon," informed by real vocal-range (Fach) and instrumental
reference points (celesta's bright register for "magical/ethereal,"
vs. the low, brooding register Beethoven's *Moonlight Sonata* actually
uses despite its name) rather than picked arbitrarily.

Four register candidates were A/B'd against the current range, all at
the accepted design (3-voice detuned chorus, floor=0.26), across
New/Half/Full moon, loudness-matched (register doesn't affect
amplitude in this design, confirmed identical RMS per pair before each
listen):

- `300–600Hz` and `600–1200Hz` — both read as heading into "siren/alarm
  territory," rejected quickly.
- `200–400Hz` (a modest step up) and `220–350Hz` (a "luminous midrange"
  reference pulled from an outside source — grounded in one real fact,
  `220Hz` is standard A3 tuning pitch, but "luminous midrange" itself
  isn't a term with rigorous psychoacoustic backing) — both tested
  more carefully, including regrouping playback (all of A, then all of
  B, rather than interleaved) and adding silent gaps between samples
  after feedback that back-to-back comparison wasn't giving enough
  time to actually register a difference. Verdict: "it doesn't get me
  closer."

**Kept `140–280Hz` as-is.** All four alternatives were genuinely
listened to, not dismissed — none of them moved the moon voice closer
to "moon" than the current range already was. Worth having on record
that this was tested and not just left unquestioned.


Merges the moon voice design worked out and A/B-tested over several
prior sessions (2026-08-19→20, via throwaway scratch scripts, not the
real project files until now) into the actual codebase, plus a
`demo_sender.py` rebuild needed to properly audition it, plus a real
pre-existing bug found while building that rebuild. Full reasoning
trail — every A/B round, every measurement, why two earlier attempts
at the detune fell short — is in `PSYCHOACOUSTICS.md` Part II
(§7-11); this entry is the terse "what actually changed and what was
verified" record. `LISTEN.md`'s sonic-parameters table, `SCIENCE.md`
§5, `v1_redesign.md`'s Feature 3b, and `TODO.md` item 3 are all updated
to match.

### Changed — `listen/osc_to_sound.py`: moon voice

Replaced the single-sine-plus-octave moon voice with a 3-voice
detuned/chorused one, and raised the new-moon amplitude floor. Both
changes came out of direct, iterative A/B listening against a
throwaway scratch harness (loudness-matched via RMS at every step —
never let a candidate simply be louder and get credited for "sounding
better") before being merged here, not designed in the abstract.

**Diagnosis, in order:**
1. Reported "buzzing"/"electronic." FFT of the isolated signal showed
   only 2 clean spectral peaks (fundamental + the intended quiet
   octave) — ruled out synthesis-side distortion.
2. A/B: same waveform, register shifted 140-280Hz → 300-600Hz.
   Result: "its definitely not the pitch yet, its the electronic-ness"
   — ruled out register placement as the cause.
3. Reframed: a static, perfectly phase-locked, harmonically-simple
   tone is close to the definition of a synthesizer test signal,
   regardless of register. Fix direction: chorus (multiple detuned
   voices), not a different single tone.

**Detune tuning, 3 rounds:**
- Round 1 — static ±7 cents, 3 voices (weights `[0.5, 1.0, 0.5]`).
  Feedback: "too oscillatory... almost braying." Measured cause: a
  fixed **0.6-2.3Hz** beat (the audible pulse from two close
  frequencies drifting in and out of phase), slow enough to read as a
  distinct periodic wobble, and static — never varying — so
  mechanical rather than organic.
- Round 2 — smaller ±3 cents + slow ±1.5c drift (independent 11s/13s
  periods per side voice, so the two sides' beats don't sync).
  Helped ("somewhere in between"), but full moon specifically reported
  "less ok." Measured cause: cents are a ratio, so the beat rate
  **scales with base frequency** — measured **0.73Hz at 140Hz vs.
  1.46Hz at 280Hz**, exactly double, since full moon sits an octave
  above new moon.
- Round 3 (landed) — **fixed Hz offsets, not cents**:
  `MOON_DETUNE_BASE_HZ = [-0.4, 0, +0.4]`,
  `MOON_DETUNE_DRIFT_HZ = [0.2, 0, 0.2]` on independent
  `MOON_DETUNE_DRIFT_PERIOD_S = [11.0, 1.0, 13.0]` — keeps the beat
  rate ~constant regardless of register (`0.8Hz` steady-state,
  `~1.2Hz` worst-case, everywhere 140-280Hz). Confirmed: full moon's
  wobble dropped to "very slight." Direct reaction to the overall
  direction: **"less like a bee, more like an orca."**

**Gain correction:** detuned (near-unison) voices partially cancel
instead of fully reinforcing — measured ~39% quieter than an
equivalent single voice at the same amplitude target, an unfair A/B
bias (quieter reading as "thinner"). Fixed via `MOON_DETUNE_GAIN_
CORRECTION = 1.6674`, numerically converged (ratio of measured RMS, 6
iterations) to restore exact parity. Verified this generalized beyond
the single condition it was derived from — within ~4% independently at
new/half/full moon.

**New-moon amplitude floor:** `MOON_AMPLITUDE_FLOOR` raised
`0.10 → 0.26`. Was inaudible/barely audible at new moon ("can't hear
the sound still, or I barely do" — reported twice, across two separate
detune rounds). Raised via direct incremental listening —
`0.10, 0.14, 0.18, 0.22, 0.26`, `+0.04` steps, chosen deliberately
small to avoid the overcorrection an earlier, unrelated moon-volume
change had already run into once (see this file's 2026-08-08 moon-
audibility entries) — landing where new moon read as
quiet-but-present without erasing the loudness contrast against full
moon entirely (new moon now ~65% of full moon's loudness, vs. ~39% at
the original floor — compressed, not flattened). **Re-verified in the
real full mix**, not just the isolated moon voice: the `tanh` limiter
is shared across all 3 voices (moon + cloud noise + star grains summed
once, then limited — not per-voice), so isolated-moon testing might
not generalize. Re-tested with real cloud noise and real star grains
playing simultaneously (the actual `AudioEngine`, not reimplemented) —
RMS held within ~3% of the isolated numbers at a representative
moderate cloud/star level.

**Implementation notes:** `AudioEngine.__init__`'s single
`self.moon_phase` float became `self.moon_voice_phases` (a list of 3,
one running phase per detuned voice) plus a new `self.moon_drift_tt`
clock driving the drift LFOs, independent of the voices' own phase
accumulators. `moon_target`'s formula is otherwise unchanged
(`(floor + 0.16×illumination) × night_boost`, gated by
`above_horizon`/`mute_moon`) — only the floor constant and the
waveform built from it changed.

**Verified:** every constant above was derived via real measurement
(FFT, RMS, computed beat frequencies) against either isolated scratch
renders or the real `AudioEngine`/`STATE`, not asserted. After
merging into the real file: re-ran the same RMS checks directly
against the real `AudioEngine.render_block()` (not the scratch
harness) at new/half/full moon — matched the scratch-tested numbers
within measurement noise.

### Changed — `listen/demo_sender.py`: moon phase cycle

Was a continuous sine sweep on illumination — became its own confound
once actually tuning the voice's timbre: "the speed of frequency
increasing isn't a feature of my application and is messing with my
head." Replaced with a **static hold through 4 real lunar phases**
— New → First Quarter → Full → Last Quarter → repeat,
`MOON_PHASE_HOLD_S = 20.0` seconds each (an 80s full cycle) — a
genuine simplified real lunar cycle, not an arbitrary loop, per
request ("20s New, 20s Half, 20s Full... 20s half and 20s new before
repeating"). `above_horizon` is now always `1` (this demo's purpose is
auditioning the moon voice itself, not simulating rise/set timing —
previously it also oscillated, sometimes cutting the moon to silence
mid-demo). Phase data is now real: each phase name feeds
`sky_model.moon_phase_info()` for `/moon/phase_index` and
`/moon/waxing` (matching `Main.py`/`stargazer.py`'s own logic) instead
of numbers derived from the old sine's raw progress.

**Verified:** live `pty`-free direct OSC sampling at `t=2/22/42/62/82s`
across a full cycle — every illumination/phase_index/waxing/
above_horizon value matched the intended schedule exactly, including
the wrap back to New at `t=82s` confirming the loop repeats correctly.
Separately verified the real `demo_sender.py` feeding the real
`osc_to_sound.py`'s `STATE` end-to-end (not just demo_sender's own OSC
output in isolation) — illumination stepped `0.0 → 0.5 → 1.0` at the
right timestamps in `STATE.moon_illumination` itself.

### Fixed — `Python Files/sky_model.py`: `moon_phase_info()` waxing bug

Found while building the phase-cycle rebuild above, which needed
`FIRST_QUARTER` to correctly read as waxing. The waxing/waning check
was **substring-based** (`"WAXING" in key`) — silently wrong for
`FIRST_QUARTER`, which is literally the midpoint of the waxing half of
the cycle (between `WAXING_CRESCENT` and `WAXING_GIBBOUS`) but doesn't
contain the word "WAXING" in its own name. Fixed to be **index-based**
instead: `waxing = index in (0, 1, 2, 3)` (`NEW_MOON`..
`WAXING_GIBBOUS`), preserving every other phase's existing (already
correct) behavior — `FULL_MOON` stays grouped with the non-waxing half,
same convention the old check already used.

**Not a demo-only bug**: `Main.py` and `stargazer.py` both call this
exact function on real AstronomyAPI data — real first-quarter moons
have been mislabeled non-waxing this entire time, until this fix.

**Verified:** re-ran `moon_phase_info()` against all 8 real
`PHASE_ORDER` names before/after — confirmed only `FIRST_QUARTER`
changed (`waxing: 0 → 1`), all 7 other phases identical to before.
Also checked edge cases (`None`, unrecognized string, case/whitespace
variants) — all still fall back sensibly.

---

## 2026-08-20 (4) — fix, take two: `(3)` wasn't enough — a third nonlinearity in the twinkle generator itself

Feedback right after `(3)` shipped, specific enough to act on directly:
"5 feels like a 7, 4 feels like a 6, 3 feels like a little over 5, and
2 feels like between 4 and 5. There is still such an explosion between
0.97 and 1." `(3)` evened out *density* — turns out that wasn't the
last nonlinearity. `density` still has to pass through the twinkle
generator's `cooldown`/`trigger_prob`/`max_grains` interaction before
it's actually audible, and *that* relationship is itself sharply
convex:

| density | avg grains alive (measured, real engine) |
|---|---|
| 0.00 | 0.171 |
| 0.50 | 0.351 |
| 0.85 | 1.015 |
| 0.90 | 1.447 |
| 0.95 | 2.251 |
| 1.00 | 4.969 |

A ~28x range, roughly half of it concentrated in the last 15% of
density — so `(3)`'s evenly-spaced density still produced an uneven,
top-heavy ladder, just shifted from where it was originally.

Cross-checked the user's specific reports against `(3)`'s actual
values before building the fix, not just after: `(3)`'s Bortle 5
(`density=0.5`, `0.351` avg grains) sits almost exactly where this
fix's own Bortle-7 target (`0.405`) lands — "5 feels like a 7" was
numerically accurate, not just a vibe.

### Changed — `listen/demo_sender.py`

- **`darkness_for_even_bortle_steps()` replaced with a hardcoded
  `BORTLE_DARKNESS` lookup table**, not a formula — no closed form
  exists for this inversion since the twinkle generator's grain
  activity is a stochastic simulation, not an algebraic function.
  Derived by: Monte Carlo measuring avg-grains-alive across 101
  density samples (3 seeds each, 25s simulated per sample) against the
  *real* spawn logic, building a monotonic table, targeting evenly
  **log-spaced** grain count (9 steps, same "equal ratios not equal
  differences" principle `DARKNESS_CURVE_K` itself was built on) via
  numeric inversion of that table, then converting each target density
  back to darkness through the existing (analytic) density-curve
  inverse. Bortle `1`/`9` pinned to exactly `1.0`/`0.0` rather than
  interpolated — those are well-defined boundary conditions, and the
  measured table has a genuine flat/ambiguous region right at the
  bottom (density `0.00-0.03` are statistically indistinguishable at
  this sample size) that produced a wrong non-zero result for Bortle 9
  before pinning it explicitly.
  ```
  9: 0.0000   6: 0.9286   3: 0.9877
  8: 0.7586   5: 0.9596   2: 0.9951
  7: 0.8749   4: 0.9760   1: 1.0000
  ```
- Table depends on `osc_to_sound.py`'s current `DARKNESS_CURVE_K=4.5`,
  `MIN_GRAINS`/`MAX_GRAINS`, and cooldown/trigger_prob formulas — will
  go stale if any of those change, documented explicitly in the code
  comment rather than left as an implicit trap. No clean way around
  that without duplicating the entire spawn-simulation logic into
  `demo_sender.py` just to regenerate it live, which seemed like worse
  duplication than a table with this comment.

### Verified

- Round-tripped the new table through the **real** `AudioEngine`
  (not the simplified grain-tracking simulation used to build the
  table) — consecutive Bortle steps land at a consistent **~1.5x**
  grain-activity ratio (`1.41x`-`1.66x` across all 8 steps), replacing
  the old pattern of ~flat-then-2.2x-at-the-end.
- Live `pty`-based real-keypress test through all 9 keys (`9` down to
  `1`) — every value matches the table exactly.

---

## 2026-08-20 (3) — fix: Bortle steps were unevenly perceived — evenly spaced darkness, unevenly spaced audible density

Feedback right after `(2)` shipped: "the jump between 2 and 1 is too
drastic... 2 feels like a 6 to me... it builds too slowly and explodes
on 1." Measured before touching anything: `darkness_for_bortle()`
spaces darkness evenly (`0.125`/class), but that darkness passes
through `osc_to_sound.py`'s exponential `_density_curve` (`K=4.5`,
tuned earlier for the real ~47x light-polluted/pristine star-count
contrast) before it's heard. Equal darkness steps produce wildly
unequal density steps under that curve:

| Bortle | darkness (old) | density heard (old) |
|---|---|---|
| 9→4 | `0.000 → 0.625` | `0.000 → 0.176` (barely moves) |
| 3→2→1 | `0.75 → 0.875 → 1.0` | `0.317 → 0.565 → 1.000` (explodes) |

Bortle 2's `0.565` is a genuinely moderate density, not a
near-pristine one — exactly matching "2 feels like a 6."

### Added — `listen/demo_sender.py`

- **`darkness_for_even_bortle_steps()`** — inverts the density curve
  directly (duplicates `osc_to_sound.py`'s `DARKNESS_CURVE_K=4.5` as
  `BORTLE_DENSITY_CURVE_K`, same reasoning as the existing
  `CLOUD_PERCEPTUAL_GAMMA` duplication — these two scripts don't
  import from each other) so all 9 Bortle keys land on *evenly spaced
  audible density* (`0, 0.125, 0.25, ..., 1.0`) instead of evenly
  spaced darkness. Replaces `sky_model.darkness_for_bortle()` as what
  the keyboard control actually calls. Bortle 1 still lands on exactly
  `1.0` (same as `osc_to_sound.py`'s `d` override) either way — only
  classes 2-8 actually differ from the old mapping.
- Verified against the **real** `osc_to_sound._density_curve()`
  function (imported directly, not a re-derived copy) — confirms all
  9 classes now land on exactly `0.0, 0.125, 0.25, 0.375, 0.5, 0.625,
  0.75, 0.875, 1.0` density. Re-verified live with the same `pty`-based
  real-keypress test as `(2)`: `9 → 0.0`, `6 → 0.7861`, `2 → 0.9707`,
  `1 → 1.0` — matches the derived table exactly.

### Changed — `Python Files/sky_model.py`

- **`darkness_for_bortle()`'s docstring corrected** — it no longer
  describes what `demo_sender.py`'s control actually uses (that
  changed above); clarified as the scientifically literal inverse of
  `bortle_class()`, kept for other uses, with a pointer to the new
  function for the perceptually-corrected one. The function itself is
  unchanged — still a correct, exact inverse, just not what this one
  control calls anymore.

---

## 2026-08-20 (2) — Bortle-input teaching control in `demo_sender.py`

Closes `TODO.md`'s long-open "Bortle scale demo" Production item, and
directly unblocks an upcoming beta-user demo — introducing the Bortle
scale live (press 9, then press 1, hear the difference immediately)
beats narrating it, and is far better than restarting `demo_sender.py`
with a different `--lat`/`--lon` mid-conversation. Collaborator (Max
side) is away for a while, so this and near-term work stays scoped to
the Python side entirely — `MAX_INTERFACE.md`'s action items are
shelved, not abandoned, and don't need any changes for this.

### Added — `Python Files/sky_model.py`

- **`darkness_for_bortle(bortle)`** — exact inverse of `bortle_class()`,
  not an approximation: `(9 - bortle) / 8`. Round-trips cleanly for all
  9 classes (verified: `bortle_class(darkness_for_bortle(b)) == b` for
  `b` in `1..9`). `darkness_for_bortle(1) == 1.0` exactly — same value
  `osc_to_sound.py`'s `d` key already forces.

### Added — `listen/demo_sender.py`

- **Press `1`–`9`** (interactive terminal only, same cbreak-mode
  approach as `osc_to_sound.py`'s toggle keys) to instantly hear that
  Bortle class instead of the real `--lat`/`--lon` reading — **`0`**
  releases the override, back to the real value. New
  `CURRENT_DARKNESS` (what's actually sent each tick, mutable) split
  from `REAL_DARKNESS` (the real computed value, never changes) so the
  override doesn't destroy the ability to go back.
- Verified with a real pseudo-terminal (`pty`), not just reasoned
  about — actually simulated keypresses and read the resulting
  `/stars/darkness` OSC traffic: baseline `0.0209` (real Boston) → `9`
  → `0.0` → `1` → `1.0` → `0` → back to `0.0209`. Confirmed exactly,
  including the `d`-equivalence note printing correctly on `1`.

---

## 2026-08-20 (1) — replaced the (2) timer with a real request/response — `Main.py` now listens too

Follow-up from a design question after `(2)` shipped: does a blind
10-second broadcast timer create baggage for a future web-service
deployment, and couldn't this have been solved receiver-side instead?
Worth the honest answer: no receiver-only fix is possible at all — UDP
here is one-way, so a listener fundamentally cannot conjure data
nobody sent it; any fix has to touch the sender. But *which* sender-side
fix matters for where this is headed. A blind timer doesn't generalize
well to "arbitrary web clients connecting/disconnecting"; a real
request/response does — a browser/backend connecting to a future web
service would naturally do "connect → request current state" (a
WebSocket `on-connect` handler, or a `GET /current-state` call), which
is this shape almost exactly. Agreed to replace rather than layer on
top.

### Changed — `Python Files/Main.py`

- **`Main.py` listens for the first time ever** — new `CONTROL_PORT =
  7402`, a `Dispatcher`/`ThreadingOSCUDPServer` (same pattern
  `listen/osc_to_sound.py` already used receiver-side) mapped to
  `/request/refresh`. On receiving it, `handle_refresh_request()`
  immediately calls `send_cached_refresh()` — the same cheap,
  already-in-memory `DARKNESS`/`MOON_STATE` resend `(2)`'s timer used
  to do, just event-driven instead of polled.
- **`FAST_RESEND_INTERVAL`/the 10s timer is gone entirely** — replaced,
  not kept alongside.
- **`MOON_STATE` gained a lock** (`MOON_STATE_LOCK`) — now genuinely
  read from two threads (the main loop, and the new control-server
  thread), unlike before. Matches `listen/osc_to_sound.py`'s existing
  `STATE.lock` pattern rather than relying on CPython dict-write
  atomicity to happen to be safe.
- `last_slow_update is not None`'s guard (against sending `MOON_STATE`'s
  startup placeholder as if real) renamed to an explicit `HAS_REAL_DATA`
  flag — same behavior, clearer at the call site now that it's checked
  from a different function than the one that sets it.

### Changed — `listen/osc_to_sound.py`

- **Sends the other half**: `request_refresh()` pings `Main.py`'s
  `CONTROL_PORT` on startup — a small burst (`t=0, 2, 5s`) rather than
  once, to cover the rarer case of both scripts cold-starting at
  roughly the same moment (`Main.py` does a real network location
  lookup before its control server binds, so there's a brief real
  window where it isn't listening yet). Pure fire-and-forget: if
  `Main.py` isn't running at all, these just go nowhere — the existing
  `⚠ STALE` indicator still covers that case on its own, unchanged.

### Verified

- Full real end-to-end, not just simulated: started a fresh `Main.py`,
  let it run 20s past its own startup burst (purely idle-cycling, the
  exact "listener joins later" scenario), then called
  `osc_to_sound.py`'s real `request_refresh()` directly against
  `STATE.stars_darkness`. Before: `0.5` (placeholder). After (within
  1.5s): `0.1239` — the real value, matching `Main.py`'s own log
  exactly. `Main.py`'s log confirmed the ping handler fired exactly
  once, no double-processing.
- Confirmed no leftover processes or port bindings after each test run.

---

## 2026-08-19 (2) — fix: darkness could still be stuck for up to 5 minutes if the *listener* restarted late — superseded, see `(1)` above

**Superseded the next day** — replaced with a real request/response
instead of a timer; see `2026-08-20 (1)`. Left below as an accurate
record of what actually shipped and why, at the time.

Follow-up to `(9)`'s `STARTUP_RESEND_OFFSETS` fix from a few days
earlier, which only covered `Main.py`'s own first 15 seconds. Caught
live: `Main.py` running since 23:42, `listen/osc_to_sound.py` restarted
independently at 23:44 (to pick up the pentatonic change) — well past
that window — showed the `0.5` placeholder for several minutes until
`Main.py`'s regular 5-minute cycle happened to land. Confirmed via
`ps` timestamps and wall-clock math before touching anything, then
confirmed again live: the user watched it correct itself right around
the computed `~23:47:15` mark.

This is the more common case in practice than the original cold-start
scenario `(9)` fixed — restarting just the listener mid-session, to
test a change, while `Main.py` keeps running, is exactly what
iterative sound-design work looks like.

### Fixed — `Python Files/Main.py`

- **New `FAST_RESEND_INTERVAL = 10` (seconds).** `DARKNESS` (computed
  once from location alone, no API call ever) and `MOON_STATE`'s
  cached `illumination`/`above_horizon` (already in memory from the
  last real `run_moon()` fetch) are now resent on their own short,
  independent cycle — no new API calls, just two small UDP sends every
  10s — regardless of where `Main.py` is in its 5-minute real-data
  cycle. A late-starting/restarting listener now waits at most ~10s
  for real darkness, not up to 300s. `MOON_STATE` resend is guarded on
  `last_slow_update is not None` so its startup placeholder
  (`0.0`/`False`) never gets sent as if it were real.
- Verified via the same pure timing-logic simulation approach as
  `(9)`: fast resends land every 10s continuously
  (`[10, 20, 30, ...]`), full/slow updates unaffected and still land
  at `[0, 5, 15, 315, ...]` — no interference between the two
  schedules.
- Not yet fixed the same way: `/clouds/density_perceptual` and the
  rest of the full-update payload (wind, sky color) still only refresh
  on the 5-minute cycle, since — unlike darkness/moon — nothing
  currently caches their last-fetched values for a cheap resend. Left
  alone for now rather than restructuring further without being asked.

---

## 2026-08-19 (1) — star pitch: consonance earned by density, not applied uniformly

Ahead of testing with real (visually impaired) beta users, and
following up on a real disagreement between the two collaborators —
one wanting a genuinely beautiful sonic experience, the other wanting
beauty to be *earned* by actually rare/good conditions rather than
applied as a constant coat of paint over the data. Resolved as a
design, not a compromise: see `PSYCHOACOUSTICS.md` §4 for the full
reasoning.

### Added

- **`PSYCHOACOUSTICS.md`** — new doc. Why pentatonic specifically (the
  4th/7th removal, why that avoids dissonance), why blending happens
  in log-frequency space (pitch is perceived logarithmically, not
  linear Hz), the earned-consonance design rationale above, verified
  behavior, and an honest "not yet researched" section (pitch-
  brightness cross-modal correspondence, pitch-range-scales-with-
  density as a complementary idea) rather than overclaiming authority
  on psychoacoustics this doc doesn't actually have yet.

### Changed — `listen/osc_to_sound.py`

- **Star grain frequency is no longer uniform-random regardless of
  conditions.** Each grain still independently rolls a random
  frequency (350–900Hz), but is now pulled toward the nearest note in
  a new `STAR_PENTATONIC_SCALE` (8 notes, 350–882Hz, major pentatonic)
  by `strength = density` — the same exponential curve that already
  governs how many grains can sound at once. Light-polluted nights:
  `strength ≈ 0`, pitch stays fully unconstrained (costs nothing
  audibly, since sparse non-overlapping grains can't clash regardless
  of pitch). Pristine nights: `strength → 1`, pitch snaps to the scale
  — exactly where overlapping grains would otherwise risk audible
  dissonance, and exactly the nights the design intends to sound
  genuinely rich.
- New `_quantize_toward_scale()` and `_build_pentatonic_scale()`
  helpers; new `STAR_PENTATONIC_SCALE`/`STAR_SCALE_ROOT_HZ`/
  `STAR_SCALE_MAX_HZ`/`STAR_SCALE_SEMITONE_STEPS` constants.
- Verified: `strength=0.0` leaves 2000 random draws unchanged;
  `strength=1.0` snaps 100% of them exactly onto the scale while still
  using all 8 notes (confirms snapping, not collapsing to one pitch);
  `strength=0.5` lands almost none exactly on a note but roughly halves
  the average log-frequency distance to the nearest one (confirms
  proportionate partial pull, not a binary switch). Re-confirmed
  end-to-end through a real `AudioEngine` loop at both darkness
  extremes.

---

## 2026-08-09 (1) — `MAX_INTERFACE.md`: closed the stargazer.py question, noted startup-reliability applies to Max too

Confirmed with the user: no reconciling `stargazer.py`'s address
naming with `Main.py`'s, since `stargazer.py` was never connected to
`Stargazer.maxpat` in the first place (zero literal reference to it
anywhere in the patch — the shared "Stargazer" name is coincidental)
and isn't intended to be; it's a separate one-shot cron/website tool.
Simplified `MAX_INTERFACE.md`'s intro accordingly rather than leaving
it framed as an open reconciliation question.

Also added a note that `(9)`'s startup-burst-resend fix (`Main.py`
resending at `t=0/5/15s` instead of once) is sender-side and
protocol-agnostic — it already benefits Max the same way it benefits
`listen/osc_to_sound.py`, no separate Max-side fix needed.

---

## 2026-08-08 (11) — `stargazer.py`: fixed stale date default, matched `Main.py`'s port split

Follow-up from auditing `stargazer.py` end to end after (10)'s Max
interface work turned up more divergence between the two entry points
than just address naming.

### Fixed

- **`DATE`/`TIME` defaulted to a hardcoded `"2026-02-24"`/`"20:00:00"`**
  instead of "now" — running `stargazer.py` without explicitly setting
  both env vars silently computed moon/star data for that one fixed
  moment (as of today, ~5.5 months stale) instead of the actual
  current sky, with no error or warning either way. Now defaults to
  `datetime.now()`, still fully overridable via the same `DATE`/`TIME`
  env vars for reproducible runs or fixed-time snapshots. Verified:
  `load_config()` now returns today's actual date/time by default.

### Changed

- **Stars now get their own OSC port**, matching `Main.py`'s
  moon/clouds/wind on one port + stars on a dedicated second port
  split, instead of `stargazer.py`'s previous single-port-for-
  everything architecture. New `STAR_OSC_PORT` config (default
  `7401`, matching `Main.py`'s hardcoded stars port) alongside the
  existing `OSC_PORT` (default `7400`). Deliberate choice to keep the
  two entry points on one shared OSC topology rather than diverging
  ones, particularly since stars is the highest-message-volume
  category and the most likely to grow (e.g. a future
  hundreds-of-stars deployment). Verified end-to-end against two
  scratch ports: every `/stars/*` address landed exclusively on the
  stars port, everything else (`/moon/*`, `/weather/*`) on the main
  port, matching `Main.py`'s split exactly.

Note: this still leaves the address-*naming* divergence from
`Main.py` in place (`/moon/phase_name` vs `/moon/phase`, `/weather/*`
vs `/clouds/*`+`/wind/*`, `/stars/count_above_horizon` vs
`/stars/count`) — not addressed here, see `MAX_INTERFACE.md`'s intro
note. This fix only closes the port-topology gap, which was the more
structurally severe of the two (naming differences are at least
patchable in Max; a single-port sender can't reach a
`udpreceive 7401` object at all).

---

## 2026-08-08 (10) — new: `MAX_INTERFACE.md`, and two README corrections

Follow-up from checking what a Max/MSP-side collaborator would
actually need: is darkness the only gap between what `Main.py` sends
and what `Stargazer.maxpat` routes? Checked by parsing the patch's
JSON directly (`route`/`o.route` object text) rather than trusting
docs or assuming.

**Finding: no, 5 gaps, not 1.** `/moon/phase`, `/moon/phase_index`,
`/moon/waxing`, `/clouds/density_perceptual`, `/stars/darkness`,
`/stars/mag_limit`, and `/time/is_night` are all sent by `Main.py` but
have zero matching route leaf anywhere in `Stargazer.maxpat` — plus
`/wind/*`'s routing status is unclear (only a prefix splitter found,
no confirmed named-leaf routing downstream). Also found: `/stars/
visible_named` is still routed in the patch but no Python script has
sent it since the star list went dynamic — a dead route, harmless but
worth knowing about.

### Added

- **`MAX_INTERFACE.md`** — full OSC contract reference: every address
  `Main.py` sends, its port/type/range, and wired-vs-not status
  verified directly against the patch file, plus a prioritized action
  list for whoever wires up the missing routes.

### Fixed — `README.md`

- The OSC address table's header previously stated every listed
  address is "consumed by `Stargazer.maxpat`'s `route`/`o.route`
  objects" — not true for several rows, per the above. Now points to
  `MAX_INTERFACE.md` instead of asserting that.
- The Max setup instructions said "start `Main.py` (or `stargazer.py`)"
  as if interchangeable — they aren't; `stargazer.py` sends several of
  the same concepts under different addresses entirely (`/moon/
  phase_name` not `/moon/phase`, `/weather/*` not `/clouds/*` +
  `/wind/*`, `/stars/count_above_horizon` not `/stars/count`) and
  would silently starve most of the patch's routes. Corrected to say
  `Main.py` only.

---

## 2026-08-08 (9) — fix: `Main.py`'s one-shot startup burst could be missed entirely

Root cause of the `0.42` vs `0.50` investigation a few entries up:
`Main.py` sent its full update (moon/clouds/stars/wind/sky) exactly
once immediately on startup, then went quiet for a full
`SLOW_INTERVAL` (5 minutes). UDP has no delivery guarantee and no
"listener not ready yet" signal, so if `listen/osc_to_sound.py` (or
Max) wasn't already bound to the port at that exact instant — e.g.
started a few seconds after `Main.py`, an entirely normal thing to do
— that one message was simply gone, and the listener was stuck on its
placeholder default for however long was left until the next
5-minute mark. Confirmed via direct comparison: `Main.py`'s own
`[STARS]` log showed the correctly-computed `Darkness: 0.4194`; the
listener was still showing `0.50` regardless.

### Fixed — `Python Files/Main.py`

- **`STARTUP_RESEND_OFFSETS = [0, 5, 15]`**: the startup burst now
  fires at `t=0s`, `t=5s`, and `t=15s` after launch instead of once,
  before falling back to the normal every-`SLOW_INTERVAL` cadence
  (measured from the last of those resends). Covers any realistic
  "started the two scripts within ~15s of each other, in either
  order" case, without adding any actual delivery-guarantee machinery
  — still fire-and-forget UDP, just resent a few times while it's
  cheap to do so (process startup only, not ongoing).
- Verified: isolated simulation of the new timing logic against a
  321-second synthetic clock — sends land at exactly `[0, 5, 15,
  315]`, confirming no double-fire (an earlier draft of this fix had
  the `t=0` send satisfy both the startup-resend and normal-interval
  checks simultaneously, causing a redundant extra API call around
  `t=1s` — caught and fixed before landing). Underlying darkness
  compute-and-send mechanics re-tested on a scratch port to confirm
  unchanged. Live end-to-end already independently confirmed by
  restarting `Main.py` against an already-running listener — status
  line moved `0.50 → 0.42` within the expected window.

---

## 2026-08-08 (8) — stale-data awareness in `listen/osc_to_sound.py`

Follow-up from a live-testing report: killing `Main.py` (Ctrl+C)
didn't stop the audio — expected, since UDP has no "sender
disconnected" signal and the audio engine just keeps rendering from
whatever `STATE` it last had, forever. Explicitly scoped as an
*awareness* fix, not a behavior change: audio still plays from
frozen/last-known values while stale, it's just now surfaced rather
than silent.

### Added

- **`STATE.last_message_time`**, touched by all four OSC handlers
  (`handle_moon`/`handle_clouds`/`handle_time`/`handle_stars`) on any
  recognized message, not just the specific leaf values used.
- **`STALE_AFTER_SECONDS = 5.0`** threshold, checked against
  `/time/*` traffic specifically (via being one of the four handlers)
  since it's the one signal both `Main.py` (every 1s) and
  `demo_sender.py` (every 0.1s) send continuously regardless of their
  other data's update cadence — real `Main.py`'s moon/clouds/stars only
  refresh every 5 minutes by design, so those alone would false-flag
  every quiet stretch between updates as "dead."
- `_print_toggle_status()` now prints a `⚠ STALE — no OSC data received
  in Ns...` line once the gap exceeds that threshold;
  `_status_snapshot()`/`status_watcher()` include the stale boolean, so
  the existing auto-refresh mechanism ((4) in this log) fires the
  warning the moment it actually goes stale — not spammed every poll
  while it remains so — and clears automatically once data resumes.
- Verified: simulated a message arriving, then a >5s gap, then a
  message resuming — confirmed the warning appears exactly once on the
  transition to stale and disappears exactly once data resumes.

---

## 2026-08-08 (7) — documented: darkness model's sensitivity near a bundled city's own coordinate

No code change — a limitation of `estimate_darkness()` found while
comparing real values (current IP location vs. Houston, TX vs. Boston,
MA per request), added to `SCIENCE.md` §1. Querying a point almost
exactly on one of the CSV's ~34k city coordinates lets
`MIN_DISTANCE_KM=1.0` plus the `^2.5` falloff let that single city's
population dominate the sum near-independent of everything else.
Concretely: the CSV's own "Cypress, TX" coordinate gave `darkness =
0.0995`, a real point ~10km away in the same town gave `darkness =
0.4194` — a >4x swing from moving 10km within what's realistically the
same suburb, because the closer point happened to sit almost exactly on
the dataset's registered coordinate. See `SCIENCE.md` for the full
breakdown (which city dominates at each point, and why it doesn't show
up the same way for a city as large as Houston).

---

## 2026-08-08 (6) — moon drone: dialed back after "jarring"

Follow-up from listening to (4)'s louder moon — worked (audible now)
but reported "jarring." Amplitude target `(0.15 + 0.25 × illumination)`
→ `(0.10 + 0.16 × illumination)`; overtone mix `0.3×` → `0.2×`.
Frequency range (140–280 Hz) unchanged. Verified: RMS at the loudest
case (full moon, above horizon, night boost maxed) `0.32 → 0.21` — down
~35%, still above the original 60–180Hz version's `0.18` but at a
frequency range that's actually audible rather than relying on raw
loudness to compensate. `LISTEN.md`'s sonic-parameters table updated to
match.

---

## 2026-08-08 (5) — moon drone audibility, sonic-parameters reference doc

Follow-up from a live-listening report: "I cannot hear the moon at all."

### Fixed — `listen/osc_to_sound.py`

- **Moon drone was effectively inaudible on typical speakers.** It was
  a bare sine at `60–180 Hz`, amplitude `~0.08–0.26` pre-mix — both a
  frequency range small/laptop speakers reproduce poorly and quieter
  than the cloud/star layers it was competing with. Raised to
  `140–280 Hz`, raised amplitude to `~0.15–0.40`, and added a quiet
  (`0.3×`) octave-up overtone phase-locked to the fundamental purely
  for presence — not a tonality redesign, just making it audible.
  Verified: isolated the moon voice (clouds/stars muted, full moon,
  above horizon, night boost maxed) and measured RMS — `0.18 → 0.32`
  (~1.8×, ~+5dB) at the loudest case.

### Added

- **`listen/LISTEN.md` "Sonic parameters reference"** — every tunable
  constant in `AudioEngine.render_block()` (moon frequency/amplitude/
  overtone, cloud loudness/muffling-kernel, star density-curve/
  cooldown/trigger-probability/grain-ceiling/per-grain envelope, plus
  the global sample rate/block size/limiter), so tuning by ear means
  changing a documented number instead of hunting through the function.

---

## 2026-08-08 (4) — demo: fixed real darkness, mute-stars silence bug, live status refresh

Follow-up from live-testing the scoped-down demo pair against real speakers.

### Fixed — `listen/osc_to_sound.py`

- **`s` (mute_stars) didn't actually silence stars.** `density` was
  correctly zeroed, but `trigger_prob`'s `0.15` floor and
  `MIN_GRAINS=2` both stay `> 0` even at `density=0`, so new blips kept
  firing (quietly, but audibly) while "muted"; any grain already
  ringing when mute was pressed also wasn't cut, so up to 0.5s of
  decay tail leaked through every time. Fixed by gating the spawn
  condition on `not mute_stars` directly, and explicitly zeroing
  `star_l`/`star_r` post-mix whenever muted. Verified: direct
  `AudioEngine` exercise at `darkness=1.0` (the worst case for
  leakage) — 0 grains spawned across ~4.6s of blocks while muted,
  normal spawning (4 grains alive) resumed immediately on unmuting.
- **The toggle status line could show a stale `darkness in use for
  stars: 0.50` indefinitely.** It only printed once at startup and
  again on each keypress — if the real value arrived after that
  startup print and you didn't happen to press a key, the `0.5`
  placeholder default (`STATE.stars_darkness`'s initial value) just
  sat on screen looking like a live reading. Replaced the
  print-on-keypress-only model with a `status_watcher()` background
  thread that reprints whenever the toggle/darkness snapshot actually
  changes (polled every 0.2s) — so it self-corrects moments after
  startup without needing a keypress, and continues to track any
  future changes live. Verified: simulated the placeholder→real-value
  transition directly, confirmed an unprompted reprint within 0.2s.
- Removed the `— press again to undo` suffix from the toggle status
  line per feedback that it wasn't useful.

### Changed — `listen/demo_sender.py`

- **`/stars/darkness` is no longer an oscillating sine wave.** It's
  now computed once at startup via `sky_model.estimate_darkness()`
  (imported — the one exception to this file's previous "zero project
  imports" rule; still no network call or API key involved, since
  `estimate_darkness()` only reads the bundled CSV — see updated
  module docstring) for a hardcoded location, then held fixed for the
  entire run. Moon and clouds are untouched and still oscillate.
  Default location: **Boston, MA** (`42.3601, -71.0589`, also
  `Main.py`'s own IP-lookup-failure fallback) → real computed
  `darkness=0.0209`, Bortle ~9. Override with `--lat`/`--lon`.
- Startup now prints the fixed darkness value and Bortle class
  up front, e.g. `Darkness fixed at 0.0209 (Bortle ~9) for (42.3601,
  -71.0589)`.

### Verified

- Syntax check on both files.
- Direct `AudioEngine.render_block()` exercise for the mute-stars fix
  (see above).
- Live UDP smoke test: ran `demo_sender.py` against a bare OSC
  listener for 2s — 19/19 received `/stars/darkness` messages carried
  the identical fixed value (no drift).
- `status_watcher()` exercised directly against a simulated
  placeholder→real-value transition.
- Confirmed no leftover processes or port bindings after each test run.

---

## 2026-08-08 (3) — fix: darkness→star-density was nearly linear, flattening a ~47x real difference into "marginally different"

**Backfilled entry** — this work happened (and was verified) in an
earlier session, but was never actually written up here; caught and
fixed only when asked directly whether it had been documented. The
numbers below were re-measured independently just now to confirm the
fix is still in place, rather than only trusting the original report.

**The complaint:** a light-polluted (suburban) sky and a pristine dark
sky are dramatically different experiences — real visible star counts
differ by **~47x** between them (measured via
`sky_model.visible_stars()`: ~224 stars in urban Tokyo vs. ~10,608 in
rural Wyoming) — but `listen/osc_to_sound.py`'s star-twinkle generator
was only sounding "marginally different" between the two, not
dramatically so.

**Root cause:** `/stars/darkness` is already a log-compressed 0-1 proxy
for that ~47x real-world range (see `sky_model.estimate_darkness()`),
but the twinkle generator was mapping it back into audible density
*linearly* — flattening the non-linearity right back out. A first
attempt (exponential shaping on trigger-probability alone, plus a
grain-count ceiling) barely helped (~2.5x contrast) — the actual
bottleneck was a **fixed cooldown/grain-life ratio**: with a constant
gap between blip attempts, average grains-alive is bounded regardless
of how high trigger probability goes, putting a hard ceiling on max
audible busyness no exponential curve on probability alone could get
past.

**The fix:** two parts, both now documented in `LISTEN.md`'s sonic-
parameters table:
- `density = (e^(K·darkness) − 1) / (e^K − 1)`, `K = DARKNESS_CURVE_K =
  4.5` (`≈ ln(47)`, rounded up for headroom) — convex, so most of the
  audible change is concentrated in the last stretch toward truly dark,
  matching the real ~47x relationship instead of a straight line.
- Critically, **the cooldown gap between blip attempts itself now
  scales with density** (`2.5s` apart at `density≈0` down to `0.08s`
  at `density=1`), removing the fixed-ratio ceiling that capped the
  first attempt.

**Verified** (re-measured independently in this session, not just
carried over from the original report): 8s of blocks at each extreme,
`darkness=0.0` vs `darkness=1.0`, moon/clouds muted to isolate stars —
**27.6x contrast in average grains alive** (`0.17 → 4.81`) and **14.6x
contrast in RMS loudness** (`0.0101 → 0.1484`). Confirms the fix is
still active and effective regardless of which script (`demo_sender.py`
or `Main.py`) is feeding `osc_to_sound.py` the darkness value, since
this logic lives entirely on the receiving side.

Also fixed in the same original (undocumented) pass, per the earlier
report: the toggle status line's on/off labels were inverted (`mute_*
= False`, i.e. *not* muted, was printing as "off" instead of "ON"), and
the cloud noise bed's `0.03` ambient floor wasn't actually silenced by
the clouds mute toggle. Independently re-verified just now, separately
from the grain-density numbers above: `mute_clouds=True` at
`density_perceptual=1.0` (the case that would have leaked the most)
produces exactly `0.0` RMS output — the floor fix still holds.

---

## 2026-08-08 (2) — demo scoped to exactly 3 signals

Follow-up from a design discussion: the demo pairing
(`demo_sender.py` + `osc_to_sound.py`) was carrying data/complexity
(wind, 12 individually-tracked stars) that TODO.md's own v1 scope
never asked for — it was inherited from the original per-star Max
architecture (`FM_PATCH.maxpat`'s one-voice-per-star design) without
being re-questioned for fit. Trimmed both files down to exactly:
stellar density, moon illumination/phase, perceived cloud cover — plus
time-of-day, kept because it gates the moon voice's loudness rather
than being an unrelated 4th signal.

**Note:** this only touches the `listen/` demo pair. `Main.py`,
`stargazer.py`, and the Max patch are untouched — they still send/use
the full data set (wind, sky color, per-star positions) for the real
experience this demo doesn't attempt to reproduce.

### Changed — `listen/osc_to_sound.py`

- **Removed wind entirely** — no `/wind/*` handling, no wind
  contribution to the noise bed. The noise bed is cloud-only now:
  `/clouds/density_perceptual` drives both its loudness *and* how
  muffled/dull it sounds (more cloud = duller), replacing wind's old
  role in shaping brightness. No data-driven stereo pan source remains
  for it, so it's centered.
- **Removed all per-star tracking** — no more `Star` dataclass, no
  `STATE.stars` dict, no `/stars/star<N>/*` handling. Replaced the
  "loop over up to 12 stars, each independently rolling dice with its
  own cooldown" spawn logic with **one** generator: a single
  darkness-scaled trigger probability, pitch/pan randomized per grain
  instead of sourced from a specific star's magnitude/x-position.
- **The twinkle generator's simultaneous-grain ceiling now also scales
  with darkness** (`MIN_GRAINS=2` at darkness 0 → `MAX_GRAINS=10` at
  darkness 1, was a flat `10`), on top of the trigger-probability
  scaling already there — a bigger, more intentional contrast between
  "a few dim stars" and "a celestial ocean full of sparkles" per
  TODO.md's own phrasing, not just a quieter/busier version of the same
  density.
- **New toggle key `d`**: forces `/stars/darkness` to a pristine `1.0`
  regardless of what's actually arriving — a live "what would this
  sound like without light pollution" A/B, distinct from the existing
  mute toggles. `TOGGLE_KEYS` dropped `w` (mute_wind, removed with
  wind) accordingly: now `m`/`c`/`s`/`d`.
- Dropped `/clouds/density`'s local-gamma-curve fallback — `Main.py`,
  `stargazer.py`, and `demo_sender.py` all now send
  `/clouds/density_perceptual` directly, so the fallback path this
  demo never actually needed was removed rather than left dead.
- Verified: syntax check, direct `AudioEngine.render_block()` exercise
  across the full darkness range / all mute combinations / the
  override (all outputs finite, override confirmed to produce
  pristine-range output even with darkness=0 incoming), a live
  `demo_sender.py` → `osc_to_sound.py` run over real UDP, and a 200-
  block Monte Carlo of grains-alive at each darkness extreme (~1.5 avg
  at darkness=0, ~3.3 avg at darkness=1, both well under their
  respective ceilings — expected, ceiling is a safety cap not a
  target).

### Changed — `listen/demo_sender.py`

- Removed the `/wind/*` messages and the whole 12-iteration fake-star
  loop. Now sends exactly: `/moon/illumination`, `/moon/above_horizon`,
  `/moon/phase_index`, `/moon/waxing`, `/clouds/density_perceptual`,
  `/time/night_depth`, `/time/is_night`, `/stars/darkness`. Phase
  index/waxing are derived from the same illumination sine wave it
  already animates, so they stay internally consistent with each
  other rather than being independently-faked numbers.

---

## 2026-08-08 (1) — fix: Skyfield cache location, demo_sender.py parity

Follow-up from a user report ("hip_main.dat is taking around 1 minute
to load").

### Fixed

- **`sky_model.py` now pins Skyfield's download cache to
  `data/skyfield_cache/`**, instead of using the default loader, which
  caches in whatever directory the process happens to be launched from.
  Running `Main.py`/`stargazer.py` from a different working directory
  on different occasions was silently re-downloading the ~53MB
  Hipparcos catalog + ~17MB DE421 ephemeris every time — almost
  certainly the cause of the reported ~1-minute load. Verified fixed:
  timed a run from an unrelated `cwd` (`/tmp`) after the fix — ~1s,
  cache correctly reused, nothing re-downloaded, no stray files left
  behind at the invocation directory.
- Moved the two large files that had already been downloaded to the
  project root (`de421.bsp`, `hip_main.dat`) into the new pinned cache
  dir, and added `data/skyfield_cache/` to `.gitignore`.
- Own bug, caught by re-testing after the above: an `Edit` to
  `sky_model.py` briefly left `_load_ephemeris()` missing its `return`
  statement (silently returning `None`) with a stray unreachable
  duplicate line left in `timescale()`. Fixed and re-verified before
  reporting this as done.

### Changed

- **`listen/demo_sender.py` now sends the v1 additions** it was
  previously fully silent on: `/stars/darkness` (slowly oscillating, to
  audibly demonstrate `osc_to_sound.py`'s darkness-scaled twinkle
  rate), `/clouds/density_perceptual`, and `/moon/phase_index` /
  `/moon/waxing` (derived from the same illumination cycle it already
  animates, so the two stay consistent with each other). `NUM_STARS`
  bumped from `6` to `12` to match `sky_model.MAX_STAR_SLOTS` /
  how many slots `Stargazer.maxpat` actually routes. Previously,
  pairing `demo_sender.py` with `osc_to_sound.py` didn't exercise any
  of the v1 stellar-density/cloud-perceptual/moon-phase work at all —
  it now does, without needing real credentials.

---

## 2026-08-07 — v1 redesign implemented

Implements the three "enough for v1" sonification items from `TODO.md`
(stellar density, perceptual cloud cover, defined moon phases) plus the
two Demo application features, per the plan in `v1_redesign.md`. See
`SCIENCE.md` for the models/equations/sources behind the new numbers.

### Added

- **`Python Files/sky_model.py`** — new shared module. `Main.py` and
  `stargazer.py` both now call into this instead of each carrying their
  own copy of star/distance/moon logic, which is how they'd drifted
  apart before (two different `BRIGHT_STARS` lists, two distance
  formulas, two moon fetchers).
- **`data/cities_population.csv`** — bundled GeoNames `cities15000`
  dump (~34k places, name/country/lat/lon/population), used to estimate
  location-based light pollution via Walker's Law. No new API key, no
  live network call at runtime.
- **`SCIENCE.md`** — models, equations, sources, and known limitations
  behind every number `sky_model.py` produces.
- **`v1_redesign.md`** — the design doc this implementation followed.
- New OSC addresses (see `README.md`'s address table for the full,
  current list): `/stars/mag_limit` (now dynamic, was a fixed
  `stargazer.py`-only constant), `/stars/darkness`,
  `/clouds/density_perceptual`, `/moon/phase_index`, `/moon/waxing`.
  `stargazer.py` also now sends a per-star breakdown
  (`/stars/star<N>/*`), matching `Main.py`'s shape, which it never did
  before.
- **Live layer toggles in `listen/osc_to_sound.py`** — press `m` / `w`
  / `c` / `s` while it's running (interactive terminal only) to
  mute/un-mute moon / wind / clouds / stars, for isolating one feature
  at a time.

### Changed

- **Stellar density is now real, location-aware, and dynamic**, in both
  `Main.py` and `stargazer.py`:
  - `Main.py` previously guessed `visible_star_count = 2000 -
    illumination*1800` (moon-only, no location) and sent a hardcoded
    20-star array. It now filters the real Hipparcos catalog (~118k
    stars) by a limiting magnitude derived from this location's
    Walker's-Law darkness estimate plus current moonlight — same
    mechanism `stargazer.py` already used for its aggregate stats, now
    shared and dynamic on both sides.
  - `stargazer.py` previously filtered the catalog against a **static**
    `STAR_MAG_LIMIT` (`.env`, default `6.0`) that ignored location and
    moonlight entirely. That's now the *optional* manual override
    (`STAR_MAG_LIMIT` still works if set); left unset, the limit is
    computed dynamically via `sky_model.limiting_magnitude()`, same as
    `Main.py`.
- **Cloud cover is now perceptually shaped.** Both entry points send a
  new `/clouds/density_perceptual` alongside the existing raw
  `/clouds/density` (nothing that depended on the raw value breaks).
  `listen/osc_to_sound.py` prefers the perceptual value when present,
  and falls back to computing the same curve locally when paired with
  `demo_sender.py` (which doesn't send it).
- **Moon phase is now more than illumination.** `Main.py` already sent
  `/moon/phase` (a correction to an earlier claim made mid-design-
  discussion that it didn't — it did); what was actually missing on
  both entry points was a numeric ordinal (`/moon/phase_index`) and an
  explicit waxing/waning bit (`/moon/waxing`), both now derived from
  AstronomyAPI's phase string rather than by diffing illumination
  between updates.
- **`stargazer.py` now calls `load_dotenv()`.** Pre-existing gap, found
  while smoke-testing this change: it never read the project's `.env`
  file at all, only variables already exported in the calling shell —
  silently defeating the README's `.env`-based setup instructions for
  this entry point specifically. Now consistent with `Main.py`/`moon.py`.
- **`Main.py`'s `SLOW_INTERVAL` fixed from `10` to `300`.** The comment
  said "5 minutes" and the README documents 5-minute updates, but the
  actual value was `10` (seconds) — meaning every run was hitting
  AstronomyAPI and OpenWeatherMap every 10 seconds instead of every 5
  minutes. Also a pre-existing bug, found while reading through the
  loop to wire in the new star engine.
- **`Main.py`/`stargazer.py` no longer make redundant moon API calls.**
  `Main.py`'s old `run_stars()` made its own separate AstronomyAPI
  request just to re-fetch moon illumination that `run_moon()` had
  already fetched moments earlier in the same cycle; it now reads a
  small shared `MOON_STATE` populated by `run_moon()` instead.

### Removed

- `Main.py`'s hardcoded 20-star `BRIGHT_STARS` list, and its
  `normalise_distance()`/`altitude_azimuth_to_xy()` helpers — superseded
  by `sky_model.visible_stars()`, which computes the same shape of data
  (x/y/twinkle/magnitude/distance) from the real catalog instead.
- `/stars/visible_named` (was: how many of the fixed 20 named stars
  were above the horizon). No equivalent concept exists once stars come
  from the full catalog rather than a small named list — dropped rather
  than sending a number nothing meaningful backs.
- `stargazer.py`'s local `compute_stars()` catalog-loading/filtering
  logic and its local `bv_to_temperature_k()` — both now live once in
  `sky_model.py`.

### Known follow-ups (not done here)

- `listen/osc_to_sound.py` receives `/moon/phase_index` and
  `/moon/waxing` nowhere yet — the moon voice there is still
  illumination-only. Making waxing/waning audible (e.g. a pitch-drift
  direction) is still open; see `LISTEN.md`.
- `data/cities_population.csv` only includes places with population >
  15,000 — see `SCIENCE.md` for what that misses.
- The `Max Patches/` side wasn't touched — the new OSC addresses aren't
  wired into `Stargazer.maxpat` yet, only into `Main.py`/`stargazer.py`
  (senders) and `listen/osc_to_sound.py` (the Max-free listener).
- Per `v1_redesign.md`, the "Demo" scope (better tonality, live toggles)
  was assumed to target the `listen/` Python stack rather than the Max
  patch — flagged there as an assumption, not explicitly confirmed.
- The "Production" TODO items (sky-scanning mode, Max-free deployment)
  are explicitly out of scope for this round.
