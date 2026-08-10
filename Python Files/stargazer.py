import base64
import math
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

import requests
from dotenv import load_dotenv
from pythonosc import udp_client

import sky_model as sm

# Pre-existing gap fixed here: this file never called load_dotenv(),
# so it only ever read credentials from variables already exported in
# the shell — the project's .env (which every other entry point uses)
# was silently ignored. Matches Main.py/moon.py's behaviour now.
load_dotenv()


@dataclass(frozen=True)
class Config:
    astronomy_app_id: str
    astronomy_app_secret: str
    latitude: float
    longitude: float
    date: str
    time: str
    osc_host: str
    osc_port: int
    star_osc_port: int
    star_mag_limit_override: Optional[float]


def load_config() -> Config:
    app_id = os.getenv("ASTRONOMY_APP_ID", "")
    app_secret = os.getenv("ASTRONOMY_APP_SECRET", "")
    if not app_id or not app_secret:
        raise RuntimeError(
            "Missing AstronomyAPI credentials. Set ASTRONOMY_APP_ID and ASTRONOMY_APP_SECRET."
        )

    # STAR_MAG_LIMIT is now an optional manual override (e.g. for a
    # fixed cron deployment that wants a stable, testable value). Leave
    # it unset and the limit is computed per-run from sky_model —
    # darkness at this location (Walker's Law over a bundled city
    # population table) plus how much moonlight is washing things out
    # right now. See sky_model.py / SCIENCE.md / v1_redesign.md.
    raw_override = os.getenv("STAR_MAG_LIMIT")

    # DATE/TIME default to *now* — was hardcoded to a fixed
    # "2026-02-24"/"20:00:00", so running this without explicitly
    # setting both env vars silently computed moon/star data for that
    # one fixed moment instead of the actual current sky, no error or
    # warning either way. Still fully overridable (e.g. for a
    # reproducible test run, or a cron job snapshotting a specific
    # time) via the same DATE/TIME env vars as before.
    _now = datetime.now()
    default_date = _now.strftime("%Y-%m-%d")
    default_time = _now.strftime("%H:%M:%S")

    return Config(
        astronomy_app_id=app_id,
        astronomy_app_secret=app_secret,
        latitude=float(os.getenv("LATITUDE", "42.3601")),
        longitude=float(os.getenv("LONGITUDE", "-71.0589")),
        date=os.getenv("DATE", default_date),
        time=os.getenv("TIME", default_time),
        osc_host=os.getenv("OSC_HOST", "127.0.0.1"),
        osc_port=int(os.getenv("OSC_PORT", "7400")),
        # Matches Main.py's dual-port split (stars on their own port)
        # rather than a single-port architecture — see CHANGELOG.md:
        # the two entry points should share one OSC topology, not
        # grow incompatible ones, especially since a future per-star
        # deployment (hundreds of stars) is exactly the case a shared
        # stars port matters most for.
        star_osc_port=int(os.getenv("STAR_OSC_PORT", "7401")),
        star_mag_limit_override=float(raw_override) if raw_override else None,
    )


def astronomyapi_headers(app_id: str, app_secret: str) -> dict:
    credentials = base64.b64encode(f"{app_id}:{app_secret}".encode()).decode()
    return {"Authorization": f"Basic {credentials}"}


