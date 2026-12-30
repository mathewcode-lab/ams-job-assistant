"""Chooses which CV profile fits a job title."""
from __future__ import annotations

from .config import Profile


def pick_profile(title: str, profiles: list[Profile]) -> Profile | None:
    """Returns the first profile whose keywords appear in the title, or None.

    The order of the profiles in config.toml is the priority order, so put the most
    specific profile first.
    """
    for profile in profiles:
        if profile.matches(title):
            return profile
    return None
