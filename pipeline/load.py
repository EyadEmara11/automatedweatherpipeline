import os
import datetime as dt
from pathlib import Path
from typing import Optional

import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

from .extract import LOGS_DIR, ROOT_DIR
from .transform import CLEAN_DATA_DIR


DB_URL_ENV_NAME = "DB_URL"


def log_info(message: str):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / "load.log"
    timestamp = dt.datetime.utcnow().isoformat()
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"[INFO] {timestamp} - {message}\n")


def log_error(message: str):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / "load.log"
    timestamp = dt.datetime.utcnow().isoformat()
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"[ERROR] {timestamp} - {message}\n")


def setup_environment():
    """
    Load environment variables from config/config.env.
    """
    config_path = ROOT_DIR / "config" / "config.env"
    if config_path.exists():
        load_dotenv(dotenv_path=config_path)
    else:
        raise FileNotFoundError(f"Config file not found: {config_path}")

    CLEAN_DATA_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)


def get_db_engine():
    """
    Create a SQLAlchemy engine from DB_URL in environment.
    """
    db_url = os.getenv(DB_URL_ENV_NAME)
    if not db_url:
        raise ValueError(f"{DB_URL_ENV_NAME} is not set in config.env")

    engine = create_engine(db_url)
    return engine


def get_latest_clean_file() -> Optional[Path]:
    """
    Find the most recent clean CSV file in data/clean/.
    Returns None if no file exists.
    """
    if not CLEAN_DATA_DIR.exists():
        return None

    csv_files = list(CLEAN_DATA_DIR.glob("weather_clean_hourly_*.csv"))
    if not csv_files:
        return None

    csv_files.sort(key=lambda p: p.stat().st_mtime)
    return csv_files[-1]


def load_clean_data(file_path: Path) -> pd.DataFrame:
    """
    Read the clean CSV into a pandas DataFrame.
    """
    df = pd.read_csv(file_path, parse_dates=["time"])
    return df


def filter_already_loaded_rows(df: pd.DataFrame, engine) -> pd.DataFrame:
    """
    Basic idempotency: avoid inserting rows where 'time' already exists in the DB.

    This keeps the load step safe to re-run for the same dataset.
    """
    # If table doesn't exist yet, just return original df
    with engine.connect() as conn:
        result = conn.execute(
            text(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='weather_hourly';"
            )
        )
        table_exists = result.first() is not None

    if not table_exists:
        log_info("Table 'weather_hourly' does not exist yet. All rows will be inserted.")
        return df

    # Fetch existing timestamps
    with engine.connect() as conn:
        existing_times = pd.read_sql(
            "SELECT time FROM weather_hourly;", conn, parse_dates=["time"]
        )

    if existing_times.empty:
        return df

    merged = df.merge(existing_times, on="time", how="left", indicator=True)
    new_rows = merged[merged["_merge"] == "left_only"].drop(columns=["_merge"])

    if len(new_rows) < len(df):
        log_info(
            f"Filtered out {len(df) - len(new_rows)} rows that were already loaded."
        )

    return new_rows


def insert_into_db(df: pd.DataFrame, engine):
    """
    Insert DataFrame rows into the weather_hourly table.
    """
    if df.empty:
        log_info("No new rows to insert into database.")
        return

    # to_sql will create the table if it doesn't exist
    df.to_sql("weather_hourly", engine, if_exists="append", index=False)
    log_info(f"Inserted {len(df)} new rows into 'weather_hourly' table.")


def main():
    """
    Entry point for the load step:
    - Setup environment
    - Get latest clean file
    - Read clean data
    - Filter already loaded rows (idempotency)
    - Insert new rows into DB
    """
    setup_environment()
    log_info("Starting load step")

    latest_clean = get_latest_clean_file()
    if latest_clean is None:
        log_error("No clean weather file found in data/clean/")
        raise FileNotFoundError("No clean weather file found in data/clean/")

    log_info(f"Using latest clean file: {latest_clean}")

    engine = get_db_engine()
    df = load_clean_data(latest_clean)
    df_new = filter_already_loaded_rows(df, engine)
    insert_into_db(df_new, engine)

    log_info("Finished load step")


if __name__ == "__main__":
    main()
