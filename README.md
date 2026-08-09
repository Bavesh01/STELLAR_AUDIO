# STELLAR AUDIO — sonifying the sky above you

STELLAR AUDIO turns real-time astronomy and weather data for your location
into a generative soundscape. Python scripts pull the data (moon position,
visible stars, cloud cover, wind, time of night) and broadcast it as
[OSC](https://en.wikipedia.org/wiki/Open_Sound_Control) messages; a
Max/MSP patch listens for those messages and turns them into sound.

```
 IP-geolocation, AstronomyAPI,          OSC over UDP           Max/MSP synthesis
 OpenWeatherMap / Open-Meteo    ─────►  127.0.0.1:7400/7401  ─────►  audio out
      (Python Files/*.py)                                     (Max Patches/*.maxpat)
```

No Max? See [`listen/LISTEN.md`](listen/LISTEN.md) for a small Python-only
adapter that plays a basic version of the same soundscape straight through
your speakers.

## Data flow

1. **Location** is auto-detected from your public IP (`ip-api.com`) — no
   manual entry needed. Falls back to Boston if that lookup fails.
2. **Python** (`Python Files/`) polls a couple of free/paid APIs for that
   location and does some local astronomy math, then sends the results as
   OSC messages over UDP.
3. **Max/MSP** (`Max Patches/Stargazer.maxpat`) receives those OSC messages
   and routes each value to a synthesis voice.

| Port | Carries                              |
|------|----------------------------------------|
| 7400 | moon, clouds, wind, time, sky color   |
| 7401 | stars (kept separate — most messages) |

### OSC address reference

Every address `Main.py` sends. **Not all of these are actually routed
by `Stargazer.maxpat` yet** — see [MAX_INTERFACE.md](MAX_INTERFACE.md)
for exactly which ones are wired vs. still need a route added,
verified directly against the patch file rather than assumed:

| Address                              | Range / meaning                                   |
|---------------------------------------|----------------------------------------------------|
| `/moon/illumination`                  | 0.0 (new moon) – 1.0 (full moon)                  |
| `/moon/phase`                         | AstronomyAPI's phase name, e.g. `"Waxing Gibbous"` |
| `/moon/phase_index`                   | 0–7 ordinal (0=new..4=full..7=waning crescent), -1 if unrecognised |
| `/moon/waxing`                        | 0 or 1 — growing vs. shrinking                     |
| `/moon/magnitude`                     | apparent brightness, more negative = brighter      |
| `/moon/altitude`, `/moon/azimuth`     | degrees, position in the sky                      |
| `/moon/above_horizon`                 | 0 or 1                                            |
| `/stars/count`                        | real count of Hipparcos-catalog stars above the horizon at/below the current limiting magnitude |
| `/stars/mag_limit`                    | the limiting magnitude driving that count — dynamic, from location darkness + moonlight |
| `/stars/darkness`                     | 0 (light-polluted) – 1 (pristine dark sky), this location's Walker's-Law estimate |
| `/stars/moon_interference`            | 0–1, how much moonlight is washing stars out (= moon illumination) |
| `/stars/star<N>/x`, `/y`               | on-sky position, -1..1 (you are at the centre)     |
| `/stars/star<N>/twinkle`               | 0–1, higher near the horizon                       |
| `/stars/star<N>/magnitude`             | apparent brightness (lower = brighter)             |
| `/stars/star<N>/distance_ly`, `/distance_norm` | light-years (absent for a few catalog stars with no usable parallax), and a log-normalised 0–1 version |
| `/clouds/density`                     | 0–1, raw cloud cover %                            |
| `/clouds/density_perceptual`           | 0–1, gamma-shaped version of the above (see SCIENCE.md) — use this one for anything meant to *feel* linear |
| `/clouds/size`, `/movement`, `/visibility` | 0–1, derived from weather condition/wind      |
| `/wind/direction`                      | degrees, meteorological (0=from the North)         |
| `/wind/speed`, `/gust`                 | 0–1, normalised against 20 m/s                    |
| `/wind/pan`                           | -1..1, east/west component of wind direction       |
| `/time/hour`, `/minute`, `/second`     | wall clock                                        |
| `/time/is_night`, `/night_depth`       | 0/1, and 0–1 progress through the night            |
| `/time/season`                        | 0–1, sine wave over the year (0/1 = winter, 0.5 = summer) |
| `/time/normalised`                    | 0–1, time of day                                  |
| `/sky/r`, `/g`, `/b`                   | approximate sky colour, 0–1 each channel           |
| `/sky/brightness`, `/warmth`           | 0–1 derived from the RGB above                     |

`stars/star<N>` indices (0–11 — `Stargazer.maxpat`'s `o.route` objects only
route that many) are the brightest currently-visible catalog stars, brightest
first, recomputed every update — star 0 isn't always the same physical star.
See [SCIENCE.md](SCIENCE.md) for the models behind `/stars/*` and
`/clouds/density_perceptual`, and [v1_redesign.md](v1_redesign.md) /
[CHANGELOG.md](CHANGELOG.md) for how this changed from the original fixed
20-star list.

## Python side (`Python Files/`)

Two different entry points — different execution models (continuous loop
vs. one-shot/cron), not different feature sets. Both call into
**`sky_model.py`** for the actual star/darkness/cloud/moon-phase math, so
they can't drift apart the way they originally did (see
[CHANGELOG.md](CHANGELOG.md)):

