# SPDX-License-Identifier: AGPL-3.0-or-later
"""Themes for the Stats Widget: palettes, fonts, shapes. Pure data + small helpers, no GTK.

A theme is a dict (see BASE for every key). `resolve(cfg)` merges the chosen theme with the user's own
overrides from config.toml ([appearance] font / title_font / font_scale / icons and the [colors] section) and
returns everything apply_config.py writes into theme.scss.

Colours are "#rgb" / "#rrggbb" / "#rrggbbaa". Palettes of well-known editor themes are re-drawn here from their
public colour tables (Nord, Dracula, Solarized, Gruvbox, Catppuccin, Tokyo Night, Rose Pine, One Dark, ...).
"""
import re

# ───────────────────────── fonts ─────────────────────────
# Fonts that ship with the widget (widget/fonts) - always there.
BUNDLED_FONTS = ("Alata", "Material Icons Outlined")
# Fonts of https://fonts.rayaz.org (TZL Fonts, open licences). `stats-widget fonts` downloads the ones a theme needs.
TZL_FONTS = (
    "Aileron", "Alata", "Amiri", "Caladea", "Cardiff", "Coolvetica", "Ethnocentric", "Expressway", "Good Times",
    "Luckiest Guy", "Metropolis", "Montserrat", "Noto Naskh Arabic", "Noto Sans Bengali", "Open Sans", "Pricedown",
    "Roboto", "Roboto Slab", "Source Sans Pro", "SutonnyMJ", "SutonnyOMJ", "TeX Gyre Adventor",
    "UnifrakturMaguntia", "Young Serif",
)
# Average text width of a font relative to Alata (the font the layout was drawn with). Wider fonts get a
# smaller size so the rows still fit their column. `font_scale` in config.toml adjusts this by hand.
FONT_WIDTH = {
    "Alata": 1.00, "Aileron": 0.98, "Amiri": 1.00, "Caladea": 1.00, "Cardiff": 0.96, "Coolvetica": 0.96,
    "Ethnocentric": 0.62, "Expressway": 0.96, "Good Times": 0.62, "Luckiest Guy": 0.90, "Metropolis": 0.93,
    "Montserrat": 0.90, "Open Sans": 0.96, "Pricedown": 0.92, "Roboto": 1.00, "Roboto Slab": 0.93,
    "Source Sans Pro": 1.04, "TeX Gyre Adventor": 0.90, "UnifrakturMaguntia": 0.95, "Young Serif": 0.94,
    "DejaVu Sans Mono": 0.82, "monospace": 0.82,
}
SYSTEM_FONTS = ("DejaVu Sans Mono", "monospace", "sans-serif", "serif", "system-ui")   # never downloaded
FALLBACK = "Alata"        # the bundled font every stack ends with before the generic family

# ───────────────────────── colour helpers ─────────────────────────
HEX = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


def parse_color(text):
    """'#rgb' | '#rrggbb' | '#rrggbbaa' | 'transparent' -> (r, g, b, a) with a in 0..1, or None if not a colour."""
    t = str(text).strip()
    if t.lower() == "transparent":
        return (0, 0, 0, 0.0)
    m = HEX.match(t)
    if not m:
        return None
    h = m.group(1)
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
    return (r, g, b, a)


def css_color(text, alpha_mul=1.0):
    """CSS rgba() for a theme colour; alpha_mul scales its opacity (used for the background slider)."""
    r, g, b, a = parse_color(text) or (0, 0, 0, 1.0)
    return f"rgba({r}, {g}, {b}, {round(a * alpha_mul, 3)})"


def hex_of(text):
    """'#rrggbb' without alpha (icons are fetched with a plain colour), or None."""
    c = parse_color(text)
    return None if c is None else "#%02x%02x%02x" % c[:3]


def _lin(v):
    v /= 255
    return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4


def luminance(text):
    r, g, b, _a = parse_color(text) or (0, 0, 0, 1.0)
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def flatten(color, backdrop):
    """A colour with transparency drawn over a backdrop -> the opaque colour you would see (glass themes)."""
    r, g, b, a = parse_color(color) or (0, 0, 0, 1.0)
    br, bg_, bb, _ = parse_color(backdrop) or (0, 0, 0, 1.0)
    return "#%02x%02x%02x" % tuple(round(x * a + y * (1 - a)) for x, y in ((r, br), (g, bg_), (b, bb)))


