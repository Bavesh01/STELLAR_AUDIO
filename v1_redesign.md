# STELLAR AUDIO — v1 Redesign

Implementation plan for the items marked "enough for v1" in `TODO.md`
(Aug 6 2026). Scoped to three sonification upgrades — stellar density,
perceptual cloud cover, defined moon phases — plus the two "Demo"
application features. The "Production" section (sky-scanning mode,
Max-free deployment) is deliberately out of scope here; see
[Explicitly deferred](#explicitly-deferred) at the bottom.

## Architecture change: a shared core module

`Python Files/Main.py` and `Python Files/stargazer.py` currently
duplicate and have **drifted apart**: two separate copies of
`BRIGHT_STARS`, two different distance-normalisation functions, two
different moon fetchers, two different OSC address schemes. Before
adding new features on top of that, pull the actual computation out of
both into one shared module both files import from:

```
Python Files/
├── sky_model.py     ← NEW: all the "what's the number" logic below
├── Main.py           ← loop: owns timing, ports, /time/*, /sky/* color
└── stargazer.py       ← one-shot: owns env-config, single-port send
```

`sky_model.py` exposes plain functions (`estimate_darkness(...)`,
`limiting_magnitude(...)`, `visible_stars(...)`, `perceived_cloud_cover(...)`,
`moon_phase_info(...)`) that take primitive inputs and return primitive
outputs — no OSC, no I/O, no globals — so both entry points call the
same logic and can't silently diverge again. `Main.py` keeps its loop,
its dual ports, its once-a-second `/time/*` tick, and its `/sky/*`
color computation (nothing else currently produces those, and the Max
patch depends on them — see the cron/loop tradeoffs discussed above).
`stargazer.py` keeps its one-shot shape and `Config` dataclass, and
stays the right tool for a future cron/website snapshot use.

No new dependencies for this: `skyfield` and `pandas` are already in
`requirements.txt` (currently only used by `stargazer.py`) — `Main.py`
just needs to start importing them via `sky_model`.

## Feature 1 — Stellar density (location- and light-pollution-aware)

**Problem today:** `Main.py` invents a count (`2000 - illumination*1800`,
moon-only, no location) and sends a fixed 20-star array. `stargazer.py`
filters the real Hipparcos catalog but against a **static** magnitude
cutoff (`STAR_MAG_LIMIT=6.0` env var) that ignores both location and
moonlight. Neither is a real "how full does the sky look from here"
number.

**Pipeline:**

```
population/distance darkness proxy ─┐
   (Walker's Law, see below)         ├─► sky background brightness (μ) ─► limiting magnitude ─► filter Hipparcos catalog
moon light contribution              │        mag/arcsec²                  (Crumey formula /      (mag ≤ limit, alt > 0)
   (stargazer.py already has          ┘                                     Bortle↔NELM table)            │
    estimate_moon_lux())                                                                                    ▼
                                                                                                real count + real list of
                                                                                                visible stars (pos/mag/color)
```

1. **Darkness proxy — Walker's Law.** Sky glow from a population
   center falls off roughly as `population / distance^2.5`
   ([Walker 1977](https://arxiv.org/pdf/astro-ph/9811293); still the
   standard first-order model, e.g. used in
   [NPS's light-pollution modeling](http://www.georgewright.org/184albers.pdf)).
   Sum that ratio over the nearest ~few hundred entries in a bundled
   city/population table (a
   [GeoNames](https://www.geonames.org/)-derived CSV — a few MB, static,
   no API key, no live network call) to get a single darkness score for
   the current lat/lon.
   - *Action item:* source/trim the actual GeoNames cities file and
     commit it (or a generation script) under a new `data/` folder.
   - This deliberately skips the 2.9GB VIIRS/Falchi raster option —
     same underlying physics at negligible integration cost.

2. **Convert darkness → limiting magnitude.** Either the full
   [Crumey (2014)](https://arxiv.org/pdf/1405.4209) formula
   `m_lim = 0.426·μ − 2.365 − 2.5·log(F)`, or the simpler
   [Bortle-class ↔ NELM lookup table](https://en.wikipedia.org/wiki/Bortle_scale)
   (Class 1 ≈ NELM 7.6–8.0 … Class 9 ≈ NELM ≤4.0) if the formula proves
   fiddly to tune by ear. Combine with moonlight's own brightening
   effect (already computed as `light_lux` in `stargazer.py`) so a full
   moon washes out faint stars even at a dark-sky location, same as
   real life.

3. **Filter the catalog.** Reuse `stargazer.py`'s existing
   `compute_stars()` shape (Hipparcos via Skyfield, `magnitude ≤ limit`
   and `altitude > 0`), but with the limit now computed per-call from
   step 2 instead of a fixed constant. This replaces `Main.py`'s
   hardcoded 20-star array *and* gives real per-star position/magnitude/
   color data to sonify — strictly more than the current fixed list.

**OSC changes:** `/stars/count` becomes real (catalog-derived, not
guessed); add `/stars/mag_limit` (already exists in `stargazer.py`,
newly dynamic) and `/stars/darkness` (0–1, the Walker's-Law proxy
itself — useful as its own sonification input, not just an
intermediate value).

## Feature 2 — Cloud cover, perceptually shaped

**Problem today:** `/clouds/density` is sent as raw 0–1 cover
percentage — linear. Your own note is right that this won't *feel*
linear: perceived intensity of most stimuli follows a compressive
power-law response (Stevens' power law) — differences near the extremes
register less than the same-sized difference in the middle.

**Fix:** add `perceived_cloud_cover(raw)` to `sky_model.py` — a gamma
curve, `perceived = raw ** gamma` with `gamma < 1` (start around
0.5–0.6), which stretches out sensitivity in the 0–60% range and
compresses the 80–100% range where it currently "all sounds the same."
Send **both**: keep `/clouds/density` as the raw value (some Max voices
may already be tuned to it) and add `/clouds/density_perceptual` as the
new shaped one, so existing patch wiring doesn't silently break.

- *Action item:* the exact `gamma` is an ear-tuning constant, not a
  research question — pick a starting value, listen, adjust. Good
  candidate for the "Live toggles" tool below (isolate clouds, sweep
  gamma live).

## Feature 3 — Moon phases (not just illumination)

**Problem today:** AstronomyAPI already returns a categorical phase
string (`moon_data["extraInfo"]["phase"]["string"]`, e.g.
`"WAXING_GIBBOUS"`) — `moon.py` and `stargazer.py` read it, but
**`Main.py` discards it entirely**, sending only the continuous
`illumination` fraction. That fraction alone can't distinguish waxing
from waning (25% illuminated is ambiguous between first-crescent and
last-crescent) — which is exactly the "cultural moon markers" gap you
flagged.

**Fix:** this is mostly a plumbing fix, not new research:
1. Stop dropping `phase_name` in `Main.py` — send it, same as
   `stargazer.py` already does.
2. Add `moon_phase_info()` to `sky_model.py` that maps the API's phase
   string to: `/moon/phase_name` (string, unchanged), `/moon/phase_index`
   (0–7 ordinal across the traditional 8 phases, for anything in Max
   that wants a number rather than a symbol to route on), and
   `/moon/waxing` (0/1 — growing vs shrinking), derived straight from
   the string rather than by differencing illumination over time (which
   `stargazer.py`'s one-shot model couldn't do anyway, having no memory
   of the previous run).
3. Sound-design note for whoever wires the Max voice (flagged, not
   decided here): waxing vs. waning is the one bit this feature adds
   that illumination alone never could — e.g. a slow upward vs.
   downward pitch drift, or a distinct timbre swap at new/full, is
   where that bit should actually become audible.

## Application features (Demo)

Both target the `listen/` Python stack (`osc_to_sound.py` /
`demo_sender.py`), not the Max patch — matching how the README already
frames Max as "Production" and `listen/` as the free/fast-iteration
path. **Flagging this as an assumption**, not yet confirmed with you —
flip it if you meant the Max synth voices instead.

- **Better sound / tonality:** worth a short spike comparing a couple
  of Python music/synthesis approaches for the moon drone + star blips
  before committing — e.g. constraining frequencies to a scale (via a
  small library like `mingus` or just a hardcoded scale-quantization
  function) instead of the current raw-Hz mapping in
  `osc_to_sound.py`'s `AudioEngine`, so the twinkle/drone pitches
  always land in-key rather than at arbitrary frequencies.
- **Live toggles:** a terminal keypress toggle running alongside
  `osc_to_sound.py` (e.g. `m`/`w`/`c`/`s` to mute/solo moon/wind-clouds/
  stars) — no new dependencies, fastest to build, and directly useful
  for tuning the new cloud gamma and star density curve by ear in
  isolation.
  **Status: done**, current key set is `m`/`c`/`s`/`d` (wind dropped
  along with the rest of the demo's wind support; `d` added as a
  pristine-sky A/B beyond the original mute-only plan) — see
  `LISTEN.md` for the current table and `CHANGELOG.md` for the
  mute-stars silence fix and live-refreshing status line that came out
  of actually using this by ear.

## File-by-file summary

- **New `Python Files/sky_model.py`**: `estimate_darkness()`,
  `limiting_magnitude()`, `visible_stars()`, `perceived_cloud_cover()`,
  `moon_phase_info()`. Pure functions, no OSC/I/O.
- **`Main.py`**: drop `BRIGHT_STARS`/`normalise_distance`/
  `altitude_azimuth_to_xy` and the fake star-count formula; call
  `sky_model` instead. Stop dropping `phase_name`. Keep the loop, dual
  ports, `/time/*` tick, `/sky/*` color — untouched.
- **`stargazer.py`**: swap the static `STAR_MAG_LIMIT` config value for
  a call into `sky_model.limiting_magnitude()`. Gains the same darkness-
  aware star count and cloud-perceptual value "for free" without
  changing its one-shot/cron shape.
- **`listen/osc_to_sound.py`**: add the mute/solo keypress toggle;
  handle the two new OSC addresses (`/clouds/density_perceptual`,
  `/stars/darkness`) alongside the existing ones per its own
  "intentionally left out" list in `LISTEN.md`.
- **`README.md` / `listen/LISTEN.md`**: OSC address reference tables
  need the new addresses added once implemented.

## Explicitly deferred

Per your own "-- that is enough for v1 --" line and the "Production"
heading: the sky-scanning/traversal mode and Max-free (website)
deployment are **not** part of this redesign. Worth a `v2_redesign.md`
of their own once v1's three sonification changes have actually been
heard and tuned.
