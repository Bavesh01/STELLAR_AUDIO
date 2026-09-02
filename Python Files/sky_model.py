"""
sky_model.py — shared sonification math for STELLAR AUDIO.

Pure computation only: no OSC sends. `Main.py` (the live loop) and
`stargazer.py` (the one-shot/cron entry point) both call into this
instead of each carrying their own copy of the star list, distance
math, and moon fetch — which is how they drifted apart before this
module existed. See ../v1_redesign.md for the design rationale and
sources behind the constants below.
"""

import csv
import math
import os

# ============================================================
#  1. Stellar density — darkness estimate (Walker's Law)
# ============================================================
# Walker (1977): sky glow contributed by a population center falls off
# roughly as population / distance^2.5 — steeper than plain inverse-
# square, because it folds in atmospheric scattering on top of simple
# geometric spreading. Still the standard first-order light-pollution
# model (e.g. used in NPS's own modeling work).
#   https://arxiv.org/pdf/astro-ph/9811293
#   http://www.georgewright.org/184albers.pdf
#
# Bundled dataset: GeoNames "cities15000" dump — every named place
# with population > 15,000 worldwide (~34k rows), trimmed down to
# name/country/lat/lon/population. CC-BY 4.0, https://www.geonames.org/
CITIES_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "cities_population.csv")

WALKER_EXPONENT = 2.5
MIN_DISTANCE_KM = 1.0        # floor so standing in a city doesn't divide by ~0
SEARCH_RADIUS_KM = 300.0     # beyond this a city's ^-2.5 contribution is negligible

# log10(skyglow) calibration points the darkness score is stretched
# between. -1 (skyglow ~0.1) reads as pristine/Bortle-1-ish; 6
# (skyglow ~1,000,000 — roughly "a few km from a multi-million-person
# city center") reads as fully light-polluted/Bortle-9-ish. Tunable —
# see v1_redesign.md.
DARKNESS_LOG_MIN = -1.0
DARKNESS_LOG_MAX = 6.0

_cities_cache = None


