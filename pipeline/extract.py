import os
import json
import datetime as dt
from pathlib import Path

import requests
from dotenv import load_dotenv

# Base paths
ROOT_DIR = Path(__file__).resolve().parents[1]  # project root
CONFIG_PATH = ROOT_DIR / "config" / "config.env"
RAW_DATA_DIR = ROOT_DIR / "data" / "raw"
LOGS_DIR = ROOT_DIR / "logs"


def setup_environment():
    """
    Load environment variables from config/config.env
    and ensure required folders exist.
    """
    # Load .env file
    if CONFIG_PATH.exists():
        load_dotenv(dotenv_path=CONFIG_PATH)
    else:
        raise FileNotFoundError(f"Config file not found: {CONFIG_PATH}")

    # Ensure directories exist
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)


def get_weather_config():
    """
    Read weather-related configuration from environment variables.
    """
    api_url = os.getenv("WEATHER_API_URL")
    lat = os.getenv("WEATHER_LATITUDE")
    lon = os.getenv("WEATHER_LONGITUDE")
    timezone = os.getenv("WEATHER_TIMEZONE", "UTC")

    if not api_url or not lat or not lon:
        raise ValueError(
            "Missing WEATHER_API_URL or WEATHER_LATITUDE or WEATHER_LONGITUDE in config.env"
        )

    return {
        "api_url": api_url,
        "latitude": float(lat),
        "longitude": float(lon),
        "timezone": timezone,
    }


def fetch_weather_data(config: dict) -> dict:
    """
    Call the weather API and return the JSON response as a Python dict.

    We use Open-Meteo style query:
    - hourly temperature, humidity, windspeed
    - daily max/min temperature
    """
    params = {
        "latitude": config["latitude"],
        "longitude": config["longitude"],
        "hourly": "temperature_2m,relativehumidity_2m,windspeed_10m",
        "daily": "temperature_2m_max,temperature_2m_min",
        "timezone": config["timezone"],
    }

    try:
        response = requests.get(config["api_url"], params=params, timeout=15)
        response.raise_for_status()  # raise HTTPError if bad status
    except requests.exceptions.RequestException as e:
        log_error(f"Error fetching weather data: {e}")
        raise

    try:
        data = response.json()
    except json.JSONDecodeError as e:
        log_error(f"Error decoding JSON from weather API: {e}")
        raise

    return data


def save_raw_data(data: dict) -> Path:
    """
    Save the raw JSON data into data/raw/ with a timestamped filename.
    Returns the file path.
    """
    # Example filename: weather_raw_2025-12-10T07-30-00.json
    timestamp = dt.datetime.utcnow().strftime("%Y-%m-%dT%H-%M-%SZ")
    filename = f"weather_raw_{timestamp}.json"
    file_path = RAW_DATA_DIR / filename

    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    log_info(f"Saved raw weather data to {file_path}")
    return file_path


def log_info(message: str):
    """
    Simple logger for info messages.
    Appends text to logs/extract.log with a timestamp.
    """
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / "extract.log"
    timestamp = dt.datetime.utcnow().isoformat()
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"[INFO] {timestamp} - {message}\n")


def log_error(message: str):
    """
    Simple logger for error messages.
    """
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / "extract.log"
    timestamp = dt.datetime.utcnow().isoformat()
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"[ERROR] {timestamp} - {message}\n")


def main():
    """
    Entry point for the extract step:
    - Load config
    - Fetch weather data
    - Save raw JSON to disk
    """
    setup_environment()
    cfg = get_weather_config()
    log_info("Starting weather data extraction")

    data = fetch_weather_data(cfg)
    save_raw_data(data)

    log_info("Finished weather data extraction")


if __name__ == "__main__":
    main()
