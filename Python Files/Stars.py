import os
import requests
import base64
import math
from datetime import datetime
from dotenv import load_dotenv
from pythonosc import udp_client
from astropy.coordinates import EarthLocation, AltAz, SkyCoord
from astropy.time import Time
import astropy.units as u

# ============================================================
#  STARGAZER — stars.py
#  Sends star data to port 7401
#  Location is detected automatically from your IP address.
#
#  X/Y COORDINATE SYSTEM:
#  You are at the centre (0, 0)
#  X: -1 = due West,  +1 = due East
#  Y: -1 = due South, +1 = due North
#
#  DISTANCE SCALE:
#  Raw distances in light years, normalised on a LOG scale
#  0.0 = Sirius (closest, 8.6ly)
#  1.0 = Deneb  (furthest, 2600ly)
#  Log scale used so all stars get meaningfully distinct values
# ============================================================

# --- CREDENTIALS (from .env, see .env.example) ---
load_dotenv()
APP_ID     = os.getenv("ASTRONOMY_APP_ID", "")
APP_SECRET = os.getenv("ASTRONOMY_APP_SECRET", "")
if not APP_ID or not APP_SECRET:
    raise RuntimeError("Missing ASTRONOMY_APP_ID/ASTRONOMY_APP_SECRET — copy .env.example to .env and fill in.")

# --- OSC CLIENT — stars go to port 7401 ---
osc_stars = udp_client.SimpleUDPClient("127.0.0.1", 7401)

# --- AUTO LOCATION DETECTION ---
def get_location():
    try:
        response = requests.get("http://ip-api.com/json/")
        data = response.json()
        print(f"[LOCATION] Detected: {data['city']}, {data['country']} ({data['lat']}, {data['lon']})")
        return {"lat": data["lat"], "lon": data["lon"]}
    except Exception as e:
        print(f"[LOCATION] Could not detect, defaulting to Boston: {e}")
        return {"lat": 42.3601, "lon": -71.0589}

LOCATION  = get_location()
LATITUDE  = LOCATION["lat"]
LONGITUDE = LOCATION["lon"]

# --- BRIGHT STARS ---
# distance_ly = actual distance in light years
# magnitude   = apparent brightness (-1.46=brightest, 6=faintest)
BRIGHT_STARS = [
    {"name": "Sirius",     "ra": 101.2875, "dec": -16.7161, "magnitude": -1.46, "distance_ly": 8.6},
    {"name": "Canopus",    "ra": 95.9879,  "dec": -52.6957, "magnitude": -0.74, "distance_ly": 310.0},
    {"name": "Arcturus",   "ra": 213.9153, "dec":  19.1822, "magnitude": -0.05, "distance_ly": 36.7},
    {"name": "Vega",       "ra": 279.2347, "dec":  38.7837, "magnitude":  0.03, "distance_ly": 25.0},
    {"name": "Capella",    "ra": 79.1723,  "dec":  45.9980, "magnitude":  0.08, "distance_ly": 42.9},
    {"name": "Rigel",      "ra": 78.6345,  "dec":  -8.2016, "magnitude":  0.13, "distance_ly": 860.0},
    {"name": "Procyon",    "ra": 114.8275, "dec":   5.2250, "magnitude":  0.40, "distance_ly": 11.4},
    {"name": "Betelgeuse", "ra": 88.7929,  "dec":   7.4070, "magnitude":  0.42, "distance_ly": 700.0},
    {"name": "Altair",     "ra": 297.6958, "dec":   8.8683, "magnitude":  0.77, "distance_ly": 16.7},
    {"name": "Aldebaran",  "ra": 68.9802,  "dec":  16.5093, "magnitude":  0.87, "distance_ly": 65.0},
    {"name": "Antares",    "ra": 247.3519, "dec": -26.4320, "magnitude":  1.06, "distance_ly": 550.0},
    {"name": "Spica",      "ra": 201.2983, "dec": -11.1613, "magnitude":  1.04, "distance_ly": 250.0},
    {"name": "Pollux",     "ra": 116.3289, "dec":  28.0262, "magnitude":  1.16, "distance_ly": 33.7},
    {"name": "Fomalhaut",  "ra": 344.4127, "dec": -29.6223, "magnitude":  1.16, "distance_ly": 25.1},
    {"name": "Deneb",      "ra": 310.3579, "dec":  45.2803, "magnitude":  1.25, "distance_ly": 2600.0},
    {"name": "Regulus",    "ra": 152.0929, "dec":  11.9672, "magnitude":  1.35, "distance_ly": 79.0},
    {"name": "Castor",     "ra": 113.6495, "dec":  31.8883, "magnitude":  1.58, "distance_ly": 51.0},
    {"name": "Bellatrix",  "ra": 81.2827,  "dec":   6.3497, "magnitude":  1.64, "distance_ly": 240.0},
    {"name": "Alnath",     "ra": 81.5728,  "dec":  28.6078, "magnitude":  1.65, "distance_ly": 130.0},
    {"name": "Mimosa",     "ra": 191.9303, "dec": -59.6888, "magnitude":  1.25, "distance_ly": 280.0},
]

