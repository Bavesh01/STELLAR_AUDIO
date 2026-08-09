import os
import requests
import base64
from dotenv import load_dotenv
from pythonosc import udp_client

# --- CREDENTIALS (from .env, see .env.example) & LOCATION ---
load_dotenv()
APP_ID = os.getenv("ASTRONOMY_APP_ID", "")
APP_SECRET = os.getenv("ASTRONOMY_APP_SECRET", "")
if not APP_ID or not APP_SECRET:
    raise RuntimeError("Missing ASTRONOMY_APP_ID/ASTRONOMY_APP_SECRET — copy .env.example to .env and fill in.")
LATITUDE = 42.3601
LONGITUDE = -71.0589
DATE = "2026-02-24"

# --- AUTHENTICATION ---
credentials = base64.b64encode(f"{APP_ID}:{APP_SECRET}".encode()).decode()
headers = {"Authorization": f"Basic {credentials}"}

# --- REQUEST ---
url = "https://api.astronomyapi.com/api/v2/bodies/positions"
params = {
    "latitude": LATITUDE,
    "longitude": LONGITUDE,
    "elevation": 0,
    "from_date": DATE,
    "to_date": DATE,
    "time": "20:00:00"
}

response = requests.get(url, headers=headers, params=params)
data = response.json()

# --- EXTRACT MOON DATA ---
bodies = data["data"]["table"]["rows"]

moon_data = None
for row in bodies:
    if row["entry"]["name"] == "Moon":
        moon_data = row["cells"][0]
        break

# Moon brightness (magnitude — more negative = brighter)
magnitude = float(moon_data["extraInfo"]["magnitude"])

# Moon shape — illumination fraction (0.0 = new moon, 1.0 = full moon)
illumination = float(moon_data["extraInfo"]["phase"]["fraction"])
phase_name = moon_data["extraInfo"]["phase"]["string"]

# Moon position in the sky
altitude = float(moon_data["position"]["horizontal"]["altitude"]["degrees"])
azimuth = float(moon_data["position"]["horizontal"]["azimuth"]["degrees"])
above_horizon = int(altitude > 0)

print("--- MOON ---")
print(f"Phase:        {phase_name}")
print(f"Illumination: {illumination * 100:.1f}%  (shape — 0=new, 1=full)")
print(f"Magnitude:    {magnitude}  (brightness — more negative = brighter)")
print(f"Altitude:     {altitude}°  (height in sky)")
print(f"Azimuth:      {azimuth}°  (compass direction)")
print(f"Above horizon:{above_horizon}  (1=visible, 0=below horizon)")

# --- SEND TO MAX VIA OSC ---
client = udp_client.SimpleUDPClient("127.0.0.1", 7400)
client.send_message("/moon/illumination", illumination)   # 0.0 - 1.0
client.send_message("/moon/magnitude", magnitude)         # e.g. -10.47
client.send_message("/moon/altitude", altitude)           # degrees
client.send_message("/moon/azimuth", azimuth)             # degrees
client.send_message("/moon/above_horizon", above_horizon) # 1 or 0

print("\nOSC messages sent to Max on port 7400")