#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fonts for the themes, from https://fonts.rayaz.org (TZL Fonts: open licences, no tracking).

Alata and the Material icon font ship with the widget. Most themes use another family; this tool downloads them into
~/.local/share/fonts/stats-widget-themes and refreshes the font cache. Until a font is installed the widget simply
shows the bundled Alata, so nothing breaks.

    stats-widget fonts                 fonts of the current theme
    stats-widget fonts all             every font any theme can use
    stats-widget fonts "Metropolis" "Roboto Slab"
    stats-widget fonts list            what is installed and what is missing
"""
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://fonts.rayaz.org"
DEST = Path.home() / ".local" / "share" / "fonts" / "stats-widget-themes"   # kept apart from the bundled fonts, which an update replaces
WEIGHTS = "400;600;700"
PREFER = ("truetype", "opentype", "woff", "woff2")      # what fontconfig / Pango read most reliably
EXT = {"truetype": "ttf", "opentype": "otf", "woff": "woff", "woff2": "woff2"}


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "eww-stats-widget"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def css_url(family, weights=WEIGHTS):
    q = urllib.parse.quote_plus(family)
    spec = f"family={q}:wght@{weights}" if weights else f"family={q}"
    return f"{BASE}/css2?{spec}&display=swap&legacy=1"


def parse_css(css):
    """-> [(weight, italic, url, format)] one entry per @font-face, choosing the most readable format."""
    out = []
    for block in re.findall(r"@font-face\s*\{(.*?)\}", css, re.S):
        w = re.search(r"font-weight:\s*(\d+)", block)
        italic = "italic" in (re.search(r"font-style:\s*(\w+)", block) or [None, ""])[1]
        files = {fmt: url.strip("'\"") for url, fmt in re.findall(r"url\(([^)]+)\)\s*format\(\s*['\"]([^'\"]+)['\"]\s*\)", block)}
        for fmt in PREFER:
            if fmt in files:
                out.append((int(w.group(1)) if w else 400, italic, files[fmt], fmt))
                break
    return out


def list_files():
    """{file path: [family names]} for every font file fontconfig knows."""
    seen = {}
    if not shutil.which("fc-list"):
        return seen
    try:
        text = subprocess.run(["fc-list", "--format", "%{file}|%{family}\\n"], capture_output=True, text=True,
                              timeout=20).stdout
    except Exception:
        return seen
    for line in text.splitlines():
        path, _, fam = line.partition("|")
        seen[path] = [f.strip() for f in fam.split(",") if f.strip()]
    return seen


def installed_families():
    """Every family name fontconfig knows (set)."""
    names = set()
    for fams in list_files().values():
        names.update(fams)
    return names


def install_family(family, log=print):
    """Download one family. -> list of files written ([] = failed)."""
    css = None
    for weights in (WEIGHTS, ""):                      # a font with a single style may reject the weight list
        try:
            css = _get(css_url(family, weights)).decode("utf-8", "replace")
            if "@font-face" in css:
                break
        except Exception as exc:
            css = None
            err = getattr(exc, "reason", exc)
    if not css or "@font-face" not in css:
        log(f"  ✗ {family}: not available from fonts.rayaz.org ({err if css is None else 'no styles'})")
        return []
    DEST.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", family.lower()).strip("-")
    written = []
    for weight, italic, url, fmt in parse_css(css):
        dest = DEST / f"{slug}-{weight}{'-italic' if italic else ''}.{EXT[fmt]}"
        try:
            data = _get(url, timeout=60)
            tmp = dest.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(dest)
            written.append(dest)
        except Exception as exc:
            log(f"  ✗ {family} {weight}: {getattr(exc, 'reason', exc)}")
    return written


def install(families, log=print):
    """Download the given families and refresh fontconfig. -> (installed, failed)."""
    from themes import TZL_FONTS
    done, failed = [], []
    for fam in families:
        if fam not in TZL_FONTS:
            log(f"  - {fam}: not a TZL font (system font or bundled), skipped")
            continue
        log(f"  ↓ {fam} ...")
        files = install_family(fam, log)
        (done if files else failed).append(fam)
    if done and shutil.which("fc-cache"):
        subprocess.run(["fc-cache", "-f", str(DEST)], capture_output=True)
        # tell the user when fontconfig names a family differently from the TZL page
        known = installed_families()
        for fam in done:
            if fam not in known:
                log(f"  ! {fam} was downloaded but fontconfig lists it under another name - run `fc-list | grep -i "
                    f"{fam.split()[0]}` and put that name in config.toml under [appearance] font")
    return done, failed


def missing_for(families):
    """Which of these TZL families are not installed yet (bundled ones and system fonts never are 'missing')."""
    from themes import fonts_to_install
    want = fonts_to_install(families)
    if not want:
        return []
    known = installed_families()
    return [f for f in want if f not in known]


def auto(log=print):
    """Background job started by the widget: install the current theme's missing fonts, then restart the widget so
    it picks them up. Tries at most once every 30 minutes (offline machines are not hammered)."""
    import time

    import themes
    from common import CACHE, ROOT, load_config
    stamp = CACHE / "fonts-auto.stamp"
    try:
        if time.time() - stamp.stat().st_mtime < 1800:
            return 0
    except OSError:
        pass
    families = themes.resolve(load_config())["families"]
    missing = missing_for(families)
    if not missing:
        return 0
    CACHE.mkdir(parents=True, exist_ok=True)
    stamp.touch()
    done, _failed = install(missing, log=log)
    if done:
        stamp.unlink(missing_ok=True)
        exe = ROOT / "bin" / "stats-widget"
        if subprocess.run([str(exe), "status"], capture_output=True).returncode == 0:
            subprocess.run([str(exe), "restart"], capture_output=True)       # a running widget only sees new fonts after a restart
    return 0


def spawn_auto():
    """Start auto() detached, so starting the widget never waits for the network."""
    import os
    if os.environ.get("STATS_WIDGET_OFFLINE"):
        return
    subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--auto"], stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def main(argv):
    if argv[:1] == ["--auto"]:
        return auto(log=lambda *_: None)
    import themes
    from common import load_config
    look = themes.resolve(load_config())
    args = [a for a in argv if a]
    if args[:1] == ["list"]:
        known = installed_families()
        for fam in themes.TZL_FONTS:
            state = "bundled" if fam in themes.BUNDLED_FONTS else ("installed" if fam in known else "-")
            print(f"  {state:9} {fam}")
        return 0
    if args[:1] == ["all"]:
        families = [f for f in themes.TZL_FONTS if f not in themes.BUNDLED_FONTS]
        families = sorted({f for t in themes.THEMES.values() for f in (t["font"], t["title_font"]) if f in families})
    elif args:
        families = args
    else:
        families = look["families"]
    print(f"Fonts from {BASE} -> {DEST}")
    done, failed = install(families)
    if done:
        print("Installed: " + ", ".join(done) + "   (run `stats-widget reload` to see them)")
    if not done and not failed:
        print("Nothing to download: this theme only uses the bundled font or system fonts.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
