# SCIENCE.md — models, equations, and limitations behind `sky_model.py`

This documents the actual math in `Python Files/sky_model.py`: what each
model is trying to approximate, the equation, where it comes from, and
where it's known to fall short. The goal throughout was "audibly
plausible and directionally correct," not research-grade astrophysics —
several of the constants below are explicitly ear-tuning knobs, called
out as such rather than presented as settled numbers.

See [v1_redesign.md](v1_redesign.md) for the feature-level rationale and
[CHANGELOG.md](CHANGELOG.md) for what this replaced.

---

## 1. Darkness — Walker's Law

**What it models:** how much artificial sky glow reaches a given lat/lon
from nearby population centers.

**Equation** (`estimate_darkness()`):

```
skyglow(lat, lon) = Σ  population_i / distance_i^2.5      for every bundled
                                                             city within 300km
darkness = 1 - clip( (log10(skyglow) - LOG_MIN) / (LOG_MAX - LOG_MIN), 0, 1 )
```

`LOG_MIN = -1`, `LOG_MAX = 6` are calibration points (skyglow ≈0.1 reads
as pristine, skyglow ≈1,000,000 reads as fully light-polluted) — picked
to spread real-world locations across the 0–1 range sensibly, not
derived from a fit against measured data.

**Source:** [Walker (1977)](https://arxiv.org/pdf/astro-ph/9811293) — an
empirical relation between sky brightness, a city's population, and
distance; the `distance^2.5` (steeper than plain inverse-square) accounts
for atmospheric scattering on top of geometric spreading. Still used as
the standard first-order light-pollution model, e.g. in
[NPS's own modeling work](http://www.georgewright.org/184albers.pdf).

**Data:** `data/cities_population.csv` — trimmed from GeoNames'
`cities15000` dump (every named place with population > 15,000
worldwide, ~34k rows). [GeoNames](https://www.geonames.org/), CC-BY 4.0.

**Limitations:**
- **Population as a proxy for light output** is itself an approximation
  — per-capita outdoor lighting varies a lot by country/development
  level and city planning; Walker's Law doesn't correct for that.
- **Places under 15,000 population aren't in the dataset at all.** A
  cluster of small towns, highway lighting, or industrial/mining sites
  near a "remote" point won't register — `estimate_darkness()` will read
  darker than the sky may actually be there.
- **No terrain.** A city 50km away behind a mountain range contributes
  the same as one 50km away across open plain — real skyglow is
  partially blocked by terrain; this model has no elevation data.
- **No atmosphere-of-the-night.** Real sky glow also varies with
  humidity, aerosols, and airglow on a given night; this is a static
  proxy based only on location, computed once per session in `Main.py`.
- The 300km cutoff and the `LOG_MIN`/`LOG_MAX` calibration are
  reasonable-guess constants, not fit against measured sky-brightness
  data — a good candidate to revisit if you get access to real SQM
  (Sky Quality Meter) readings to calibrate against.
- **Sharp sensitivity right at a bundled city's own coordinate**, from
  `MIN_DISTANCE_KM = 1.0` combined with the `^2.5` falloff: querying a
  point sitting almost exactly on one of the CSV's ~34k city
  coordinates lets that single city's population dominate the whole
  sum, near-independent of every other contributor, because it's being
  treated as "distance ≈ 1km from a population center" regardless of
  that city's actual physical size. Concretely — querying the CSV's own
  "Cypress, TX" coordinate (pop. 200,839) gave `darkness = 0.0995`
  (Bortle 8), but a real IP-geolocated point just ~10km away in the
  same town gave `darkness = 0.4194` (Bortle 6): moving off the exact
  coordinate dropped that one city's contribution from ~200,839 down to
  ~600 (99.8% of the original total), leaving Houston — now the nearest
  large contributor at 34km — dominant instead, at a much lower total.
  Net effect: two points that are both "the same suburb, real-world
  indistinguishable" can land noticeably far apart in darkness/Bortle
  class purely from floating-point proximity to a dataset coordinate,
  not from anything physically different about the two points.
  Sharpest right around small-to-mid-population cities (large enough to
  matter, small enough that one city's `pop_i` swings the sum) —
  Houston's own coordinate doesn't show this same swing, since its
  population alone already saturates `LOG_MAX` at any distance a person
  could plausibly stand.

---

## 2. Limiting magnitude — how faint a star the eye still catches

**What it models:** the faintest star magnitude visible to the naked
eye, given how bright the sky background is.

**Equation** (`limiting_magnitude()`):

```
bortle = clip(round(9 - darkness*8), 1, 9)
base_nelm = BORTLE_NELM[bortle]        # lookup table, see below
if moon above horizon:
    base_nelm -= moon_illumination * MAX_MOON_PENALTY_MAG * darkness
```

**Bortle → NELM lookup** (midpoints of Bortle's own published ranges,
from the [Bortle scale](https://en.wikipedia.org/wiki/Bortle_scale)):

| Bortle class | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|
| NELM | 7.8 | 7.3 | 6.8 | 6.3 | 5.8 | 5.3 | 4.8 | 4.3 | 4.0 |

**A more rigorous alternative that exists but isn't implemented:**
[Crumey (2014)](https://arxiv.org/pdf/1405.4209) derived a continuous
formula, `m_lim = 0.426·μ − 2.365 − 2.5·log(F)` (μ = sky brightness in
mag/arcsec², F = a field-of-view factor ~1.4–2.4). The Bortle table was
used instead because it's simpler to reason about and tune by ear — if
the 9-bucket steps ever sound audibly discrete/steppy, switching to
Crumey's formula is the documented next move.

**Moon penalty — `MAX_MOON_PENALTY_MAG = 2.5`:** how many magnitudes of
depth a full moon overhead can cost on an otherwise-pristine sky, scaled
by `darkness` (moonlight matters less where artificial skyglow already
dominates the background). **This constant is a rough approximation,
not a radiative-transfer-grade figure** — real moon-glow contribution
depends on lunar phase angle, altitude, atmospheric extinction, and
angular distance from the target patch of sky, none of which are
modeled here.

**Limitations:**
- Bucketing into 9 Bortle classes discards resolution — two locations
  with meaningfully different darkness can land in the same bucket.
- The moon penalty formula was picked to be "roughly right and audibly
  reasonable," not fit against measured moon-glow data.

---

## 3. Visible stars — Hipparcos catalog, filtered

**What it models:** which real stars are actually above the horizon and
bright enough to count as "visible" right now, from this location.

**Method** (`visible_stars()`): loads the Hipparcos catalog (~118,000
stars, via [Skyfield](https://rhodesmill.org/skyfield/)), filters to
`magnitude <= limiting_magnitude` and `altitude > 0` at the observer's
lat/lon/time, and returns the count plus the brightest N (capped at
`MAX_STAR_SLOTS = 12`, matching how many slots `Stargazer.maxpat`
routes) with on-sky position, magnitude, and (where parallax allows) a
log-normalised distance.

**Distance from parallax:** `distance_ly = 3261.56 / parallax_mas`
(standard parallax–distance relation: `distance_pc = 1000 / parallax_mas`,
1 pc = 3.26156 ly).

**Color/temperature (when available):**
[Ballesteros (2012)](https://arxiv.org/abs/1201.1809)'s B−V-to-temperature
approximation, `T = 4600 · (1/(0.92·BV+1.7) + 1/(0.92·BV+0.62))` — this
was already in the codebase before this redesign, carried over as-is.

**Limitations:**
- **263 Hipparcos entries have incomplete astrometry** (NaN RA/Dec) and
  are dropped outright — a handful of real, presumably faint, stars are
  permanently excluded rather than mis-plotted.
- **`color_index` isn't present** in the currently-installed
  Skyfield/Hipparcos loader's dataframe at all (checked directly while
  building this) — `avg_bv`/`brightest_bv`/temperature fields come back
  `None` in practice today, even though the code path to fill them in
  is there and was already defensively written (`if "color_index" in
  df.columns`) before this redesign. Not a regression, just a
  pre-existing gap worth knowing about if you were expecting temperature
  data to show up.
- **No atmospheric extinction near the horizon.** A star at 2° altitude
  is dramatically harder to actually see than the same star at 80° —
  real extinction can cost 1–3 magnitudes near the horizon. This model
  only checks `altitude > 0`, so low-horizon stars are counted as
  "visible" more readily than a human eye would perceive.
- **Some parallax values are negative or highly uncertain** (a known
  property of the raw Hipparcos catalog, especially for distant/faint
  stars) — negative/zero parallax entries are excluded from distance
  calculation (`distance_ly = None`) rather than producing nonsense
  distances, but the *surviving* values still carry real measurement
  uncertainty this model doesn't propagate.
- **Raw catalog counts vs. commonly-cited "human eye" star counts**:
  figures like "~2,500–4,500 stars visible on a dark clear night" also
  factor in horizon extinction, eye adaptation, and visual crowding —
  things this model doesn't simulate. Expect the raw magnitude-filtered
  catalog count to run higher than those folk-astronomy figures,
  especially at low (dark-sky) magnitude limits.

---

## 4. Cloud cover — perceptual shaping

**What it models:** that a change in cloud cover doesn't *feel* linear
— the same 10-percentage-point change registers differently near 0%,
50%, or 100% cover.

**Equation** (`perceived_cloud_cover()`):

```
perceived = clip(raw, 0, 1) ** gamma        # gamma = 0.55
```

**Grounding:** [Stevens' power law](https://en.wikipedia.org/wiki/Stevens%27s_power_law)
— perceived intensity of most stimuli follows a compressive power-law
response to physical stimulus magnitude, not a linear one. This is a
well-established finding in psychophysics generally.

**Limitation — be clear-eyed about this one:** Stevens' power law is
normally cited with an exponent *measured for a specific modality*
(e.g. ~0.6 for loudness, ~0.33 for brightness). **There is no measured
exponent for "perceived cloudiness"** — `gamma = 0.55` is a plausible
analogy-based starting point, not a sourced constant. It's flagged in
the code itself as an ear-tuning value: change it, listen, adjust.

---

## 5. Moon phase — discrete markers

**What it models:** the cultural/discrete phase concept (new, waxing
crescent, first quarter, ... waning crescent) on top of the continuous
illumination fraction, plus whether the moon is currently waxing or
waning — which illumination fraction alone can't disambiguate (25%
illuminated is ambiguous between early waxing crescent and late waning
crescent).

**Method** (`moon_phase_info()`): reads AstronomyAPI's own categorical
phase string (`extraInfo.phase.string`, e.g. `"WAXING_GIBBOUS"`) and
maps it to an ordinal 0–7 index and a waxing/waning boolean, rather than
inferring the trend by differencing illumination across updates. The
waxing/waning boolean is index-based (`index in (0,1,2,3)`, i.e.
`NEW_MOON..WAXING_GIBBOUS`) — **was** substring-based (`"WAXING" in
key`) until a bug fix (2026-08-20+ session): that check silently
mislabeled `FIRST_QUARTER` as non-waxing, since that string doesn't
literally contain the word "WAXING" despite being the exact midpoint
of the waxing half of the cycle. Affected real `Main.py`/`stargazer.py`
output, not just a cosmetic issue — see `CHANGELOG.md`.

**Limitations:**
- **The exact AstronomyAPI string format wasn't re-verified against a
  live call while writing this** — the matching in `moon_phase_info()`
  is deliberately forgiving of case/spacing, but if AstronomyAPI's enum
  ever uses different tokens, `phase_index` will silently come back
  `-1`. Worth spot-checking the first live response.
- **Observed anomaly during testing:** running `stargazer.py` against
  its default test date (`2026-02-24`) returned `illumination = 0.03`
  (3%) paired with `phase_name = "Waxing Gibbous"` — a gibbous moon
  should read well above 50% illuminated. This looks like an
  inconsistency inside AstronomyAPI's own response for that specific
  date/time, not something introduced by this redesign — `sky_model.py`
  faithfully passes through whatever string the API returns. Worth
  spot-checking against a few live dates if the phase/illumination
  relationship matters for your sound design.
- This entirely depends on AstronomyAPI staying available and
  consistent; there's no local fallback phase calculation.

---

## General limitations of the whole pipeline

- **Everything here optimizes for "audibly interesting and directionally
  correct,"** not scientific precision — it's a sonification project,
  not an observatory tool. Treat every constant in `sky_model.py` as a
  documented starting point, not a fixed truth.
- **No real-time atmospheric seeing/turbulence.** Two nights with
  identical cloud-cover% and moon illumination will sound identical here,
  even if actual observing conditions (haze, humidity, transparency)
  differed.
- **Darkness is computed once per `Main.py` session**, not re-evaluated
  — correct, since it's a function of location alone and location is
  detected once at startup, but worth knowing if you ever add mid-session
  location changes.

## References

- Walker, M. F. (1977). *The California Site Survey.* — sky-glow vs.
  population/distance. https://arxiv.org/pdf/astro-ph/9811293
- Albers, S. & Duriscoe, D. — light-pollution modeling from population
  data, National Park Service. http://www.georgewright.org/184albers.pdf
- Bortle, J. E. (2001). *The Bortle Dark-Sky Scale.*
  https://en.wikipedia.org/wiki/Bortle_scale
- Crumey, A. (2014). *Human Contrast Threshold and Astronomical
  Visibility.* https://arxiv.org/pdf/1405.4209
- Stevens, S. S. (1957). *On the psychophysical law.*
  https://en.wikipedia.org/wiki/Stevens%27s_power_law
- Ballesteros, F. J. (2012). *New insights into black bodies* (B−V to
  temperature approximation). https://arxiv.org/abs/1201.1809
- ESA Hipparcos catalog, via
  [Skyfield](https://rhodesmill.org/skyfield/)/[hipparcos.URL](https://rhodesmill.org/skyfield/api-stars.html)
- [GeoNames](https://www.geonames.org/) `cities15000` dump, CC-BY 4.0
- AstronomyAPI — https://astronomyapi.com (moon position/phase/magnitude)
