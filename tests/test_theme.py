"""The design tokens and the files generated from them stay in sync."""
import tomllib
from pathlib import Path

from routewise import theme

ROOT = Path(__file__).resolve().parent.parent


def test_config_toml_is_generated_from_tokens():
    on_disk = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    assert on_disk == theme.streamlit_config(), "Run `python -m routewise.theme` after editing routewise/theme.py"


def test_config_has_light_and_dark_themes_and_theme_menu():
    config = tomllib.loads(theme.streamlit_config())
    assert config["theme"]["light"]["primaryColor"] == theme.LIGHT.primary
    assert config["theme"]["dark"]["backgroundColor"] == theme.DARK.background
    assert config["theme"]["light"]["sidebar"]["backgroundColor"] == theme.LIGHT.surface
    # "minimal" hides the ⋮ menu, and with it Streamlit's System / Light / Dark choice.
    assert config["client"]["toolbarMode"] != "minimal"


def test_css_variables_cover_both_themes():
    css = theme.css_variables()
    assert f"--rw-primary:{theme.LIGHT.primary}" in css
    assert ':root[data-rw-theme="dark"]' in css and f"--rw-primary:{theme.DARK.primary}" in css


def test_stylesheet_survives_html_sanitizing():
    # st.html sanitizes with DOMPurify, which drops a <style> block containing "<" text.
    css = (ROOT / "routewise" / "ui" / "assets" / "app.css").read_text(encoding="utf-8")
    assert "<" not in css and "<" not in theme.css_variables()


def test_stylesheet_uses_tokens_not_hex_colors():
    css = (ROOT / "routewise" / "ui" / "assets" / "app.css").read_text(encoding="utf-8")
    hexes = [part for part in css.replace(";", " ").split() if part.startswith("#") and len(part) in (4, 7)]
    assert hexes in ([], ["#fff"]) or set(hexes) == {"#fff"}, hexes
