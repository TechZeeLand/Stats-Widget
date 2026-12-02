#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Turns config.toml into the files eww needs:
  window.yuck  where the window goes and how big it is
  theme.scss   background opacity and the scale factors
  eww.yuck     the layout, rendered from eww.yuck.in for the chosen size"""
import re
import sys


from common import (ANCHORS, DESIGN_H, DESIGN_W, LAYERS, MID_PARTS, ROOT, SECTIONS, column_needs, config_path,
                    design_height, disk_hidden, disk_limit, load_config, rnd, save_config, section_flags, widget_size,
                    _flag)

TOKEN = re.compile(r"\{\{(x|y|f|c)(?::(\d+))?(\d?)\}\}")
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


def render_sections(template, sections=None):
    """Keep only the parts of eww.yuck.in that are switched on.

    The template marks them with whole-line comments:
        ;;@if calendar and not weather   ...   ;;@else   ...   ;;@endif
    Names: server clock weather calendar pc, and mid (= any of clock/weather/calendar). Blocks can be nested.
    `@first:mid@` / `@first:pc@` become " first" on whichever column is the leftmost one that is shown (it
    must not draw the 5 px separator line next to the frame), and "" on the others."""
    flags = {k: True for k in SECTIONS} if sections is None else {k: bool(sections.get(k, True)) for k in SECTIONS}
    flags["mid"] = any(flags[k] for k in MID_PARTS)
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


def render_layout(template, width, height, design_h=DESIGN_H, sections=None):
    """Replace {{x:249}} {{y:50}} {{f:14}} (scaled numbers) and {{c1}} {{c2}} {{c3}} (column widths); drop the
    blocks that `sections` (see common.section_flags; None = everything) switches off."""
    template = render_sections(template, sections)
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
    (ROOT / "theme.scss").write_text(
        "// GENERATED by scripts/apply_config.py - edit config.toml instead.\n"
        f"$bg-opacity: {opacity};\n"
        f"$sx: {sx:.6f};\n$sy: {sy:.6f};\n$sf: {sf:.6f};\n"
        f"$border: {rnd(BORDER * sf)}px;\n", encoding="utf-8")

    template = (ROOT / "eww.yuck.in").read_text(encoding="utf-8")
    (ROOT / "eww.yuck").write_text(
        ";; GENERATED from eww.yuck.in by scripts/apply_config.py - edit eww.yuck.in, not this file.\n"
        + render_layout(template, width, height, design_h, sections), encoding="utf-8")


if __name__ == "__main__":
    apply()