def fetch_moon(cfg: Config) -> dict:
    url = "https://api.astronomyapi.com/api/v2/bodies/positions"
    params = {
        "latitude": cfg.latitude,
        "longitude": cfg.longitude,
        "elevation": 0,
        "from_date": cfg.date,
        "to_date": cfg.date,
        "time": cfg.time,
    }
    resp = requests.get(
        url,
        headers=astronomyapi_headers(cfg.astronomy_app_id, cfg.astronomy_app_secret),
        params=params,
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()

    bodies = data["data"]["table"]["rows"]
    for row in bodies:
        if row["entry"]["name"] == "Moon":
            moon = row["cells"][0]
            illumination = float(moon["extraInfo"]["phase"]["fraction"])  # 0..1
            phase_name = str(moon["extraInfo"]["phase"]["string"])
            altitude = float(moon["position"]["horizontal"]["altitude"]["degrees"])
            azimuth = float(moon["position"]["horizontal"]["azimuth"]["degrees"])
            magnitude = float(moon["extraInfo"]["magnitude"])
            above_horizon = altitude > 0
            light_lux = estimate_moon_lux(magnitude=magnitude, altitude_deg=altitude)
            return {
                "illumination": illumination,
                "phase_name": phase_name,
                "altitude": altitude,
                "azimuth": azimuth,
                "magnitude": magnitude,
                "above_horizon": above_horizon,
                "light_lux": light_lux,
            }

    raise RuntimeError("Moon not found in AstronomyAPI response.")


def estimate_moon_lux(magnitude: float, altitude_deg: float) -> float:
    """
    Rough ground illuminance estimate from apparent magnitude.
    Calibrated so full moon (m ≈ -12.74) ≈ 0.25 lux at zenith.
    """
    if altitude_deg <= 0:
        return 0.0

    # 0.25 lux at m = -12.74 (full moon), scaled by magnitude difference.
    lux_zenith = 0.25 * (10 ** (-0.4 * (magnitude + 12.74)))

    # Simple altitude projection term; ignores extinction.
    alt_rad = math.radians(altitude_deg)
    return float(max(0.0, lux_zenith * math.sin(alt_rad)))


def fetch_weather_open_meteo(cfg: Config) -> Optional[dict]:
    # No API key required; returns local-time timestamps when timezone=auto.
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": cfg.latitude,
        "longitude": cfg.longitude,
        "hourly": ",".join(
            [
                "cloud_cover",
                "cloud_cover_low",
                "cloud_cover_mid",
                "cloud_cover_high",
                "wind_speed_10m",
                "wind_direction_10m",
            ]
        ),
        "timezone": "auto",
    }
    resp = requests.get(url, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    hourly = data.get("hourly") or {}
    times = hourly.get("time") or []
    if not times:
        return None

    # Match nearest hour to cfg.date + cfg.time
    target_iso_hour = f"{cfg.date}T{cfg.time[:2]}:00"
    try:
        idx = times.index(target_iso_hour)
    except ValueError:
        # Fallback: take the first hour of the requested date, if present.
        idx = next(
            (i for i, t in enumerate(times) if t.startswith(f"{cfg.date}T")),
            None,
        )
        if idx is None:
            return None

    def pick(key: str) -> Optional[float]:
        arr = hourly.get(key)
        if not isinstance(arr, list) or idx >= len(arr):
            return None
        v = arr[idx]
        return None if v is None else float(v)

    cloud_cover = pick("cloud_cover")
    cloud_low = pick("cloud_cover_low")
    cloud_mid = pick("cloud_cover_mid")
    cloud_high = pick("cloud_cover_high")
    wind_speed = pick("wind_speed_10m")
    wind_dir = pick("wind_direction_10m")

    return {
        "cloud_cover": cloud_cover,
        "cloud_low": cloud_low,
        "cloud_mid": cloud_mid,
        "cloud_high": cloud_high,
        "wind_speed": wind_speed,
        "wind_dir": wind_dir,
        # “density/thickness” isn’t directly measurable here; treat cloud_cover% as opacity proxy.
        "cloud_opacity": (cloud_cover / 100.0) if cloud_cover is not None else None,
    }


def compute_stars(cfg: Config, darkness: float, moon: dict) -> dict:
    """
    Uses the shared sky_model.visible_stars() (Hipparcos via Skyfield)
    to compute count/brightness/color stats plus a capped per-star
    list, filtered by a limiting magnitude that's either the manual
    STAR_MAG_LIMIT override or dynamically derived from this
    location's darkness and current moonlight. See sky_model.py.
    """
    y, m, d = (int(x) for x in cfg.date.split("-"))
    hh, mm, ss = (int(x) for x in cfg.time.split(":"))
    t = sm.timescale().utc(y, m, d, hh, mm, ss)

    mag_limit = cfg.star_mag_limit_override
    if mag_limit is None:
        mag_limit = sm.limiting_magnitude(
            darkness,
            moon_illumination=moon["illumination"],
            moon_above_horizon=moon["above_horizon"],
        )

    return sm.visible_stars(cfg.latitude, cfg.longitude, t, mag_limit)


def send_osc(cfg: Config, moon: dict, darkness: float, stars: dict, weather: Optional[dict]) -> None:
    c = udp_client.SimpleUDPClient(cfg.osc_host, cfg.osc_port)
    # Stars get their own client/port, matching Main.py's split rather
    # than a diverging single-port architecture — see load_config()'s
    # comment on star_osc_port for why (highest message volume of any
    # category, and the one most likely to grow, e.g. hundreds of
    # stars in a future deployment).
    c_stars = udp_client.SimpleUDPClient(cfg.osc_host, cfg.star_osc_port)

    # Moonlight / moonshape
    phase = sm.moon_phase_info(moon["phase_name"])
    c.send_message("/moon/illumination", moon["illumination"])
    c.send_message("/moon/phase_name", moon["phase_name"])
    c.send_message("/moon/phase_index", phase["phase_index"])
    c.send_message("/moon/waxing", phase["waxing"])
    c.send_message("/moon/altitude", moon["altitude"])
    c.send_message("/moon/azimuth", moon["azimuth"])
    c.send_message("/moon/magnitude", moon["magnitude"])
    c.send_message("/moon/above_horizon", int(moon["above_horizon"]))
    c.send_message("/moon/light_lux", moon["light_lux"])

    # Light pollution / stellar density — all /stars/* on c_stars now
    c_stars.send_message("/stars/darkness", darkness)
    c_stars.send_message("/stars/mag_limit", stars["mag_limit"])
    c_stars.send_message("/stars/count_above_horizon", stars["count"])
    if stars["avg_mag"] is not None:
        c_stars.send_message("/stars/avg_mag", stars["avg_mag"])
    if stars["brightest_mag"] is not None:
        c_stars.send_message("/stars/brightest/mag", stars["brightest_mag"])
        c_stars.send_message("/stars/brightest/altitude", stars["brightest_alt"])
        c_stars.send_message("/stars/brightest/azimuth", stars["brightest_az"])
    if stars["avg_bv"] is not None:
        c_stars.send_message("/stars/avg_bv", stars["avg_bv"])
    if stars["avg_temp_k"] is not None:
        c_stars.send_message("/stars/avg_temp_k", stars["avg_temp_k"])
    if stars["brightest_bv"] is not None:
        c_stars.send_message("/stars/brightest/bv", stars["brightest_bv"])
    if stars["brightest_temp_k"] is not None:
        c_stars.send_message("/stars/brightest/temp_k", stars["brightest_temp_k"])
    # Per-star breakdown (brightest sm.MAX_STAR_SLOTS first) — same
    # shape Main.py sends, so a future consumer doesn't need to care
    # which entry point produced the data.
    for i, star in enumerate(stars["stars"]):
        base = f"/stars/star{i}"
        c_stars.send_message(f"{base}/x", star["x"])
        c_stars.send_message(f"{base}/y", star["y"])
        c_stars.send_message(f"{base}/twinkle", star["twinkle"])
        c_stars.send_message(f"{base}/magnitude", star["magnitude"])
        if star["distance_ly"] is not None:
            c_stars.send_message(f"{base}/distance_ly", star["distance_ly"])
        c_stars.send_message(f"{base}/distance_norm", star["distance_norm"])

    # Cloud cover density/thickness (proxy) + wind direction
    if weather:
        for key, addr in [
            ("cloud_cover", "/weather/cloud_cover"),
            ("cloud_low", "/weather/cloud_low"),
            ("cloud_mid", "/weather/cloud_mid"),
            ("cloud_high", "/weather/cloud_high"),
            ("cloud_opacity", "/weather/cloud_opacity"),
            ("wind_speed", "/weather/wind_speed_10m"),
            ("wind_dir", "/weather/wind_direction_10m"),
        ]:
            val = weather.get(key)
            if val is not None:
                c.send_message(addr, val)
        if weather.get("cloud_opacity") is not None:
            c.send_message("/weather/cloud_opacity_perceptual",
                            sm.perceived_cloud_cover(weather["cloud_opacity"]))


def main() -> None:
    cfg = load_config()
    moon = fetch_moon(cfg)
    darkness = sm.estimate_darkness(cfg.latitude, cfg.longitude)
    stars = compute_stars(cfg, darkness=darkness, moon=moon)
    weather = fetch_weather_open_meteo(cfg)
    send_osc(cfg, moon=moon, darkness=darkness, stars=stars, weather=weather)


if __name__ == "__main__":
    main()