def contrast(a, b, backdrop=None):
    """WCAG contrast ratio between two colours (1 = identical, 21 = black on white)."""
    if backdrop is not None:
        b = flatten(b, backdrop)
        a = flatten(a, b)
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# ───────────────────────── the theme model ─────────────────────────
COLOR_KEYS = (
    "bg",          # window background
    "frame",       # outer frame
    "sep",         # lines between the three columns and between clock / weather / calendar
    "bar",         # title bars (Server Stats, PC Stats, section bars, weekday row, seconds tab)
    "on_bar",      # text and icons on those bars
    "fg",          # main text
    "dim",         # secondary text (date under the clock, weather phrase)
    "grey",        # days of the previous / next month, offline values
    "weekend",     # weekend days in the calendar, "bad" status, bars over 90 %
    "weekend_bar", # weekend names on the weekday bar
    "ok", "warn",  # healthy / warning status text
    "track",       # empty part of a usage bar
    "fill",        # usage bar
    "fill_end",    # usage bar, far end (same as fill = flat colour)
    "hot",         # usage bar at 90 % and more
    "today",       # box around today in the calendar
    "icon",        # icons (weather, pin, strip)
)

BASE = {
    "name": "", "desc": "", "mode": "dark",
    "font": "Alata", "title_font": "", "weight": 600, "bold": 700,     # title_font "" = same as font
    "title_scale": 1.0,                  # size of titles / clock relative to the body text (wide display fonts < 1)
    "title_spacing": 0,                  # extra letter spacing of titles, px at design size
    "bar_radius": 0, "frame_radius": 0, "track_radius": 3,
    "bar_line": 0,                       # > 0: bars get a line of this width (design px) at the bottom, in the `on_bar` colour
    "glow": "",                          # colour of a soft glow around titles / clock ("" = none)
    "icons": "material",                 # default icon pack: material (bundled) | tzl (icons.rayaz.org)
    "bg_alpha": 1.0,                     # extra transparency of the background (glass looks); the slider multiplies it
}


def _t(name, desc, mode, c, **kw):
    """Build a theme. c = the colours that differ from the defaults derived below."""
    t = dict(BASE, name=name, desc=desc, mode=mode)
    t.update(kw)
    fg, bg = c["fg"], c["bg"]
    col = {
        "frame": fg, "sep": fg, "bar": fg, "on_bar": bg, "dim": None, "grey": None,
        "weekend": "#ff3b30", "weekend_bar": None, "ok": "#34d17a", "warn": "#ffb000",
        "track": None, "fill": None, "fill_end": None, "hot": None, "today": None, "icon": None,
    }
    col.update(c)
    col["weekend_bar"] = col["weekend_bar"] or col["weekend"]
    col["fill"] = col["fill"] or col["bar"]
    col["fill_end"] = col["fill_end"] or col["fill"]
    col["hot"] = col["hot"] or col["weekend"]
    col["today"] = col["today"] or col["fg"]
    col["icon"] = col["icon"] or col["fg"]
    # derived greys: a mix of text and background, so it works on dark and light themes alike
    col["dim"] = col["dim"] or mix(fg, bg, 0.58)
    col["grey"] = col["grey"] or mix(fg, bg, 0.62)
    col["track"] = col["track"] or mix(fg, bg, 0.16)
    t["colors"] = col
    return t


def mix(a, b, amount):
    """Colour a blended with b: amount = share of a (0..1). Alpha of the result is 1."""
    ca, cb = parse_color(a) or (0, 0, 0, 1), parse_color(b) or (0, 0, 0, 1)
    rgb = [round(x * amount + y * (1 - amount)) for x, y in zip(ca[:3], cb[:3])]
    return "#%02x%02x%02x" % tuple(rgb)


# ───────────────────────── the themes ─────────────────────────
# Order = order in the settings window. The first one is the original look and the default.
THEMES = {}


def add(key, *args, **kw):
    THEMES[key] = _t(*args, **kw)


# --- the original and its close relatives --------------------------------------------------------
add("classic", "Classic", "The original: black with white bars.", "dark",
    dict(bg="#000000", fg="#ffffff", weekend="#ff0000", ok="#00ff00", grey="#aaaaaa", dim="#8c8c8c",
         track="#2e2e2e", hot="#ff0000"))
