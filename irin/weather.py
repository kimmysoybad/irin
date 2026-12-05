"""Today's weather and place search from Open-Meteo (free, no account or API key).

The forecast request sends only the configured latitude and longitude.
The place search sends only the typed name.
"""
from __future__ import annotations

import httpx

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"

# WMO weather interpretation codes used by Open-Meteo.
WMO_CODES = {
    0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast",
    45: "fog", 48: "freezing fog",
    51: "light drizzle", 53: "drizzle", 55: "heavy drizzle",
    56: "freezing drizzle", 57: "heavy freezing drizzle",
    61: "light rain", 63: "rain", 65: "heavy rain",
    66: "freezing rain", 67: "heavy freezing rain",
    71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains",
    80: "light showers", 81: "showers", 82: "violent showers",
    85: "snow showers", 86: "heavy snow showers",
    95: "thunderstorms", 96: "thunderstorms with hail", 99: "thunderstorms with heavy hail",
}


def describe_code(code) -> str:
    try:
        return WMO_CODES.get(int(code), "unknown conditions")
    except (TypeError, ValueError):
        return "unknown conditions"


def parse_forecast(data: dict) -> dict:
    """Pick today's values out of an Open-Meteo forecast response."""
    daily = data.get("daily") or {}
    current = data.get("current") or {}

    def first(key):
        values = daily.get(key) or []
        return values[0] if values else None

    return {
        "conditions": describe_code(first("weather_code")),
        "temp_min_c": first("temperature_2m_min"),
        "temp_max_c": first("temperature_2m_max"),
        "rain_chance_pct": first("precipitation_probability_max"),
        "temp_now_c": current.get("temperature_2m"),
    }


def fetch_weather(lat: str, lon: str, timeout: float = 15.0) -> dict:
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "current": "temperature_2m",
        "timezone": "auto",
        "forecast_days": 1,
    }
    response = httpx.get(FORECAST_URL, params=params, timeout=timeout)
    response.raise_for_status()
    return parse_forecast(response.json())


def format_weather(weather: dict, place: str = "") -> str:
    where = f" in {place}" if place else ""
    parts = [f"{weather['conditions']}{where}"]
    if weather.get("temp_min_c") is not None and weather.get("temp_max_c") is not None:
        parts.append(f"{round(weather['temp_min_c'])}-{round(weather['temp_max_c'])}°C")
    if weather.get("temp_now_c") is not None:
        parts.append(f"now {round(weather['temp_now_c'])}°C")
    if weather.get("rain_chance_pct") is not None:
        parts.append(f"{weather['rain_chance_pct']}% chance of rain")
    return ", ".join(parts)


def parse_places(data: dict) -> list[dict]:
    """Turn an Open-Meteo geocoding response into a short list of places."""
    places = []
    for r in (data or {}).get("results") or []:
        if r.get("latitude") is None or r.get("longitude") is None:
            continue
        places.append({
            "name": r.get("name") or "",
            "country": r.get("country") or "",
            "admin": r.get("admin1") or "",
            "lat": r["latitude"],
            "lon": r["longitude"],
            "timezone": r.get("timezone") or None,
        })
    return places


def search_places(name: str, count: int = 8, timeout: float = 10.0) -> list[dict]:
    params = {"name": name, "count": count, "language": "en", "format": "json"}
    response = httpx.get(GEOCODING_URL, params=params, timeout=timeout)
    response.raise_for_status()
    return parse_places(response.json())
