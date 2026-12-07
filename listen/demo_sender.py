#!/usr/bin/env python3
"""
demo_sender.py — fakes a StarGazer data stream so you can audition
osc_to_sound.py without any API keys or network access.

Scoped to exactly the same 3 signals osc_to_sound.py listens for —
stellar density, moon illumination/phase, perceived cloud cover — plus
time-of-day, which gates the moon voice (see ../TODO.md,
../v1_redesign.md for why those 3, ../SCIENCE.md for the models
behind them):

    7400  /moon/*  /clouds/density_perceptual  /time/*
    7401  /stars/darkness

Clouds alternate between two fixed, already-perceptual levels (light
0.25, moderate 0.5) every CLOUD_HOLD_S — replacing a slow sine drift
that passed through clear sky, where the noise bed is unfiltered,
bright hiss, and that couldn't be narrated on cue. Moon and
stars/darkness:

- Moon steps through a static 4-phase cycle (New -> First Quarter ->
  Full -> Last Quarter -> repeat, MOON_PHASE_HOLD_S each) rather than
  continuously sweeping — an earlier sine-swept version made the pitch
  glide rate itself a confound while tuning the moon voice's timbre
  ("the speed of frequency increasing... is messing with my head").
  Real phase names feed sky_model.moon_phase_info() for
  /moon/phase_index and /moon/waxing, matching Main.py/stargazer.py's
  own logic rather than placeholder numbers.
- Stars/darkness is computed once at startup from DEMO_LATITUDE/
  DEMO_LONGITUDE below via sky_model.estimate_darkness() (the same
  real Walker's-Law model Main.py uses) and held constant for the rest
  of the run — a real, stable, location-tied reading.

This is why this file imports sky_model at all (previously it had no
project imports, matching osc_to_sound.py's "no API keys or network
access" philosophy) — both moon_phase_info() and estimate_darkness()
only do local computation (a lookup table; reading the bundled CSV), so
no network call or API key is introduced either way.

While running in an interactive terminal, press 1-9 to instantly hear
that Bortle class instead of the real computed value (teaching/demo
aid — see TODO.md's "Bortle scale demo" item); press 0 to release the
override and go back to the real --lat/--lon reading.

Usage:
    python listen/demo_sender.py
    python listen/demo_sender.py --lat 40.7128 --lon -74.0060
"""

import argparse
import os
import select
import sys
import threading
import time

from pythonosc import udp_client

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "Python Files"))
import sky_model as sm

MOON_PORT = 7400
STAR_PORT = 7401

# Hardcoded stand-in location — change here, or pass --lat/--lon.
# Currently Boston, MA (also Main.py's own IP-lookup-failure fallback).
DEMO_LATITUDE = 42.3601
DEMO_LONGITUDE = -71.0589

# Clouds: alternate between these /clouds/density_perceptual values
# (already on the perceptual scale osc_to_sound.py expects), holding
# each for CLOUD_HOLD_S. Independent of the moon's 4-phase cycle.
CLOUD_LEVELS_PERCEPTUAL = [0.25, 0.5]   # light, moderate
CLOUD_HOLD_S = 30.0

# Moon: a discrete 4-phase cycle (New -> First Quarter -> Full -> Last
# Quarter -> repeat) held static for MOON_PHASE_HOLD_S each, replacing
# an earlier continuously-oscillating sine sweep. Direct feedback: "the
# speed of frequency increasing isn't a feature of my application and
# is messing with my head" — a moving pitch target was its own
# confound on top of whatever the moon voice itself sounded like,
# unrelated to any actual design question. Static holds let each phase
# be judged on its own. Real phase NAMES (not raw illumination alone)
# feed sky_model.moon_phase_info() for /moon/phase_index and
# /moon/waxing, same as Main.py/stargazer.py — so this is also real,
# internally-consistent phase data, not placeholder numbers; useful
# groundwork for whenever the moon voice starts reacting to
# waxing/waning (still open, see v1_redesign.md's Feature 3b, Layer 2).
# First Quarter -> Full -> Last Quarter -> New also happens to be a
# genuine simplified lunar cycle (skipping the crescent/gibbous
# in-between phases), not an arbitrary 4-step loop.
MOON_PHASE_HOLD_S = 20.0
MOON_PHASE_CYCLE = [
    (0.0, "NEW_MOON"),
    (0.5, "FIRST_QUARTER"),
    (1.0, "FULL_MOON"),
    (0.5, "LAST_QUARTER"),
]
MOON_PHASE_CYCLE_TOTAL_S = MOON_PHASE_HOLD_S * len(MOON_PHASE_CYCLE)

