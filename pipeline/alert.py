import os
import datetime as dt
from pathlib import Path
from typing import List, Tuple

import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import smtplib
from email.message import EmailMessage

from .extract import ROOT_DIR, LOGS_DIR


def log_info(message: str):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / "alert.log"
    timestamp = dt.datetime.utcnow().isoformat()
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"[INFO] {timestamp} - {message}\n")


def log_error(message: str):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / "alert.log"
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

    LOGS_DIR.mkdir(parents=True, exist_ok=True)


def get_db_engine():
    db_url = os.getenv("DB_URL")
    if not db_url:
        raise ValueError("DB_URL is not set in config.env")
    return create_engine(db_url)


def check_recent_data_anomalies(engine) -> List[str]:
    """
    Run some simple anomaly checks on the most recent data:
    - No rows in the last 24 hours
    - Temperatures outside a reasonable range
    Returns a list of human-readable issue strings.
    """
    issues: List[str] = []

    # 1) Check if table exists
    with engine.connect() as conn:
        result = conn.execute(
            text(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='weather_hourly';"
            )
        )
        table_exists = result.first() is not None

    if not table_exists:
        issues.append("Table 'weather_hourly' does not exist.")
        return issues

    # 2) Load last 24 hours
    now = dt.datetime.utcnow()
    since = now - dt.timedelta(hours=24)

    with engine.connect() as conn:
        df = pd.read_sql(
            text(
                """
                SELECT *
                FROM weather_hourly
                WHERE time >= :since
                """
            ),
            conn,
            params={"since": since},
            parse_dates=["time"],
        )

    if df.empty:
        issues.append("No weather data found in the last 24 hours.")
        return issues

    # 3) Check unreasonable temperatures
    min_temp = df["temperature_2m"].min()
    max_temp = df["temperature_2m"].max()

    # You can tune these thresholds
    if min_temp < -30:
        issues.append(f"Unrealistically low temperature detected: {min_temp} °C")

    if max_temp > 60:
        issues.append(f"Unrealistically high temperature detected: {max_temp} °C")

    return issues


def build_alert_message(issues: List[str]) -> Tuple[str, str]:
    """
    Build subject and body text for the alert email/log from issues list.
    """
    subject = "[ALERT] Weather pipeline anomalies detected"
    body_lines = [
        "The automated weather data pipeline has detected the following issues:",
        "",
    ]
    body_lines.extend(f"- {issue}" for issue in issues)
    body_lines.append("")
    body_lines.append(f"Timestamp (UTC): {dt.datetime.utcnow().isoformat()}")

    body = "\n".join(body_lines)
    return subject, body


def send_email_alert(subject: str, body: str):
    """
    Send an email alert using SMTP configuration from environment.
    If SMTP config is incomplete, just log a warning instead.
    """
    to_email = os.getenv("ALERT_EMAIL_TO")
    from_email = os.getenv("ALERT_EMAIL_FROM")

    smtp_server = os.getenv("SMTP_SERVER")
    smtp_port = os.getenv("SMTP_PORT")
    smtp_username = os.getenv("SMTP_USERNAME")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_use_tls = os.getenv("SMTP_USE_TLS", "true").lower() == "true"

    if not (to_email and from_email and smtp_server and smtp_port):
        log_error(
            "SMTP or alert email configuration is incomplete. "
            "Alert will be logged but not emailed."
        )
        log_error(f"ALERT (not emailed): {subject} -- {body}")
        return

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = from_email
    msg["To"] = to_email
    msg.set_content(body)

    try:
        with smtplib.SMTP(smtp_server, int(smtp_port)) as server:
            if smtp_use_tls:
                server.starttls()
            if smtp_username and smtp_password:
                server.login(smtp_username, smtp_password)
            server.send_message(msg)
        log_info(f"Alert email sent to {to_email}")
    except Exception as e:
        log_error(f"Failed to send alert email: {e}")
        log_error(f"ALERT (not emailed): {subject} -- {body}")


def main():
    """
    Entry point for the alert step:
    - Setup environment
    - Connect to DB
    - Run anomaly checks
    - If issues found -> log + send email alert
    """
    setup_environment()
    log_info("Starting alert check")

    engine = get_db_engine()
    issues = check_recent_data_anomalies(engine)

    if not issues:
        log_info("No anomalies detected. No alert sent.")
        return

    subject, body = build_alert_message(issues)
    log_info(f"Anomalies detected: {issues}")
    send_email_alert(subject, body)

    log_info("Finished alert step")


if __name__ == "__main__":
    main()
