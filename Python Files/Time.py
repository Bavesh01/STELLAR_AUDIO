from datetime import datetime
import math
from pythonosc import udp_client

# --- GET CURRENT TIME (no API needed — Python has a built-in clock) ---
now = datetime.now()

hour        = now.hour            # 0-23
minute      = now.minute          # 0-59
second      = now.second          # 0-59
day_of_year = now.timetuple().tm_yday  # 1-365

# --- TIME OF NIGHT ---
# Map the hour to a 0.0-1.0 value representing how deep into the night we are
# We define "night" as 8pm (20:00) to 6am (06:00)
# Before 8pm or after 6am = daytime (not ideal for stargazing)
def night_progress(hour, minute):
    total_minutes = hour * 60 + minute
    # Night starts at 20:00 (1200 minutes) and ends at 06:00 (360 minutes next day)
    if total_minutes >= 1200:
        # Evening: 8pm onwards
        elapsed = total_minutes - 1200
        total_night = (24 * 60 - 1200) + 360  # from 8pm to 6am = 600 minutes
        return min(elapsed / total_night, 1.0)
    elif total_minutes <= 360:
        # Early morning before 6am
        elapsed = (24 * 60 - 1200) + total_minutes
        total_night = (24 * 60 - 1200) + 360
        return min(elapsed / total_night, 1.0)
    else:
        return 0.0  # daytime

night_depth = night_progress(hour, minute)  # 0.0 = just started night, 1.0 = nearly dawn

# --- SEASON ---
# Map day of year to a 0.0-1.0 season value
# 0.0 = winter solstice (Dec 21, day 355), 0.5 = summer solstice (Jun 21, day 172)
# We use a sine wave to smoothly cycle through seasons
season = (math.sin(math.radians((day_of_year - 80) * (360 / 365))) + 1) / 2
# 0.0 = deepest winter, 1.0 = peak summer

# --- SEASON NAME ---
if day_of_year < 80 or day_of_year >= 355:
    season_name = "Winter"
elif 80 <= day_of_year < 172:
    season_name = "Spring"
elif 172 <= day_of_year < 264:
    season_name = "Summer"
else:
    season_name = "Autumn"

# --- IS IT CURRENTLY NIGHT? ---
is_night = int(hour >= 20 or hour < 6)

# --- TIME NORMALISED (for slow evolution of sound) ---
# Full 24h cycle mapped to 0.0-1.0 (useful for slow generative changes in Max)
time_of_day_normalised = (hour * 3600 + minute * 60 + second) / 86400.0

print("--- TIME ---")
print(f"Current time:   {now.strftime('%H:%M:%S')}")
print(f"Date:           {now.strftime('%Y-%m-%d')}")
print(f"Season:         {season_name}  (value: {season:.3f}, 0=winter, 1=summer)")
print(f"Night depth:    {night_depth:.3f}  (0=just started, 1=nearly dawn)")
print(f"Is night:       {is_night}  (1=yes, 0=daytime)")
print(f"Time normalised:{time_of_day_normalised:.5f}  (0.0-1.0 over 24h)")

# --- SEND TO MAX VIA OSC ---
client = udp_client.SimpleUDPClient("127.0.0.1", 7400)
client.send_message("/time/hour",       hour)
client.send_message("/time/minute",     minute)
client.send_message("/time/is_night",   is_night)
client.send_message("/time/night_depth",float(night_depth))           # 0.0-1.0
client.send_message("/time/season",     float(season))                # 0.0-1.0
client.send_message("/time/normalised", float(time_of_day_normalised))# 0.0-1.0

print("\nOSC messages sent to Max on port 7400")