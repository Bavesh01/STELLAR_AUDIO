# MAX_INTERFACE.md — the OSC contract between Python and `Stargazer.maxpat`

This is the handoff spec for whoever maintains the Max/MSP side: every
OSC address `Python Files/Main.py` actually sends, on which port, what
it means and its range/type, and — checked directly against the patch
file, not assumed — whether `Max Patches/Stargazer.maxpat` currently
routes it or not.

**Scope: `Main.py` specifically.** Confirmed the only thing actually
feeding `Stargazer.maxpat` — the patch has zero literal reference to
`stargazer.py` anywhere in it; the shared "Stargazer" name is
coincidental. `stargazer.py` is a separate one-shot tool (intended for
a future cron/website snapshot use, per `v1_redesign.md`) with its own
diverging address scheme (`/moon/phase_name` not `/moon/phase`,
`/weather/*` not `/clouds/*`+`/wind/*`, etc.) — confirmed **not** worth
reconciling with this doc's addresses, since it was never meant to
feed Max in the first place. Not covered further here.

**Startup-reliability note:** `Main.py` resends its full update at
`t=0s/5s/15s` on launch (`CHANGELOG.md`'s `(9)` entry), not just once
— fixed because a Python listener could otherwise miss the one-shot
burst if it started a few seconds late. That fix is sender-side and
protocol-agnostic, so it applies equally whether Max or
`listen/osc_to_sound.py` is on the receiving end — no Max-side action
needed, just worth knowing you no longer have to race to open the
patch before starting `Main.py`.

See [SCIENCE.md](SCIENCE.md) for what each computed value actually
means, [CHANGELOG.md](CHANGELOG.md) for when each address was added,
and [listen/LISTEN.md](listen/LISTEN.md) for the Max-free Python
listener — which deliberately consumes only a v1 subset (moon
illumination/horizon, perceptual clouds, darkness, time) and ignores
the rest; this doc is specifically about the gap on the Max side.

---

## Ports

| Port | Carries |
|---|---|
| `7400` | moon, clouds, wind, time, sky color |
| `7401` | stars (kept separate — highest message volume, one block per visible star) |
| `7402` | *not data* — `Main.py` listens here for `/request/refresh`, replying instantly with its cached darkness/moon state instead of making a listener wait out its normal 5-minute cycle. Built for `listen/osc_to_sound.py`'s benefit (pings it automatically on startup, see `CHANGELOG.md`'s 2026-08-20 entry); Max could send the same ping itself, from a `udpsend` object, if useful for testing — not required for normal operation. |

Both are `udpreceive` objects already present in `Stargazer.maxpat` —
the port-level plumbing isn't the gap, specific address routing is.

---

## Status legend

