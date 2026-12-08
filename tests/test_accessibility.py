"""Tests for the text size and contrast display preferences.

The preferences are applied in the browser (static/display.js sets data
attributes on <html>, static/styles.css reacts to them), so these tests check
what the server sends and what the stylesheet contains, including WCAG contrast
ratios for the color pairs the interface actually uses.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STYLES = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
DISPLAY_JS = (ROOT / "static" / "display.js").read_text(encoding="utf-8")

PAGES = [
    "/",
    "/patients",
    "/dashboard/1",
    "/appointments/1",
    "/tasks/1",
    "/messages/1",
    "/results/1",
    "/medications/1",
    "/privacy",
    "/login",
    "/dashboard/999999",  # renders the error page
]

TEXT_SIZE_VALUES = ["default", "large", "xlarge"]
CONTRAST_VALUES = ["standard", "high"]


# ---------------------------------------------------------------- helpers


def css_blocks(css):
    """Yield (selector, body) for each top-level rule, skipping @media nesting."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for match in re.finditer(r"(?m)^([^\s@}][^{]*)\{([^{}]*)\}", css):
        yield match.group(1).strip(), match.group(2)


def variables(selector):
    """Return the --custom-properties declared in the rule with this exact selector."""
    found = {}
    for sel, body in css_blocks(STYLES):
        if sel == selector:
            found.update(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", body))
    return {name: value.strip() for name, value in found.items()}


def luminance(color):
    color = color.lstrip("#")
    channels = [int(color[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(foreground, background):
    lighter, darker = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


STANDARD = variables(":root")
HIGH = variables(':root[data-contrast="high"]')

# (text color token, background token) for text the interface actually draws.
TEXT_PAIRS = [
    ("--text", "--bg"),
    ("--text", "--surface"),
    ("--text", "--badge-bg"),
    ("--muted", "--bg"),
    ("--muted", "--surface"),
    ("--muted", "--empty-bg"),
    ("--on-accent", "--pink"),
    ("--on-accent", "--pink-dark"),
    ("--pink", "--surface"),
    ("--pink", "--bg"),
    ("--pink-dark", "--surface"),
    ("--pink-dark", "--pink-soft"),
    ("--rose-ink", "--pink-soft"),
    ("--mint-ink", "--mint"),
    ("--butter-ink", "--butter"),
    ("--lavender-ink", "--lavender"),
    ("--sky-ink", "--sky"),
    ("--peach-ink", "--peach"),
    ("--danger", "--surface"),
    ("--danger-dark", "--danger-soft"),
]


# ------------------------------------------------------- server-rendered page


@pytest.mark.parametrize("path", PAGES)
def test_every_page_includes_the_display_controls(client, path):
    html = client.get(path).get_data(as_text=True)
    assert 'class="display-menu"' in html
    for value in TEXT_SIZE_VALUES:
        assert f'data-display-setting="textSize" data-display-value="{value}"' in html
    for value in CONTRAST_VALUES:
        assert f'data-display-setting="contrast" data-display-value="{value}"' in html


@pytest.mark.parametrize("path", PAGES)
def test_controls_are_real_buttons_with_pressed_state(client, path):
    html = client.get(path).get_data(as_text=True)
    buttons = re.findall(r"<button[^>]*data-display-setting[^>]*>", html)
    assert len(buttons) == len(TEXT_SIZE_VALUES) + len(CONTRAST_VALUES)
    for button in buttons:
        assert 'type="button"' in button  # must never submit a form
        assert "aria-pressed=" in button


def test_defaults_are_marked_pressed_in_the_html(client):
    html = client.get("/patients").get_data(as_text=True)
    assert re.search(r'data-display-value="default" aria-pressed="true"', html)
    assert re.search(r'data-display-value="standard" aria-pressed="true"', html)
    assert re.search(r'data-display-value="large" aria-pressed="false"', html)
    assert re.search(r'data-display-value="high" aria-pressed="false"', html)


def test_controls_start_hidden_until_javascript_reveals_them(client):
    html = client.get("/patients").get_data(as_text=True)
    assert re.search(r'<details class="display-menu" hidden>', html)


def test_display_script_loads_in_head_without_defer(client):
    html = client.get("/patients").get_data(as_text=True)
    head = html.split("</head>")[0]
    match = re.search(r"<script[^>]*display\.js[^>]*>", head)
    assert match, "display.js must load in <head> so saved settings apply before paint"
    assert "defer" not in match.group(0)


def test_static_assets_are_served(client):
    assert client.get("/static/display.js").status_code == 200
    assert client.get("/static/styles.css").status_code == 200


def test_logo_icon_follows_the_theme_color(client):
    html = client.get("/patients").get_data(as_text=True)
    assert 'fill="currentColor"' in html
    assert "#bf4466" not in html


# ------------------------------------------------------------------ stylesheet


def test_font_sizes_use_rem_so_text_size_scales_everything():
    assert not re.findall(r"font-size:\s*[\d.]+px", STYLES)


def test_root_font_size_is_a_percentage_not_pixels():
    root = next(body for sel, body in css_blocks(STYLES) if sel == ":root")
    assert re.search(r"font-size:\s*100%", root)


def test_text_size_selectors_scale_up_in_order():
    sizes = {}
    for sel, body in css_blocks(STYLES):
        match = re.fullmatch(r':root\[data-text-size="(\w+)"\]', sel)
        if match:
            sizes[match.group(1)] = float(re.search(r"font-size:\s*([\d.]+)%", body).group(1))
    assert sizes.keys() == {"large", "xlarge"}
    assert 100 < sizes["large"] < sizes["xlarge"]


def test_no_hardcoded_colors_outside_theme_blocks():
    """Colors must be variables, or a theme cannot change them."""
    outside = "\n".join(
        body for sel, body in css_blocks(STYLES) if not sel.startswith(":root")
    )
    # Also catch declarations inside @media blocks, which css_blocks skips.
    outside += "\n" + "\n".join(re.findall(r"@media[^{]*\{(.*?)\n\}", STYLES, flags=re.S))
    assert not re.findall(r"#[0-9a-fA-F]{3,8}\b", outside)
    assert not re.findall(r"rgba?\(", outside)


def test_templates_have_no_hardcoded_colors():
    for template in (ROOT / "templates").glob("*.html"):
        text = template.read_text(encoding="utf-8")
        assert not re.search(r'(fill|stroke|color)="#', text), template.name
        assert not re.search(r"style=\"[^\"]*#[0-9a-fA-F]{3,6}", text), template.name


def test_high_contrast_theme_defines_every_color_token():
    """A token missing from the high-contrast block would silently keep its pastel value."""
    assert STANDARD, "could not parse :root variables"
    assert HIGH, "could not parse the high-contrast variables"
    missing = set(STANDARD) - set(HIGH)
    assert not missing, f"high-contrast theme is missing: {sorted(missing)}"
    extra = set(HIGH) - set(STANDARD)
    assert not extra, f"high-contrast theme defines tokens that do not exist: {sorted(extra)}"


# -------------------------------------------------------------------- contrast


@pytest.mark.parametrize("foreground,background", TEXT_PAIRS)
def test_standard_theme_text_meets_wcag_aa(foreground, background):
    ratio = contrast(STANDARD[foreground], STANDARD[background])
    assert ratio >= 4.5, f"{foreground} on {background} is {ratio:.2f}:1 (needs 4.5:1)"


@pytest.mark.parametrize("foreground,background", TEXT_PAIRS)
def test_high_contrast_theme_text_meets_wcag_aaa(foreground, background):
    ratio = contrast(HIGH[foreground], HIGH[background])
    assert ratio >= 7.0, f"{foreground} on {background} is {ratio:.2f}:1 (needs 7:1)"


@pytest.mark.parametrize("theme", [STANDARD, HIGH], ids=["standard", "high"])
def test_focus_ring_is_visible_against_the_page(theme):
    assert contrast(theme["--focus"], theme["--surface"]) >= 3.0
    assert contrast(theme["--focus"], theme["--bg"]) >= 3.0


def test_high_contrast_borders_are_visible():
    assert contrast(HIGH["--border"], HIGH["--bg"]) >= 3.0
    assert contrast(HIGH["--border-strong"], HIGH["--bg"]) >= 3.0


# ------------------------------------------------- script / markup consistency


def test_script_choices_match_the_buttons_and_the_stylesheet():
    for value in TEXT_SIZE_VALUES + CONTRAST_VALUES:
        assert f'"{value}"' in DISPLAY_JS, f"display.js does not know about {value!r}"
    for value in ("large", "xlarge"):
        assert f':root[data-text-size="{value}"]' in {sel for sel, _ in css_blocks(STYLES)}
    assert ':root[data-contrast="high"]' in {sel for sel, _ in css_blocks(STYLES)}


def test_script_guards_against_blocked_storage():
    """localStorage can throw in private windows or with site data blocked."""
    assert re.search(r"try\s*\{[^}]*localStorage\.getItem", DISPLAY_JS, flags=re.S)
    assert re.search(r"try\s*\{[^}]*localStorage\.setItem", DISPLAY_JS, flags=re.S)
