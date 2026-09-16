# Things to explore, improve: (Aug 6 2026)

> **v1 status (2026-09-04):** scope locked. Stellar density, cloud
> cover, and the moon's illumination/timbre are all demo-ready as of
> this date — user's own call. **One item remains before v1 is
> actually done: waxing vs. waning needs to be audibly distinct**
> (item 3 below). Everything else that's been discussed since (moon
> chord/composition, altitude sonification, ensemble analysis,
> specific stars/planets, Max wiring) is explicitly deferred past v1 —
> see each item's notes for where. See `v1_redesign.md` for the
> original plan, `CHANGELOG.md` for exactly what changed, and
> `SCIENCE.md` for the models/equations/sources behind the numbers.

## Information to sonify
1. **(NEW) Stellar density:** How bright does the sky feel? Is it just a few dim stars in the sky or a celestial ocean full of sparkles. Can we do it based on location, and can it be implicitly affected by light pollution?

   ✅ **Done.** Location-based, light-pollution-aware, dynamic: a
   Walker's-Law darkness estimate (bundled GeoNames city/population
   data, no new API key) feeds a limiting magnitude that filters the
   real Hipparcos star catalog — replacing the old hardcoded 20-star
   list and moon-only guessed count in both `Main.py` and
   `stargazer.py`. `listen/osc_to_sound.py`'s demo mode makes it
   audible via a single darkness-driven twinkle generator (both how
   often it fires and how many blips can layer at once scale with
   darkness) rather than tracking individual stars — see
   `listen/LISTEN.md`'s "why no per-star data" note for why that's a
   more honest fit for "density" than the original per-star approach
   was. See `SCIENCE.md` §1–3 for the model and its
   limitations (notably: no atmospheric extinction near the horizon,
   no terrain shielding, places under 15k population aren't in the
   dataset).

2. **Cloud cover:** Are there clouds blocking the view? What is the realistic experience of cloud cover? It can't be linear from 0 to 100% as towards the end it feels saturated or not as much change is felt... just a heuristic.

   ✅ **Done.** A gamma/power-law curve (Stevens' power law — see
   `SCIENCE.md` §4) now shapes cloud density before it's used for
   volume in `listen/osc_to_sound.py`; sent as `/clouds/density_perceptual`
   alongside the original raw value from both `Main.py` and
   `stargazer.py`. The exact curve (`gamma = 0.55`) is explicitly an
   ear-tuning constant, not a measured one — adjust and listen.

