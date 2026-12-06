#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Icon pack "tzl": the SVG icons of https://icons.rayaz.org (AGPL-3.0-or-later), drawn in the theme's icon colour.

The widget normally draws its icons with the bundled Material Icons font. With  [appearance] icons = "tzl"  (or a theme
that asks for it) the pictures below are downloaded ONCE into ~/.cache/stats-widget/icons/ (one small SVG per icon and
colour) and shown from there, so the widget never waits for the network. If a download fails, the widget quietly keeps
using the Material font for that start.

    stats-widget icons        download the icons for the current theme now
"""
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from common import CACHE

BASE = "https://icons.rayaz.org"
SIZE = 64                                   # px the SVG is requested at (it is scaled to the widget anyway)

# fixed pictures of the weather strip -> TZL icon names
STATIC = {"pin": "map-pin", "sunrise": "sunrise", "sunset": "sunset", "humidity": "droplet", "rain": "umbrella"}
# weather condition -> (day, night)
WEATHER = {
    "clear": ("sun", "moon"), "partly-cloudy": ("cloud-sun", "cloud-moon"), "cloudy": ("cloud", "cloud"),
    "fog": ("cloud-fog", "cloud-fog"), "rain": ("cloud-rain", "cloud-rain"), "sleet": ("cloud-drizzle", "cloud-drizzle"),
    "snow": ("cloud-snow", "cloud-snow"), "storm": ("cloud-lightning", "cloud-lightning"),
    "unknown": ("help-circle", "help-circle"),
}
# wind arrow (the Material name weather.py uses, pointing where the wind blows to) -> TZL icon
WIND = {"south": "arrow-down", "south_west": "arrow-down-left", "west": "arrow-left", "north_west": "arrow-up-left",
        "north": "arrow-up", "north_east": "arrow-up-right", "east": "arrow-right", "south_east": "arrow-down-right"}


def needed():
    """Every icon name the widget can show."""
    names = set(STATIC.values()) | set(WIND.values())
    for day, night in WEATHER.values():
        names.update((day, night))
    return sorted(names)


def cache_dir():
    return CACHE / "icons"


def _plain(color):
    return str(color).lstrip("#").lower()


def path_for(name, color):
    return cache_dir() / f"{name}-{_plain(color)}.svg"


def url_for(name, color):
    return f"{BASE}/i/{name}.svg?size={SIZE}&color={_plain(color)}"


def file_if_present(name, color):
    """Absolute path of a cached icon, or "" (the layout then shows nothing, never a broken picture)."""
    p = path_for(name, color)
    return str(p) if p.is_file() else ""


def download(name, color, timeout=5):
    """Fetch one icon into the cache. True when the file is there afterwards."""
    dest = path_for(name, color)
    if dest.is_file():
        return True
    try:
        req = urllib.request.Request(url_for(name, color), headers={"User-Agent": "eww-stats-widget"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(200_000)
        if b"<svg" not in data[:2000]:
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(dest)
        return True
    except Exception:
        return False


def ensure(color, timeout=5):
    """Make sure every icon exists in this colour. -> (all_present, names_missing)."""
    todo = [n for n in needed() if not path_for(n, color).is_file()]
    if todo:
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda n: download(n, color, timeout), todo))
    missing = [n for n in needed() if not path_for(n, color).is_file()]
    return not missing, missing


def main(argv):
    import themes
    from common import load_config
    cfg = load_config()
    look = themes.resolve(cfg)
    color = themes.hex_of(look["colors"]["icon"]) or "#ffffff"
    ok, missing = ensure(color, timeout=10)
    if ok:
        print(f"icons.rayaz.org icons are cached for {color} ({len(needed())} icons) in {cache_dir()}")
        if look["icons"] != "tzl":
            print('To use them: set  icons = "tzl"  under [appearance] (or in stats-widget config -> Theme).')
        return 0
    print(f"{len(missing)} icon(s) could not be downloaded ({', '.join(missing[:6])}...). Check your network, "
          "or keep icons = \"material\".", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
