import argparse
import os
import requests
import base64
import math
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
from pythonosc import udp_client
from pythonosc.dispatcher import Dispatcher
from pythonosc.osc_server import ThreadingOSCUDPServer

import sky_model as sm

# ============================================================
#  STARGAZER — main.py
#  Fully location-independent star gazing installation.
#  Location is detected automatically from your IP address,
#  or set by hand with --lat/--lon (see below).
#
#  Time        → updates every 1 second  → port 7400
#  Stars       → updates every 5 minutes → port 7401
#  Everything else → updates every 5 minutes → port 7400
#
#  Star count/list, cloud "feel", and moon phase are computed by
#  sky_model.py (shared with stargazer.py) — see v1_redesign.md and
#  SCIENCE.md for what these numbers mean and where they come from.
# ============================================================

# --- CREDENTIALS (from .env, see .env.example) ---
load_dotenv()
APP_ID              = os.getenv("ASTRONOMY_APP_ID", "")
APP_SECRET          = os.getenv("ASTRONOMY_APP_SECRET", "")
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY", "")
if not APP_ID or not APP_SECRET or not OPENWEATHER_API_KEY:
    raise RuntimeError(
        "Missing credentials. Copy .env.example to .env and fill in "
        "ASTRONOMY_APP_ID, ASTRONOMY_APP_SECRET, OPENWEATHER_API_KEY."
    )

# --- OSC CLIENTS ---
osc       = udp_client.SimpleUDPClient("127.0.0.1", 7400)  # everything except stars
osc_stars = udp_client.SimpleUDPClient("127.0.0.1", 7401)  # stars only

# ============================================================
#  AUTO LOCATION DETECTION
# ============================================================
def get_location():
    try:
        response = requests.get("http://ip-api.com/json/")
        data = response.json()
        lat     = data["lat"]
        lon     = data["lon"]
        city    = data["city"]
        country = data["country"]
        tz      = data.get("timezone")
        print(f"[LOCATION] Detected: {city}, {country} ({lat}, {lon}) {tz or ''}")
        return {"lat": lat, "lon": lon, "city": city, "country": country, "tz": tz}
    except Exception as e:
        print(f"[LOCATION] Could not detect location, defaulting to Boston: {e}")
        return {"lat": 42.3601, "lon": -71.0589, "city": "Boston", "country": "US",
                "tz": "America/New_York"}

# Optional manual location (e.g. to hear a dark-sky site in a demo):
#   python "Python Files/Main.py" grandcanyon         <- a preset below
#   python "Python Files/Main.py" --lat 36.05 --lon -112.14 --name "Somewhere"
# With neither, location is detected from your IP as before.
#
# The timezone matters: AstronomyAPI reads the time we send as local time
# AT THE SITE, and /time/* (night gating) should be the site's night too.
# Sending this machine's clock for a remote site put the Grand Canyon moon
# 23 degrees off on 2026-12-06 (see CHANGELOG).
PLACES = {
    "grandcanyon": (36.0544, -112.1401, "Grand Canyon (South Rim), AZ", "America/Phoenix"),
    "bryce":       (37.5930, -112.1871, "Bryce Canyon, UT",             "America/Denver"),
    "boston":      (42.3601,  -71.0589, "Boston, MA",                   "America/New_York"),
}
parser = argparse.ArgumentParser(description="STELLAR AUDIO live data sender")
parser.add_argument("place", nargs="?", choices=PLACES,
                    help="preset location (instead of --lat/--lon)")
parser.add_argument("--lat", type=float, help="latitude in degrees (needs --lon)")
parser.add_argument("--lon", type=float, help="longitude in degrees (needs --lat)")
parser.add_argument("--name", default="Custom location",
                    help="label printed for a manual location")
parser.add_argument("--tz", help="IANA timezone of a --lat/--lon location, "
                    "e.g. America/Phoenix (default: this computer's)")
args = parser.parse_args()
if (args.lat is None) != (args.lon is None):
    parser.error("--lat and --lon must be given together")
if args.place and args.lat is not None:
    parser.error("give a preset place or --lat/--lon, not both")
if args.place:
    args.lat, args.lon, args.name, args.tz = PLACES[args.place]

# Detect location once at startup
if args.lat is not None:
    LOCATION = {"lat": args.lat, "lon": args.lon, "city": args.name, "country": "",
                "tz": args.tz}
    print(f"[LOCATION] Manual: {args.name} ({args.lat}, {args.lon}) {args.tz or ''}")
else:
    LOCATION = get_location()
