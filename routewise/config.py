"""Reads optional settings from environment variables (or a local .env file).

Secrets such as API keys are NEVER written in the code. Put them in your
environment or in a `.env` file (see `.env.example`).
"""
from __future__ import annotations

import os
from dataclasses import dataclass

try:  # python-dotenv is optional; without it, only real environment variables are used.
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

DEFAULT_NOMINATIM_USER_AGENT = "RouteWise-WNY/0.1 (local MVP)"


@dataclass(frozen=True)
class Settings:
    ors_api_key: str = ""
    geocoder: str = "auto"  # auto | sample | openrouteservice | nominatim
    router: str = "auto"  # auto | straight_line | openrouteservice
    nominatim_user_agent: str = DEFAULT_NOMINATIM_USER_AGENT


def load_settings() -> Settings:
    return Settings(
        ors_api_key=os.getenv("ORS_API_KEY", "").strip(),
        geocoder=os.getenv("ROUTEWISE_GEOCODER", "auto").strip().lower() or "auto",
        router=os.getenv("ROUTEWISE_ROUTER", "auto").strip().lower() or "auto",
        nominatim_user_agent=os.getenv("NOMINATIM_USER_AGENT", "").strip()
        or DEFAULT_NOMINATIM_USER_AGENT,
    )
