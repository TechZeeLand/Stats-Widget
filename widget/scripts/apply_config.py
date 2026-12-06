#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Turns config.toml into the files eww needs:
  window.yuck  where the window goes and how big it is
  theme.scss   background opacity and the scale factors
  eww.yuck     the layout, rendered from eww.yuck.in for the chosen size"""
import re
import sys

import themes

from common import (ANCHORS, DESIGN_H, DESIGN_W, LAYERS, MID_PARTS, ROOT, SECTIONS, column_needs, config_path,
                    design_height, disk_hidden, disk_limit, load_config, rnd, save_config, section_flags, widget_size,
                    _flag)

TOKEN = re.compile(r"\{\{(x|y|f|c)(?::(\d+))?(\d?)\}\}")
ICON_TOKEN = re.compile(r"\{\{i:([a-z0-9_-]+)\}\}")          # {{i:sunrise}} -> path of that icon (icons = "tzl")
BORDER = 10                      # design px of the white frame around the widget
COLS = (249, 265, 261)           # design widths of the three columns (sum + 2 * BORDER = 795)


def factors(width, height, design_h=DESIGN_H):
    """Scale factors against the design size (795 x 475). design_h is 475 unless a column has extra rows
    (see common.design_height): then everything is squeezed a little so it still fits the window."""
    sx, sy = width / DESIGN_W, height / design_h
    return sx, sy, min(sx, sy)


IF_LINE = re.compile(r"^\s*;;@if\s+(.+?)\s*$")
ELSE_LINE = re.compile(r"^\s*;;@else\s*$")
END_LINE = re.compile(r"^\s*;;@endif\s*$")


def render_sections(template, sections=None, extras=None):
    """Keep only the parts of eww.yuck.in that are switched on.

    The template marks them with whole-line comments:
        ;;@if calendar and not weather   ...   ;;@else   ...   ;;@endif
    Names: server clock weather calendar pc, and mid (= any of clock/weather/calendar); icons_tzl is true when the
    "tzl" icon pack is in use (SVG pictures instead of the Material font). Blocks can be nested.
    `@first:mid@` / `@first:pc@` become " first" on whichever column is the leftmost one that is shown (it
    must not draw the 5 px separator line next to the frame), and "" on the others."""
    flags = {k: True for k in SECTIONS} if sections is None else {k: bool(sections.get(k, True)) for k in SECTIONS}
    flags["mid"] = any(flags[k] for k in MID_PARTS)
    flags["icons_tzl"] = False                                            # the Material icon font, unless asked otherwise
    flags.update({k: bool(v) for k, v in (extras or {}).items()})
    first = "server" if flags["server"] else "mid" if flags["mid"] else "pc"
    out, stack = [], []
    for n, line in enumerate(template.splitlines(), 1):
        m = IF_LINE.match(line)
        if m:
            stack.append(bool(eval(m.group(1), {"__builtins__": {}}, dict(flags))))   # our own template, not user input
        elif ELSE_LINE.match(line):
            if not stack:
                raise ValueError(f"eww.yuck.in line {n}: ;;@else without ;;@if")
            stack[-1] = not stack[-1]
        elif END_LINE.match(line):
            if not stack:
                raise ValueError(f"eww.yuck.in line {n}: ;;@endif without ;;@if")
            stack.pop()
        elif all(stack):
            out.append(line)
    if stack:
        raise ValueError("eww.yuck.in: ;;@if without ;;@endif")
    text = "\n".join(out) + "\n"
    for col in ("mid", "pc"):
        text = text.replace(f"@first:{col}@", " first" if first == col else "")
    return text


def render_layout(template, width, height, design_h=DESIGN_H, sections=None, extras=None, icon_files=None):
    """Replace {{x:249}} {{y:50}} {{f:14}} (scaled numbers) and {{c1}} {{c2}} {{c3}} (column widths); drop the
    blocks that `sections` (see common.section_flags; None = everything) switches off."""
    template = render_sections(template, sections, extras)
    sx, sy, sf = factors(width, height, design_h)
    border = rnd(BORDER * sf)
    c1, c2 = rnd(COLS[0] * sx), rnd(COLS[1] * sx)
    cols = {"1": c1, "2": c2, "3": width - 2 * border - c1 - c2}     # last column takes the rounding rest

    def one(m):
        kind, num, suffix = m.group(1), m.group(2), m.group(3)
        if kind == "c":
            return str(cols[suffix])
        return str(rnd(int(num) * {"x": sx, "y": sy, "f": sf}[kind]))

    # {{c1}}: the regex sees kind "c", no ":number", suffix "1"
    icon_files = icon_files or {}
    template = ICON_TOKEN.sub(lambda m: icon_files.get(m.group(1), ""), template)
    return TOKEN.sub(one, template)


def pc_facts(cfg):
    """What the PC column will contain on this machine -> (drive rows, has_battery, has_vram), read without
    waking anything up. The layout is sized from this, so it always has room for every drive."""
    import drives
    import pcstats
    return (drives.count(disk_hidden(cfg), disk_limit(cfg)), pcstats.has_battery(), pcstats.has_vram())


def window_size(cfg, facts=None):
    """(width, height) of the window that is really opened. [appearance] width/height is the size with every
    block switched on; columns that are off take their width away, and when the tallest column that is left
    is shorter than the full layout the window gets shorter too. Everything keeps its scale."""
    width, height = widget_size(cfg)
    facts = facts if facts is not None else pc_facts(cfg)
    design_h = design_height(cfg, *facts)
    sx, sy, sf = factors(width, height, design_h)
    border = rnd(BORDER * sf)
    c1, c2 = rnd(COLS[0] * sx), rnd(COLS[1] * sx)
    cols = {"server": c1, "mid": c2, "pc": width - 2 * border - c1 - c2}
    needs = column_needs(cfg, *facts)
    win_w = 2 * border + sum(cols[k] for k in needs)
    win_h = rnd(min(design_h, max(needs.values())) * sy)
    return win_w, win_h


def _var(name):
    return "$" + name.replace("_", "-")


def theme_scss(look, opacity, sx, sy, sf, border):
    """The variables eww.scss reads: scale factors, every theme colour, fonts, radii."""
    c = look["colors"]
    lines = [
        "// GENERATED by scripts/apply_config.py - edit config.toml instead.",
        f"// theme: {look['key']}  ({look['name']})",
        f"$bg-opacity: {opacity};",
        f"$sx: {sx:.6f};", f"$sy: {sy:.6f};", f"$sf: {sf:.6f};", f"$border: {border}px;",
        f"$bg: {themes.css_color(c['bg'], opacity * look['bg_alpha'])};",
    ]
    for key in themes.COLOR_KEYS:
        if key != "bg":
            lines.append(f"{_var(key)}: {themes.css_color(c[key])};")
    glow = (f"0 0 (round(7 * $sf) * 1px) {themes.css_color(look['glow'], 0.85)}" if look["glow"] else "none")
    lines += [
        f"$font: {look['font']};", f"$title-font: {look['title_font']};",
        f"$w-semi: {look['weight']};", f"$w-bold: {look['bold']};",
        f"$fs: {look['fs']};", f"$ts: {look['ts']};", f"$title-ls: {look['title_spacing']};",
        f"$bar-radius: {look['bar_radius']};", f"$frame-radius: {look['frame_radius']};",
        f"$track-radius: {look['track_radius']};", f"$bar-line: {look['bar_line']};",
        f"$glow: {glow};",
        f"$fill-flat: {'true' if themes.parse_color(c['fill']) == themes.parse_color(c['fill_end']) else 'false'};",
    ]
    return "\n".join(lines) + "\n"


def icon_plan(look):
    """-> (use tzl icons?, {name: file}). Falls back to the Material font when the SVGs cannot be fetched."""
    if look["icons"] != "tzl":
        return False, {}
    import icons
    color = themes.hex_of(look["colors"]["icon"]) or "#ffffff"
    ok, missing = icons.ensure(color)
    if not ok:
        print(f"stats-widget: {len(missing)} icon(s) of icons.rayaz.org could not be downloaded - using the "
              "bundled Material icons for now (run: stats-widget icons)", file=sys.stderr)
        return False, {}
    return True, {key: icons.file_if_present(name, color) for key, name in icons.STATIC.items()}


def font_hint(look):
    """If the theme's font is a TZL font that is not installed yet, fetch it in the background (Alata shows meanwhile)."""
    try:
        import fonts
        missing = fonts.missing_for(look["families"])
    except Exception:
        return
    if missing:
        print(f"stats-widget: downloading font(s) in the background: {', '.join(missing)} (the widget restarts by "
              "itself when they are ready; bundled font meanwhile)", file=sys.stderr)
        fonts.spawn_auto()


