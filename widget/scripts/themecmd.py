#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""stats-widget theme                 list all themes (the current one is marked *)
stats-widget theme nord             switch to a theme (name or a unique start of it: "cat" is ambiguous, "nord" is not)
stats-widget theme next | prev      step through the list
stats-widget theme random           surprise me
stats-widget theme nord --no-fonts  do not try to download the theme's fonts"""
import difflib
import random
import sys

import themes
from apply_config import apply
from common import load_config, reload_widget, save_config


def find(word):
    """Theme key for what the user typed, or (None, [suggestions])."""
    w = word.strip().lower().replace(" ", "-").replace("_", "-")
    if w in themes.THEMES:
        return w, []
    starts = [k for k in themes.THEMES if k.startswith(w)]
    if len(starts) == 1:
        return starts[0], []
    by_name = [k for k, t in themes.THEMES.items() if t["name"].lower().replace(" ", "-") == w]
    if by_name:
        return by_name[0], []
    pool = starts or difflib.get_close_matches(w, list(themes.THEMES), n=4, cutoff=0.5)
    return None, pool


def listing(current):
    out = []
    for mode in ("dark", "light"):
        out.append(f"\n{mode.capitalize()} themes")
        for key, t in themes.THEMES.items():
            if t["mode"] != mode:
                continue
            fonts = t["font"] if not t["title_font"] else f"{t['title_font']} + {t['font']}"
            out.append(f" {'*' if key == current else ' '} {key:22} {t['name']:22} {fonts:30} {t['desc']}")
    return "\n".join(out)


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    cfg = load_config()
    current = themes.resolve(cfg)["key"]
    if not args or args[0] == "list":
        print(listing(current))
        print("\nSwitch with:  stats-widget theme <name>      (fonts: stats-widget fonts, icons: stats-widget icons)")
        return 0
    word = args[0].lower()
    keys = list(themes.THEMES)
    if word in ("next", "prev", "previous"):
        key = keys[(keys.index(current) + (1 if word == "next" else -1)) % len(keys)]
    elif word == "random":
        key = random.choice([k for k in keys if k != current])
    else:
        key, near = find(word)
        if key is None:
            print(f"stats-widget: no theme called '{word}'." + (f" Did you mean: {', '.join(near)}?" if near else
                  " Run `stats-widget theme` for the list."), file=sys.stderr)
            return 2
    cfg["appearance"]["theme"] = key
    save_config(cfg)
    look = themes.resolve(cfg)
    print(f"Theme: {look['name']} - {look['desc']}")
    if "--no-fonts" not in argv:
        try:
            import fonts
            missing = fonts.missing_for(look["families"])
            if missing:
                print("Fonts for this theme are not installed yet, downloading from fonts.rayaz.org ...")
                fonts.install(missing)
        except Exception as exc:                      # offline etc. - the bundled font is used meanwhile
            print(f"(could not fetch fonts: {exc})", file=sys.stderr)
    apply()
    reload_widget()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