- **`Main.py`** — the one to actually run. A continuous loop: time updates
  every second, everything else every 5 minutes, all sent automatically for
  your current (IP-detected) location. Uses the AstronomyAPI + OpenWeatherMap
  APIs.
- **`stargazer.py`** — a cleaner one-shot rewrite. Configured entirely via
  environment variables (see below), and uses Open-Meteo (no API key)
  instead of OpenWeatherMap for wind/clouds. Run it once (e.g. from cron)
  rather than as a loop — see the cron/loop tradeoffs in
  [v1_redesign.md](v1_redesign.md) for why it stays one-shot rather than
  being merged into `Main.py`.
- **`sky_model.py`** — the shared engine: real-catalog star counts filtered
  by a location- and moonlight-aware limiting magnitude, the light-pollution
  darkness estimate, the perceptual cloud-cover curve, and moon-phase
  classification. Pure functions, no OSC/network — see
  [SCIENCE.md](SCIENCE.md) for what each one models and where the numbers
  come from.
- **`moon.py`, `Sky.py`, `Stars.py`, `Time.py`, `Wind.py`, `Clouds.py`** —
  the single-purpose scripts `Main.py` was originally assembled from. Handy
  for testing one data source in isolation (e.g. `python "Python Files/Wind.py"`
  just to check wind data/OSC without waiting on the full loop). These still
  use their own older, standalone logic (e.g. `Stars.py`'s fixed star list) —
  they weren't ported to `sky_model.py`, since they're meant as quick
  single-source checks, not sound sources in their own right.
  `Clouds.py` is a raw API-response dumper, not a sender.

### Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# then edit .env and fill in ASTRONOMY_APP_ID / ASTRONOMY_APP_SECRET
# (from https://astronomyapi.com) and OPENWEATHER_API_KEY
# (from https://openweathermap.org/api) — stargazer.py doesn't need the
# weather key since it uses Open-Meteo instead.
```

> **Credentials note:** this project was borrowed with live API keys
> hardcoded directly in five of the source files. They've been moved into
> a git-ignored `.env` (see `.env.example` for the expected variable
> names) so nothing is sitting in plaintext source anymore. If this folder
> was ever shared or backed up somewhere before today, treat those keys as
> already exposed — it'd be worth asking whoever's account they belong to
> whether to rotate them.

Then run the live loop:

```bash
python "Python Files/Main.py"
```

## Max/MSP side (`Max Patches/`)

- **`Stargazer.maxpat`** — the main patch. Opens two `udpreceive` objects
  (7400, 7401), routes incoming OSC addresses, and feeds each data stream
  to the relevant synthesis voice below. **Uses CNMAT's
  [odot](https://cnmat.berkeley.edu/odot) objects** (`o.route`,
  `o.atomize`) for some of the OSC handling — if objects show up with a red
  border/missing when you open it, install the `odot` package via Max's
  Package Manager. Also uses Max 8's multichannel (`mc.*`) objects.
- **`FM_PATCH.maxpat`** — an FM synthesis voice (`poly~`/`thispoly~`),
  driven per-star: this is what actually makes each star's twinkle audible.
- **`MOON.maxpat`** / **`Moonharmonic.maxpat`** — the moon's continuous
  drone/harmonic tone, `cycle~`-based, scaled by moon illumination.
  `MOON.maxpat` looks like the earlier standalone version;
  `Moonharmonic.maxpat` is the smaller polyphonic voice actually wired into
  `Stargazer.maxpat`.
- **`Noise_Granulator.maxpat`** — granular texture (`buffer~`/`record~` +
  `mc.play~`/`mc.voiceallocator~`) used for the wind/cloud noise bed —
  records ambient noise into a buffer and grain-plays it back, modulated
  by wind speed and cloud density.

Open `Stargazer.maxpat` in Max 8+, start `Main.py`, and turn on the
`ezdac~` in the patch. **Use `Main.py`, not `stargazer.py`** — despite
both being viable-looking Python entry points, they send several of
the same concepts under different addresses (see
[MAX_INTERFACE.md](MAX_INTERFACE.md)'s intro), so `stargazer.py` would
silently starve most of this patch's routes.

## Listening without Max

If you just want to hear *something* reacting to the data — no Max
license/install needed — see [`listen/LISTEN.md`](listen/LISTEN.md). It's a
small Python script that opens the same two OSC ports and plays a basic
(sine drone + filtered noise + star blips) version of the soundscape
directly through your speakers.

## Project layout

```
STELLAR_AUDIO/
├── README.md               ← this file
├── TODO.md                 ← the running wishlist this v1 redesign was scoped from
├── v1_redesign.md           ← implementation plan for this round of changes
├── SCIENCE.md               ← models/equations/sources/limitations behind sky_model.py
├── CHANGELOG.md              ← what actually changed, in order
├── requirements.txt
├── .env / .env.example      ← API credentials (.env is git-ignored)
├── data/
│   └── cities_population.csv  ← GeoNames city/population table (light-pollution darkness proxy)
├── Python Files/            ← data-fetchers, OSC senders, and sky_model.py (shared engine)
├── Max Patches/             ← the Max/MSP synthesis side
├── listen/                  ← Max-free listening adapter (see LISTEN.md)
└── archive/
    └── StarGazer_original.zip   ← untouched original, kept as a backup
```