LATITUDE  = LOCATION["lat"]
LONGITUDE = LOCATION["lon"]
CITY      = LOCATION["city"]
try:
    SITE_TZ = ZoneInfo(LOCATION["tz"]) if LOCATION.get("tz") else None
except Exception:
    print(f"[LOCATION] Unknown timezone {LOCATION['tz']!r}; using this computer's clock")
    SITE_TZ = None

def site_now():
    """Current wall-clock time at the sky location (this computer's
    clock if the site's timezone is unknown)."""
    return datetime.now(SITE_TZ) if SITE_TZ else datetime.now()

# Darkness (light-pollution proxy, see sky_model.estimate_darkness) is
# a function of location only, so it's computed once here rather than
# on every star update.
DARKNESS       = sm.estimate_darkness(LATITUDE, LONGITUDE)
SKYFIELD_TS    = sm.timescale()

# Populated by run_moon() each cycle, read by run_stars() so the two
# don't each make their own separate AstronomyAPI call for the same
# moon data. Now also read by handle_refresh_request() (see below) from
# a different thread, hence the lock — DARKNESS doesn't need one, it's
# set once above and never mutated again.
MOON_STATE = {"illumination": 0.0, "above_horizon": False}
MOON_STATE_LOCK = threading.Lock()
# Set True once the first real run_moon()/run_stars()/etc. cycle has
# actually completed — guards against a refresh request (or the old
# FAST_RESEND_INTERVAL timer this replaced) sending MOON_STATE's
# startup placeholder (0.0/False) as if it were real data.
HAS_REAL_DATA = False

# ============================================================
#  1. MOON → port 7400
# ============================================================
def run_moon():
    try:
        now  = site_now()
        date = now.strftime("%Y-%m-%d")
        credentials = base64.b64encode(f"{APP_ID}:{APP_SECRET}".encode()).decode()
        headers = {"Authorization": f"Basic {credentials}"}
        url = "https://api.astronomyapi.com/api/v2/bodies/positions"
        params = {
            "latitude": LATITUDE, "longitude": LONGITUDE,
            "elevation": 0, "from_date": date, "to_date": date,
            "time": now.strftime("%H:%M:%S")
        }
        data = requests.get(url, headers=headers, params=params).json()

        moon_data = None
        for row in data["data"]["table"]["rows"]:
            if row["entry"]["name"] == "Moon":
                moon_data = row["cells"][0]
                break

        illumination  = float(moon_data["extraInfo"]["phase"]["fraction"])
        phase_name    = moon_data["extraInfo"]["phase"]["string"]
        altitude      = float(moon_data["position"]["horizontal"]["altitude"]["degrees"])
        azimuth       = float(moon_data["position"]["horizontal"]["azimuth"]["degrees"])
        magnitude     = float(moon_data["extraInfo"]["magnitude"])
        above_horizon = int(altitude > 0)
        phase         = sm.moon_phase_info(phase_name)

        osc.send_message("/moon/phase",         phase_name)
        osc.send_message("/moon/phase_index",   phase["phase_index"])
        osc.send_message("/moon/waxing",        phase["waxing"])
        osc.send_message("/moon/illumination",  illumination)
        osc.send_message("/moon/magnitude",     magnitude)
        osc.send_message("/moon/altitude",      altitude)
        osc.send_message("/moon/azimuth",       azimuth)
        osc.send_message("/moon/above_horizon", above_horizon)

        with MOON_STATE_LOCK:
            MOON_STATE["illumination"]  = illumination
            MOON_STATE["above_horizon"] = bool(above_horizon)

        print(f"[MOON]   Phase: {phase_name} (waxing={bool(phase['waxing'])}) | "
              f"Illumination: {illumination*100:.1f}% | Alt: {altitude}°")

    except Exception as e:
        print(f"[MOON]   Error: {e}")