def _load_cities():
    global _cities_cache
    if _cities_cache is None:
        cities = []
        with open(CITIES_PATH, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                cities.append((float(row["lat"]), float(row["lon"]), int(row["population"])))
        _cities_cache = cities
    return _cities_cache


def _haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def estimate_darkness(latitude, longitude):
    """
    0.0 (max light pollution, e.g. a megacity core) .. 1.0 (pristine
    dark sky). Sums Walker's-Law contributions from every bundled city
    within SEARCH_RADIUS_KM, then log-compresses the huge dynamic
    range (a city center can be ~7 orders of magnitude "brighter" than
    a remote rural point) onto 0..1.
    """
    skyglow = 0.0
    for lat, lon, pop in _load_cities():
        dist = _haversine_km(latitude, longitude, lat, lon)
        if dist > SEARCH_RADIUS_KM:
            continue
        dist = max(MIN_DISTANCE_KM, dist)
        skyglow += pop / (dist ** WALKER_EXPONENT)

    log_skyglow = math.log10(max(skyglow, 1e-6))
    normalised = (log_skyglow - DARKNESS_LOG_MIN) / (DARKNESS_LOG_MAX - DARKNESS_LOG_MIN)
    darkness = 1.0 - max(0.0, min(1.0, normalised))
    return round(darkness, 4)


def bortle_class(darkness):
    """Rough Bortle 1 (darkest) .. 9 (inner city) from a 0..1 darkness value."""
    return max(1, min(9, round(9 - darkness * 8)))


def darkness_for_bortle(bortle):
    """Exact inverse of bortle_class(): the darkness value a real
    location would need to score to be labeled this Bortle class (1..9)
    — evenly spaced in *darkness*, 0.125 per class. Round-trips exactly:
    bortle_class(darkness_for_bortle(b)) == b for every class boundary.

    Note: `listen/demo_sender.py`'s Bortle-input keyboard control does
    NOT use this — evenly spaced darkness produces very unevenly
    spaced *audible* density once it passes through
    osc_to_sound.py's exponential density curve (almost the entire
    Bortle 9..4 range is barely distinguishable, then it explodes
    between 3..1). That script has its own
    darkness_for_even_bortle_steps(), tuned for evenly perceived
    steps instead — see its docstring and CHANGELOG.md. This function
    is the scientifically literal one; that one is the teaching-ladder
    one. Bortle 1 -> 1.0 and Bortle 9 -> 0.0 either way, only classes
    2-8 actually differ between the two.
    """
    b = max(1, min(9, round(bortle)))
    return (9 - b) / 8.0


# ============================================================
#  2. Limiting magnitude — how faint a star the naked eye still catches
# ============================================================
# Bortle-class -> naked-eye limiting magnitude (NELM), taken from the
# midpoints of Bortle's own published ranges:
#   https://en.wikipedia.org/wiki/Bortle_scale
# A rigorous alternative is Crumey (2014)'s continuous formula,
#   m_lim = 0.426*u - 2.365 - 2.5*log(F)   (u = sky brightness, mag/arcsec^2)
#   https://arxiv.org/pdf/1405.4209
# — the table is used here since it's simpler to reason about and to
# tune by ear; swap in Crumey's formula later if the step-wise feel of
# 9 Bortle buckets turns out to be audible/undesirable.
BORTLE_NELM = {1: 7.8, 2: 7.3, 3: 6.8, 4: 6.3, 5: 5.8, 6: 5.3, 7: 4.8, 8: 4.3, 9: 4.0}

# How many magnitudes of depth a full moon, straight overhead, costs
# on an otherwise-pristine sky. Scaled by `darkness` so moonlight
# matters less where artificial skyglow already dominates the
# background. Approximate — an ear-tuning constant, not a radiative-
# transfer-grade figure. See v1_redesign.md.
MAX_MOON_PENALTY_MAG = 2.5


def limiting_magnitude(darkness, moon_illumination=0.0, moon_above_horizon=False):
    base = BORTLE_NELM[bortle_class(darkness)]
    if moon_above_horizon and moon_illumination > 0:
        base -= moon_illumination * MAX_MOON_PENALTY_MAG * darkness
    return round(base, 2)


# ============================================================
#  3. Visible stars — Hipparcos catalog filtered by limiting magnitude
# ============================================================
# Stargazer.maxpat currently only routes /stars/star0 .. /stars/star11
# (12 slots) via its o.route objects — capping here at that number
# rather than silently sending data nothing listens for.
MAX_STAR_SLOTS = 12

_catalog_cache = None
_ephemeris_cache = None

# Skyfield's default `skyfield.api.load` caches downloads in whatever
# directory the process happens to be launched from — so running
# Main.py/stargazer.py from a different cwd on different days re-
# downloads the ~53MB Hipparcos catalog + ~17MB DE421 ephemeris every
# time (that's almost certainly why a load can take up to a minute).
# Pinning an explicit Loader directory here makes the cache location
# deterministic regardless of cwd, so it only ever downloads once.
SKYFIELD_CACHE_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "skyfield_cache")


def _skyfield_loader():
    from skyfield.api import Loader
    os.makedirs(SKYFIELD_CACHE_DIR, exist_ok=True)
    return Loader(SKYFIELD_CACHE_DIR)


def _load_catalog():
    global _catalog_cache
    if _catalog_cache is None:
        from skyfield.data import hipparcos
        with _skyfield_loader().open(hipparcos.URL) as f:
            _catalog_cache = hipparcos.load_dataframe(f)
    return _catalog_cache


def _load_ephemeris():
    global _ephemeris_cache
    if _ephemeris_cache is None:
        _ephemeris_cache = _skyfield_loader()("de421.bsp")
    return _ephemeris_cache


def timescale():
    """Skyfield timescale (leap-second data), via the same pinned
    cache directory as the catalog/ephemeris above."""
    return _skyfield_loader().timescale()


def bv_to_temperature_k(bv):
    """Ballesteros (2012) approximation for effective temperature from B-V."""
    return 4600.0 * (1.0 / (0.92 * bv + 1.7) + 1.0 / (0.92 * bv + 0.62))


