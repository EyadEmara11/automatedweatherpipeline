import json
import datetime as dt
from pathlib import Path
from typing import Optional

import pandas as pd

from .extract import RAW_DATA_DIR, LOGS_DIR  # reuse paths


CLEAN_DATA_DIR = RAW_DATA_DIR.parent / "clean"  # data/clean


def log_info(message: str):
    CLEAN_DATA_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / "transform.log"
    timestamp = dt.datetime.utcnow().isoformat()
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"[INFO] {timestamp} - {message}\n")


def log_error(message: str):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / "transform.log"
    timestamp = dt.datetime.utcnow().isoformat()
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"[ERROR] {timestamp} - {message}\n")


def get_latest_raw_file() -> Optional[Path]:
    """
    Find the most recent raw JSON file in data/raw/.
    Returns None if no file exists.
    """
    if not RAW_DATA_DIR.exists():
        return None

    json_files = list(RAW_DATA_DIR.glob("weather_raw_*.json"))
    if not json_files:
        return None

    # Sort by modification time (latest last)
    json_files.sort(key=lambda p: p.stat().st_mtime)
    return json_files[-1]


def load_raw_json(file_path: Path) -> dict:
    """
    Load JSON content from the given raw file path.
    """
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


def build_hourly_dataframe(data: dict) -> pd.DataFrame:
    """
    Convert hourly part of Open-Meteo style JSON into a pandas DataFrame.

    Expected structure:
    data["hourly"]["time"] -> list of timestamps
    data["hourly"]["temperature_2m"] -> list of floats
    data["hourly"]["relativehumidity_2m"] -> list of floats
    data["hourly"]["windspeed_10m"] -> list of floats
    """
    hourly = data.get("hourly")
    if hourly is None:
        raise ValueError("JSON does not contain 'hourly' key")

    time = hourly.get("time")
    temp = hourly.get("temperature_2m")
    hum = hourly.get("relativehumidity_2m")
    wind = hourly.get("windspeed_10m")

    if not (time and temp and hum and wind):
        raise ValueError("Hourly data missing one or more required fields")

    if not (len(time) == len(temp) == len(hum) == len(wind)):
        raise ValueError("Hourly arrays have inconsistent lengths")

    df = pd.DataFrame(
        {
            "time": time,
            "temperature_2m": temp,
            "relativehumidity_2m": hum,
            "windspeed_10m": wind,
        }
    )

    # Convert time column to datetime
    df["time"] = pd.to_datetime(df["time"])

    # Add date column for grouping if needed
    df["date"] = df["time"].dt.date

    return df


def add_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add simple derived features for demo:
    - feels_like (very simplistic formula)
    - temp_range_day (later per date if needed)
    """
    # Simple "feels like" approximation: temp adjusted by humidity factor
    df["feels_like"] = df["temperature_2m"] + 0.1 * (df["relativehumidity_2m"] - 50)

    # We can also compute daily aggregates later if needed in another step.
    return df


def save_clean_data(df: pd.DataFrame) -> Path:
    """
    Save the cleaned hourly data to data/clean/ with timestamped filename.
    Returns the saved file path.
    """
    CLEAN_DATA_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = dt.datetime.utcnow().strftime("%Y-%m-%dT%H-%M-%SZ")
    filename = f"weather_clean_hourly_{timestamp}.csv"
    file_path = CLEAN_DATA_DIR / filename

    df.to_csv(file_path, index=False)
    log_info(f"Saved clean hourly data to {file_path}")
    return file_path


def main():
    """
    Entry point for the transform step:
    - Find latest raw file
    - Load JSON
    - Build hourly DataFrame
    - Add derived features
    - Save clean CSV
    """
    log_info("Starting transform step")

    latest_raw = get_latest_raw_file()
    if latest_raw is None:
        log_error("No raw weather file found in data/raw/")
        raise FileNotFoundError("No raw weather file found in data/raw/")

    log_info(f"Using latest raw file: {latest_raw}")

    data = load_raw_json(latest_raw)
    df = build_hourly_dataframe(data)
    df = add_derived_features(df)
    save_clean_data(df)

    log_info("Finished transform step")


if __name__ == "__main__":
    main()
