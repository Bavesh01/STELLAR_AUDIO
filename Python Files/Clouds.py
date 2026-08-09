import os
import requests
import json
from dotenv import load_dotenv

load_dotenv()
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY", "")
if not OPENWEATHER_API_KEY:
    raise RuntimeError("Missing OPENWEATHER_API_KEY — copy .env.example to .env and fill in.")
LATITUDE = 42.3601
LONGITUDE = -71.0589

url = "https://api.openweathermap.org/data/2.5/weather"
params = {
    "lat": LATITUDE,
    "lon": LONGITUDE,
    "appid": OPENWEATHER_API_KEY,
    "units": "metric"
}

response = requests.get(url, params=params)
data = response.json()

print(json.dumps(data, indent=2))