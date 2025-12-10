import datetime as dt
from pathlib import Path

from pipeline.extract import main as extract_main
from pipeline.transform import main as transform_main
from pipeline.load import main as load_main

# Base paths
ROOT_DIR = Path(__file__).resolve().parent
LOGS_DIR = ROOT_DIR / "logs"


def log(message: str, level: str = "INFO"):
    """
    Simple logger for the overall pipeline.
    Writes to logs/pipeline.log
    """
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / "pipeline.log"
    timestamp = dt.datetime.utcnow().isoformat()
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"[{level}] {timestamp} - {message}\n")


def run_pipeline():
    """
    Orchestrates the full ETL:
    - Extract from API
    - Transform raw → clean
    - Load clean → database
    """
    log("Starting full weather pipeline")

    try:
        log("Running extract step")
        extract_main()
        log("Extract step completed")
    except Exception as e:
        log(f"Extract step FAILED: {e}", level="ERROR")
        raise

    try:
        log("Running transform step")
        transform_main()
        log("Transform step completed")
    except Exception as e:
        log(f"Transform step FAILED: {e}", level="ERROR")
        raise

    try:
        log("Running load step")
        load_main()
        log("Load step completed")
    except Exception as e:
        log(f"Load step FAILED: {e}", level="ERROR")
        raise

    log("Full weather pipeline finished successfully")


if __name__ == "__main__":
    run_pipeline()
