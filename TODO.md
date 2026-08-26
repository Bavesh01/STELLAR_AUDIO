# Things to explore, improve: (Aug 6 2026)

> **v1 status (2026-08-07):** the three "Information to sonify" items and
> "Live toggles" are implemented — see `v1_redesign.md` for the plan,
> `CHANGELOG.md` for exactly what changed, and `SCIENCE.md` for the
> models/equations/sources behind the new numbers. Notes on each item
> below.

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

   **Next up (planned, not started).** Current moon voice is a single
   static sine + quiet octave — reads as a test tone, not a presence.
   Two-layer plan discussed:
   - **Timbre/space:** gentle detuning across 2-3 voices (chorus —
     the standard "tone" → "alive" trick), slow amplitude/pitch LFO
     ("breathing," ~5-15s), actual stereo width (currently dead mono),
     reconsider the 140-280Hz register (warm/low, not silvery) — maybe
     a quiet higher shimmer layer beyond just the octave.
   - **Character earned by data**, closing the gap above: waxing vs.
     waning should shape trajectory (brightening vs. dimming over
     time), not just be silently ignored — right now 50% illumination
     sounds identical either way. New moon vs. full moon should differ
     in more than raw illumination too — new moon near-silent even
     above horizon (matches reality), full moon gets the richest/
     widest/most chorused version of the voice.
   
   Sequenced after the Bortle-scale demo control (done) and before the
   larger "specific stars/planets" idea (Production, not scoped yet) —
   moon was picked as the actual v1 daily-engagement hook: darkness is
   a one-time reveal for a fixed location, moon phase is what
   meaningfully changes night to night. Scoped to the Python listener
   only for now — Max collaborator is away for a while, see
   `MAX_INTERFACE.md`'s intro.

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