add("classic-light", "Classic Light", "The original, inverted: white with black bars.", "light",
    dict(bg="#ffffff", fg="#000000", weekend="#d60000", weekend_bar="#ff6b6b", ok="#0a7d2c", warn="#a86400",
         grey="#777777", dim="#5c5c5c", track="#dcdcdc", hot="#d60000"))
add("outline", "Outline", "No filled bars: thin lines on black, everything in white.", "dark",
    dict(bg="#000000", fg="#ffffff", bar="#000000", on_bar="#ffffff", sep="#5a5a5a", frame="#5a5a5a",
         weekend="#ff4d4d", ok="#4dff88", fill="#ffffff", track="#262626"),
    bar_line=2, track_radius=0)
add("ink", "Ink on Paper", "Warm paper, black ink, serif headings.", "light",
    dict(bg="#f4ecd8", fg="#2b2118", bar="#2b2118", on_bar="#f4ecd8", sep="#2b2118", frame="#2b2118",
         weekend="#b3261e", weekend_bar="#ff9a8f", ok="#2f6b2f", warn="#9a5b00", fill="#2b2118",
         dim="#6b5a48", grey="#9a8b76", track="#dccfb4"),
    font="Source Sans Pro", title_font="Young Serif", weight=600, bold=700, title_scale=0.96, track_radius=1)

# --- dark editor palettes ----------------------------------------------------------------------
add("midnight", "Midnight", "Deep navy with a cyan accent.", "dark",
    dict(bg="#0b1220", fg="#e6edf7", bar="#22d3ee", on_bar="#04202a", sep="#1f2d47", frame="#22d3ee",
         weekend="#ff6b81", weekend_bar="#7a0f26", ok="#4ade80", warn="#fbbf24", track="#18243b",
         fill="#22d3ee", fill_end="#60a5fa", dim="#8ea1c0", grey="#5f7191", today="#22d3ee", icon="#22d3ee"),
    font="Metropolis", bar_radius=6, frame_radius=14, track_radius=3)
add("nord", "Nord", "Cool arctic blues and greys.", "dark",
    dict(bg="#2e3440", fg="#eceff4", bar="#88c0d0", on_bar="#2e3440", sep="#434c5e", frame="#88c0d0",
         weekend="#bf616a", weekend_bar="#8b2d38", ok="#a3be8c", warn="#ebcb8b", track="#3b4252",
         fill="#88c0d0", fill_end="#81a1c1", dim="#a8b2c4", grey="#6b7690", today="#88c0d0", icon="#88c0d0"),
    font="Roboto", bar_radius=4, frame_radius=12)
add("dracula", "Dracula", "Purple and pink on charcoal.", "dark",
    dict(bg="#282a36", fg="#f8f8f2", bar="#bd93f9", on_bar="#282a36", sep="#44475a", frame="#bd93f9",
         weekend="#ff5555", weekend_bar="#7a1f24", ok="#50fa7b", warn="#f1fa8c", track="#3b3d4f",
         fill="#bd93f9", fill_end="#ff79c6", dim="#a9acc6", grey="#6c7194", today="#ff79c6", icon="#8be9fd"),
    font="Open Sans", bar_radius=6, frame_radius=12)
add("solarized-dark", "Solarized Dark", "Ethan Schoonover's classic, dark side.", "dark",
    dict(bg="#002b36", fg="#eee8d5", bar="#268bd2", on_bar="#00212b", sep="#073642", frame="#268bd2",
         weekend="#dc322f", weekend_bar="#fdf6e3", ok="#859900", warn="#b58900", track="#073642",
         fill="#2aa198", fill_end="#268bd2", dim="#93a1a1", grey="#657b83", today="#2aa198", icon="#2aa198"),
    font="Source Sans Pro", bar_radius=2)
add("gruvbox", "Gruvbox Dark", "Warm retro browns and oranges.", "dark",
    dict(bg="#282828", fg="#ebdbb2", bar="#d79921", on_bar="#282828", sep="#504945", frame="#d79921",
         weekend="#fb4934", weekend_bar="#7c1b13", ok="#b8bb26", warn="#fe8019", track="#3c3836",
         fill="#d79921", fill_end="#fe8019", dim="#a89984", grey="#7c6f64", today="#fabd2f", icon="#fabd2f"),
    font="Roboto Slab", weight=600, bar_radius=0, track_radius=0)
