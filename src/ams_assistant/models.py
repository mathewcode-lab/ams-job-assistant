"""Small data classes shared by all modules."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Job:
    """One job ad as read from the portal."""

    job_id: str
    url: str
    title: str                 # first line of the title (without employer)
    order_number: str          # "Auftragsnummer", can be empty
    text: str                  # full visible text of the ad
    mailtos: list[str] = field(default_factory=list)
    links: list[tuple[str, str]] = field(default_factory=list)   # (href, link text)


@dataclass
class Decision:
    """What the assistant decided about one job."""

    status: str                # READY | ONLINE | NO_CONTACT | SKIP | IRRELEVANT
    reason: str = ""
    profile: str = ""          # name of the CV profile that fits the title
    email: str = ""
    license_hits: list[str] = field(default_factory=list)
    online_links: list[str] = field(default_factory=list)