def apply():
    cfg = load_config()
    if not config_path().exists():
        save_config(cfg)                      # first run: write a commented default config

    lay = cfg.get("layout", {}) if isinstance(cfg.get("layout"), dict) else {}
    if not any(_flag(lay.get("show_" + k)) for k in SECTIONS):
        print("stats-widget: every [layout] block is switched off - nothing to show, so all of them stay on. "
              "To stop the widget use: stats-widget stop", file=sys.stderr)
    sections = section_flags(cfg)

    p = cfg["position"]
    anchor = p["anchor"] if p["anchor"] in ANCHORS else "top left"
    layer = p["layer"] if p["layer"] in LAYERS else "bottom"
    monitor = str(p["monitor"]).strip()
    monitor = monitor if monitor.lstrip("-").isdigit() else f'"{monitor}"'
    width, height = widget_size(cfg)              # size with every block on: the scale comes from this
    facts = pc_facts(cfg)
    design_h = design_height(cfg, *facts)
    win_w, win_h = window_size(cfg, facts)        # what is actually opened (smaller when blocks are off)

    (ROOT / "window.yuck").write_text(f""";; GENERATED by scripts/apply_config.py from config.toml - edit config.toml (or run `stats-widget config`), not this file.
(defwindow stats
  :monitor {monitor}
  :geometry (geometry :x "{int(p['x'])}px" :y "{int(p['y'])}px" :width "{win_w}px" :height "{win_h}px" :anchor "{anchor}")
  :stacking "{layer}"        ;; Wayland layer
  :exclusive false           ;; don't reserve screen space like a panel
  :focusable "none"          ;; never steal keyboard focus
  :namespace "stats-widget"
  :windowtype "desktop"      ;; X11 only
  :wm-ignore true            ;; X11 only
  (stats-widget))
""", encoding="utf-8")

    opacity = max(0, min(100, int(cfg["appearance"]["background_opacity"]))) / 100
    sx, sy, sf = factors(width, height, design_h)
    look = themes.resolve(cfg)
    (ROOT / "theme.scss").write_text(theme_scss(look, opacity, sx, sy, sf, rnd(BORDER * sf)), encoding="utf-8")
    font_hint(look)

    use_tzl, icon_files = icon_plan(look)
    template = (ROOT / "eww.yuck.in").read_text(encoding="utf-8")
    (ROOT / "eww.yuck").write_text(
        ";; GENERATED from eww.yuck.in by scripts/apply_config.py - edit eww.yuck.in, not this file.\n"
        + render_layout(template, width, height, design_h, sections, {"icons_tzl": use_tzl}, icon_files),
        encoding="utf-8")


if __name__ == "__main__":
    apply()