# ============================================================
#  2. STARS → port 7401
#  Real Hipparcos catalog (~118k stars), filtered by a limiting
#  magnitude that's dynamic per-tick: darker location + less moon
#  interference = fainter stars become "visible". Replaces the old
#  fixed 20-star list and the moon-only guessed count. See
#  sky_model.visible_stars() / SCIENCE.md.
# ============================================================
def run_stars():
    try:
        with MOON_STATE_LOCK:
            moon_illumination_snapshot = MOON_STATE["illumination"]
            moon_above_horizon_snapshot = MOON_STATE["above_horizon"]
        mag_limit = sm.limiting_magnitude(
            DARKNESS,
            moon_illumination=moon_illumination_snapshot,
            moon_above_horizon=moon_above_horizon_snapshot,
        )
        result = sm.visible_stars(LATITUDE, LONGITUDE, SKYFIELD_TS.now(), mag_limit)

        # All star messages go to port 7401
        osc_stars.send_message("/stars/count",             result["count"])
        osc_stars.send_message("/stars/mag_limit",         mag_limit)
        osc_stars.send_message("/stars/darkness",          DARKNESS)
        osc_stars.send_message("/stars/moon_interference", moon_illumination_snapshot)

        for i, star in enumerate(result["stars"]):
            base = f"/stars/star{i}"
            osc_stars.send_message(f"{base}/x",             star["x"])
            osc_stars.send_message(f"{base}/y",             star["y"])
            osc_stars.send_message(f"{base}/twinkle",       star["twinkle"])
            osc_stars.send_message(f"{base}/magnitude",     star["magnitude"])
            if star["distance_ly"] is not None:
                osc_stars.send_message(f"{base}/distance_ly", star["distance_ly"])
            osc_stars.send_message(f"{base}/distance_norm", star["distance_norm"])

        print(f"[STARS]  Bortle ~{sm.bortle_class(DARKNESS)} | Darkness: {DARKNESS} | "
              f"Mag limit: {mag_limit} | Visible: ~{result['count']} "
              f"(sending brightest {len(result['stars'])})")
        print(f"         {'X':>7} {'Y':>7} {'Twinkle':>8} {'Mag':>6} {'Dist(ly)':>10} {'Dist(norm)':>11}")
        print(f"         {'-'*55}")
        for s in result["stars"]:
            dly = f"{s['distance_ly']:.1f}" if s["distance_ly"] is not None else "?"
            print(f"         {s['x']:>7} {s['y']:>7} {s['twinkle']:>8} {s['magnitude']:>6} {dly:>10} {s['distance_norm']:>11}")

    except Exception as e:
        print(f"[STARS]  Error: {e}")


# ============================================================
#  3. CLOUDS → port 7400
# ============================================================
def run_clouds():
    try:
        url = "https://api.openweathermap.org/data/2.5/weather"
        params = {"lat": LATITUDE, "lon": LONGITUDE,
                  "appid": OPENWEATHER_API_KEY, "units": "metric"}
        data = requests.get(url, params=params).json()

        cloud_density  = data["clouds"]["all"]
        weather_id     = data["weather"][0]["id"]
        weather_desc   = data["weather"][0]["description"]
        wind_speed     = data["wind"]["speed"]
        cloud_movement = min(wind_speed / 20.0, 1.0)
        visibility_m   = data.get("visibility", 10000)
        visibility     = visibility_m / 10000.0

        if weather_id == 800:           cloud_size = 0.0
        elif weather_id in [801, 802]:  cloud_size = 0.3
        elif weather_id in [803, 804]:  cloud_size = 0.8
        elif 700 <= weather_id < 800:   cloud_size = 0.6
        elif 300 <= weather_id < 400:   cloud_size = 0.9
        elif 500 <= weather_id < 600:   cloud_size = 1.0
        else:                           cloud_size = 0.5

        density_raw        = cloud_density / 100.0
        density_perceptual = sm.perceived_cloud_cover(density_raw)

        osc.send_message("/clouds/density",             density_raw)
        osc.send_message("/clouds/density_perceptual",  density_perceptual)
        osc.send_message("/clouds/size",                cloud_size)
        osc.send_message("/clouds/movement",            cloud_movement)
        osc.send_message("/clouds/visibility",          visibility)

        print(f"[CLOUDS] Density: {cloud_density}% (perceptual: {density_perceptual*100:.0f}%) | {weather_desc}")

    except Exception as e:
        print(f"[CLOUDS] Error — API key may not be active yet: {e}")


# ============================================================
#  4. WIND → port 7400
# ============================================================
def run_wind():
    try:
        url = "https://api.openweathermap.org/data/2.5/weather"
        params = {"lat": LATITUDE, "lon": LONGITUDE,
                  "appid": OPENWEATHER_API_KEY, "units": "metric"}
        data = requests.get(url, params=params).json()

        wind_deg              = data["wind"]["deg"]
        wind_speed            = data["wind"]["speed"]
        wind_gust             = data["wind"].get("gust", wind_speed)
        wind_speed_normalised = min(wind_speed / 20.0, 1.0)
        wind_gust_normalised  = min(wind_gust  / 20.0, 1.0)
        pan                   = math.sin(math.radians(wind_deg))

        osc.send_message("/wind/direction", wind_deg)
        osc.send_message("/wind/speed",     wind_speed_normalised)
        osc.send_message("/wind/gust",      wind_gust_normalised)
        osc.send_message("/wind/pan",       float(pan))

        print(f"[WIND]   Direction: {wind_deg}° | Speed: {wind_speed} m/s")

    except Exception as e:
        print(f"[WIND]   Error — API key may not be active yet: {e}")


