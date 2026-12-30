"""All rules that decide whether a job is suitable. Pure functions, easy to test.

The ads are in German, so the patterns are German.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

from .config import Profile
from .cv_picker import pick_profile
from .models import Decision, Job

# ---------- driving licence class B ----------
LICENSE_B_PATTERNS = {
    "Fuehrerschein B": r"f(ü|u)hrerschein\w*\s*(der\s+|gruppe\s+|klasse\s+)*\(?b\b",
    "Klasse B": r"\bklasse\s*b(e)?\b",
    "Class B": r"\bclass\s*b\b",
    "B-Schein": r"\bb[-\s]?(schein|f(ü|u)hrerschein)\b",
    "Lenkberechtigung": r"lenk(er)?berechtigung\w*\s*(der\s+|klasse\s+)*b\b",
    "PKW-Fuehrerschein": r"pkw[-\s]?f(ü|u)hrerschein",
}

# ---------- reasons to skip a job (matched against the full ad text) ----------
EXCLUDE_TEXT_RULES = [
    ("forklift", r"stapler"),
    ("crane", r"\bkran(?!k)|kranf(ü|u)hrer"),
    ("licence C/D", r"(f(ü|u)hrerschein|lenk(er)?berechtigung)\w*\s*(der\s+)?(klasse\s*|gruppe\s*)?\(?(c|ce|c1|d)\b"),
    ("training or degree", r"lehrabschluss|abgeschlossene\w*\s+(berufs)?ausbildung|\bmatura\b|studium|hochschul"),
    ("experience required", r"berufserfahrung[^.\n]{0,40}erforderlich|einschl(ä|a)gige\w*\s+berufserfahrung|mehrj(ä|a)hrige\w*\s+berufserfahrung"),
    ("high German level", r"deutsch\w*\s*(kenntnisse)?\s*(auf\s*)?(niveau\s*)?(b2|c1|c2)\b|sehr gute\w*\s+deutsch|verhandlungssicher|perfekte\w*\s+deutsch|deutsch\w*\s+auf\s+muttersprach"),
]

# ---------- reasons to skip a job (matched against the title) ----------
EXCLUDE_TITLE = re.compile(
    r"taxi|berufskraftfahrer|g(ü|u)terbef(ö|o)rderung|kleinbus|\blkw|bus\s*fahrer|"
    r"baggerfahrer|kranf(ü|u)hrer|staplerfahrer|chef|leiter|meister|lehre|lehrling|"
    r"praktik|\bkoch\b|k(ö|o)chin",
    re.I,
)

# ---------- "you need your own car" ----------
_CAR = re.compile(
    r"(eigen\w*|privat\w*)\s*(pkw|kfz|fahrzeug|auto)\b|"
    r"fahrzeug\s+(f(ü|u)r\s+die\s+anfahrt|zum\s+erreichen)|"
    r"(pkw|kfz)\s+zum\s+erreichen",
    re.I,
)
_CAR_OPTIONAL = re.compile(r"vorteil|w(ü|u)nschenswert|erw(ü|u)nscht|zur\s+verf(ü|u)gung", re.I)

# ---------- contact data ----------
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_BAD_EMAIL = re.compile(r"noreply|no-reply|datenschutz|support|webmaster", re.I)

# ---------- "apply on another website" ----------
_SKIP_HOSTS = re.compile(
    r"(^|\.)(ams\.at|facebook\.com|instagram\.com|twitter\.com|x\.com|youtube\.com|google\.com|apple\.com|linkedin\.com)$",
    re.I,
)
_APPLY_WORDS = re.compile(r"bewerb|apply|karriere|career|jobs?\b|formular|portal|recruit|stellen|online", re.I)
_ONLINE_TEXT = re.compile(
    r"online\s+bewerb|bewerb\w*\s+(bitte\s+|nur\s+)?(ausschlie(ß|ss)lich\s+)?(online|über|auf|unter)|"
    r"bewerbungsportal|karriereportal|bewerbungsformular|"
    r"auf\s+unserer\s+(homepage|website|webseite)\s+(bewerben|unter)",
    re.I,
)
_URL_IN_TEXT = re.compile(r"(?:https?://|www\.)[^\s)>\"',;]+", re.I)


def license_hits(text: str) -> list[str]:
    """Names of all 'licence B' wordings found in the ad."""
    return [name for name, pat in LICENSE_B_PATTERNS.items() if re.search(pat, text, re.I)]


def exclusion_reason(text: str) -> str:
    """First rule from EXCLUDE_TEXT_RULES that matches the ad text, or ''."""
    for name, pat in EXCLUDE_TEXT_RULES:
        if re.search(pat, text, re.I):
            return name
    return ""


def needs_own_car(text: str) -> bool:
    """True if the ad requires a private car. 'von Vorteil' (a plus) does not count."""
    for m in _CAR.finditer(text):
        window = text[max(0, m.start() - 50): m.end() + 70]
        if not _CAR_OPTIONAL.search(window):
            return True
    return False


def extract_email(text: str, mailtos: list[str]) -> str:
    """First usable contact address from mailto links and the visible text."""
    for candidate in [*mailtos, *_EMAIL.findall(text)]:
        candidate = candidate.strip()
        if "@" in candidate and not _BAD_EMAIL.search(candidate):
            return candidate
    return ""


def online_apply_info(text: str, links: list[tuple[str, str]]) -> tuple[bool, list[str]]:
    """Does the ad ask you to apply on another website? Returns (flag, up to 3 links)."""
    found: list[str] = []
    for href, label in links:
        host = (urlparse(href).hostname or "").lower()
        if host and not _SKIP_HOSTS.search(host) and (_APPLY_WORDS.search(label or "") or _APPLY_WORDS.search(href)):
            found.append(href)
    for url in _URL_IN_TEXT.findall(text):
        url = url.rstrip(".")
        if not url.lower().startswith("http"):
            url = "https://" + url
        host = (urlparse(url).hostname or "").lower()
        if host and "@" not in url and not _SKIP_HOSTS.search(host):
            found.append(url)
    found = list(dict.fromkeys(found))[:3]
    return (bool(found) or bool(_ONLINE_TEXT.search(text))), found


def evaluate_job(job: Job, profiles: list[Profile]) -> Decision:
    """Runs every rule on one job and returns the final decision."""
    hits = license_hits(job.text)
    profile = pick_profile(job.title, profiles)
    if profile is None:
        return Decision("IRRELEVANT", "title does not fit any profile", license_hits=hits)

    if EXCLUDE_TITLE.search(job.title):
        return Decision("SKIP", "title needs a permit or qualification", profile.name, license_hits=hits)
    reason = exclusion_reason(job.text)
    if reason:
        return Decision("SKIP", reason, profile.name, license_hits=hits)
    if needs_own_car(job.text):
        return Decision("SKIP", "own car needed", profile.name, license_hits=hits)

    email = extract_email(job.text, job.mailtos)
    online, links = online_apply_info(job.text, job.links)
    if email:
        return Decision("READY", "", profile.name, email, hits, links)
    if online:
        return Decision("ONLINE", "apply on the employer's website", profile.name, "", hits, links)
    return Decision("NO_CONTACT", "no contact address in the ad", profile.name, "", hits)