add("catppuccin-mocha", "Catppuccin Mocha", "Soft pastel on a dark mocha base.", "dark",
    dict(bg="#1e1e2e", fg="#cdd6f4", bar="#cba6f7", on_bar="#1e1e2e", sep="#313244", frame="#cba6f7",
         weekend="#f38ba8", weekend_bar="#6b1a33", ok="#a6e3a1", warn="#f9e2af", track="#313244",
         fill="#cba6f7", fill_end="#f5c2e7", dim="#a6adc8", grey="#6c7086", today="#f5c2e7", icon="#89b4fa"),
    font="Montserrat", bar_radius=10, frame_radius=16, track_radius=4)
add("catppuccin-macchiato", "Catppuccin Macchiato", "The slightly lighter Catppuccin, in blue.", "dark",
    dict(bg="#24273a", fg="#cad3f5", bar="#8aadf4", on_bar="#24273a", sep="#363a4f", frame="#8aadf4",
         weekend="#ed8796", weekend_bar="#6b1f2c", ok="#a6da95", warn="#eed49f", track="#363a4f",
         fill="#8aadf4", fill_end="#91d7e3", dim="#a5adcb", grey="#6e738d", today="#91d7e3", icon="#8aadf4"),
    font="Montserrat", bar_radius=10, frame_radius=16, track_radius=4)
add("tokyo-night", "Tokyo Night", "Neon city after dark.", "dark",
    dict(bg="#1a1b26", fg="#c0caf5", bar="#7aa2f7", on_bar="#1a1b26", sep="#2f334d", frame="#7aa2f7",
         weekend="#f7768e", weekend_bar="#6b1c2b", ok="#9ece6a", warn="#e0af68", track="#292e42",
         fill="#7aa2f7", fill_end="#bb9af7", dim="#8b94c4", grey="#565f89", today="#bb9af7", icon="#7dcfff"),
    font="Open Sans", bar_radius=5, frame_radius=10)
add("rose-pine", "Rosé Pine", "All natural pine, faux fur and a bit of soho vibes.", "dark",
    dict(bg="#191724", fg="#e0def4", bar="#ebbcba", on_bar="#191724", sep="#26233a", frame="#ebbcba",
         weekend="#eb6f92", weekend_bar="#6e1a33", ok="#9ccfd8", warn="#f6c177", track="#26233a",
         fill="#c4a7e7", fill_end="#ebbcba", dim="#9e99bd", grey="#6e6a86", today="#ebbcba", icon="#c4a7e7"),
    font="Metropolis", bar_radius=12, frame_radius=16, track_radius=4)
add("one-dark", "One Dark", "Atom's evergreen dark theme.", "dark",
    dict(bg="#282c34", fg="#abb2bf", bar="#61afef", on_bar="#1b1e24", sep="#3b4048", frame="#61afef",
         weekend="#e06c75", weekend_bar="#7a2830", ok="#98c379", warn="#e5c07b", track="#3a3f4b",
         fill="#61afef", fill_end="#c678dd", dim="#8d95a3", grey="#5c6370", today="#c678dd", icon="#56b6c2"),
    font="Roboto", bar_radius=3, frame_radius=8)
add("monokai", "Monokai", "High-contrast classic: lime, orange and pink.", "dark",
    dict(bg="#272822", fg="#f8f8f2", bar="#a6e22e", on_bar="#272822", sep="#49483e", frame="#a6e22e",
         weekend="#f92672", weekend_bar="#6e0f30", ok="#a6e22e", warn="#e6db74", track="#3e3d32",
         fill="#a6e22e", fill_end="#e6db74", dim="#a6a68f", grey="#75715e", today="#fd971f", icon="#66d9ef"),
    font="Source Sans Pro", bar_radius=0, track_radius=0)
add("everforest", "Everforest", "Green forest tones, easy on the eyes.", "dark",
    dict(bg="#2d353b", fg="#d3c6aa", bar="#a7c080", on_bar="#2d353b", sep="#3d484d", frame="#a7c080",
         weekend="#e67e80", weekend_bar="#7a2f31", ok="#a7c080", warn="#dbbc7f", track="#3d484d",
         fill="#a7c080", fill_end="#83c092", dim="#9da9a0", grey="#7a8478", today="#dbbc7f", icon="#83c092"),
    font="Aileron", bar_radius=8, frame_radius=12)