_EMPTY_RESULT = {
    "mag_limit": None, "count": 0, "avg_mag": None,
    "brightest_mag": None, "brightest_alt": None, "brightest_az": None,
    "avg_bv": None, "avg_temp_k": None, "brightest_bv": None,
    "brightest_temp_k": None, "stars": [],
}


def visible_stars(latitude, longitude, when, mag_limit, max_slots=MAX_STAR_SLOTS):
    """
    `when`: a Skyfield Time (e.g. `load.timescale().now()` or `.utc(...)`).

    Returns aggregate stats (count/avg/brightest — same shape
    stargazer.py has always sent) plus a `stars` list capped at
    `max_slots`, brightest first, each with alt/az->xy, twinkle,
    magnitude, and a log-normalised distance where the catalog's
    parallax allows computing one. This replaces both Main.py's
    hardcoded 20-star array/guessed count and stargazer.py's
    previously-static magnitude cutoff with one real, dynamic source.
    """
    from skyfield.api import Star, wgs84
    import numpy as np

    df = _load_catalog()
    eph = _load_ephemeris()
    observer = eph["earth"] + wgs84.latlon(latitude, longitude)

    # A small number of Hipparcos entries have incomplete astrometric
    # solutions (NaN ra/dec) — left in, those NaNs propagate into
    # Skyfield's light-deflection calc and blow up the ephemeris
    # lookup entirely, so they have to be dropped up front.
    sub = df[
        df["magnitude"].notna()
        & df["ra_degrees"].notna()
        & df["dec_degrees"].notna()
        & (df["magnitude"] <= mag_limit)
    ]
    if sub.empty:
        return {**_EMPTY_RESULT, "mag_limit": mag_limit}

    stars = Star.from_dataframe(sub)
    apparent = observer.at(when).observe(stars).apparent()
    alt, az, _ = apparent.altaz()
    alt_deg, az_deg = alt.degrees, az.degrees

    visible = alt_deg > 0
    count = int(np.sum(visible))
    if count == 0:
        return {**_EMPTY_RESULT, "mag_limit": mag_limit}

    mags = sub["magnitude"].to_numpy()[visible]
    alts = alt_deg[visible]
    azs = az_deg[visible]
    parallax = (
        sub["parallax_mas"].to_numpy()[visible]
        if "parallax_mas" in sub.columns
        else np.full(count, np.nan)
    )

    avg_mag = float(np.mean(mags))
    order = np.argsort(mags)  # brightest (lowest magnitude) first
    brightest_i = int(order[0])

    avg_bv = avg_temp_k = brightest_bv = brightest_temp_k = None
    if "color_index" in sub.columns:
        bv = sub["color_index"].to_numpy()[visible]
        valid_bv = bv[~np.isnan(bv)]
        if valid_bv.size:
            avg_bv = float(np.mean(valid_bv))
            avg_temp_k = float(bv_to_temperature_k(avg_bv))
        if not np.isnan(bv[brightest_i]):
            brightest_bv = float(bv[brightest_i])
            brightest_temp_k = float(bv_to_temperature_k(brightest_bv))
    # Note: the currently-installed skyfield/Hipparcos loader doesn't
    # expose a `color_index` column at all, so avg_bv/brightest_bv end
    # up None in practice today — this mirrors stargazer.py's existing
    # (already-defensive) behaviour rather than introducing a new gap.

    with np.errstate(divide="ignore", invalid="ignore"):
        distance_ly = np.where(parallax > 0, 3261.56 / parallax, np.nan)
    finite_d = distance_ly[np.isfinite(distance_ly)]
    log_min = math.log(max(float(np.min(finite_d)), 1e-3)) if finite_d.size else 0.0
    log_max = math.log(max(float(np.max(finite_d)), 1e-3)) if finite_d.size else 1.0

    star_list = []
    for idx in order[:max_slots]:
        idx = int(idx)
        altitude = float(alts[idx])
        azimuth = float(azs[idx])
        edge_distance = 1.0 - (altitude / 90.0)
        az_rad = math.radians(azimuth)
        x = round(edge_distance * math.sin(az_rad), 4)
        y = round(edge_distance * math.cos(az_rad), 4)
        twinkle = round(edge_distance, 4)

        d_ly = float(distance_ly[idx])
        if math.isfinite(d_ly) and log_max > log_min:
            distance_norm = round((math.log(max(d_ly, 1e-3)) - log_min) / (log_max - log_min), 4)
        else:
            d_ly, distance_norm = None, 0.5

        star_list.append({
            "x": x, "y": y, "twinkle": twinkle,
            "magnitude": float(mags[idx]),
            "distance_ly": d_ly,
            "distance_norm": distance_norm,
        })

    return {
        "mag_limit": mag_limit,
        "count": count,
        "avg_mag": avg_mag,
        "brightest_mag": float(mags[brightest_i]),
        "brightest_alt": float(alts[brightest_i]),
        "brightest_az": float(azs[brightest_i]),
        "avg_bv": avg_bv,
        "avg_temp_k": avg_temp_k,
        "brightest_bv": brightest_bv,
        "brightest_temp_k": brightest_temp_k,
        "stars": star_list,
    }


