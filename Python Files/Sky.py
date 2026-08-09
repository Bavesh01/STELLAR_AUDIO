import os
import requests
import math
from datetime import datetime
from dotenv import load_dotenv
from pythonosc import udp_client

# --- CREDENTIALS (from .env, see .env.example) & LOCATION ---
load_dotenv()
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY", "")
if not OPENWEATHER_API_KEY:
    raise RuntimeError("Missing OPENWEATHER_API_KEY — copy .env.example to .env and fill in.")
LATITUDE = 42.3601
LONGITUDE = -71.0589

# --- GET CURRENT TIME ---
now = datetime.now()
hour = now.hour
minute = now.minute
time_decimal = hour + minute / 60.0  # e.g. 20.5 = 8:30pm

# --- GET WEATHER FOR CLOUD COVER ---
url = "https://api.openweathermap.org/data/2.5/weather"
params = {
    "lat": LATITUDE,
    "lon": LONGITUDE,
    "appid": OPENWEATHER_API_KEY,
    "units": "metric"
}
response = requests.get(url, params=params)
data = response.json()
cloud_cover = data["clouds"]["all"] / 100.0  # 0.0-1.0

# --- CALCULATE SKY COLOR FROM TIME + SUN POSITION ---
# We approximate sky color based on time of day
# and send RGB values (0.0-1.0) to Max

def get_sky_color(hour_decimal, clouds):
    """
    Returns (r, g, b) values 0.0-1.0 based on time of day and cloud cover.
    Approximates the color a sighted person would see looking up.
    """
    # Define key color moments of the day
    # Format: (hour, r, g, b)
    color_timeline = [
        (0,   0.02, 0.02, 0.08),  # midnight — deep navy
        (4,   0.02, 0.02, 0.06),  # pre-dawn — darkest point
        (5,   0.10, 0.05, 0.15),  # pre-sunrise — deep purple
        (6,   0.80, 0.35, 0.10),  # sunrise — orange/red
        (7,   0.85, 0.60, 0.30),  # early morning — golden
        (8,   0.50, 0.70, 0.95),  # morning — light blue
        (12,  0.30, 0.55, 1.00),  # noon — bright blue
        (17,  0.70, 0.55, 0.90),  # late afternoon — warm blue/purple
        (18,  0.95, 0.50, 0.15),  # sunset — orange
        (19,  0.60, 0.20, 0.30),  # dusk — deep red/purple
        (20,  0.05, 0.05, 0.20),  # night — dark blue
        (22,  0.02, 0.02, 0.10),  # deep night — near black
        (24,  0.02, 0.02, 0.08),  # midnight again
    ]

    # Find surrounding keyframes and interpolate
    for i in range(len(color_timeline) - 1):
        t0, r0, g0, b0 = color_timeline[i]
        t1, r1, g1, b1 = color_timeline[i + 1]
        if t0 <= hour_decimal < t1:
            alpha = (hour_decimal - t0) / (t1 - t0)
            r = r0 + (r1 - r0) * alpha
            g = g0 + (g1 - g0) * alpha
            b = b0 + (b1 - b0) * alpha

            # Clouds shift sky towards grey/white during day, darker at night
            if hour_decimal >= 6 and hour_decimal <= 20:
                grey = 0.7  # daytime cloud grey
                r = r + (grey - r) * clouds * 0.6
                g = g + (grey - g) * clouds * 0.6
                b = b + (grey - b) * clouds * 0.6
            else:
                # Clouds at night make sky darker/murkier
                r = r * (1.0 - clouds * 0.5)
                g = g * (1.0 - clouds * 0.5)
                b = b * (1.0 - clouds * 0.5)

            return round(r, 3), round(g, 3), round(b, 3)

    return (0.02, 0.02, 0.08)  # fallback: dark night

r, g, b = get_sky_color(time_decimal, cloud_cover)

# --- BRIGHTNESS (overall luminance of sky) ---
brightness = (0.299 * r + 0.587 * g + 0.114 * b)  # perceptual luminance formula

# --- WARMTH (how warm/cool the color is — warm=sunset/sunrise, cool=night/day) ---
warmth = r - b  # positive = warm (red/orange), negative = cool (blue)
warmth_normalised = (warmth + 1.0) / 2.0  # map -1.0:1.0 to 0.0:1.0

print("--- SKY COLOR ---")
print(f"Time:       {now.strftime('%H:%M')}")
print(f"Cloud cover:{cloud_cover * 100:.0f}%")
print(f"Sky R:      {r}  (red channel 0.0-1.0)")
print(f"Sky G:      {g}  (green channel 0.0-1.0)")
print(f"Sky B:      {b}  (blue channel 0.0-1.0)")
print(f"Brightness: {brightness:.3f}  (0=black, 1=bright white)")
print(f"Warmth:     {warmth_normalised:.3f}  (0=cool blue, 1=warm orange/red)")

# --- SEND TO MAX VIA OSC ---
client = udp_client.SimpleUDPClient("127.0.0.1", 7400)
client.send_message("/sky/r",          r)                   # 0.0-1.0
client.send_message("/sky/g",          g)                   # 0.0-1.0
client.send_message("/sky/b",          b)                   # 0.0-1.0
client.send_message("/sky/brightness", float(brightness))   # 0.0-1.0
client.send_message("/sky/warmth",     float(warmth_normalised))  # 0.0-1.0

print("\nOSC messages sent to Max on port 7400")