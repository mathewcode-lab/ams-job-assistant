import tempfile
from datetime import datetime

from ams_assistant import storage
from ams_assistant.pipeline import prepare_applications, sent_today
from helpers import make_config


def _row(n, title, email, status="READY", profile="cleaning"):
    return {"job_id": f"id{n}", "url": f"https://jobs.example/{n}", "title": title, "order_number": str(n),
            "status": status, "reason": "", "profile": profile, "email": email,
            "license_hits": "", "online_links": "", "found_at": "2026-11-17 10:00"}


def _save(cfg, rows):
    storage.append_rows(storage.jobs_path(cfg.data_dir), storage.JOB_COLUMNS, rows)


def test_only_ready_jobs_are_prepared_and_each_address_once():
    cfg = make_config(tempfile.mkdtemp())
    _save(cfg, [
        _row(1, "Reinigungskraft", "a@firma.at"),
        _row(2, "Reinigungskraft", "a@firma.at"),            # same address: only one email
        _row(3, "Abwascher/in", "b@firma.at"),
        _row(4, "Reinigungskraft", "", status="NO_CONTACT"),  # no address: never prepared
        _row(5, "Bauingenieur", "c@firma.at"),                # no profile: never prepared
    ])
    batch = prepare_applications(cfg)
    assert [r["email"] for r, _, _ in batch] == ["a@firma.at", "b@firma.at"]


def test_limit_is_respected():
    cfg = make_config(tempfile.mkdtemp())
    _save(cfg, [_row(i, "Reinigungskraft", f"p{i}@firma.at") for i in range(10)])
    assert len(prepare_applications(cfg, limit=3)) == 3
    assert len(prepare_applications(cfg, limit=0)) == 0


def test_already_sent_jobs_and_recent_addresses_are_skipped():
    cfg = make_config(tempfile.mkdtemp())
    _save(cfg, [_row(1, "Reinigungskraft", "a@firma.at"), _row(2, "Abwascher/in", "b@firma.at"),
                _row(3, "Reinigungskraft", "c@firma.at")])
    now = datetime(2026, 11, 20, 9, 0)
    storage.append_rows(storage.log_path(cfg.data_dir), storage.LOG_COLUMNS, [
        {"date": "2026-11-19 09:00", "status": "SENT", "title": "x", "order_number": "1",
         "email": "a@firma.at", "profile": "cleaning", "url": "https://jobs.example/1"},    # same job + recent
        {"date": "2026-11-18 09:00", "status": "SENT", "title": "x", "order_number": "9",
         "email": "b@firma.at", "profile": "cleaning", "url": "https://jobs.example/other"},  # recent address
    ])
    batch = prepare_applications(cfg, now=now)
    assert [r["email"] for r, _, _ in batch] == ["c@firma.at"]


def test_repeat_flag_after_waiting_period():
    cfg = make_config(tempfile.mkdtemp())
    _save(cfg, [_row(1, "Reinigungskraft", "a@firma.at")])
    storage.append_rows(storage.log_path(cfg.data_dir), storage.LOG_COLUMNS, [
        {"date": "2026-10-01 09:00", "status": "SENT", "title": "x", "order_number": "9",
         "email": "a@firma.at", "profile": "cleaning", "url": "https://jobs.example/old"}])
    batch = prepare_applications(cfg, now=datetime(2026, 11, 20))
    assert len(batch) == 1 and batch[0][2] is True


def test_sent_today_counts_only_today():
    cfg = make_config(tempfile.mkdtemp())
    storage.append_rows(storage.log_path(cfg.data_dir), storage.LOG_COLUMNS, [
        {"date": "2026-11-20 08:00", "status": "SENT", "title": "x", "order_number": "1", "email": "a@x.at", "profile": "p", "url": "u1"},
        {"date": "2026-11-19 08:00", "status": "SENT", "title": "x", "order_number": "2", "email": "b@x.at", "profile": "p", "url": "u2"},
    ])
    assert sent_today(cfg, now=datetime(2026, 11, 20, 12, 0)) == 1
