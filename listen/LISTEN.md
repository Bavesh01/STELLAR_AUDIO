# Listening without Max

`osc_to_sound.py` is a small stand-in for `Max Patches/Stargazer.maxpat`,
**scoped to exactly the 3 v1 signals** (see [`../TODO.md`](../TODO.md),
[`../v1_redesign.md`](../v1_redesign.md)): stellar density, moon
illumination/phase, and perceived cloud cover — plus time-of-day, kept
because it gates when the moon voice is audible. It listens on the same
two OSC ports the Python data-fetchers send to, and turns the numbers
into sound directly through your speakers — no Max/MSP install required.

It is deliberately simple: a three-voice detuned drone for the moon, one
filtered-noise bed for clouds, and short decaying "blip" grains for stars. See
[README.md](../README.md) for what the full Max patch does instead —
that side still gets the full data set (wind, sky color, per-star
positions); this demo intentionally doesn't.

## One-time setup

From the project root:

```bash
python3 -m venv .venv          # if you haven't already
source .venv/bin/activate
pip install -r requirements.txt
```

Every terminal you run these scripts in needs the virtual environment —
your prompt should start with `(.venv)`. If it doesn't, either
`source .venv/bin/activate` again, or call its Python directly
(`.venv/bin/python listen/osc_to_sound.py`). Running with the system
`python3` instead gives `ModuleNotFoundError: No module named 'pythonosc'`.

Audio playback shells out to `paplay` (PulseAudio, on most Linux desktops)
or falls back to `aplay` — both are already on this machine, so no extra
audio libraries (PortAudio, etc.) are needed. On macOS you'd want to adapt
`find_player()` to use `afplay` or install `sox`'s `play`; not tested here.

## Hearing it right now, with fake data

You don't need API keys for this — `demo_sender.py` fakes a plausible
moon/cloud data stream so you can audition the sound engine
immediately. Stellar density (`/stars/darkness`) is the one exception:
it's a **real, fixed** value computed via `sky_model.estimate_darkness()`
for a hardcoded location (Boston, MA by default), not a fake number —
pass `--lat`/`--lon` to point it somewhere else:

```bash
python listen/demo_sender.py --lat 40.7128 --lon -74.0060   # e.g. NYC
```

Terminal 1:
```bash
source .venv/bin/activate
python listen/demo_sender.py
```

Terminal 2:
```bash
source .venv/bin/activate
python listen/osc_to_sound.py
```

You should hear the moon drone step through New → First Quarter → Full
→ Last Quarter → repeat (20s each — a static hold per phase, not a
continuous sweep, so each one can be judged on its own), a cloud noise
bed switching between light (`0.25`) and moderate (`0.5`) cloud every
30s (`CLOUD_LEVELS_PERCEPTUAL`, `CLOUD_HOLD_S`), and star "twinkle" blips at a
pace set by the fixed darkness value (dense/frequent near pristine,
sparse/rare near light-polluted — a heavily light-polluted default
location like Boston will sound noticeably sparse). Ctrl+C either one
to stop.

`demo_sender.py` prints a `[moon]` line each time the phase changes
(and a `[clouds]` line each time the cloud level switches)
(`Now playing: FIRST_QUARTER (illumination=0.50, ...)`) — useful both
for confirming the schedule is actually correct and for narrating a
live demo without counting seconds yourself.

**Teaching/demo aid — hear any Bortle class on demand.** While
`demo_sender.py` is running in an interactive terminal, press `1`–`9`
to instantly hear that Bortle class instead of the real `--lat`/`--lon`
reading — useful for live-demoing "here's Bortle 9, here's Bortle 1"
back to back without restarting anything. Press `0` to release the
override and go back to the real reading. `1` lands on darkness exactly
`1.0`, identical to `osc_to_sound.py`'s `d` override below.

The 9 classes are spaced for **evenly perceived audible steps** —
`demo_sender.py`'s `BORTLE_DARKNESS` table, not
`sky_model.darkness_for_bortle()` (that one's the scientifically
literal inverse, still there for other uses, just not this control).
The table targets evenly log-spaced *audible grain activity* (each
step ≈ 1.5× the last), because neither evenly spaced darkness nor
evenly spaced density sounded even through the nonlinear density
curve. That's why most classes' darkness values sit compressed near
`1.0` — expected, not a bug. Measurement trail in `CHANGELOG.md`.

While `osc_to_sound.py` is running in an actual interactive terminal (not
piped/redirected), press a key to toggle:

| Key | Effect |
|-----|--------|
| `m` | mute/un-mute the moon voice |
| `c` | mute/un-mute the cloud noise bed |
| `s` | mute/un-mute the star-twinkle generator (fully silent when on — no new blips, no decay tail from ones already ringing) |
| `d` | force `/stars/darkness` to a pristine `1.0`, regardless of what's actually arriving — a quick "what would this sound like without light pollution" A/B for a demo |