# --- LOG SCALE NORMALISATION ---
# Find min and max log distances across all stars
MIN_LOG = math.log(min(s["distance_ly"] for s in BRIGHT_STARS))  # log(8.6)
MAX_LOG = math.log(max(s["distance_ly"] for s in BRIGHT_STARS))  # log(2600)

def normalise_distance(distance_ly):
    """
    Converts raw light year distance to a 0.0-1.0 log-normalised value.
    0.0 = Sirius (closest, 8.6ly)
    1.0 = Deneb  (furthest, 2600ly)
    Uses log scale so all stars get meaningfully distinct values.
    """
    log_dist = math.log(distance_ly)
    return round((log_dist - MIN_LOG) / (MAX_LOG - MIN_LOG), 4)

# --- COORDINATE CONVERSION ---
def altitude_azimuth_to_xy(altitude, azimuth):
    distance = 1.0 - (altitude / 90.0)
    az_rad   = math.radians(azimuth)
    x        = round(distance * math.sin(az_rad), 4)
    y        = round(distance * math.cos(az_rad), 4)
    return x, y

# --- MAIN FUNCTION ---
def run_stars():
    try:
        # Current time and location as astropy objects
        now         = Time(datetime.utcnow(), scale="utc")
        location    = EarthLocation(lat=LATITUDE*u.deg, lon=LONGITUDE*u.deg, height=0*u.m)
        altaz_frame = AltAz(obstime=now, location=location)

        # Get moon illumination for star visibility estimate
        credentials = base64.b64encode(f"{APP_ID}:{APP_SECRET}".encode()).decode()
        headers     = {"Authorization": f"Basic {credentials}"}
        url         = "https://api.astronomyapi.com/api/v2/bodies/positions"
        date        = datetime.now().strftime("%Y-%m-%d")
        params      = {
            "latitude": LATITUDE, "longitude": LONGITUDE,
            "elevation": 0, "from_date": date, "to_date": date,
            "time": datetime.now().strftime("%H:%M:%S")
        }
        data = requests.get(url, headers=headers, params=params).json()
        moon_illumination = 0.0
        for row in data["data"]["table"]["rows"]:
            if row["entry"]["name"] == "Moon":
                moon_illumination = float(row["cells"][0]["extraInfo"]["phase"]["fraction"])
                break

        # Estimate total visible stars
        visible_star_count = int(2000 - (moon_illumination * 1800))

        # Calculate position and distance for each star
        visible_stars = []
        for star in BRIGHT_STARS:
            coord    = SkyCoord(ra=star["ra"]*u.deg, dec=star["dec"]*u.deg, frame="icrs")
            altaz    = coord.transform_to(altaz_frame)
            altitude = float(altaz.alt.deg)
            azimuth  = float(altaz.az.deg)

            if altitude > 0:
                x, y             = altitude_azimuth_to_xy(altitude, azimuth)
                twinkle          = round(1.0 - (altitude / 90.0), 4)
                magnitude        = star["magnitude"]
                distance_ly      = star["distance_ly"]
                distance_norm    = normalise_distance(distance_ly)

                visible_stars.append({
                    "name":          star["name"],
                    "x":             x,
                    "y":             y,
                    "twinkle":       twinkle,
                    "magnitude":     magnitude,
                    "distance_ly":   distance_ly,
                    "distance_norm": distance_norm
                })

        # --- SEND TO MAX ON PORT 7401 ---
        osc_stars.send_message("/stars/count",             visible_star_count)
        osc_stars.send_message("/stars/moon_interference", moon_illumination)
        osc_stars.send_message("/stars/visible_named",     len(visible_stars))

        for i, star in enumerate(visible_stars):
            base = f"/stars/star{i}"
            osc_stars.send_message(f"{base}/x",             star["x"])
            osc_stars.send_message(f"{base}/y",             star["y"])
            osc_stars.send_message(f"{base}/twinkle",       star["twinkle"])
            osc_stars.send_message(f"{base}/magnitude",     star["magnitude"])
            osc_stars.send_message(f"{base}/distance_ly",   star["distance_ly"])
            osc_stars.send_message(f"{base}/distance_norm", star["distance_norm"])

        # Print summary table
        print(f"\n[STARS]  Visible: {len(visible_stars)}/{len(BRIGHT_STARS)} | Est. total: ~{visible_star_count}")
        print(f"         {'Name':<12} {'X':>7} {'Y':>7} {'Twinkle':>8} {'Mag':>6} {'Dist(ly)':>10} {'Dist(norm)':>11}")
        print(f"         {'-'*65}")
        for s in visible_stars:
            print(f"         {s['name']:<12} {s['x']:>7} {s['y']:>7} {s['twinkle']:>8} {s['magnitude']:>6} {s['distance_ly']:>10} {s['distance_norm']:>11}")

        print(f"\n         Distance scale: 0.0=Sirius(8.6ly closest) → 1.0=Deneb(2600ly furthest)")
        print(f"         Log scale used — all stars have meaningfully distinct values")
        print(f"\nOSC messages sent to Max on port 7401")

    except Exception as e:
        print(f"[STARS]  Error: {e}")

run_stars()