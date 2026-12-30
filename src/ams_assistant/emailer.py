"""Builds application emails and (only if you allow it) sends them."""
from __future__ import annotations

import os
import random
import smtplib
import time
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from .config import Config, Profile

PASSWORD_ENV = "AMS_ASSISTANT_PASSWORD"   # Gmail "app password", never written into a file


class CvError(Exception):
    """The CV file is missing, empty or not a real PDF."""


def validate_pdf(path: str | Path) -> bytes:
    """Returns the file content, or raises CvError. This stops empty attachments."""
    try:
        data = Path(path).read_bytes()
    except OSError as err:
        raise CvError(f"CV not readable: {path} ({err})") from None
    if len(data) < 10_000 or not data.startswith(b"%PDF-") or b"%%EOF" not in data[-1024:]:
        raise CvError(f"CV is empty or damaged: {path}")
    return data


def address_blocked(history: dict[str, list[datetime]], address: str, *,
                    resend_after_days: int, max_per_address: int,
                    now: datetime | None = None) -> str:
    """Returns a reason if this address must not get another email now, else ''."""
    now = now or datetime.now()
    dates = history.get(address.lower(), [])
    if not dates:
        return ""
    if len(dates) >= max_per_address:
        return f"already emailed {len(dates)} times"
    days = (now - max(dates)).days
    if days < resend_after_days:
        return f"emailed {days} days ago (waiting {resend_after_days} days)"
    return ""


def render_body(cfg: Config, profile: Profile, job_title: str, order_number: str, repeat: bool) -> str:
    template = Path(cfg.template).read_text(encoding="utf-8")
    order_ref = f" (Auftragsnummer {order_number})" if order_number else ""
    repeat_line = ("Nachdem ich mich bereits zuvor beworben habe, sende ich Ihnen hiermit "
                   "meinen aktualisierten Lebenslauf.\n\n") if repeat else ""
    return template.format(
        job_title=job_title, order_ref=order_ref, paragraph=profile.paragraph,
        repeat_line=repeat_line, name=cfg.name, phone=cfg.phone, email=cfg.email,
    )


def build_message(cfg: Config, profile: Profile, job_title: str, order_number: str,
                  to_address: str, repeat: bool = False) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = f"{cfg.name} <{cfg.email}>"
    msg["To"] = to_address
    subject = f"Bewerbung als {job_title}"
    if order_number:
        subject += f" \u2013 Auftragsnummer {order_number}"
    msg["Subject"] = subject
    msg.set_content(render_body(cfg, profile, job_title, order_number, repeat))
    data = validate_pdf(profile.cv)
    msg.add_attachment(data, maintype="application", subtype="pdf",
                       filename=f"Lebenslauf_{cfg.name.replace(' ', '_')}.pdf")
    return msg


def send_messages(cfg: Config, messages: list[EmailMessage]):
    """Sends the messages one by one with a random pause. Yields each message after sending."""
    password = os.environ.get(PASSWORD_ENV, "").replace(" ", "")
    if not password:
        raise RuntimeError(f"Set the environment variable {PASSWORD_ENV} to your Gmail app password.")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(cfg.email, password)
        for number, msg in enumerate(messages):
            smtp.send_message(msg)
            yield msg
            if number < len(messages) - 1:
                time.sleep(random.randint(cfg.delay_min, cfg.delay_max))
