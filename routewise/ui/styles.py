"""Loads RouteWise's stylesheet and theme bridge once per page run."""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from ..theme import css_variables

ASSETS = Path(__file__).resolve().parent / "assets"


def _stylesheet() -> str:
    # Read on every run (tiny file), so CSS edits show up without restarting the server.
    # Note: st.html sanitizes with DOMPurify, which drops a <style> block containing "<" text.
    return "<style>" + css_variables() + (ASSETS / "app.css").read_text(encoding="utf-8") + "</style>"


def _bridge_script() -> str:
    return "<script>" + (ASSETS / "theme_bridge.js").read_text(encoding="utf-8") + "</script>"


def apply_styles() -> None:
    """Call once at the top of every run (app.py does this for all pages)."""
    with st.container(key="rw_assets"):  # hidden by CSS; takes no space
        st.html(_stylesheet())
        # Our own fixed script (no user input): see assets/theme_bridge.js for what it does.
        st.html(_bridge_script(), unsafe_allow_javascript=True)


def hide_on_narrow_screens(key: str) -> None:
    """Below 640px, hide the container with this key (used by the Stops / Map switch)."""
    with st.container(key=f"rw_style_{key}"):  # hidden by CSS; takes no space
        st.html(f"<style>@media (max-width: 640px) {{ .st-key-{key} {{ display: none; }} }}</style>")
