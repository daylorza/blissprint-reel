"""Pure-stdlib color token derivation for Blissprint Reel light & dark themes."""
from __future__ import annotations

import argparse
import colorsys
import json
import re

DEFAULT_ACCENT = "#0D99FF"
THEMES = ("light", "dark")

_HEX_RE = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_TOKEN_BLOCK_RE = re.compile(
    r"/\*\s*BLISSPRINT_TOKENS_START\s*\*/.*?/\*\s*BLISSPRINT_TOKENS_END\s*\*/",
    re.DOTALL,
)


def normalize_hex(accent_hex: str) -> str:
    """Validate and normalize a 3- or 6-digit hex color to uppercase #RRGGBB."""
    if not isinstance(accent_hex, str):
        raise ValueError(f"Accent color must be a string, got {type(accent_hex).__name__}")
    m = _HEX_RE.match(accent_hex.strip())
    if not m:
        raise ValueError(f"Invalid hex color: {accent_hex!r} (expected #RRGGBB or #RGB)")
    raw = m.group(1)
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    return f"#{raw.upper()}"


def hex_to_rgb(accent_hex: str) -> tuple[int, int, int]:
    """Convert normalized hex color to (R, G, B) integers in 0..255."""
    hx = normalize_hex(accent_hex)[1:]
    return int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)


def rgb_to_hex(r: int, g: int, b: int) -> str:
    """Convert (R, G, B) integers in 0..255 to uppercase #RRGGBB."""
    clamp = lambda v: max(0, min(255, int(round(v))))
    return f"#{clamp(r):02X}{clamp(g):02X}{clamp(b):02X}"


def _hsl_to_hex(h: float, s: float, l: float) -> str:
    r, g, b = colorsys.hls_to_rgb(h % 1.0, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
    return rgb_to_hex(r * 255.0, g * 255.0, b * 255.0)


def _blend_hex(fg_rgb: tuple[int, int, int], bg_rgb: tuple[int, int, int], alpha: float) -> str:
    return rgb_to_hex(
        fg_rgb[0] * alpha + bg_rgb[0] * (1.0 - alpha),
        fg_rgb[1] * alpha + bg_rgb[1] * (1.0 - alpha),
        fg_rgb[2] * alpha + bg_rgb[2] * (1.0 - alpha),
    )


def _relative_luminance(r: int, g: int, b: int) -> float:
    def lin(c: int) -> float:
        x = c / 255.0
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def derive_accent_tokens(accent_hex: str = DEFAULT_ACCENT, theme: str = "light") -> dict[str, str]:
    """Derive accent-family CSS custom properties from a single hex color."""
    if theme not in THEMES:
        raise ValueError(f"Unsupported theme {theme!r}; expected one of {THEMES}")

    accent = normalize_hex(accent_hex)
    r, g, b = hex_to_rgb(accent)
    h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)

    dark_l = max(0.18, min(0.43, l * 0.78 if l > 0.35 else l * 0.72))
    accent_dark = _hsl_to_hex(h, min(1.0, s * 1.03), dark_l)

    bright_l = min(0.84, max(0.68, l + 0.16))
    accent_bright = _hsl_to_hex(h, min(1.0, max(0.60, s * 0.96)), bright_l)

    if theme == "dark":
        # Blended deep accent tint over elevated dark charcoal (#151A23)
        accent_soft = _blend_hex((r, g, b), (21, 26, 35), 0.18)
        accent_glow = f"rgba({r}, {g}, {b}, 0.44)"
    else:
        # Soft pastel tint over crisp white (#FFFFFF)
        accent_soft = _blend_hex((r, g, b), (255, 255, 255), 0.11)
        accent_glow = f"rgba({r}, {g}, {b}, 0.34)"

    accent_on = "#0D0E12" if _relative_luminance(r, g, b) > 0.54 else "#FFFFFF"

    return {
        "--accent": accent,
        "--accent-rgb": f"{r}, {g}, {b}",
        "--accent-dark": accent_dark,
        "--accent-soft": accent_soft,
        "--accent-bright": accent_bright,
        "--accent-glow": accent_glow,
        "--accent-on": accent_on,
    }