# ============================================================
#  5. TIME → port 7400 (every second)
# ============================================================
def run_time():
    try:
        now         = site_now()
        hour        = now.hour
        minute      = now.minute
        second      = now.second
        day_of_year = now.timetuple().tm_yday

        def night_progress(h, m):
            total = h * 60 + m
            if total >= 1200:
                return min((total - 1200) / 600.0, 1.0)
            elif total <= 360:
                return min(((24 * 60 - 1200) + total) / 600.0, 1.0)
            return 0.0

        night_depth            = night_progress(hour, minute)
        season                 = (math.sin(math.radians((day_of_year - 80) * (360/365))) + 1) / 2
        is_night               = int(hour >= 20 or hour < 6)
        time_of_day_normalised = (hour * 3600 + minute * 60 + second) / 86400.0

        osc.send_message("/time/hour",        hour)
        osc.send_message("/time/minute",      minute)
        osc.send_message("/time/second",      second)
        osc.send_message("/time/is_night",    is_night)
        osc.send_message("/time/night_depth", float(night_depth))
        osc.send_message("/time/season",      float(season))
        osc.send_message("/time/normalised",  float(time_of_day_normalised))

    except Exception as e:
        print(f"[TIME]   Error: {e}")


# ============================================================
#  6. SKY COLOR → port 7400
# ============================================================
def run_sky():
    try:
        now          = site_now()
        time_decimal = now.hour + now.minute / 60.0

        url = "https://api.openweathermap.org/data/2.5/weather"
        params = {"lat": LATITUDE, "lon": LONGITUDE,
                  "appid": OPENWEATHER_API_KEY, "units": "metric"}
        data = requests.get(url, params=params).json()
        cloud_cover = data["clouds"]["all"] / 100.0

        color_timeline = [
            (0,   0.02, 0.02, 0.08),
            (4,   0.02, 0.02, 0.06),
            (5,   0.10, 0.05, 0.15),
            (6,   0.80, 0.35, 0.10),
            (7,   0.85, 0.60, 0.30),
            (8,   0.50, 0.70, 0.95),
            (12,  0.30, 0.55, 1.00),
            (17,  0.70, 0.55, 0.90),
            (18,  0.95, 0.50, 0.15),
            (19,  0.60, 0.20, 0.30),
            (20,  0.05, 0.05, 0.20),
            (22,  0.02, 0.02, 0.10),
            (24,  0.02, 0.02, 0.08),
        ]

        r, g, b = 0.02, 0.02, 0.08
        for i in range(len(color_timeline) - 1):
            t0, r0, g0, b0 = color_timeline[i]
            t1, r1, g1, b1 = color_timeline[i + 1]
            if t0 <= time_decimal < t1:
                alpha = (time_decimal - t0) / (t1 - t0)
                r = r0 + (r1 - r0) * alpha
                g = g0 + (g1 - g0) * alpha
                b = b0 + (b1 - b0) * alpha
                if 6 <= time_decimal <= 20:
                    grey = 0.7
                    r = r + (grey - r) * cloud_cover * 0.6
                    g = g + (grey - g) * cloud_cover * 0.6
                    b = b + (grey - b) * cloud_cover * 0.6
                else:
                    r *= (1.0 - cloud_cover * 0.5)
                    g *= (1.0 - cloud_cover * 0.5)
                    b *= (1.0 - cloud_cover * 0.5)
                break

        brightness        = (0.299 * r + 0.587 * g + 0.114 * b)
        warmth_normalised = ((r - b) + 1.0) / 2.0

        osc.send_message("/sky/r",          round(r, 3))
        osc.send_message("/sky/g",          round(g, 3))
        osc.send_message("/sky/b",          round(b, 3))
        osc.send_message("/sky/brightness", float(brightness))
        osc.send_message("/sky/warmth",     float(warmth_normalised))

        print(f"[SKY]    R:{round(r,2)} G:{round(g,2)} B:{round(b,2)} | Brightness: {brightness:.3f}")

    except Exception as e:
        print(f"[SKY]    Error — API key may not be active yet: {e}")


# ============================================================
#  MAIN LOOP
# ============================================================
SLOW_INTERVAL = 300  # 5 minutes (was `10` — a stale value that didn't
                      # match this comment or the README; fixed here
                      # since it was hammering both APIs every 10s)
FAST_INTERVAL = 1     # 1 second

