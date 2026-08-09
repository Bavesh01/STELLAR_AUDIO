import os
import requests
from dotenv import load_dotenv
from pythonosc import udp_client

# --- CREDENTIALS (from .env, see .env.example) & LOCATION ---
load_dotenv()
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY", "")
if not OPENWEATHER_API_KEY:
    raise RuntimeError("Missing OPENWEATHER_API_KEY — copy .env.example to .env and fill in.")
LATITUDE = 42.3601
LONGITUDE = -71.0589

# --- REQUEST CURRENT WEATHER ---
url = "https://api.openweathermap.org/data/2.5/weather"
params = {
    "lat": LATITUDE,
    "lon": LONGITUDE,
    "appid": OPENWEATHER_API_KEY,
    "units": "metric"
}

response = requests.get(url, params=params)
data = response.json()

# --- WIND DIRECTION ---
# OpenWeatherMap gives wind direction in degrees (meteorological)
# 0° = wind coming FROM the North
# 90° = wind coming FROM the East
# 180° = wind coming FROM the South
# 270° = wind coming FROM the West
wind_deg = data["wind"]["deg"]  # 0-360

# Convert degrees to a compass label
def degrees_to_compass(deg):
    directions = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                  "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
    index = round(deg / 22.5) % 16
    return directions[index]

compass = degrees_to_compass(wind_deg)

# --- WIND SPEED ---
wind_speed = data["wind"]["speed"]  # m/s
wind_speed_normalised = min(wind_speed / 20.0, 1.0)  # 0.0-1.0

# --- WIND GUSTS (if available) ---
wind_gust = data["wind"].get("gust", wind_speed)  # falls back to speed if no gust data
wind_gust_normalised = min(wind_gust / 20.0, 1.0)

# --- MAP DIRECTION TO STEREO PAN ---
# We can pan the wind sound in Max based on where it's coming from
# West wind (270°) = hard left, East wind (90°) = hard right
# Map 0-360 degrees to -1.0 (left) to 1.0 (right)
# Using sine of direction to get east-west component
import math
pan = math.sin(math.radians(wind_deg))  # -1.0 (west) to 1.0 (east)

print("--- WIND ---")
print(f"Direction:  {wind_deg}° ({compass})  — wind is coming FROM this direction")
print(f"Speed:      {wind_speed} m/s  (normalised: {wind_speed_normalised:.3f})")
print(f"Gusts:      {wind_gust} m/s  (normalised: {wind_gust_normalised:.3f})")
print(f"Stereo pan: {pan:.3f}  (-1=west, 0=north/south, 1=east)")

# --- SEND TO MAX VIA OSC ---
client = udp_client.SimpleUDPClient("127.0.0.1", 7400)
client.send_message("/wind/direction",   wind_deg)               # 0-360 degrees
client.send_message("/wind/speed",       wind_speed_normalised)  # 0.0-1.0
client.send_message("/wind/gust",        wind_gust_normalised)   # 0.0-1.0
client.send_message("/wind/pan",         float(pan))             # -1.0 to 1.0

print("\nOSC messages sent to Max on port 7400")