# Bortle-input teaching control (1-9 keyboard, below) — a hardcoded
# lookup table, not a formula. First attempt spaced darkness evenly
# (sky_model.darkness_for_bortle()); user feedback: "the jump between
# 2 and 1 is too drastic... 2 feels like a 6... builds too slowly and
# explodes on 1." Measured why: darkness passes through
# osc_to_sound.py's exponential density curve (K=4.5), which alone
# already compresses Bortle 9..4 into barely-distinguishable density.
# Second attempt evened out *density* instead — measurably better, but
# a THIRD nonlinearity remained: density itself passes through the
# twinkle generator's cooldown/trigger_prob/max_grains interaction
# before it's actually audible as grain activity, and that relationship
# is itself sharply convex (avg grains alive spans ~0.18 at density=0
# to ~5.0 at density=1, a ~28x range concentrated mostly in the top
# 15% of density) — evenly-spaced density still produced an uneven,
# top-heavy audible ladder. This table instead targets evenly
# LOG-spaced average grain count (same "equal ratios, not equal
# differences" principle DARKNESS_CURVE_K itself was built on) —
# measured via Monte Carlo against the real spawn logic, then inverted
# back through the density curve to a darkness value. Consecutive
# steps now sit at a consistent ~1.5x grain-count ratio (verified:
# 1.41-1.66x across all 8 steps, see CHANGELOG.md), not the wildly
# uneven ratios before. Bortle 1/9 pinned to exactly 1.0/0.0 (boundary
# conditions, not interpolated) — 1.0 still matches osc_to_sound.py's
# 'd' override.
#
# Depends on osc_to_sound.py's current DARKNESS_CURVE_K=4.5,
# MIN_GRAINS=2, MAX_GRAINS=10, and the cooldown/trigger_prob formulas
# in AudioEngine.render_block() — if any of those change, this table
# goes stale and would need remeasuring, not just re-deriving from a
# formula. No good way around that without duplicating the whole
# twinkle-generator's spawn logic here just to regenerate it live,
# which seemed like worse duplication than a table with this comment.
BORTLE_DARKNESS = {
    9: 0.0000,
    8: 0.7586,
    7: 0.8749,
    6: 0.9286,
    5: 0.9596,
    4: 0.9760,
    3: 0.9877,
    2: 0.9951,
    1: 1.0000,
}


def darkness_for_even_bortle_steps(bortle):
    b = max(1, min(9, round(bortle)))
    return BORTLE_DARKNESS[b]

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--lat", type=float, default=DEMO_LATITUDE)
parser.add_argument("--lon", type=float, default=DEMO_LONGITUDE)
args = parser.parse_args()

# Computed once, held fixed for the whole run — mirrors how Main.py
# treats darkness (location-derived, not something that should drift
# mid-session). REAL_DARKNESS never changes after this; CURRENT_DARKNESS
# is what actually gets sent each tick, and is what the Bortle-input
# keyboard control below reassigns.
REAL_DARKNESS = sm.estimate_darkness(args.lat, args.lon)
CURRENT_DARKNESS = REAL_DARKNESS
BORTLE_OVERRIDE = None  # set to 1..9 by the keyboard control, or None for the real value

moon_client = udp_client.SimpleUDPClient("127.0.0.1", MOON_PORT)
star_client = udp_client.SimpleUDPClient("127.0.0.1", STAR_PORT)

print(f"[demo] Sending fake data -> 127.0.0.1:{MOON_PORT} and :{STAR_PORT}. Ctrl+C to stop.")
print(f"[demo] Darkness fixed at {REAL_DARKNESS} (Bortle ~{sm.bortle_class(REAL_DARKNESS)}) "
      f"for ({args.lat}, {args.lon}) — clouds alternate 0.25/0.5 every {CLOUD_HOLD_S:.0f}s, moon holds through "
      f"New/First Quarter/Full/Last Quarter ({MOON_PHASE_HOLD_S:.0f}s each), stars fixed.")