def derive_tokens(accent_hex: str = DEFAULT_ACCENT, theme: str = "light") -> dict[str, str]:
    """Return full CSS custom property dictionary for the requested theme and accent."""
    if theme not in THEMES:
        raise ValueError(f"Unsupported theme {theme!r}; expected one of {THEMES}")

    accent_tokens = derive_accent_tokens(accent_hex, theme=theme)
    if theme == "dark":
        surface_tokens = {
            "--paper": "#0C1017",
            "--grid": "rgba(148, 163, 184, 0.075)",
            "--compass-primary": "rgba(148, 163, 184, 0.38)",
            "--compass-secondary": "rgba(148, 163, 184, 0.22)",
            "--compass-axis": "rgba(148, 163, 184, 0.16)",
            "--ink": "#F8FAFC",
            "--muted": "#94A3B8",
            "--card": "#151A23",
            "--card-border": "rgba(255, 255, 255, 0.09)",
            "--card-subtle": "#1B2230",
            "--card-subtle-border": "rgba(255, 255, 255, 0.10)",
            "--dark": "#0B0E14",
            "--dark-bar": "#161B26",
            "--mac-bar-bg": "#1A202C",
            "--mac-bar-border": "rgba(255, 255, 255, 0.08)",
            "--mac-title": "#94A3B8",
            "--handle-bg": "#0C1017",
            "--pip-bg-top": "#1D2330",
            "--pip-bg-bottom": "#141923",
            "--shadow-color": "rgba(0, 0, 0, 0.45)",
            "--shadow-strong": "rgba(0, 0, 0, 0.65)",
            "--scrim-bg": "rgba(8, 11, 17, 0.88)",
            "--badge-bg": "#0B0E14",
            "--badge-text": "#F8FAFC",
            "--pill-surface-text": accent_tokens["--accent-bright"],
        }
    else:
        surface_tokens = {
            "--paper": "#F5F5F5",
            "--grid": "rgba(15, 23, 42, 0.055)",
            "--compass-primary": "#94A3B8",
            "--compass-secondary": "#CBD5E1",
            "--compass-axis": "#E2E8F0",
            "--ink": "#0D0E12",
            "--muted": "#525866",
            "--card": "#FFFFFF",
            "--card-border": "rgba(15, 23, 42, 0.08)",
            "--card-subtle": "#F8FAFC",
            "--card-subtle-border": "#E2E8F0",
            "--dark": "#111318",
            "--dark-bar": "#1B1E26",
            "--mac-bar-bg": "#F3F4F6",
            "--mac-bar-border": "#E5E7EB",
            "--mac-title": "#6B7280",
            "--handle-bg": "#FFFFFF",
            "--pip-bg-top": "#E2E3E5",
            "--pip-bg-bottom": "#D2D4D7",
            "--shadow-color": "rgba(13, 14, 18, 0.12)",
            "--shadow-strong": "rgba(13, 14, 18, 0.24)",
            "--scrim-bg": "rgba(13, 14, 18, 0.80)",
            "--badge-bg": "#0D0E12",
            "--badge-text": "#FFFFFF",
            "--pill-surface-text": accent_tokens["--accent-dark"],
        }

    return {**surface_tokens, **accent_tokens}


def _render_var_lines(tokens: dict[str, str], indent: str = "  ") -> str:
    return "\n".join(f"{indent}{k}: {v};" for k, v in tokens.items())


def render_theme_css_block(accent_hex: str = DEFAULT_ACCENT, default_theme: str = "light") -> str:
    """Render both light and dark CSS variable blocks derived from a single accent hex."""
    light = derive_tokens(accent_hex, theme="light")
    dark = derive_tokens(accent_hex, theme="dark")
    root_tokens = dark if default_theme == "dark" else light

    return (
        "/* BLISSPRINT_TOKENS_START */\n"
        ":root {\n"
        f"{_render_var_lines(root_tokens)}\n"
        "}\n\n"
        '[data-theme="light"] {\n'
        f"{_render_var_lines(light)}\n"
        "}\n\n"
        '[data-theme="dark"] {\n'
        f"{_render_var_lines(dark)}\n"
        "}\n"
        "/* BLISSPRINT_TOKENS_END */"
    )


def apply_tokens_to_css(
    css_text: str,
    accent_hex: str = DEFAULT_ACCENT,
    theme: str = "light",
) -> str:
    """Replace the token marker block in window.css with freshly derived light/dark tokens."""
    block = render_theme_css_block(accent_hex=accent_hex, default_theme=theme)
    if _TOKEN_BLOCK_RE.search(css_text):
        return _TOKEN_BLOCK_RE.sub(lambda _: block, css_text, count=1)
    return block + "\n\n" + css_text


def format_inline_accent_style(accent_hex: str = DEFAULT_ACCENT) -> str:
    """Return an optional inline style attribute when accent differs from default."""
    norm = normalize_hex(accent_hex)
    if norm == DEFAULT_ACCENT:
        return ""
    r, g, b = hex_to_rgb(norm)
    return f'style="--accent: {norm}; --accent-rgb: {r}, {g}, {b};"'


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--accent", default=DEFAULT_ACCENT, help="Accent hex color (default: #0D99FF)")
    p.add_argument("--theme", choices=THEMES, default="light", help="Theme variant (default: light)")
    p.add_argument("--format", choices=("json", "css"), default="json", help="Output format")
    args = p.parse_args()

    if args.format == "css":
        print(render_theme_css_block(args.accent, default_theme=args.theme))
    else:
        print(json.dumps(derive_tokens(args.accent, theme=args.theme), indent=2))


if __name__ == "__main__":
    main()
