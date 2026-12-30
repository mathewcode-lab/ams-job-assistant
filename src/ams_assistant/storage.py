"""Reads and writes the small CSV files that hold the assistant's memory."""
from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

JOB_COLUMNS = [
    "job_id", "url", "title", "order_number", "status", "reason",
    "profile", "email", "license_hits", "online_links", "found_at",
]
LOG_COLUMNS = ["date", "status", "title", "order_number", "email", "profile", "url"]


def _path(data_dir: str | Path, name: str) -> Path:
    folder = Path(data_dir)
    folder.mkdir(parents=True, exist_ok=True)
    return folder / name


def read_rows(path: Path) -> list[dict]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def append_rows(path: Path, columns: list[str], rows: list[dict]) -> None:
    exists = path.exists() and path.stat().st_size > 0
    with open(path, "a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        if not exists:
            writer.writeheader()
        writer.writerows(rows)


def jobs_path(data_dir: str | Path) -> Path:
    return _path(data_dir, "jobs.csv")


def log_path(data_dir: str | Path) -> Path:
    return _path(data_dir, "applications.csv")


def known_job_ids(data_dir: str | Path) -> set[str]:
    """Ids of every job that was already evaluated (so it is not fetched twice)."""
    return {r["job_id"] for r in read_rows(jobs_path(data_dir))}


def send_history(data_dir: str | Path) -> dict[str, list[datetime]]:
    """{address: [dates of every application that was really sent]}."""
    history: dict[str, list[datetime]] = {}
    for row in read_rows(log_path(data_dir)):
        if row["status"] != "SENT":
            continue
        try:
            when = datetime.strptime(row["date"], "%Y-%m-%d %H:%M")
        except ValueError:
            when = datetime.now()
        history.setdefault(row["email"].lower(), []).append(when)
    return history