# ============================================================
#  4. Cloud cover — perceptual (non-linear) shaping
# ============================================================
# Perceived intensity of most stimuli compresses at the extremes
# (Stevens' power law) — a change near 0% or 100% cover registers as
# less than the same-sized change in the middle. gamma < 1 stretches
# sensitivity across the low/mid range and compresses the high end,
# matching the "feels saturated near 100%, not linear" note in
# TODO.md. An ear-tuning constant — adjust and listen, no fixed
# "correct" value.
CLOUD_PERCEPTUAL_GAMMA = 0.55


def perceived_cloud_cover(raw_density, gamma=CLOUD_PERCEPTUAL_GAMMA):
    raw = max(0.0, min(1.0, raw_density))
    return round(raw ** gamma, 4)


# ============================================================
#  5. Moon phase — discrete cultural markers, not just illumination
# ============================================================
# AstronomyAPI already returns a categorical phase string (e.g.
# "WAXING_GIBBOUS") in extraInfo.phase.string — moon.py and
# stargazer.py read it; Main.py used to discard it. This gives it a
# stable ordinal index (for Max objects that want a number to route on
# rather than a symbol) and an explicit waxing/waning bit read
# straight off the name, rather than by differencing illumination
# between updates — which a one-shot script like stargazer.py couldn't
# do anyway, having no memory of the previous run.
PHASE_ORDER = [
    "NEW_MOON", "WAXING_CRESCENT", "FIRST_QUARTER", "WAXING_GIBBOUS",
    "FULL_MOON", "WANING_GIBBOUS", "LAST_QUARTER", "WANING_CRESCENT",
]


def moon_phase_info(phase_name):
    """
    phase_name: the string AstronomyAPI returns (spot-check the first
    live response against PHASE_ORDER above — the exact casing/
    spacing of AstronomyAPI's enum wasn't re-verified against a live
    call while writing this, so the normalisation below is
    deliberately forgiving of case/spacing variants).
    """
    key = (phase_name or "").strip().upper().replace(" ", "_")
    try:
        index = PHASE_ORDER.index(key)
    except ValueError:
        index = -1
    # Index-based, not substring-based. The previous check
    # (`"WAXING" in key`) mislabeled FIRST_QUARTER (index 2) as
    # waxing=False — it's literally the midpoint of the waxing half of
    # the cycle (between WAXING_CRESCENT and WAXING_GIBBOUS), it just
    # doesn't happen to contain the word "WAXING" in its name. Indices
    # 0-3 (NEW_MOON..WAXING_GIBBOUS) are the growing half; 4-7
    # (FULL_MOON..WANING_CRESCENT) are not — FULL_MOON is grouped with
    # the non-waxing half here, same convention the old check already
    # used (it never matched FULL_MOON as waxing either). An
    # unrecognised name (index -1) also correctly falls out as
    # non-waxing. Found and fixed while building demo_sender.py's
    # phase cycle, which needed FIRST_QUARTER to correctly read as
    # waxing — see CHANGELOG.md. This also corrects real Main.py/
    # stargazer.py output: both call this same function, so real
    # first-quarter moons were mislabeled non-waxing before this fix.
    waxing = index in (0, 1, 2, 3)
    return {"phase_name": phase_name, "phase_index": index, "waxing": int(waxing)}
