import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from ams_assistant.emailer import CvError, address_blocked, build_message, validate_pdf
from helpers import fake_pdf, make_config, raises


def test_empty_or_damaged_cv_is_rejected():
    folder = Path(tempfile.mkdtemp())
    empty = folder / "empty.pdf"
    empty.write_bytes(b"")
    with raises(CvError):
        validate_pdf(empty)
    broken = folder / "broken.pdf"
    broken.write_bytes(b"not a pdf" * 5000)
    with raises(CvError):
        validate_pdf(broken)
    with raises(CvError):
        validate_pdf(folder / "missing.pdf")
    assert validate_pdf(fake_pdf(folder / "ok.pdf")).startswith(b"%PDF-")


def test_address_rules():
    now = datetime(2026, 11, 20)
    rules = dict(resend_after_days=14, max_per_address=3, now=now)
    history = {
        "recent@x.at": [now - timedelta(days=3)],
        "old@x.at": [now - timedelta(days=20)],
        "many@x.at": [now - timedelta(days=60)] * 3,
    }
    assert address_blocked(history, "new@x.at", **rules) == ""
    assert "days ago" in address_blocked(history, "recent@x.at", **rules)
    assert address_blocked(history, "old@x.at", **rules) == ""
    assert "3 times" in address_blocked(history, "many@x.at", **rules)
    assert address_blocked(history, "RECENT@x.at", **rules) != ""      # not case sensitive


def test_message_has_subject_text_and_full_cv():
    cfg = make_config(tempfile.mkdtemp())
    msg = build_message(cfg, cfg.profiles[1], "Reinigungskraft (m/w/d)", "17364455", "hr@firma.at")
    assert msg["Subject"] == "Bewerbung als Reinigungskraft (m/w/d) \u2013 Auftragsnummer 17364455"
    body = msg.get_body(preferencelist=("plain",)).get_content()
    assert "Ich reinige gründlich." in body
    assert "(Auftragsnummer 17364455)" in body
    assert "Nachdem ich mich bereits zuvor beworben habe" not in body
    attachments = list(msg.iter_attachments())
    assert len(attachments) == 1 and len(attachments[0].get_payload(decode=True)) > 10_000


def test_repeat_application_has_extra_line_and_no_order_number_is_ok():
    cfg = make_config(tempfile.mkdtemp())
    msg = build_message(cfg, cfg.profiles[0], "Abwascher/in", "", "hr@firma.at", repeat=True)
    assert msg["Subject"] == "Bewerbung als Abwascher/in"
    body = msg.get_body(preferencelist=("plain",)).get_content()
    assert "Nachdem ich mich bereits zuvor beworben habe" in body
    assert "Auftragsnummer" not in body


def test_message_is_not_built_with_a_broken_cv():
    folder = tempfile.mkdtemp()
    cfg = make_config(folder)
    Path(cfg.profiles[0].cv).write_bytes(b"")
    with raises(CvError):
        build_message(cfg, cfg.profiles[0], "Abwascher/in", "1", "hr@firma.at")