add("kanagawa", "Kanagawa", "Colours of Hokusai's Great Wave.", "dark",
    dict(bg="#1f1f28", fg="#dcd7ba", bar="#7e9cd8", on_bar="#1f1f28", sep="#363646", frame="#7e9cd8",
         weekend="#e82424", weekend_bar="#7a1111", ok="#98bb6c", warn="#e6c384", track="#2a2a37",
         fill="#7e9cd8", fill_end="#957fb8", dim="#a09f8c", grey="#727169", today="#ffa066", icon="#7fb4ca"),
    font="Caladea", weight=600, bar_radius=3, frame_radius=6, title_font="Young Serif", title_scale=0.94)
add("github-dark", "GitHub Dark", "Familiar, calm and readable.", "dark",
    dict(bg="#0d1117", fg="#e6edf3", bar="#1f6f30", on_bar="#ffffff", sep="#30363d", frame="#30363d",
         weekend="#ff7b72", weekend_bar="#ffa198", ok="#3fb950", warn="#d29922", track="#21262d",
         fill="#2f81f7", fill_end="#2f81f7", dim="#8b949e", grey="#6e7681", today="#2f81f7", icon="#8b949e"),
    font="Open Sans", bar_radius=6, frame_radius=8)
add("material-ocean", "Material Ocean", "Deep sea blue with candy accents.", "dark",
    dict(bg="#0f111a", fg="#eeffff", bar="#82aaff", on_bar="#0f111a", sep="#1f2233", frame="#82aaff",
         weekend="#ff5370", weekend_bar="#701629", ok="#c3e88d", warn="#ffcb6b", track="#1a1c2a",
         fill="#82aaff", fill_end="#c792ea", dim="#8f93a2", grey="#546e7a", today="#c792ea", icon="#89ddff"),
    font="Roboto", bar_radius=4, frame_radius=10)
add("ayu-mirage", "Ayu Mirage", "Dusky blue-grey with golden highlights.", "dark",
    dict(bg="#1f2430", fg="#cccac2", bar="#ffcc66", on_bar="#1f2430", sep="#33415e", frame="#ffcc66",
         weekend="#f28779", weekend_bar="#7a2b22", ok="#d5ff80", warn="#ffa759", track="#2a3040",
         fill="#73d0ff", fill_end="#ffcc66", dim="#9a9890", grey="#707a8c", today="#ffcc66", icon="#73d0ff"),
    font="Source Sans Pro", bar_radius=5, frame_radius=8)

# --- light palettes ------------------------------------------------------------------------------
add("solarized-light", "Solarized Light", "Ethan Schoonover's classic, light side.", "light",
    dict(bg="#fdf6e3", fg="#073642", bar="#2075b3", on_bar="#fdf6e3", sep="#93a1a1", frame="#2075b3",
         weekend="#c62926", weekend_bar="#fdf6e3", ok="#5d7000", warn="#946c00", track="#eee8d5",
         fill="#2aa198", fill_end="#268bd2", dim="#586e75", grey="#93a1a1", today="#2aa198", icon="#1f7a73"),
    font="Source Sans Pro", bar_radius=2)
add("catppuccin-latte", "Catppuccin Latte", "The light Catppuccin: creamy pastel.", "light",
    dict(bg="#eff1f5", fg="#4c4f69", bar="#8839ef", on_bar="#eff1f5", sep="#ccd0da", frame="#8839ef",
         weekend="#d20f39", weekend_bar="#ffc9d3", ok="#2f7a1f", warn="#9a5c00", track="#ccd0da",
         fill="#8839ef", fill_end="#ea76cb", dim="#6c6f85", grey="#9ca0b0", today="#ea76cb", icon="#1e66f5"),
    font="Montserrat", bar_radius=10, frame_radius=16, track_radius=4)
add("rose-pine-dawn", "Rosé Pine Dawn", "The light Rosé Pine: warm and gentle.", "light",
    dict(bg="#faf4ed", fg="#575279", bar="#d7827e", on_bar="#2a2340", sep="#dfdad9", frame="#d7827e",
         weekend="#b4637a", weekend_bar="#6e1a33", ok="#2f6f7a", warn="#8e5c00", track="#e7ded3",
         fill="#907aa9", fill_end="#d7827e", dim="#6e6a86", grey="#9893a5", today="#d7827e", icon="#907aa9"),
    font="Metropolis", bar_radius=12, frame_radius=16, track_radius=4)