# UDP has no delivery guarantee and no "are you listening yet" — the
# single immediate-on-startup update is silently lost entirely if the
# listener (listen/osc_to_sound.py, or Max) isn't already up and bound
# to the port at that exact moment, which then means genuinely waiting
# out the full SLOW_INTERVAL for the next one. Found via: darkness
# stuck at osc_to_sound.py's 0.5 placeholder default because it was
# started a few seconds after Main.py's one-shot burst. Cheap fix:
# repeat the startup burst a few times over the first 15s instead of
# sending it exactly once — covers any realistic "started the two
# scripts within ~15s of each other, in either order" case without
# adding any actual delivery-guarantee machinery.
STARTUP_RESEND_OFFSETS = [0, 5, 15]  # seconds after launch

# STARTUP_RESEND_OFFSETS only covers Main.py's OWN first 15 seconds —
# it doesn't help a listener that starts independently later, e.g.
# restarting listen/osc_to_sound.py to pick up a code change 10 minutes
# into a long-running Main.py session, which is the more common case
# once actively iterating rather than just at cold start. Found via
# exactly that: darkness stuck at osc_to_sound.py's placeholder for
# several minutes because the listener restarted well after Main.py's
# startup window had already passed.
#
# First fix tried: a blind FAST_RESEND_INTERVAL timer resending cached
# darkness/moon state every 10s regardless of whether anyone was
# listening. Worked, but reconsidered — it's not the pattern this
# should grow into. A future web-service deployment would want
# "client connects → immediately gets current state" (the standard
# shape for a WebSocket/HTTP backend), not "server blindly broadcasts
# on a timer forever" — and UDP being one-way here meant that blind
# broadcast was the *only* option for a receiver-only fix in the first
# place; there's no way to solve "listener has no data yet" without
# the sender doing something, so better to have it do the thing that
# actually generalizes. Replaced with a real (if minimal) request/
# response: Main.py now also *listens*, on its own small control port,
# for a "someone just started, please refresh" ping, and replies
# immediately — instant instead of up to 10s, and event-driven instead
# of a timer that runs whether or not it's needed.
CONTROL_PORT = 7402  # listen/osc_to_sound.py pings /request/refresh here on startup


def send_cached_refresh():
    """Resend whatever's already cheaply known in memory — no new API
    calls. Called on a refresh ping, and (implicitly, via the normal
    full-update path) at the end of every real cycle anyway."""
    osc_stars.send_message("/stars/darkness", DARKNESS)
    if HAS_REAL_DATA:
        with MOON_STATE_LOCK:
            illum = MOON_STATE["illumination"]
            above = MOON_STATE["above_horizon"]
        osc.send_message("/moon/illumination", illum)
        osc.send_message("/moon/above_horizon", int(above))


def handle_refresh_request(address, *args):
    print(f"[REFRESH] Ping received on :{CONTROL_PORT} — resending cached darkness/moon state.")
    send_cached_refresh()


def start_control_server():
    dispatcher = Dispatcher()
    dispatcher.map("/request/refresh", handle_refresh_request)
    server = ThreadingOSCUDPServer(("0.0.0.0", CONTROL_PORT), dispatcher)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


print("=" * 55)
print("  STARGAZER — Starting up...")
print(f"  Location:       {CITY} ({LATITUDE}, {LONGITUDE})")
print("  Time updates:        every 1 second   → port 7400")
print(f"  Refresh-on-request:  cached darkness/moon, instant → listening on :{CONTROL_PORT}")
print("  Full update (APIs):  every 5 minutes  → ports 7400/7401")
print("=" * 55)

start_control_server()

start_ts = time.time()
last_slow_update = None
startup_resends_done = 0

while True:
    now_ts = time.time()

    run_time()

    # During the startup window: fire on the STARTUP_RESEND_OFFSETS
    # schedule (t=0, 5, 15) instead of the normal SLOW_INTERVAL check,
    # so a listener that starts a few seconds late still catches real
    # data quickly. Once that schedule is exhausted, fall back to the
    # normal every-SLOW_INTERVAL cadence, measured from whichever of
    # those resends happened last.
    if startup_resends_done < len(STARTUP_RESEND_OFFSETS):
        due = now_ts - start_ts >= STARTUP_RESEND_OFFSETS[startup_resends_done]
    else:
        due = now_ts - last_slow_update >= SLOW_INTERVAL

    if due:
        print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Running full update...")
        run_moon()
        run_stars()
        run_clouds()
        run_wind()
        run_sky()
        last_slow_update = now_ts
        HAS_REAL_DATA = True
        if startup_resends_done < len(STARTUP_RESEND_OFFSETS):
            startup_resends_done += 1
        print()

    time.sleep(FAST_INTERVAL)