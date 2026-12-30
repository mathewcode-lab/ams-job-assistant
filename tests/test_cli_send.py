"""Tests the sending path with a fake SMTP server (nothing is really sent)."""
import os
import tempfile
from unittest import mock

from ams_assistant import cli, emailer, storage
from helpers import make_config
from test_pipeline import _row, _save


class FakeSMTP:
    sent = []

    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def login(self, user, password):
        assert user == "test@example.com" and password == "secretcode"

    def send_message(self, msg):
        FakeSMTP.sent.append(msg["To"])


class Args:
    send = True


def test_send_logs_every_email_and_respects_daily_limit():
    FakeSMTP.sent = []
    cfg = make_config(tempfile.mkdtemp(), send_enabled=True, daily_limit=2, delay_min=0, delay_max=0)
    _save(cfg, [_row(i, "Reinigungskraft", f"p{i}@firma.at") for i in range(5)])
    with mock.patch.object(emailer.smtplib, "SMTP_SSL", FakeSMTP), \
         mock.patch.dict(os.environ, {emailer.PASSWORD_ENV: "secret code"}):
        assert cli.cmd_apply(cfg, Args()) == 0
    assert FakeSMTP.sent == ["p0@firma.at", "p1@firma.at"]
    log = storage.read_rows(storage.log_path(cfg.data_dir))
    assert [r["status"] for r in log] == ["SENT", "SENT"]

    # second run on the same day: the daily limit is used up, nothing more is sent
    FakeSMTP.sent = []
    with mock.patch.object(emailer.smtplib, "SMTP_SSL", FakeSMTP), \
         mock.patch.dict(os.environ, {emailer.PASSWORD_ENV: "secret code"}):
        cli.cmd_apply(cfg, Args())
    assert FakeSMTP.sent == []


def test_a_broken_cv_stops_everything_before_the_first_email():
    FakeSMTP.sent = []
    cfg = make_config(tempfile.mkdtemp(), send_enabled=True, daily_limit=5, delay_min=0, delay_max=0)
    _save(cfg, [_row(1, "Reinigungskraft", "a@firma.at")])
    open(cfg.profiles[3].cv, "wb").close()            # one CV (not even the used one) is empty
    with mock.patch.object(emailer.smtplib, "SMTP_SSL", FakeSMTP), \
         mock.patch.dict(os.environ, {emailer.PASSWORD_ENV: "secret code"}):
        assert cli.cmd_apply(cfg, Args()) == 1
    assert FakeSMTP.sent == []