add("github-light", "GitHub Light", "Clean white with a blue accent.", "light",
    dict(bg="#ffffff", fg="#1f2328", bar="#0969da", on_bar="#ffffff", sep="#d0d7de", frame="#d0d7de",
         weekend="#cf222e", weekend_bar="#ffd8d3", ok="#1a7f37", warn="#8a5a00", track="#e6eaef",
         fill="#0969da", fill_end="#0969da", dim="#59636e", grey="#8c959f", today="#0969da", icon="#59636e"),
    font="Open Sans", bar_radius=6, frame_radius=8)
add("sakura", "Sakura", "Pale cherry-blossom pink with plum text.", "light",
    dict(bg="#fff1f5", fg="#4a2540", bar="#c4305a", on_bar="#fff1f5", sep="#f2c4d2", frame="#c4305a",
         weekend="#c01f4a", weekend_bar="#ffe3ea", ok="#2f7d4f", warn="#9a5b00", track="#f6d9e2",
         fill="#e0607e", fill_end="#f59ab1", dim="#7d5470", grey="#b78ca3", today="#e0607e", icon="#e0607e"),
    font="Coolvetica", bar_radius=14, frame_radius=18, track_radius=5)

# --- terminal / retro ---------------------------------------------------------------------------
add("terminal", "Terminal Green", "Green phosphor on black, monospace.", "dark",
    dict(bg="#050805", fg="#33ff66", bar="#050805", on_bar="#33ff66", sep="#1d8f3a", frame="#1d8f3a",
         weekend="#ff5f56", weekend_bar="#ff5f56", ok="#33ff66", warn="#ffd23f", track="#0f2a16",
         fill="#33ff66", dim="#1fb44a", grey="#16793a", today="#33ff66"),
    font="DejaVu Sans Mono", weight=400, bold=700, bar_line=2, track_radius=0,
    glow="#33ff66")
add("amber-crt", "Amber CRT", "Old-school amber monitor, monospace.", "dark",
    dict(bg="#120a00", fg="#ffb000", bar="#120a00", on_bar="#ffb000", sep="#8a5d00", frame="#8a5d00",
         weekend="#ff6a3d", weekend_bar="#ff6a3d", ok="#ffd34d", warn="#ff8c00", track="#2b1a00",
         fill="#ffb000", dim="#c98a00", grey="#8a5d00", today="#ffb000"),
    font="DejaVu Sans Mono", weight=400, bold=700, bar_line=2, track_radius=0,
    glow="#ffb000")
add("blueprint", "Blueprint", "White technical lines on drawing-board blue.", "dark",
    dict(bg="#0b3d91", fg="#e8f1ff", bar="#0b3d91", on_bar="#e8f1ff", sep="#7aa7ec", frame="#e8f1ff",
         weekend="#ffd166", weekend_bar="#ffd166", ok="#9be7a5", warn="#ffd166", track="#1c55b5",
         fill="#e8f1ff", dim="#b5cdf5", grey="#7aa7ec", today="#ffd166", icon="#e8f1ff"),
    font="Expressway", bar_line=2, track_radius=0)
add("retro-70s", "Retro 70s", "Brown, orange and mustard with a geometric face.", "dark",
    dict(bg="#2b1a10", fg="#f6e3c4", bar="#e8871e", on_bar="#2b1a10", sep="#6b3e1f", frame="#e8871e",
         weekend="#ff5a36", weekend_bar="#5a1a00", ok="#b5c740", warn="#ffc233", track="#412716",
         fill="#e8871e", fill_end="#ffc233", dim="#c9ad8a", grey="#8c6a4a", today="#ffc233", icon="#ffc233"),
    font="TeX Gyre Adventor", weight=700, bold=700, bar_radius=18, frame_radius=18, track_radius=5)

# --- bold designs ------------------------------------------------------------------------------
add("neon-night", "Neon Night", "Cyan and magenta glow on near-black.", "dark",
    dict(bg="#07050f", fg="#e8e6ff", bar="#07050f", on_bar="#00f0ff", sep="#ff2bd6", frame="#ff2bd6",
         weekend="#ff4d6d", weekend_bar="#ff4d6d", ok="#39ff88", warn="#ffe600", track="#1a1030",
         fill="#00f0ff", fill_end="#ff2bd6", dim="#9a8fd0", grey="#5e5490", today="#00f0ff", icon="#00f0ff"),
    font="Expressway", title_font="Good Times", title_scale=0.70, title_spacing=1, bar_line=2,
    track_radius=0, glow="#00f0ff", icons="tzl")
