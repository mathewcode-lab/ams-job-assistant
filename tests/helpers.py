"""Shared helpers for the tests (no pytest fixtures, so the tests stay simple)."""
from contextlib import contextmanager
from pathlib import Path

from ams_assistant.config import Config, Profile
from ams_assistant.models import Job

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = str(ROOT / "templates" / "application_de.txt")


def fake_pdf(path, size=20_000):
    """Writes a file that looks like a valid PDF (header, padding, %%EOF)."""
    Path(path).write_bytes(b"%PDF-1.6\n" + b"x" * size + b"\n%%EOF\n")
    return str(path)


def make_config(tmp, **overrides):
    profiles = [
        Profile("kitchen", fake_pdf(Path(tmp) / "kitchen.pdf"), ["abwasch", "küchenhilf"], "Ich arbeite sorgfältig in der Küche."),
        Profile("cleaning", fake_pdf(Path(tmp) / "cleaning.pdf"), ["reinig"], "Ich reinige gründlich."),
        Profile("delivery", fake_pdf(Path(tmp) / "delivery.pdf"), ["zusteller", "fahrer"], "Ich besitze den Führerschein B."),
        Profile("general", fake_pdf(Path(tmp) / "general.pdf"), ["helfer", "hilfskraft", "lager"], "Ich bin zuverlässig."),
    ]
    values = dict(name="Test Person", email="test@example.com", phone="+43 1 234", postcodes=["9500"],
                  keywords=["Zusteller"], template=TEMPLATE, data_dir=str(Path(tmp) / "data"), profiles=profiles)
    values.update(overrides)
    return Config(**values)


def make_job(title="Reinigungskraft (m/w/d)", text="", mailtos=None, links=None, order="12345", job_id="a" * 36):
    return Job(job_id=job_id, url=f"https://jobs.example/{job_id}", title=title, order_number=order,
               text=text, mailtos=mailtos or [], links=links or [])


@contextmanager
def raises(exc_type):
    """Tiny replacement for pytest.raises, so the tests also run without pytest."""
    try:
        yield
    except exc_type:
        return
    raise AssertionError(f"{exc_type.__name__} was not raised")
