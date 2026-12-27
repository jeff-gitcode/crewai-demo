"""SDLC project profile registry and selection."""

from __future__ import annotations

import os
import re
from pathlib import Path

from .base import CheckSpec, ProjectProfile
from .fastapi import FASTAPI_PROFILE, FastAPIProfile

DEFAULT_PROFILE_NAME = "fastapi"
_PROFILES: dict[str, ProjectProfile] = {DEFAULT_PROFILE_NAME: FASTAPI_PROFILE}


def register_profile(profile: ProjectProfile) -> None:
    """Register a profile instance under its ``name``."""
    _PROFILES[profile.name.strip().lower()] = profile


def available_profiles() -> tuple[str, ...]:
    return tuple(sorted(_PROFILES))


def get_profile(name: str | None = None) -> ProjectProfile:
    """Return a registered profile, defaulting to the FastAPI profile."""
    key = (name or DEFAULT_PROFILE_NAME).strip().lower()
    try:
        return _PROFILES[key]
    except KeyError:
        options = ", ".join(available_profiles())
        raise ValueError(f"unknown SDLC profile: {name!r}; available: {options}") from None


def _profile_from_toml(project_root: Path) -> str | None:
    path = project_root / ".sdlc.toml"
    if not path.is_file():
        return None
    match = re.search(r'^\s*profile\s*=\s*["\']([^"\']+)["\']', path.read_text(encoding="utf-8"), re.MULTILINE)
    return match.group(1).strip() if match else None


def resolve_profile(
    name: str | None = None,
    project_root: str | Path | None = None,
) -> ProjectProfile:
    """Resolve the profile from an explicit name, env var, .sdlc.toml, or default."""
    if name:
        return get_profile(name)
    env_name = os.getenv("SDLC_PROFILE", "").strip()
    if env_name:
        return get_profile(env_name)
    root = Path(project_root) if project_root is not None else Path.cwd()
    configured = _profile_from_toml(root)
    if configured:
        return get_profile(configured)
    return get_profile(DEFAULT_PROFILE_NAME)


__all__ = [
    "DEFAULT_PROFILE_NAME",
    "FASTAPI_PROFILE",
    "CheckSpec",
    "FastAPIProfile",
    "ProjectProfile",
    "available_profiles",
    "get_profile",
    "register_profile",
    "resolve_profile",
]