The status line (`[toggle] m=ON  c=ON  s=ON  d=off   darkness in use
for stars: 0.02`) auto-refreshes on its own whenever anything it shows
actually changes — a toggle press, or new data arriving — not just
after a keypress. It also watches for the *opposite* problem: if no
OSC data arrives at all for 5+ seconds (e.g. you killed the sender),
it prints a `⚠ STALE` warning — the audio itself doesn't go silent
(nothing currently makes it do that, see Troubleshooting below), but
at least you'll know it's coasting on frozen values rather than live
ones.

## Hearing your actual sky

Same as above, but instead of `demo_sender.py`, run one of the real data
scripts (needs a `.env` — see the root README's setup section):

```bash
source .venv/bin/activate
python "Python Files/Main.py"
```

Location comes from your IP address. To hear somewhere else instead
(e.g. a dark-sky site for contrast), name a preset — `grandcanyon`,
`bryce`, or `boston` — or give coordinates by hand:

```bash
python "Python Files/Main.py" grandcanyon
python "Python Files/Main.py" --lat 37.5930 --lon -112.1871 --name "Bryce Canyon" --tz America/Denver
```

Give `--tz` with hand-entered coordinates (presets already know theirs):
the moon service reads the time as local time *at the site*, so without
it a remote site's moon is computed for the wrong moment.

then, in another terminal:

```bash
source .venv/bin/activate
python listen/osc_to_sound.py
```

**Don't run Max and `osc_to_sound.py` at the same time** — they both try to
bind UDP ports 7400/7401 as servers, and only one process can hold a given
port. Pick one listener.

## How the mapping works (and how to change it)

All of the mapping logic lives in `AudioEngine.render_block()` in
`osc_to_sound.py` — meant to be tweaked:

| Data                          | Sound                                                              |
|-------------------------------|---------------------------------------------------------------------|
| `/moon/illumination`          | Drone pitch: 140 Hz (new moon) → 280 Hz (full moon), three slightly detuned voices (chorus), each with a quiet octave-up overtone for audibility on small speakers; also slightly louder toward full |
| `/moon/above_horizon`         | Drone fades to silent when the moon is below the horizon            |
| `/moon/illumination` (new/full) | Landmark motifs: a magical rising figure near full moon, a grungy falling fifth near new moon, every 15 s — regardless of horizon |
| `/moon/waxing`                | A faint, breathing overlay two octaves and a third above the moon: major third when waxing, minor third when waning; silent near new/full moon |
| `/time/night_depth`, `is_night` | Boosts the moon drone's loudness at night                        |
| `/clouds/density_perceptual`   | Noise bed loudness *and* how muffled/dull it sounds — more cloud = duller, like a blanket over the sky (see SCIENCE.md for the gamma curve this value already has applied before it gets here) |
| `/stars/darkness`             | Drives a **single** twinkle generator — not one per star, there's no per-star data in this demo at all. Both how often a blip fires and how many can sound at once (`MIN_GRAINS=2` .. `MAX_GRAINS=10`) scale with darkness, so a light-polluted sky feels sparse and a pristine one feels busy, not just quieter. |

**Why no per-star data:** the original design tracked up to 12
individual (fake or real) stars, each spawning its own twinkle grain —
that machinery exists to feed `FM_PATCH.maxpat`'s one-voice-per-star Max
architecture, which this scoped-down demo isn't trying to reproduce.
"Stellar density" per `TODO.md` is an aggregate feel ("a few dim stars
or a celestial ocean full of sparkles"), which a single darkness-driven
generator represents more honestly than faking 12 star positions to get
a similar-sounding result.

Things intentionally out of scope for this demo (the Max patch, and
`Main.py`/`stargazer.py`'s OSC output, still have all of this — see
README.md):
- `/wind/*` — no wind in this demo at all
- `/sky/r`, `/sky/g`, `/sky/b`, `/sky/warmth`, `/sky/brightness`
- `/clouds/size`, `/clouds/movement`, `/clouds/visibility`, raw `/clouds/density`
- `/stars/star<N>/*` (per-star position/magnitude/distance)
- `/moon/phase_index` — sent by `Main.py`/`stargazer.py`/`demo_sender.py`
  but not used here.
- Actual granular synthesis (the Max patch's `Noise_Granulator.maxpat` records
  and grain-plays real audio buffers; this script only shapes white noise)

## Sonic parameters reference

Every number below lives in `AudioEngine.render_block()` (or class-level
constants just above it) in `osc_to_sound.py` — this is the full list,
so tuning by ear means changing one of these rather than hunting for it.
All amplitudes are pre-mix; the final stereo sum gets a `tanh(x * 1.3)`
soft-clip/limiter, so individual voices can exceed these numbers a bit
before anything actually distorts.

**Global**

| Parameter | Value |
|---|---|
| Sample rate | `44100 Hz` |
| Block size | `1024` samples (~23ms/block — also the granularity of `STATE` reads and the smoothing steps below) |
| Output limiter | `tanh(stereo * 1.3)` on the final L/R mix |

**Moon — 3-voice detuned drone**

Was a single bare sine + phase-locked octave overtone — read as
"electronic"/a test tone at any register (confirmed by A/B: shifting
the whole range up didn't fix it). Now 3 slightly detuned copies of
the fundamental+overtone, the same chorus mechanism that makes a choir
sound like more than one voice. Full design rationale, including why
two earlier attempts (bare register shift; cents-based detuning) fell
short, in `SOUND_DESIGN.md`.

| Parameter | Value | Driven by |
|---|---|---|
| Base fundamental frequency | `140 Hz` (new moon) → `280 Hz` (full moon) | `/moon/illumination` |
| Detune (3 voices) | fixed **Hz** offsets `[-0.4, 0, +0.4]` from the base fundamental, weighted `[0.5, 1.0, 0.5]` — fixed Hz, not cents, so the resulting beat rate stays ~constant across the whole 140-280Hz register instead of doubling at the high end (an earlier cents-based version did double: measured 0.73Hz→1.46Hz) | — |
| Detune drift | each side voice's offset also wobbles ±`0.2 Hz` via a slow sine, on independent `11s`/`13s` periods (center voice fixed) — keeps the beat non-static so it doesn't read as a fixed, mechanical pulse | — |
| Overtone (per voice) | one octave above that voice's frequency, phase-locked to it, mixed at `0.2×` — same as before, purely for small-speaker audibility | — |
| Detune gain correction | `1.6674×` — detuned (near-unison, not unison) voices partially cancel instead of fully reinforcing; this numerically-converged factor restores loudness parity with a single plain voice at the same amplitude target | — |
| Amplitude target | `(0.30 + 0.16 × illumination) × night_boost`, forced to `0` when below the horizon or muted. Floor raised twice (`0.10 → 0.26 → 0.30`) via incremental listening, each round chasing new moon still feeling under-audible — see `CHANGELOG.md` for the trail | `/moon/illumination`, `/moon/above_horizon` |
| Night boost | `0.5 + 0.5 × night_depth` if `/time/is_night`, else a flat `0.5 + 0.5 × 0.15 = 0.575` | `/time/is_night`, `/time/night_depth` |
| Amplitude smoothing | one-pole toward target, `15%` of the gap closed per block (~a few blocks to settle, avoids clicks on sudden changes) | — |

**Moon — waxing/waning overlay** (`MOON_THIRD_*`; story in `SOUND_DESIGN.md` §16)

Separate from the moon voice, which it never alters. Scales with the
moon's amplitude, so it's silent whenever the moon is (below horizon,
or `m` muted). Set `MOON_THIRD_OVERLAY_ENABLED = False` to turn it off.

| Parameter | Value | Driven by |
|---|---|---|
| Interval | moon × `5.0` (2 octaves + major third) waxing, × `4.8` (2 octaves + minor third) waning → ~700–1400 Hz | `/moon/waxing`, `/moon/illumination` |
| Shimmer | 5 sine voices at `[-7, -3, 0, +4, +8]` cents, each drifting ±`2/1.5/0/1.5/2` cents on `7/13/–/17/19 s` periods, weighted `[0.6, 0.8, 1.0, 0.8, 0.6]` | — |
| Breathing | raised-cosine `3.5 s` in, `1 s` hold, `3.5 s` out, then silence; repeats every `14 s` | — |
| Reverb | mono convolution, `2.5 s` RT60, `30 ms` predelay, magnitude-flattened (so major/minor play at equal loudness); **wet only** — mixing dry back in comb-filters a steady tone | — |
| Level | `MOON_THIRD_LEVEL 0.15 × MOON_THIRD_REVERB_GAIN 0.5757` of the moon's amplitude — peaks ~36 dB under the moon | — |
| New/full silence | silent below `2.5%` / above `97.5%` illumination (~±1.5 days), full strength from `6.9%` / up to `93.1%` (~±2.5 days), raised-cosine between; smoothed `5%`/block so phase jumps fade | `/moon/illumination` |

**Moon — new/full landmark motifs** (`MOON_MOTIF_*`; story in `SOUND_DESIGN.md` §17)

Built once at engine startup (~1.5 s), then played back. Silenced by
`m`; otherwise independent of the horizon (calendar landmarks). Set
`MOON_MOTIF_ENABLED = False` to turn them off.

| Parameter | Value | Driven by |
|---|---|---|
| Windows | new: illumination below `2.5%`; full: above `97.5%` — the same ~±1.5 days where the thirds overlay is silent | `/moon/illumination` |
| Timing | first `2 s` after entering a window, then every `15 s`; a started motif always finishes (demo mode: twice per 20 s phase) | — |
| Pitch | root `1120 Hz` (= full moon × 4 = new moon × 8) | — |
| Full moon ("magical") | root → major third → fifth at `0 / 0.55 / 1.25 s`; each note 5-voice shimmer (`[-7, -3, 0, +4, +8]` cents), `60 ms` attack, `2.2 s` decay, faint octave sparkle (`0.18×`); `80%` reverb | — |
| New moon ("grungy") | falling fifth `840 → 560 Hz` at `0 / 0.8 s`; saw-like (8 harmonics), two copies ±`7 Hz`, `tanh(3x)` saturation, noise grit on attack, low-passed at `1800 Hz`, `1.4 s` decay; `40%` reverb | — |
| Reverb | same flattened `2.5 s` reverb as the overlay, applied once at build time | — |
| Level | `MOON_MOTIF_FULL_GAIN 0.04391`, `MOON_MOTIF_NEW_GAIN 0.04120` — each calibrated through the limiter to `-26 dB` RMS over its first `1.5 s` | — |

**Clouds — filtered noise bed**

| Parameter | Value | Driven by |
|---|---|---|
| Source | Gaussian white noise, regenerated every block | — |
| Loudness target | `0.03` floor (never fully silent unless muted) `+ 0.4 × density_perceptual` → up to `0.43` | `/clouds/density_perceptual` |
| Amplitude smoothing | one-pole, `10%` of the gap closed per block | — |
| "Muffling" (dullness) | boxcar moving-average filter, kernel length `= int(30 × density_perceptual)` samples — `1` (no filtering, brightest) at density 0 up to a 30-sample average (dullest) at density 1 | `/clouds/density_perceptual` |
| Panning | centered — split evenly L/R (`× √0.5` each); no pan source since wind isn't in this demo | — |
| Mute (`c`) | forces loudness target to `0`, including the floor — genuinely silent, not just quieter | — |

**Stars — single twinkle generator**

| Parameter | Value | Driven by |
|---|---|---|
| Density curve | `density = (e^(K·darkness) − 1) / (e^K − 1)`, `K = 4.5` — convex, so most of the audible change happens in the last stretch toward truly dark (matches real star counts differing ~47× between light-polluted and pristine, not linearly) | `/stars/darkness` |
| Cooldown between blip attempts | `2.5s` (density 0) down to `0.08s` (density 1) — this, not just trigger probability, is what actually bounds max audible busyness | derived from density |
| Trigger probability | `0.15` (density 0) → `0.85` (density 1) — checked once per cooldown window | derived from density |
| Simultaneous-grain ceiling | `MIN_GRAINS = 2` (density 0) → `MAX_GRAINS = 10` (density 1) | derived from density |
| Per-grain frequency | uniform random `350–900 Hz`, picked fresh at spawn, then pulled toward the nearest major-pentatonic note (root `350 Hz`) with strength `= density` — fully free on a sparse sky, fully snapped on a pristine one (see `SOUND_DESIGN.md`) | derived from density |
| Per-grain pan | uniform random `-1..1` (hard L/R spread), picked fresh at spawn | — |
| Per-grain envelope | `exp(-age / tau) × 0.25`, `tau = 0.18s` (decay time constant) | — |
| Per-grain lifetime | `0.5s`, then culled regardless of remaining envelope | — |
| Mute (`s`) | blocks all new spawns *and* zeroes any grain already ringing — fully silent, no decay-tail leak | — |

## Troubleshooting

- **No sound at all**: run `paplay --raw --format=s16le --rate=44100 --channels=2 < /dev/urandom`
  briefly — if that's silent too, it's a system audio issue, not this script.
- **"No audio player found"**: install `pulseaudio-utils` (for `paplay`) or
  `alsa-utils` (for `aplay`).
- **Nothing changes / silence**: make sure a sender (`demo_sender.py` or a
  real script) is actually running and pointed at `127.0.0.1` on the same
  ports (`7400`/`7401` by default).
- **Sound keeps playing after you stop the sender (Ctrl+C on `Main.py`
  or `demo_sender.py`)**: expected, not a bug. UDP has no "sender
  disconnected" signal, so `osc_to_sound.py` has no way to know the
  sender stopped — it just keeps rendering audio from whatever data it
  last received, indefinitely. Watch for `⚠ STALE` in the status line
  (appears automatically once 5s pass with no incoming data at all) —
  that's your cue the audio is now playing from frozen values, not
  live ones. To actually stop the sound, Ctrl+C `osc_to_sound.py`
  itself, separately, in its own terminal.