- ✅ **Wired** — confirmed present as a named leaf in an existing
  `route`/`o.route` object in `Stargazer.maxpat` (verified by parsing
  the patch's JSON directly, not by inspecting docs or assuming).
- ❌ **Not wired** — confirmed absent; zero occurrences anywhere in the
  patch file. Falls through unmatched wherever it currently lands.
- ❓ **Unclear** — a prefix-level splitter exists (e.g. `o.route
  /wind`) but no further named-leaf routing was found downstream;
  might be handled some other way this text-level check can't see —
  worth a direct look inside Max rather than trusting either column.

---

## Moon — port 7400

| Address | Type / range | Meaning | Status |
|---|---|---|---|
| `/moon/illumination` | float `0..1` | fraction illuminated | ✅ |
| `/moon/magnitude` | float | apparent magnitude | ✅ |
| `/moon/altitude` | float, degrees (can be negative) | below horizon when `< 0` | ✅ |
| `/moon/azimuth` | float, degrees `0..360` | compass direction | ✅ |
| `/moon/above_horizon` | int `0`/`1` | derived from altitude | ✅ |
| `/moon/phase` | string, e.g. `"WAXING_GIBBOUS"` | AstronomyAPI's phase label | ❌ |
| `/moon/phase_index` | int `0..7` | ordinal per `sky_model.PHASE_ORDER` | ❌ |
| `/moon/waxing` | int `0`/`1` | waxing vs. waning | ❌ |

## Clouds — port 7400

| Address | Type / range | Meaning | Status |
|---|---|---|---|
| `/clouds/density` | float `0..1` | raw cover fraction from OpenWeatherMap | ✅ |
| `/clouds/size` | float, categorical: `0 / 0.3 / 0.5 / 0.6 / 0.8 / 0.9 / 1.0` | bucketed by weather condition code | ✅ |
| `/clouds/movement` | float `0..1` | wind-speed-normalised | ✅ |
| `/clouds/visibility` | float, `visibility_m / 10000` (can exceed `1.0`) | | ✅ |
| `/clouds/density_perceptual` | float `0..1` | `density ^ 0.55` — the perceptually-shaped value, see `SCIENCE.md` §4 | ❌ |

## Wind — port 7400

| Address | Type / range | Meaning | Status |
|---|---|---|---|
| `/wind/direction` | float, degrees `0..360` | | ❓ |
| `/wind/speed` | float `0..1` | normalised, capped at 20 m/s | ❓ |
| `/wind/gust` | float `0..1` | normalised, capped at 20 m/s | ❓ |
| `/wind/pan` | float `-1..1` | `sin(direction)` | ❓ |

Only `o.route /wind` (the prefix splitter) was found — no named
`/wind/direction` etc. leaf routing downstream. Worth confirming
directly in Max whether these are actually reaching anything.

## Time — port 7400 (updates every 1s)

| Address | Type / range | Meaning | Status |
|---|---|---|---|
| `/time/hour`, `/time/minute`, `/time/second` | ints | | ✅ |
| `/time/night_depth` | float `0..1` | how deep into "night" (20:00–06:00 ramp) | ✅ |
| `/time/season` | float `0..1` | sinusoidal by day-of-year | ✅ |
| `/time/normalised` | float `0..1` | fraction through the current day | ✅ |
| `/time/is_night` | int `0`/`1` | `hour >= 20 or hour < 6` | ❌ |

## Sky color — port 7400

| Address | Type / range | Meaning | Status |
|---|---|---|---|
| `/sky/r`, `/sky/g`, `/sky/b` | float `0..1` each | | ✅ |
| `/sky/brightness` | float | weighted luminance | ✅ |
| `/sky/warmth` | float `0..1` | | ✅ |

## Stars — port 7401

| Address | Type / range | Meaning | Status |
|---|---|---|---|
| `/stars/count` | int | total visible above horizon right now | ✅ |
| `/stars/moon_interference` | float `0..1` | = current moon illumination | ✅ |
| `/stars/star<N>/x`, `/y` | float | screen-space-ish position, `N = 0..11` | ✅ |
| `/stars/star<N>/twinkle`, `/magnitude` | float | | ✅ |
| `/stars/star<N>/distance_norm` | float `0..1` | log-normalised distance | ✅ for most `N`; `star0`/`star8`/`star10`/`star11`'s route boxes are missing this leaf specifically — inconsistent, worth a look |
| `/stars/darkness` | float `0..1` | Walker's-Law light-pollution proxy, see `SCIENCE.md` §1 | ❌ |
| `/stars/mag_limit` | float | dynamic limiting magnitude, see `SCIENCE.md` §2 | ❌ |
| `/stars/visible_named` | — | **dead address** — routed in the patch, but no longer sent by any Python script (removed when the star list went dynamic, see `CHANGELOG.md`'s 2026-08-07 entry). Harmless, just never fires. | (routed, but nothing arrives) |

---

## Action items for `Stargazer.maxpat`

Five real gaps, in priority order (darkness first — it's the one with
verified, dramatic audible range once wired, see `CHANGELOG.md`'s
`(3)` entry):

1. **`/stars/darkness`** — add a `darkness` leaf to the existing
   `o.route /count /moon_interference /visible_named` object (or a new
   dedicated route), port 7401.
2. **`/moon/waxing`** and **`/moon/phase_index`** — add both as leaves
   to the existing `route /moon/illumination /moon/magnitude
   /moon/altitude /moon/azimuth /moon/above_horizon` object, port 7400.
   (`/moon/phase` is a string/symbol rather than a float — same route
   object handles symbols fine, just be aware it's not a number.)
3. **`/clouds/density_perceptual`** — add to the existing `route
   /clouds/visibility /clouds/density /clouds/size /clouds/movement`
   object, port 7400.
4. **`/time/is_night`** — add to one of the existing `/time/*` route
   objects, port 7400.
5. **Confirm wind routing** — verify `/wind/direction` /
   `/wind/speed` / `/wind/gust` / `/wind/pan` actually reach something
   playable; only the `/wind` prefix splitter was found in this check.

Optional cleanup: `/stars/mag_limit` isn't wired either (same object
as darkness) — not asked for specifically, but free to add alongside
darkness since it's the same fix.