3. **Moon Illumination (with defined phases):** Can the user tell by the sound what the illumination (plus cultural moon markers--waning/waxing, quarters, halves, full/new) is by simply hearing the sound? What combination of data might achieve that.

   🟡 **Data pipeline done, audible mapping still open.** AstronomyAPI's
   phase name was already being sent by `Main.py` (a correction to an
   earlier assumption made mid-design that it wasn't); what was missing
   — a numeric phase index and an explicit waxing/waning bit — is now
   sent by both entry points (`/moon/phase_index`, `/moon/waxing`, see
   `SCIENCE.md` §5). **Not yet done:** nothing actually listens for
   those two new addresses and makes waxing vs. waning *sound* like
   anything different, in either `listen/osc_to_sound.py` or the Max
   patch — that sound-design step is still open.

   **Update (2026-08-19→20): Layer 1 (timbre/space) mostly done.**
   The moon voice is no longer a single static sine — it's now 3
   slightly detuned voices (chorus), tuned over 3 rounds of direct
   listening feedback (a first attempt at ±7 cents was "too
   oscillatory... almost braying"; switching to fixed-Hz detune
   instead of cents fixed a second issue where full moon was
   measurably more wobbly than new/half, since cents-based detuning
   scales with register). Also tuned: the new-moon amplitude floor,
   raised in small increments after "can't hear the new moon" feedback,
   landing on a middle ground between realism and audibility. Full
   reasoning trail, including the two attempts that didn't fully work
   and why, in `PSYCHOACOUSTICS.md` Part II. **Still open from Layer
   1:** dedicated amplitude "breathing" LFO (partially covered by the
   detune drift, not a separate thing), stereo width (still mono),
   register reconsideration (tested via A/B, ruled out as the actual
   problem, left unchanged).

   **Layer 2 (character earned by real data) — still open.** Waxing
   vs. waning still isn't consumed by the audio engine at all — 50%
   illumination still sounds identical whether waxing or waning.
   `demo_sender.py` was rebuilt to cycle through 4 real lunar phases
   (New/First Quarter/Full/Last Quarter, 20s each) with real
   `sky_model.moon_phase_info()`-derived phase data, as groundwork for
   this — but nothing plays that data differently yet. A real,
   pre-existing bug was found and fixed while building this:
   `moon_phase_info()`'s waxing check was substring-based and
   mislabeled `FIRST_QUARTER` as non-waxing (see `SCIENCE.md` §5) —
   affected real `Main.py`/`stargazer.py` output too, not just the
   demo.

   Sequenced after the Bortle-scale demo control (done) and before the
   larger "specific stars/planets" idea (Production, not scoped yet) —
   moon was picked as the actual v1 daily-engagement hook: darkness is
   a one-time reveal for a fixed location, moon phase is what
   meaningfully changes night to night. Scoped to the Python listener
   only for now — Max collaborator is away for a while, see
   `MAX_INTERFACE.md`'s intro.

   **Checkpoint (2026-09-02): "~75% there, enough balance between
   representation and presentation."** User's own verdict after a
   register exploration (4 alternatives A/B'd against 140-280Hz, none
   beat it — see `CHANGELOG.md`) and a second new-moon floor raise
   (`0.26 → 0.30`, still audible-but-quiet by design). Good stopping
   point for this pass — the two open threads for whenever it resumes:
   Layer 2's waxing/waning trajectory (above), and the "new moon as
   calendar event, not just a light level" reframe (translation over
   transcription — see `PSYCHOACOUSTICS.md` §10's third bullet),
   deliberately parked as its own larger, not-yet-scoped design
   question rather than folded into this pass.

   **Declared the final v1 task (2026-09-04).** Everything else —
   stellar density, cloud cover, the moon's timbre/register/floor — is
   demo-ready; user's own call. Waxing/waning is what's left before v1
   is actually closed out. Live candidates discussed so far, cheapest
   to most involved: detune-rate-by-direction (rejected by the user's
   own reasoning — the drift is deliberately organic/near-random
   already, so its rate isn't a reliable place to hang meaning),
   overtone-mix brightening (cheap, reuses an existing parameter),
   pitch-drift direction (strongest candidate — rising while waxing /
   falling while waning, leaning on the same intuition as a Doppler
   shift: rising pitch reads as "approaching/growing," which
   structurally matches what waxing actually is). The "new moon as
   calendar event" reframe above stays explicitly deferred past v1,
   not folded into this task.

   **Bigger open question, explicitly parked for real composition/
   production judgement rather than solved solo here: should the moon
   graduate from one detuned voice into an actual chord** — 2-3
   distinct pitches, each potentially carrying a different piece of
   information (e.g. illumination, waxing/waning, altitude), rather
   than 3 near-unison voices reading as one thing? Real architectural
   difference from the current chorus/detuning, not an extension of it.
   Altitude specifically raised as possibly wanting its own
   sonification treatment too — stereo pan, breathing rate/depth, or
   drift direction near the horizon — but genuinely undecided, not a
   spec, don't build from this line alone.

   Direct tension worth holding onto rather than resolving by just
   adding things: "good economy" — every simultaneously-mapped
   dimension risks masking the others, and star+moon together are
   already hitting a perceptual ceiling with far less going on (see the
   **Ensemble analysis** item under Production, below). More voices/
   dimensions on the moon specifically cuts against that, not with it —
   worth reconciling together, not solved by instinct alone.

-- That is enough for v1, as the expectation is for the user to feel a difference and point out data --

## Application features

### Demo

- **Better sound:** Can I get good music tonality to test sonic relationships? What python libraries might allow me to achieve this?

  ⬜ **Not started.** `v1_redesign.md` proposes a short spike — scale-
  quantizing the moon/star pitches (e.g. via a small library like
  `mingus`, or a hardcoded scale-quantization function) instead of the
  current raw-Hz mapping in `osc_to_sound.py`'s `AudioEngine` — but
  that comparison/implementation hasn't been done yet.

- **Live toggles:** Would I need a SITL or a basic UI that allows me to toggle the information to play such that I can isolate and study features?

  ✅ **Done**, via the lighter of the two options rather than a full
  UI: `listen/osc_to_sound.py` now has terminal keypress mute/un-mute
  toggles (`m`/`c`/`s` for moon/clouds/stars — `w`/wind dropped when
  the demo scope narrowed to just the 3 items above) while it's
  running interactively, for isolating one feature at a time. A basic
  graphical/web UI was considered and deliberately skipped for v1 — see
  `v1_redesign.md`'s "Toggle UI" discussion.

  Also added a `d` key beyond the original ask: forces stellar density
  to a pristine dark-sky value regardless of the real incoming data —
  a live "what would this sound like without light pollution" A/B,
  for demoing the density feature specifically. See `CHANGELOG.md`.


### Production

*(explicitly out of scope for v1 — see `v1_redesign.md`'s "Explicitly
deferred" section)*

- **Scanning feature:** Is it worth having a mode to scan patches of the sky and traverse through it alongside an ambient view? In case to hear motifs of certain constellations, planets, or even locate the milky way.

- **Bortle scale demo:** Can we have a slider or a toggle that shows audio quality for different Bortle classes? It can be part of

  ✅ **Done**, via keyboard control rather than a UI slider (matches
  `osc_to_sound.py`'s existing toggle-key pattern): press `1`–`9` in
  `demo_sender.py` to instantly hear that Bortle class, `0` to release
  back to the real `--lat`/`--lon` reading. Took two follow-up fixes
  to get right — a hardcoded `BORTLE_DARKNESS` table, tuned so classes
  land as evenly *perceived* audible steps rather than evenly spaced
  darkness or density (both of which sounded uneven in practice). See
  `listen/LISTEN.md` and `CHANGELOG.md` for the full story.

- **Deployment:** Can it be deployed without using MAX/MSP? Not sure yet, but could be a website if possible.

- **Ensemble analysis (post-v1):** Testing star + moon together (not
  isolated) is hitting a real perceptual ceiling — hard to judge
  musicality or tell subtle changes apart once both voices are playing
  at once. Nearly all tuning so far (pentatonic quantization, moon
  detuning) was verified voice-by-voice, with only a light loudness
  check of the full mix at the end — not a real look at how the voices
  interact: masking, register/frequency conflicts, how much
  simultaneous information a listener can actually track. Worth
  dedicated thought once v1's individual voices are settled, not
  folded into single-voice tuning. Not started.

## Process

- **Doc verbosity/tone.** `PSYCHOACOUSTICS.md` Part II (moon) reads as
  over-explaining small tactical calls (Hz vs. cents mechanics, the
  exact `0.04` floor-increment schedule) as design philosophy — Part I
  (stars) stayed grounded in real substance (critical bands,
  established scale theory) and proportionate. `PSYCHOACOUSTICS.md`/
  `SCIENCE.md` are user-facing and should read as genuine domain
  engagement, not an implementation log — that level of granular detail
  belongs in `CHANGELOG.md` instead. Needs an editorial trim of Part II
  specifically, and more restraint on future entries. Not started.