add("vice-city", "Vice City", "Pink and turquoise sunset with a poster headline face.", "dark",
    dict(bg="#1b0f3a", fg="#fff0fa", bar="#ff4fa8", on_bar="#1b0f3a", sep="#27e6d4", frame="#ff4fa8",
         weekend="#ffd23f", weekend_bar="#2a0040", ok="#27e6d4", warn="#ffd23f", track="#33206b",
         fill="#27e6d4", fill_end="#ff4fa8", dim="#c9a8e8", grey="#7a62b0", today="#27e6d4", icon="#27e6d4"),
    font="Open Sans", title_font="Pricedown", weight=600, bold=400, title_scale=1.05, bar_radius=4, frame_radius=6)
add("cyber-grid", "Cyber Grid", "Sci-fi yellow and teal with a wide display face.", "dark",
    dict(bg="#0a0e14", fg="#d7e3f0", bar="#fcee0a", on_bar="#0a0e14", sep="#fcee0a", frame="#fcee0a",
         weekend="#ff3860", weekend_bar="#a10029", ok="#2bffd1", warn="#ffb000", track="#18212d",
         fill="#fcee0a", fill_end="#2bffd1", dim="#8aa0b8", grey="#52657a", today="#2bffd1", icon="#2bffd1"),
    font="Expressway", title_font="Ethnocentric", weight=400, bold=400, title_scale=0.58, bar_radius=0, track_radius=0)
add("comic-pop", "Comic Pop", "Chunky headlines on bright yellow.", "light",
    dict(bg="#fff6c9", fg="#1a1a1a", bar="#d62a1a", on_bar="#fff6c9", sep="#1a1a1a", frame="#1a1a1a",
         weekend="#d3001c", weekend_bar="#fff6c9", ok="#157a2a", warn="#9a5b00", track="#f0e08a",
         fill="#ff3d2e", fill_end="#ff8a00", dim="#5e5a3a", grey="#a59a5a", today="#ff3d2e", icon="#1a1a1a"),
    font="Open Sans", title_font="Luckiest Guy", weight=600, bold=400, title_scale=0.95, bar_radius=10,
    frame_radius=10, track_radius=5)
add("gothic", "Gothic", "Blackletter headings on a candle-lit dark red.", "dark",
    dict(bg="#140a0c", fg="#ecdcc8", bar="#7a1620", on_bar="#f4e6cf", sep="#7a1620", frame="#7a1620",
         weekend="#ff5a4d", weekend_bar="#ffb3a8", ok="#9ec27a", warn="#e0b050", track="#2a1417",
         fill="#b3202e", fill_end="#e0b050", dim="#b09c88", grey="#76615a", today="#e0b050", icon="#e0b050"),
    font="Amiri", title_font="UnifrakturMaguntia", weight=400, bold=700, title_scale=1.05, bar_radius=2)
add("glass", "Glass", "See-through dark panels with soft round bars.", "dark",
    dict(bg="#0e1116", fg="#ffffff", bar="#ffffff26", on_bar="#ffffff", sep="#ffffff2e", frame="#ffffff40",
         weekend="#ff7a7a", weekend_bar="#ff9d9d", ok="#6df2a0", warn="#ffcb5c", track="#ffffff26",
         fill="#ffffff", fill_end="#cfe3ff", dim="#c8ccd4", grey="#8a909c", today="#ffffff", icon="#ffffff"),
    font="Montserrat", bar_radius=12, frame_radius=20, track_radius=4, bg_alpha=0.62, weight=500, bold=600)
add("frosted", "Frosted", "Light, airy frosted glass with dark text.", "light",
    dict(bg="#f5f8ff", fg="#10203a", bar="#10203a1f", on_bar="#10203a", sep="#10203a29", frame="#10203a33",
         weekend="#c4122f", weekend_bar="#c4122f", ok="#0f7a3b", warn="#8a5a00", track="#10203a1f",
         fill="#2f6fed", fill_end="#6aa5ff", dim="#46587a", grey="#8795b0", today="#2f6fed", icon="#2f6fed"),
    font="Montserrat", bar_radius=12, frame_radius=20, track_radius=4, bg_alpha=0.78, weight=500, bold=600)
