"""Loads and checks config.toml (your private settings)."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path


class ConfigError(Exception):
    """Raised when config.toml is missing something important."""


@dataclass
class Profile:
    """One CV version plus the job-title words it is used for."""

    name: str
    cv: str
    keywords: list[str]
    paragraph: str

    def matches(self, title: str) -> bool:
        t = title.lower()
        return any(k.lower() in t for k in self.keywords)


@dataclass
class Config:
    name: str
    email: str
    phone: str
    postcodes: list[str]
    keywords: list[str]
    scan_all: bool = True
    max_pages: int = 20
    parallel: int = 6
    send_enabled: bool = False
    daily_limit: int = 10
    delay_min: int = 20
    delay_max: int = 40
    resend_after_days: int = 14
    max_per_address: int = 3
    template: str = "templates/application_de.txt"
    data_dir: str = "data"
    profiles: list[Profile] = field(default_factory=list)


def load_config(path: str | Path = "config.toml") -> Config:
    path = Path(path)
    if not path.exists():
        raise ConfigError(
            f"{path} not found. Copy config.example.toml to config.toml and fill in your details."
        )
    with open(path, "rb") as f:
        raw = tomllib.load(f)

    try:
        me = raw["me"]
        profiles = [
            Profile(name=p["name"], cv=p["cv"], keywords=list(p["keywords"]), paragraph=p["paragraph"])
            for p in raw.get("profiles", [])
        ]
        cfg = Config(
            name=me["name"],
            email=me["email"],
            phone=me.get("phone", ""),
            postcodes=list(raw["search"]["postcodes"]),
            keywords=list(raw["search"]["keywords"]),
            scan_all=raw["search"].get("scan_all", True),
            max_pages=raw["search"].get("max_pages", 20),
            parallel=raw["search"].get("parallel", 6),
            send_enabled=raw.get("send", {}).get("enabled", False),
            daily_limit=raw.get("send", {}).get("daily_limit", 10),
            delay_min=raw.get("send", {}).get("delay_min", 20),
            delay_max=raw.get("send", {}).get("delay_max", 40),
            resend_after_days=raw.get("send", {}).get("resend_after_days", 14),
            max_per_address=raw.get("send", {}).get("max_per_address", 3),
            template=raw.get("templates", {}).get("application", "templates/application_de.txt"),
            data_dir=raw.get("paths", {}).get("data_dir", "data"),
            profiles=profiles,
        )
    except KeyError as missing:
        raise ConfigError(f"config.toml is missing the setting {missing}") from None

    if not cfg.profiles:
        raise ConfigError("config.toml needs at least one [[profiles]] block.")
    if cfg.delay_min > cfg.delay_max:
        raise ConfigError("delay_min must not be bigger than delay_max.")
    return cfg
