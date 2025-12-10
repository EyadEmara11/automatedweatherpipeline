import datetime as dt
from pathlib import Path
from typing import List

import pandas as pd

from .extract import LOGS_DIR
from .transform import CLEAN_DATA_DIR


def log_info(message: str):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / "quality.log"
    timestamp = dt.datetime.utcnow().isoformat()
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"[INFO] {timestamp} - {message}\n")


def log_error(message: str):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / "quality.log"
    timestamp = dt.datetime.utcnow().isoformat()
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"[ERROR] {timestamp} - {message}\n")


def get_latest_clean_file() -> Path:
    csv_files = list(CLEAN_DATA_DIR.glob("weather_clean_hourly_*.csv"))
    if not csv_files:
        raise FileNotFoundError("No clean data files found for quality check")
    csv_files.sort(key=lambda p: p.stat().st_mtime)
    return csv_files[-1]


def load_clean_df(file_path: Path) -> pd.DataFrame:
    return pd.read_csv(file_path, parse_dates=["time"])


# -----------------------------------------
# Quality Checks
# -----------------------------------------

def check_required_columns(df: pd.DataFrame, required_cols: List[str]):
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"Missing required column: {col}")
    log_info("Required column check passed.")


def check_no_nulls(df: pd.DataFrame, critical_cols: List[str]):
    for col in critical_cols:
        if df[col].isnull().any():
            raise ValueError(f"Column '{col}' contains null values.")
    log_info("Null value check passed.")


def check_valid_ranges(df: pd.DataFrame):
    # Example basic ranges (can be tuned)
    if not df["temperature_2m"].between(-50, 60).all():
        raise ValueError("Temperature values out of expected range (-50 to 60°C).")

    if not df["relativehumidity_2m"].between(0, 100).all():
        raise ValueError("Humidity values out of expected range (0 to 100%).")

    if not df["windspeed_10m"].between(0, 200).all():
        raise ValueError("Windspeed values out of expected range (0 to 200 km/h).")

    log_info("Range checks passed.")


def check_duplicates(df: pd.DataFrame):
    if df["time"].duplicated().any():
        raise ValueError("Duplicate timestamps found in dataset.")
    log_info("Duplicate check passed.")


def check_not_empty(df: pd.DataFrame):
    if df.empty:
        raise ValueError("Dataset is empty. Quality check failed.")
    log_info("Non-empty dataset check passed.")


# -----------------------------------------
# Entry point
# -----------------------------------------

def run_quality_checks():
    log_info("Starting data quality checks.")

    file_path = get_latest_clean_file()
    df = load_clean_df(file_path)

    check_not_empty(df)
    check_required_columns(df, [
        "time",
        "temperature_2m",
        "relativehumidity_2m",
        "windspeed_10m",
        "feels_like",
        "date"
    ])
    check_no_nulls(df, ["time", "temperature_2m"])
    check_duplicates(df)
    check_valid_ranges(df)

    log_info("All data quality checks passed successfully.")

    return df  # return df so load step can use it


def main():
    run_quality_checks()


if __name__ == "__main__":
    main()