add("mono-slate", "Mono Slate", "Calm grey on grey. Nothing shouts.", "dark",
    dict(bg="#1c1e21", fg="#d9dce0", bar="#3a3e44", on_bar="#f2f4f7", sep="#34373c", frame="#34373c",
         weekend="#ff8a80", weekend_bar="#ffb4ac", ok="#8fd19e", warn="#e5c07b", track="#2b2e33",
         fill="#9aa3ad", fill_end="#9aa3ad", dim="#9097a0", grey="#656b74", today="#d9dce0", icon="#9aa3ad"),
    font="Roboto", bar_radius=4, frame_radius=8)
add("forest-light", "Meadow", "Fresh greens on a light, sunny base.", "light",
    dict(bg="#f3f8ee", fg="#1d3a26", bar="#257a43", on_bar="#f3f8ee", sep="#b9d6bf", frame="#257a43",
         weekend="#c0392b", weekend_bar="#ffdcd6", ok="#1d7a3a", warn="#946000", track="#dbe9d7",
         fill="#2f8f4e", fill_end="#7bc47f", dim="#4d6d58", grey="#8fb09a", today="#2f8f4e", icon="#2f8f4e"),
    font="Aileron", bar_radius=8, frame_radius=14, track_radius=4)

DEFAULT_THEME = "classic"
ICON_PACKS = ("material", "tzl")


def theme_names():
    return list(THEMES)


def get(key):
    """A theme by key; an unknown key gives the default (a typo in config.toml must never break the widget)."""
    return THEMES.get(str(key).strip().lower(), THEMES[DEFAULT_THEME])


def family_list(family):
    """'Metropolis' -> '"Metropolis", "Alata", sans-serif'  (the stack: chosen font, bundled fallback, generic)."""
    fam = str(family).strip().strip('"\'')
    names = [fam] if fam else []
    if FALLBACK not in names:
        names.append(FALLBACK)
    stack = ", ".join('"%s"' % n for n in names)
    generic = "monospace" if "mono" in fam.lower() else "sans-serif"
    return f"{stack}, {generic}"


def _num(value, default, lo, hi):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, v))


def resolve(cfg):
    """The final look: the theme chosen in [appearance] theme, plus the user's overrides.
    -> dict with 'colors' (key -> css colour string), 'fonts' (families needed), 'icons', scales ..."""
    a = cfg.get("appearance", {}) if isinstance(cfg.get("appearance"), dict) else {}
    th = get(a.get("theme", DEFAULT_THEME))
    colors = dict(th["colors"])
    custom = cfg.get("colors", {}) if isinstance(cfg.get("colors"), dict) else {}
    for key, value in custom.items():
        if key in colors and parse_color(value) is not None:
            colors[key] = str(value).strip()
    body = str(a.get("font") or "").strip() or th["font"]
    title = str(a.get("title_font") or "").strip() or th["title_font"] or body
    pack = str(a.get("icons") or "").strip().lower()
    if pack not in ICON_PACKS:
        pack = th["icons"]
    user_scale = _num(a.get("font_scale", 100), 100.0, 50.0, 200.0) / 100
    fs = FONT_WIDTH.get(body, 1.0) * user_scale
    # titles: the theme's own scale for its display font; a title font the user picked is sized by its width table
    ts = (th["title_scale"] if title == th["title_font"] else FONT_WIDTH.get(title, 1.0)) * user_scale
    if not th["title_font"] and title == body:
        ts = fs
    return {
        "key": next((k for k, v in THEMES.items() if v is th), DEFAULT_THEME),
        "name": th["name"], "desc": th["desc"], "mode": th["mode"],
        "colors": colors, "bg_alpha": th["bg_alpha"],
        "font": family_list(body), "title_font": family_list(title),
        "families": [f for f in dict.fromkeys((body, title)) if f],
        "weight": int(th["weight"]), "bold": int(th["bold"]),
        "fs": round(fs, 4), "ts": round(ts, 4), "title_spacing": float(th["title_spacing"]),
        "bar_radius": int(th["bar_radius"]), "frame_radius": int(th["frame_radius"]),
        "track_radius": int(th["track_radius"]),
        "bar_line": int(th["bar_line"]),
        "glow": th["glow"], "icons": pack,
    }


def fonts_to_install(families):
    """Families of this look that are neither bundled nor a system font = what `stats-widget fonts` downloads."""
    return [f for f in families if f in TZL_FONTS and f not in BUNDLED_FONTS]