# ============================================================
#  Bortle-input teaching control — press 1-9 to hear that class
#  directly, 0 to release back to the real --lat/--lon reading.
#  Same cbreak-mode approach as osc_to_sound.py's keyboard_listener();
#  silently disables itself if stdin isn't an interactive terminal.
# ============================================================
def bortle_keyboard_listener():
    try:
        import termios
        import tty
    except ImportError:
        print("[bortle] Not available on this platform (needs a POSIX tty). Skipping.")
        return

    if not sys.stdin.isatty():
        print("[bortle] stdin isn't an interactive terminal — Bortle-input control disabled.")
        return

    print("[bortle] Press 1-9 to hear that Bortle class directly, 0 to release "
          f"back to the real reading (currently Bortle {sm.bortle_class(REAL_DARKNESS)}).")
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        while True:
            ready, _, _ = select.select([sys.stdin], [], [], 0.2)
            if not ready:
                continue
            ch = sys.stdin.read(1)
            global CURRENT_DARKNESS, BORTLE_OVERRIDE
            if ch in "123456789":
                bortle = int(ch)
                BORTLE_OVERRIDE = bortle
                CURRENT_DARKNESS = darkness_for_even_bortle_steps(bortle)
                print(f"[bortle] Forced Bortle {bortle} -> darkness={CURRENT_DARKNESS:.4f}"
                      + ("  (same as osc_to_sound.py's 'd' override)" if bortle == 1 else ""))
            elif ch == "0":
                BORTLE_OVERRIDE = None
                CURRENT_DARKNESS = REAL_DARKNESS
                print(f"[bortle] Released — back to the real reading: "
                      f"Bortle {sm.bortle_class(REAL_DARKNESS)}, darkness={REAL_DARKNESS:.4f}")
    except Exception as e:
        print(f"[bortle] Stopped ({e}).")
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)


threading.Thread(target=bortle_keyboard_listener, daemon=True).start()

t0 = time.time()
last_printed_segment = None  # forces a print on the very first tick too
last_printed_cloud = None
try:
    while True:
        t = time.time() - t0

        # Moon: static hold through New -> First Quarter -> Full ->
        # Last Quarter -> repeat (see MOON_PHASE_CYCLE above). Always
        # above_horizon — this demo's purpose is auditioning the moon
        # voice itself, not simulating rise/set timing.
        segment_i = int((t % MOON_PHASE_CYCLE_TOTAL_S) // MOON_PHASE_HOLD_S)
        illumination, phase_name = MOON_PHASE_CYCLE[segment_i]
        above_horizon = 1

        # Flag which phase is currently playing — useful for both
        # debugging (confirming the schedule/values are actually
        # correct) and demoing (telling a listener "we're in X now"
        # without counting seconds). Event-driven, not printed every
        # tick — only fires on an actual segment change.
        if segment_i != last_printed_segment:
            phase_preview = sm.moon_phase_info(phase_name)
            remaining = MOON_PHASE_HOLD_S - (t % MOON_PHASE_CYCLE_TOTAL_S) % MOON_PHASE_HOLD_S
            print(f"[moon] Now playing: {phase_name} "
                  f"(illumination={illumination:.2f}, "
                  f"phase_index={phase_preview['phase_index']}, "
                  f"waxing={phase_preview['waxing']}) — holds ~{remaining:.0f}s")
            last_printed_segment = segment_i
        phase = sm.moon_phase_info(phase_name)
        moon_client.send_message("/moon/illumination", illumination)
        moon_client.send_message("/moon/above_horizon", above_horizon)
        moon_client.send_message("/moon/phase_index", phase["phase_index"])
        moon_client.send_message("/moon/waxing", phase["waxing"])

        # Clouds: two fixed levels, alternating (see CLOUD_LEVELS_PERCEPTUAL).
        cloud_i = int(t // CLOUD_HOLD_S) % len(CLOUD_LEVELS_PERCEPTUAL)
        clouds_density_perceptual = CLOUD_LEVELS_PERCEPTUAL[cloud_i]
        if cloud_i != last_printed_cloud:
            print(f"[clouds] Now: {clouds_density_perceptual:.2f} "
                  f"({'light' if cloud_i == 0 else 'moderate'}) — holds ~{CLOUD_HOLD_S - t % CLOUD_HOLD_S:.0f}s")
            last_printed_cloud = cloud_i
        moon_client.send_message("/clouds/density_perceptual", clouds_density_perceptual)

        # Time: pretend it's always deep night for a lively demo —
        # gates the moon voice's night-time volume boost.
        moon_client.send_message("/time/night_depth", 0.8)
        moon_client.send_message("/time/is_night", 1)

        # Stellar density: the one number driving osc_to_sound.py's
        # twinkle generator (both trigger rate and how many blips can
        # sound at once). Fixed at the real computed value by default
        # — see REAL_DARKNESS above — rather than oscillating, so it
        # reflects one real location instead of standing in for "many
        # different locations over time." CURRENT_DARKNESS instead of
        # REAL_DARKNESS specifically here, since the Bortle-input
        # keyboard control (1-9) reassigns it for live teaching/demo
        # use without needing a restart.
        star_client.send_message("/stars/darkness", CURRENT_DARKNESS)

        time.sleep(0.1)  # 10Hz — fast enough to hear motion, gentle on the network
except KeyboardInterrupt:
    print("\n[demo] Stopped.")
