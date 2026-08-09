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

Moon and clouds are still faked with oscillators, deliberately, so
there's something to hear moving. Stars/darkness is the exception: it
is computed once at startup from DEMO_LATITUDE/DEMO_LONGITUDE below via
sky_model.estimate_darkness() (the same real Walker's-Law model
Main.py uses) and then held constant for the rest of the run — a real,
stable, location-tied reading rather than a sine wave standing in for
one. This is the one import from the rest of the project (previously
this file had none, matching osc_to_sound.py's "no API keys or network
access" philosophy); estimate_darkness() only reads the bundled CSV,
so no network call or API key is introduced. The cloud gamma curve is
still hardcoded to sky_model.perceived_cloud_cover()'s 0.55 rather than
imported, for the same "no live network dependency" reason.

Usage:
    python listen/demo_sender.py
    python listen/demo_sender.py --lat 40.7128 --lon -74.0060
"""

import argparse
import math
import os
import sys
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

# Same curve as sky_model.perceived_cloud_cover() — duplicated here
# rather than imported, see module docstring.
CLOUD_PERCEPTUAL_GAMMA = 0.55

MOON_CYCLE_SECONDS = 2 * math.pi * 20.0  # matches the illumination sine below

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--lat", type=float, default=DEMO_LATITUDE)
parser.add_argument("--lon", type=float, default=DEMO_LONGITUDE)
args = parser.parse_args()

# Computed once, held fixed for the whole run — mirrors how Main.py
# treats darkness (location-derived, not something that should drift
# mid-session).
DARKNESS = sm.estimate_darkness(args.lat, args.lon)

moon_client = udp_client.SimpleUDPClient("127.0.0.1", MOON_PORT)
star_client = udp_client.SimpleUDPClient("127.0.0.1", STAR_PORT)

print(f"[demo] Sending fake data -> 127.0.0.1:{MOON_PORT} and :{STAR_PORT}. Ctrl+C to stop.")
print(f"[demo] Darkness fixed at {DARKNESS} (Bortle ~{sm.bortle_class(DARKNESS)}) "
      f"for ({args.lat}, {args.lon}) — moon/clouds still oscillate, stars do not.")

t0 = time.time()
try:
    while True:
        t = time.time() - t0

        # Moon: a slow illumination cycle, rising and setting, plus a
        # phase index/waxing bit derived from the same cycle so they
        # stay internally consistent with the illumination value.
        illumination = (math.sin(t / 20.0) + 1) / 2
        above_horizon = int(math.sin(t / 35.0) > -0.3)
        cycle_progress = (t / MOON_CYCLE_SECONDS) % 1.0  # 0=new .. 0.5=full .. 1=new
        phase_index = int(cycle_progress * 8) % 8
        waxing = int(cycle_progress < 0.5)
        moon_client.send_message("/moon/illumination", illumination)
        moon_client.send_message("/moon/above_horizon", above_horizon)
        moon_client.send_message("/moon/phase_index", phase_index)
        moon_client.send_message("/moon/waxing", waxing)

        # Clouds: drifting in and out, sent already perceptually shaped
        # (osc_to_sound.py only listens for the shaped value now).
        clouds_density = (math.sin(t / 25.0 + 1.5) + 1) / 2 * 0.6
        clouds_density_perceptual = clouds_density ** CLOUD_PERCEPTUAL_GAMMA
        moon_client.send_message("/clouds/density_perceptual", clouds_density_perceptual)

        # Time: pretend it's always deep night for a lively demo —
        # gates the moon voice's night-time volume boost.
        moon_client.send_message("/time/night_depth", 0.8)
        moon_client.send_message("/time/is_night", 1)

        # Stellar density: the one number driving osc_to_sound.py's
        # twinkle generator (both trigger rate and how many blips can
        # sound at once). Fixed for the whole run — see DARKNESS above
        # — rather than oscillating, so it reflects one real location
        # instead of standing in for "many different locations over
        # time."
        star_client.send_message("/stars/darkness", DARKNESS)

        time.sleep(0.1)  # 10Hz — fast enough to hear motion, gentle on the network
except KeyboardInterrupt:
    print("\n[demo] Stopped.")
