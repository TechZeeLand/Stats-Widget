# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests - run:  python3 -m unittest discover -s tests -v"""
import copy
import os
import sys
import tempfile
import unittest
import unittest.mock
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "widget" / "scripts"))
import common  # noqa: E402


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["STATS_WIDGET_CONFIG"] = str(Path(self.tmp.name) / "config.toml")
        self.saved_toml = common.tomllib

    def tearDown(self):
        common.tomllib = self.saved_toml
        self.tmp.cleanup()

    def test_defaults_when_missing(self):
        self.assertEqual(common.load_config(), common.DEFAULTS)

    def test_failover_defaults_are_the_agreed_addresses(self):
        urls = common.DEFAULTS["server"]["urls"]
        self.assertEqual(urls, ["http://192.168.0.123:8099/stats.php", "http://rayaz.netbird.cloud:8099/stats.php"])

    def test_roundtrip_both_parsers(self):
        cfg = copy.deepcopy(common.DEFAULTS)
        cfg["weather"]["display_name"] = 'Sylhet "City"'
        cfg["position"].update(x=321, y=12, anchor="bottom right", monitor="DP-1")
        cfg["server"]["urls"] = ["http://a/x.php", "http://b/y.php", "http://c/z.php"]
        cfg["general"]["use_24h"] = True
        common.save_config(cfg)
        with_tomllib = common.load_config()
        common.tomllib = None                 # force the built-in fallback parser (old Python)
        fallback = common.load_config()
        self.assertEqual(with_tomllib, fallback)
        self.assertEqual(fallback["weather"]["display_name"], 'Sylhet "City"')
        self.assertEqual(fallback["position"]["monitor"], "DP-1")
        self.assertEqual(len(fallback["server"]["urls"]), 3)

    def test_broken_file_falls_back(self):
        common.config_path().write_text("this is [not valid", encoding="utf-8")
        self.assertEqual(common.load_config(), common.DEFAULTS)

    def test_apply_config_writes_window_and_theme(self):
        import apply_config
        cfg = copy.deepcopy(common.DEFAULTS)
        cfg["position"].update(x=5, y=6, anchor="top right", monitor=1, layer="bg")
        cfg["appearance"]["background_opacity"] = 50
        common.save_config(cfg)
        apply_config.apply()
        window = (common.ROOT / "window.yuck").read_text()
        self.assertIn(':x "5px" :y "6px"', window)
        self.assertIn(':anchor "top right"', window)
        self.assertIn(":monitor 1", window)
        self.assertIn(":stacking \"bg\"", window)
        self.assertIn("$bg-opacity: 0.5;", (common.ROOT / "theme.scss").read_text())
        common.save_config(common.DEFAULTS)   # restore generated files to defaults
        apply_config.apply()


class FormatTests(unittest.TestCase):
    def test_size_pair(self):
        self.assertEqual(common.size_pair(120, 500), "120 / 500 GB")
        self.assertEqual(common.size_pair(2.14, 10.9), "2.1 / 10.9 GB")
        self.assertEqual(common.size_pair(6840, 10900), "6.7 / 10.6 TB")
        self.assertEqual(common.size_pair(900, 1862), "0.88 / 1.82 TB")        # same precision on both sides

    def test_duration(self):
        self.assertEqual(common.duration(59), "0m")
        self.assertEqual(common.duration(3 * 3600 + 120), "3h 2m")
        self.assertEqual(common.duration(14 * 86400 + 6 * 3600 + 56 * 60), "14d 6h 56m")

    def test_fmt(self):
        self.assertEqual(common.fmt(12.0), "12")
        self.assertEqual(common.fmt(12.35, 1), "12.3" if f"{12.35:.1f}" == "12.3" else "12.4")


SCFG = {"labels": [], "system_label": "System", "storage_paths": [], "storage_labels": ["RAID"],
        "show_storage": True, "net_interfaces": [], "system_path": ""}


class ServerLogicTests(unittest.TestCase):
    def setUp(self):
        import server
        self.server = server

    def test_raid_status(self):
        s = self.server.raid_status
        ok = {"ok": True, "arrays": [{"name": "md0", "level": "raid5", "devices": 4, "working": 4, "health": "ok"}]}
        self.assertEqual(s(ok, True), ("raid5 · 4/4 disks · healthy", "ok"))
        bad = {"ok": True, "arrays": [{"name": "md0", "level": "raid5", "devices": 4, "working": 3, "health": "degraded"}]}
        text, cls = s(bad, True)
        self.assertEqual(cls, "bad")
        self.assertIn("degraded", text)
        rebuilding = {"ok": True, "arrays": [{"name": "md0", "level": "raid5", "devices": 4, "working": 3,
                                              "health": "degraded", "progress": 12.6}]}
        self.assertIn("rebuilding 12.6%", s(rebuilding, True)[0])
        self.assertEqual(s({"ok": False, "error": "x", "arrays": []}, False), ("Not reachable", "bad"))
        self.assertEqual(s({"ok": True, "arrays": []}, True), ("Online", "ok"))

    def test_old_v2_payload_still_works(self):
        old = {"cpu": 10, "temp": 40, "ram_u": 4, "ram_t": 16, "ram_p": 25, "raid_u": 100, "raid_t": 1000,
               "raid_p": 10, "ssd_u": 1, "ssd_t": 2, "ssd_p": 50, "net_rx": "1", "net_tx": "1"}
        out = self.server.build(old, "Home", "h", (1.0, 2.0), SCFG)
        self.assertEqual([r["val"] for r in out["storage"]], ["100 / 1000 GB"])
        self.assertEqual(out["storage"][0]["name"], "RAID:")          # the migrated v0.3 label
        self.assertEqual(out["down"], "1.00 Mbps")
        self.assertEqual(out["clock"], "N/A")                          # old server: no cpu_mhz
        new = dict(old, host="rayaz", uptime=90061, raid={"ok": False, "error": "nope", "arrays": []})
        out = self.server.build(new, "Home", "h", (0, 0), SCFG)
        self.assertEqual(out["storage"][0]["val"], "N/A")
        self.assertEqual(out["storage"][0]["cls"], "bad")
        self.assertEqual(out["title"], "rayaz · Home")
        self.assertEqual(out["uptime"], "1d 1h 1m")

    def test_no_separate_pool_hides_storage_rows(self):
        data = {"cpu": 1, "ram_t": 8, "cpu_name": "Intel Core i3-6100", "raid_u": 0, "raid_t": 0, "raid_p": 0,
                "raid": {"present": False, "ok": False, "error": "same disk", "arrays": []}}
        out = self.server.build(data, "Home", "h", (0, 0), SCFG)
        self.assertEqual(out["storage"], [])
        self.assertEqual(out["cpu_name"], "Intel Core i3-6100")

    def test_load_average_is_gone_and_cpu_clock_is_there(self):
        out = self.server.build({"ram_t": 8, "load": [1, 2, 3], "cpu_mhz": 2840, "cpu_mhz_max": 4600}, "H", "h", (0, 0), SCFG)
        self.assertNotIn("load", out)
        self.assertEqual(out["clock"], "2.84 / 4.60 GHz")

    def test_two_pools_with_names_and_health(self):
        data = {"ram_t": 8, "storage": [
            {"path": "/raids", "kind": "raid", "ok": True, "used": 6840, "total": 10900, "percent": 62.8,
             "md": {"name": "md0", "level": "raid5", "devices": 4, "working": 3, "health": "degraded"}},
            {"path": "/mnt/media", "kind": "disk", "ok": True, "used": 50, "total": 500, "percent": 10, "md": None},
            {"path": "/gone", "kind": "disk", "ok": False, "error": "x", "used": 0, "total": 0, "percent": 0, "md": None}]}
        cfg = dict(SCFG, storage_paths=["/raids", "/mnt/media", "/gone"], storage_labels=["Main RAID", "", "Backup"])
        rows = self.server.build(data, "H", "h", (0, 0), cfg)["storage"]
        self.assertEqual([r["name"] for r in rows], ["Main RAID:", "media:", "Backup:"])
        self.assertEqual((rows[0]["cls"], rows[1]["status"], rows[2]["status"]), ("bad", "", "Not reachable"))
        # only as many rows as paths were listed (the layout was sized for that)
        one = self.server.build(data, "H", "h", (0, 0), dict(cfg, storage_paths=["/raids"], storage_labels=[]))["storage"]
        self.assertEqual(len(one), 1)

    def test_storage_can_be_switched_off(self):
        data = {"ram_t": 8, "raid_t": 100, "raid_u": 1, "raid_p": 1}
        out = self.server.build(data, "H", "h", (0, 0), dict(SCFG, show_storage=False, show_swap=False))
        self.assertEqual(out["storage"], [])
        self.assertFalse(out["show_swap"])
        self.assertTrue(out["show_uptime"])

    def test_params_sent_to_the_server(self):
        self.assertEqual(self.server.server_params(SCFG), {})        # nothing configured -> server decides
        p = self.server.server_params(dict(SCFG, storage_paths=["/a", "/b c"], system_path="/", net_interfaces=["eth0"]))
        self.assertEqual(p, {"paths[]": ["/a", "/b c"], "system": "/", "nic[]": ["eth0"]})


class ConfigFeatureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["STATS_WIDGET_CONFIG"] = str(Path(self.tmp.name) / "config.toml")

    def tearDown(self):
        self.tmp.cleanup()

    def test_v03_raid_label_is_migrated(self):
        common.config_path().write_text('[server]\nraid_label = "Tank"\n', encoding="utf-8")
        self.assertEqual(common.load_config()["server"]["storage_labels"], ["Tank"])

    def test_new_settings_roundtrip_both_parsers(self):
        cfg = copy.deepcopy(common.DEFAULTS)
        cfg["general"].update(week_start="mon", weekend=["sat", "sun"])
        cfg["server"].update(storage_paths=["/raids", "/mnt/media"], storage_labels=["RAID", ""], show_swap=False,
                             net_interfaces=["enp3s0"], system_path="/", system_label="Root")
        common.save_config(cfg)
        a = common.load_config()
        saved = common.tomllib
        common.tomllib = None
        try:
            b = common.load_config()
        finally:
            common.tomllib = saved
        self.assertEqual(a, b)
        self.assertEqual(a["server"]["storage_paths"], ["/raids", "/mnt/media"])
        self.assertIs(a["server"]["show_swap"], False)
        self.assertEqual(common.weekend_days(a), {5, 6})
        self.assertEqual(common.week_start(a), 0)

    def test_weekend_parsing_is_forgiving(self):
        self.assertEqual(common.weekend_days({"general": {"weekend": ["Friday", "SAT", "nonsense"]}}), {4, 5})
        self.assertEqual(common.weekend_days({"general": {"weekend": []}}), set())
        self.assertEqual(common.weekend_days({"general": {"weekend": "fri, sat"}}), {4, 5})
        self.assertEqual(common.week_start({"general": {"week_start": "bogus"}}), 6)

    def test_design_height(self):
        d = copy.deepcopy(common.DEFAULTS)
        self.assertEqual(common.design_height(d), 475)                      # default layout is untouched
        self.assertLessEqual(common.design_height(d, 1, True, True), 477)   # laptop + dedicated GPU: still ~the design
        d["server"]["storage_paths"] = ["/a", "/b"]
        self.assertGreater(common.design_height(d), 475)                    # an extra pool needs room
        d["server"].update(show_swap=False, show_network=False, show_temp=False)
        self.assertEqual(common.design_height(d), 475)                      # hiding rows gives it back

    def test_design_height_grows_with_pc_drives(self):
        d = copy.deepcopy(common.DEFAULTS)
        self.assertGreater(common.design_height(d, 4, True, True), 475)     # four drives + battery + VRAM overflow 475
        self.assertGreater(common.design_height(d, 4, True, True), common.design_height(d, 3, True, True))
        d["pc"]["show_disk"] = False
        self.assertEqual(common.design_height(d, 4, True, True), 475)       # drives hidden: they cost nothing

    def test_clock_format(self):
        self.assertEqual(common.clock_pair(2840, 4600), "2.84 / 4.60 GHz")
        self.assertEqual(common.clock_pair(800), "800 MHz")
        self.assertEqual(common.clock_pair(0), "N/A")
        self.assertEqual(common.clock_pair(3000, 2900), "3.00 GHz")        # never "current / smaller max"


class CalendarWeatherTests(unittest.TestCase):
    def test_calendar_shape_and_today(self):
        import calendar_grid
        data = calendar_grid.build(date(2026, 11, 15))
        self.assertEqual(len(data["weeks"]), 6)
        self.assertTrue(all(len(w) == 7 for w in data["weeks"]))
        self.assertEqual(data["title"], "NOVEMBER, 2026")
        today = [c for w in data["weeks"] for c in w if "today" in c["c"]]
        self.assertEqual(len(today), 1)
        self.assertEqual(today[0]["d"], "15")
        first = data["weeks"][0][0]                       # Nov 1 2026 is a Sunday
        self.assertEqual(first["d"], "1")
        self.assertEqual(data["weeks"][0][5]["c"], "wk")  # Friday = weekend
        self.assertEqual([h["n"] for h in data["heads"]], ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"])
        self.assertEqual([h["n"] for h in data["heads"] if h["c"]], ["FRI", "SAT"])

    def test_calendar_other_weekend_and_week_start(self):
        import calendar_grid
        data = calendar_grid.build(date(2026, 11, 15), 0, {5, 6})          # Monday first, Sat + Sun weekend
        self.assertEqual([h["n"] for h in data["heads"]], ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"])
        self.assertEqual([h["n"] for h in data["heads"] if h["c"]], ["SAT", "SUN"])
        days = {c["d"]: c["c"] for w in data["weeks"] for c in w if "out" not in c["c"]}
        self.assertEqual(days["1"], "wk")                                  # Sun 1 Nov
        self.assertEqual(days["6"], "")                                    # Fri 6 Nov is a working day now
        self.assertEqual(days["7"], "wk")
        none = calendar_grid.build(date(2026, 11, 15), 6, set())
        self.assertFalse(any("wk" in c["c"] for w in none["weeks"] for c in w))

    def test_every_weather_glyph_is_in_the_bundled_font(self):
        try:
            from fontTools.ttLib import TTFont
        except ImportError:
            self.skipTest("fontTools not installed")
        import weather
        font = TTFont(str(common.ROOT / "fonts" / "MaterialIconsOutlined-Regular.otf"))
        cmap, rev = font.getBestCmap(), {}
        for cp, name in cmap.items():
            rev.setdefault(name, chr(cp))
        ligatures = set()
        for lookup in font["GSUB"].table.LookupList.Lookup:
            for st in lookup.SubTable:
                st = getattr(st, "ExtSubTable", st)
                for first, ligs in getattr(st, "ligatures", {}).items():
                    for lig in ligs:
                        try:
                            ligatures.add(rev[first] + "".join(rev[c] for c in lig.Component))
                        except KeyError:
                            pass
        used = set(weather.ARROWS) | {g for pair in weather.GLYPHS.values() for g in pair}
        used |= {"wb_twilight", "arrow_upward", "arrow_downward", "water_drop", "umbrella", "place"}
        self.assertEqual(sorted(g for g in used if g not in ligatures), [])
        for _code, (_text, base) in weather.WMO.items():
            self.assertIn(base, weather.GLYPHS)

    def test_wind_arrow_points_downwind(self):
        import weather
        self.assertEqual(weather.wind_arrow(0), "south")        # north wind blows towards the south
        self.assertEqual(weather.wind_arrow(270), "east")       # west wind blows towards the east
        self.assertEqual(weather.wind_arrow(359), "south")


class SizeTests(unittest.TestCase):
    def setUp(self):
        import apply_config
        self.ac = apply_config
        self.tpl = (common.ROOT / "eww.yuck.in").read_text(encoding="utf-8")

    def test_default_size_keeps_the_original_numbers(self):
        out = self.ac.render_layout(self.tpl, 795, 475)       # the design size is the reference of every number
        for expected in (":width 249", ":width 265", ":width 261", ":height 108", ":width 37 :height 22"):
            self.assertIn(expected, out)

    def test_no_placeholder_left_and_parentheses_balance(self):
        for w, h in ((795, 475), (400, 238), (2385, 1425), (1000, 475)):
            out = self.ac.render_layout(self.tpl, w, h)
            self.assertNotIn("{{", out)
            depth, in_str, esc = 0, False, False
            for ch in out:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = not in_str
                elif not in_str:
                    depth += (ch == "(") - (ch == ")")
            self.assertEqual(depth, 0, (w, h))

    def test_columns_fill_the_window_exactly(self):
        import re
        for w, h in ((795, 475), (1000, 600), (643, 311), (400, 238)):
            out = self.ac.render_layout(self.tpl, w, h)
            cols = [int(x) for x in re.findall(r"space-evenly false :width (\d+)", out)[:3]]
            border = common.rnd(self.ac.BORDER * min(w / 795, h / 475))
            self.assertEqual(sum(cols) + 2 * border, w)

    def test_extra_storage_rows_shrink_the_layout_instead_of_overflowing(self):
        cfg = copy.deepcopy(common.DEFAULTS)
        cfg["server"]["storage_paths"] = ["/a", "/b"]
        design_h = common.design_height(cfg)
        self.assertGreater(design_h, 475)
        sx, sy, sf = self.ac.factors(795, 475, design_h)
        self.assertEqual(sx, 1.0)
        self.assertLess(sy, 1.0)
        self.assertEqual(sf, sy)                                   # text follows, so nothing is cut off
        self.assertEqual(self.ac.factors(795, 475), (1.0, 1.0, 1.0))
        self.assertNotIn("{{", self.ac.render_layout(self.tpl, 795, 475, design_h))

    def test_layout_has_no_load_average_and_has_dynamic_calendar_header(self):
        self.assertNotIn("Load average", self.tpl)
        self.assertIn("server.clock", self.tpl)
        self.assertIn("{cal.heads}", self.tpl)

    def test_scaling_doubles_sizes(self):
        out = self.ac.render_layout(self.tpl, 1590, 950)
        self.assertIn(":width 110 :height 110", out)             # the seconds box, 55 x 55 by default

    def test_size_is_clamped(self):
        cfg = {"appearance": {"width": 10, "height": 99999}}
        self.assertEqual(common.widget_size(cfg), (398, 1425))               # limits are 50 % / 300 % of the design
        self.assertEqual(common.widget_size({"appearance": {"width": "x"}}), (800, 420))   # bad value -> the default
        self.assertEqual(common.widget_size({"appearance": {"width": 1000, "height": "x"}}), (1000, 420))

    def test_default_size_is_800_by_420(self):
        self.assertEqual((common.DEFAULT_W, common.DEFAULT_H), (800, 420))
        self.assertEqual(common.widget_size(common.DEFAULTS), (800, 420))
        self.assertEqual(common.widget_size({}), (800, 420))

    def test_default_window_fits_the_layout(self):
        """800 x 420 squeezes the 795 x 475 design a little vertically; nothing may be left unreplaced."""
        sx, sy, sf = self.ac.factors(800, 420, common.design_height(common.DEFAULTS))
        self.assertAlmostEqual(sx, 800 / 795)
        self.assertAlmostEqual(sy, 420 / 475)
        self.assertEqual(sf, sy)
        out = self.ac.render_layout(self.tpl, 800, 420)
        self.assertNotIn("{{", out)
        import re
        cols = [int(x) for x in re.findall(r"space-evenly false :width (\d+)", out)[:3]]
        self.assertEqual(sum(cols) + 2 * common.rnd(self.ac.BORDER * sf), 800)

    def test_size_roundtrips_and_reaches_the_generated_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["STATS_WIDGET_CONFIG"] = str(Path(tmp) / "config.toml")
            cfg = copy.deepcopy(common.DEFAULTS)
            cfg["appearance"].update(width=1000, height=597)
            common.save_config(cfg)
            self.assertEqual(common.widget_size(common.load_config()), (1000, 597))
            self.ac.apply()
            self.assertIn(':width "1000px" :height "597px"', (common.ROOT / "window.yuck").read_text())
            self.assertIn("$sx: 1.257862;", (common.ROOT / "theme.scss").read_text())
            common.save_config(common.DEFAULTS)                   # restore generated files
            self.ac.apply()


class PcToggleTests(unittest.TestCase):
    """The PC Stats column: one switch per row, saved in [pc], applied by pcstats.py and the layout."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["STATS_WIDGET_CONFIG"] = str(Path(self.tmp.name) / "config.toml")
        self.saved_toml = common.tomllib

    def tearDown(self):
        common.tomllib = self.saved_toml
        self.tmp.cleanup()

    def test_every_row_has_a_switch_and_defaults_to_on(self):
        import pcstats
        flags = pcstats.pc_flags(common.load_config()["pc"])
        self.assertEqual(set(flags), {f"show_{k}" for k in common.PC_SHOW_KEYS})
        self.assertTrue(all(flags.values()))

    def test_switches_survive_save_and_both_parsers(self):
        cfg = copy.deepcopy(common.DEFAULTS)
        cfg["pc"].update(show_gpu_temp=False, show_uptime=False, show_battery=False)
        common.save_config(cfg)
        for parser in (common.tomllib, None):                 # tomllib and the built-in fallback
            common.tomllib = parser
            pc = common.load_config()["pc"]
            self.assertFalse(pc["show_gpu_temp"] or pc["show_uptime"] or pc["show_battery"])
            self.assertTrue(pc["show_cpu"] and pc["show_network"])

    def test_missing_section_means_everything_shown(self):
        Path(os.environ["STATS_WIDGET_CONFIG"]).write_text("[general]\nuse_24h = true\n")
        pc = common.load_config()["pc"]
        self.assertTrue(all(v for k, v in pc.items() if k.startswith("show_")))

    def test_layout_knows_every_pc_switch(self):
        template = (common.ROOT / "eww.yuck.in").read_text()
        for key in common.PC_SHOW_KEYS:
            self.assertIn(f"pc.show_{key}", template, key)
            self.assertIn(f'"show_{key}":true', template.split("(deflisten pc")[1].split("scripts/pcstats.py")[0], key)

    def test_vram_and_battery_switches_only_matter_when_the_hardware_exists(self):
        template = (common.ROOT / "eww.yuck.in").read_text()
        self.assertIn("pc.show_vram && pc.has_vram", template)
        self.assertIn("pc.show_battery && pc.has_battery", template)


class ServerToggleTests(unittest.TestCase):
    def setUp(self):
        import server
        self.server = server
        self.scfg = copy.deepcopy(common.DEFAULTS["server"])
        self.data = {"host": "rayaz", "cpu": 10, "ram_u": 4, "ram_t": 16, "ram_p": 25, "ssd_u": 1, "ssd_t": 2,
                     "ssd_p": 50, "net_rx": 1, "net_tx": 1}

    def test_custom_server_name_replaces_the_hostname(self):
        self.assertIn("rayaz", self.server.build(self.data, "Home", "h", (1.0, 1.0), self.scfg)["title"])
        self.scfg["name"] = " Homelab "
        self.assertEqual(self.server.build(self.data, "Home", "h", (1.0, 1.0), self.scfg)["title"], "Homelab · Home")

    def test_cpu_and_ram_can_be_hidden(self):
        self.scfg.update(show_cpu=False, show_ram=False)
        out = self.server.build(self.data, "Home", "h", (1.0, 1.0), self.scfg)
        self.assertFalse(out["show_cpu"] or out["show_ram"])
        self.assertTrue(out["show_temp"])

    def test_hidden_rows_give_the_height_back(self):
        full = common.design_height(common.DEFAULTS)
        cfg = copy.deepcopy(common.DEFAULTS)
        cfg["server"].update(show_cpu=False, show_ram=False, show_temp=False, show_swap=False)
        self.assertLessEqual(common.design_height(cfg), full)

    def test_draft_key_names_are_migrated(self):
        tmp = tempfile.TemporaryDirectory()
        os.environ["STATS_WIDGET_CONFIG"] = str(Path(tmp.name) / "config.toml")
        Path(os.environ["STATS_WIDGET_CONFIG"]).write_text(
            "[server]\nshow_clock = false\nshow_temperature = false\nshow_system_disk = false\n")
        s = common.load_config()["server"]
        self.assertFalse(s["show_cpu_clock"] or s["show_temp"] or s["show_system"])
        tmp.cleanup()

    def test_label_follows_the_position_when_the_server_picked_other_paths(self):
        self.scfg.update(storage_paths=["/mnt/media"], storage_labels=["Media"], show_storage=True)
        data = dict(self.data, storage=[{"path": "/raids", "kind": "raid", "ok": True, "used": 1, "total": 2,
                                         "percent": 50, "md": None}])
        rows = self.server.build(data, "Home", "h", (1.0, 1.0), self.scfg)["storage"]
        self.assertEqual(rows[0]["name"], "Media:")


class WeekendFallbackTests(unittest.TestCase):
    def test_unreadable_weekend_keeps_friday_saturday_but_empty_means_none(self):
        self.assertEqual(common.weekend_days({"general": {"weekend": ["xyz"]}}), {4, 5})
        self.assertEqual(common.weekend_days({"general": {"weekend": []}}), set())
        self.assertEqual(common.weekend_days({"general": {"weekend": ["Sun", "monday"]}}), {6, 0})


class GpuDetectionTests(unittest.TestCase):
    def test_apu_without_own_memory_has_no_vram_row_but_a_discrete_card_does(self):
        import pcstats
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "mem_info_vram_total").write_text(str(512 * 1024 ** 2))
            self.assertFalse(pcstats.GPU.amd_has_dedicated_vram(d))               # APU: 512 MB carve-out of the RAM
            (Path(d) / "mem_info_vram_total").write_text(str(8 * 1024 ** 3))
            self.assertTrue(pcstats.GPU.amd_has_dedicated_vram(d))                # real card
            (Path(d) / "mem_info_vram_vendor").write_text("samsung")
            (Path(d) / "mem_info_vram_total").write_text(str(512 * 1024 ** 2))
            self.assertTrue(pcstats.GPU.amd_has_dedicated_vram(d))                # memory maker named: dedicated

    def test_cpu_clock_reads_cpufreq_then_cpuinfo(self):
        import pcstats
        with tempfile.TemporaryDirectory() as d:
            cpu = Path(d) / "sys" / "devices" / "system" / "cpu" / "cpu0" / "cpufreq"
            cpu.mkdir(parents=True)
            (cpu / "scaling_cur_freq").write_text("2400000")
            (cpu / "cpuinfo_max_freq").write_text("4600000")
            self.assertEqual(pcstats.cpu_clock(str(Path(d) / "sys"), str(Path(d) / "nope")), (2400.0, 4600.0))
            proc = Path(d) / "proc"
            proc.mkdir()
            (proc / "cpuinfo").write_text("cpu MHz\t\t: 1000.0\ncpu MHz\t\t: 3000.0\n")
            self.assertEqual(pcstats.cpu_clock(str(Path(d) / "none"), str(proc)), (2000.0, 0.0))



class ConfigSizeMigrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["STATS_WIDGET_CONFIG"] = str(Path(self.tmp.name) / "config.toml")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, w, h):
        Path(os.environ["STATS_WIDGET_CONFIG"]).write_text(f"[appearance]\nwidth = {w}\nheight = {h}\n")

    def test_old_default_size_in_an_existing_config_becomes_the_new_default(self):
        self.write(795, 475)
        a = common.load_config()["appearance"]
        self.assertEqual((a["width"], a["height"]), (800, 420))

    def test_a_deliberately_chosen_size_is_kept(self):
        self.write(1000, 600)
        a = common.load_config()["appearance"]
        self.assertEqual((a["width"], a["height"]), (1000, 600))
        self.write(795, 500)                       # only the exact old pair counts as "never changed"
        a = common.load_config()["appearance"]
        self.assertEqual((a["width"], a["height"]), (795, 500))

    def test_drive_options_roundtrip(self):
        cfg = copy.deepcopy(common.DEFAULTS)
        cfg["pc"].update(disk_max=3, disk_hide=["/mnt/backup", "/mnt/old disk"])
        common.save_config(cfg)
        got = common.load_config()["pc"]
        self.assertEqual((got["disk_max"], got["disk_hide"]), (3, ["/mnt/backup", "/mnt/old disk"]))
        self.assertEqual(common.disk_limit({"pc": {"disk_max": "banana"}}), 4)
        self.assertEqual(common.disk_limit({"pc": {"disk_max": 99}}), common.MAX_DISKS)
        self.assertEqual(common.disk_limit({"pc": {"disk_max": 0}}), 1)


FEDORA_LAPTOP = r"""
22 27 0:21 / /proc rw,relatime - proc proc rw
24 27 0:6 / /dev rw,nosuid - devtmpfs devtmpfs rw
30 1 0:30 /root / rw,relatime - btrfs /dev/nvme0n1p3 rw,subvolid=257,subvol=/root
31 30 0:30 /home /home rw,relatime - btrfs /dev/nvme0n1p3 rw,subvolid=256,subvol=/home
32 30 259:2 / /boot rw,relatime - ext4 /dev/nvme0n1p2 rw
33 32 259:1 / /boot/efi rw,relatime - vfat /dev/nvme0n1p1 rw
40 30 8:17 / /run/media/zizi/Backup\040Disk rw,relatime - ntfs3 /dev/sdb1 rw
41 30 8:33 / /mnt/games rw,relatime - ext4 /dev/mapper/vg-games rw
42 30 0:50 / /mnt/nas rw,relatime - nfs4 192.168.0.5:/export rw
43 30 7:1 / /var/lib/snapd/snap/core rw,relatime - squashfs /dev/loop1 ro
44 30 0:55 / /run/user/1000 rw - tmpfs tmpfs rw
45 30 0:56 /etc/hosts /etc/hosts rw - btrfs /dev/nvme0n1p3 rw
46 30 8:49 / /var/lib/docker/overlay2/x/merged rw - overlay overlay rw
47 30 0:60 / /srv/cifs rw - cifs //nas/share rw
"""


class DriveTests(unittest.TestCase):
    def setUp(self):
        import drives
        self.d = drives
        self.tmp = tempfile.TemporaryDirectory()
        self.mi = Path(self.tmp.name) / "mountinfo"
        self.mi.write_text(FEDORA_LAPTOP)
        # fake filesystems: (used GB, total GB) per mount point; everything else is "unreadable"
        self.sizes = {"/": (120, 476.4), "/home": (120, 476.4), "/run/media/zizi/Backup Disk": (900, 1862),
                      "/mnt/games": (350, 931), "/mnt/nas": (1, 2), "/boot": (0.2, 1), "/boot/efi": (0.01, 0.5)}

    def tearDown(self):
        self.tmp.cleanup()

    def usage(self, mount):
        return self.sizes.get(mount)

    def find(self, mounts=None, **kw):
        mounts = self.d.read_mounts(str(self.mi)) if mounts is None else mounts
        labels = {"/dev/sdb1": "Backup Disk", "/dev/dm-3": ""}
        # real paths of /dev/* do not exist in the sandbox: realpath() just returns them
        return self.d.find_drives(mounts, labels, usage=self.usage, **kw)

    def isdir_everywhere(self):
        real = os.path.isdir
        return unittest.mock.patch("os.path.isdir", lambda p: p != "/etc/hosts" and (real(p) or str(p).startswith("/")))

    def test_every_real_drive_is_found_once(self):
        with self.isdir_everywhere():
            found = self.find()
        self.assertEqual([x["mount"] for x in found], ["/", "/mnt/games", "/run/media/zizi/Backup Disk"])

    def test_noise_is_skipped(self):
        with self.isdir_everywhere():
            mounts = {x["mount"] for x in self.find()}
        for bad in ("/boot", "/boot/efi", "/home", "/mnt/nas", "/srv/cifs", "/etc/hosts", "/run/user/1000", "/proc",
                    "/var/lib/docker/overlay2/x/merged", "/var/lib/snapd/snap/core"):
            self.assertNotIn(bad, mounts)

    def test_btrfs_subvolumes_are_one_drive(self):
        with self.isdir_everywhere():
            found = self.find()
        self.assertEqual(sum(1 for x in found if x["source"] == "/dev/nvme0n1p3"), 1)
        self.assertEqual(found[0]["mount"], "/")                      # "/" wins over "/home"

    def test_names_use_the_label_then_the_folder(self):
        with self.isdir_everywhere():
            rows = self.d.rows(self.find(), common.size_pair)
        self.assertEqual([r["name"] for r in rows], ["System:", "Games:", "Backup Disk:"])
        self.assertEqual(rows[0]["val"], "120 / 476 GB")
        self.assertEqual(rows[2]["val"], "0.88 / 1.82 TB")
        self.assertEqual(rows[2]["pct"], 48)

    def test_a_single_drive_keeps_the_old_name_disk(self):
        only = [{"mount": "/", "source": "/dev/sda1", "fs": "ext4", "label": "", "used": 10, "total": 100}]
        self.assertEqual(self.d.rows(only, common.size_pair)[0]["name"], "Disk:")

    def test_names_are_short_and_unique(self):
        mk = lambda mount, label="": {"mount": mount, "source": "/dev/x", "fs": "ext4", "label": label,   # noqa: E731
                                      "used": 1, "total": 2}
        rows = self.d.rows([mk("/"), mk("/a", "Data"), mk("/b", "data"), mk("/c", "A very long volume label")],
                           common.size_pair)
        self.assertEqual([r["name"] for r in rows],
                         ["System:", "Data:", "Data 2:", "A very lon…:"])

    def test_limit_and_hide(self):
        with self.isdir_everywhere():
            self.assertEqual(len(self.d.rows(self.find(), common.size_pair, limit=2)), 2)
            hidden = [x["mount"] for x in self.find(hidden=["/mnt/games/", "/nope"])]
        self.assertEqual(hidden, ["/", "/run/media/zizi/Backup Disk"])

    def test_mountinfo_parsing_handles_escaped_spaces(self):
        mounts = self.d.read_mounts(str(self.mi))
        self.assertIn("/run/media/zizi/Backup Disk", [m["mount"] for m in mounts])
        self.assertEqual(self.d.read_mounts(str(Path(self.tmp.name) / "missing")), [])

    def test_zfs_datasets_and_multi_device_btrfs_collapse_to_one_row(self):
        mounts = [
            {"root": "/", "mount": "/", "fs": "btrfs", "source": "/dev/sda2"},
            {"root": "/", "mount": "/pool", "fs": "btrfs", "source": "/dev/sdc1"},
            {"root": "/", "mount": "/pool-b", "fs": "btrfs", "source": "/dev/sdd1"},     # 2nd member of the same pool
            {"root": "/", "mount": "/tank", "fs": "zfs", "source": "tank"},
            {"root": "/", "mount": "/tank/media", "fs": "zfs", "source": "tank/media"},
        ]
        self.sizes = {"/": (10, 100), "/pool": (50, 500), "/pool-b": (50, 500), "/tank": (1, 20), "/tank/media": (1, 20)}
        with self.isdir_everywhere():
            found = self.find(mounts)
        self.assertEqual([x["mount"] for x in found], ["/", "/pool", "/tank"])

    def test_unreadable_and_empty_mounts_are_dropped(self):
        self.sizes["/mnt/games"] = None
        with self.isdir_everywhere():
            self.assertNotIn("/mnt/games", [x["mount"] for x in self.find()])

    def test_no_block_device_at_all_still_gives_one_row(self):
        """Inside a container: overlay root, nothing found -> pcstats falls back to statvfs('/')."""
        import pcstats
        with unittest.mock.patch.object(pcstats.drives, "find_drives", return_value=[]):
            rows = pcstats.disk_rows()
        self.assertEqual(len(rows), 1)

    def test_layout_reserves_room_for_the_drives_found(self):
        import apply_config
        cfg = copy.deepcopy(common.DEFAULTS)
        tpl = (common.ROOT / "eww.yuck.in").read_text(encoding="utf-8")
        self.assertIn("(for d in {pc.disks}", tpl)
        design_h = common.design_height(cfg, 4, True, True)
        sx, sy, sf = apply_config.factors(800, 420, design_h)
        self.assertLess(sy, 420 / 475)                         # four drives squeeze the layout...
        self.assertGreater(sy, 0.5)                            # ...but it stays readable


class HotplugTests(unittest.TestCase):
    """A drive appearing while the widget runs must trigger exactly one layout rebuild (after a short delay)."""

    def test_new_drive_rebuilds_the_layout_once(self):
        import pcstats
        one = [{"mount": "/", "source": "/dev/a", "fs": "ext4", "label": "", "used": 1, "total": 2}]
        two = one + [{"mount": "/mnt/usb", "source": "/dev/b", "fs": "vfat", "label": "USB", "used": 1, "total": 2}]
        state = {"drives": one, "tick": 0, "relayouts": 0, "lines": []}
        clock = {"now": 1000.0}

        def fake_sleep(sec):
            clock["now"] += max(sec, 1.0)
            state["tick"] += 1
            if state["tick"] == 3:
                state["drives"] = two                      # the stick is plugged in
            if state["tick"] > 12:
                raise StopIteration                        # end of the simulation

        def fake_relayout():
            state["relayouts"] += 1

        with unittest.mock.patch.object(pcstats.drives, "find_drives", lambda **kw: state["drives"]), \
                unittest.mock.patch.object(pcstats.time, "sleep", fake_sleep), \
                unittest.mock.patch.object(pcstats.time, "monotonic", lambda: clock["now"]), \
                unittest.mock.patch.object(pcstats, "relayout", fake_relayout), \
                unittest.mock.patch.object(pcstats, "emit", lambda obj: state["lines"].append(len(obj["disks"]))):
            with self.assertRaises(StopIteration):
                pcstats.main()
        self.assertEqual(state["relayouts"], 1)            # not zero (the layout would clip), not repeated
        self.assertEqual(state["lines"][0], 1)
        self.assertEqual(state["lines"][-1], 2)            # the new drive shows up in the data right away


class ServerLayoutAndGpuNameTests(unittest.TestCase):
    def setUp(self):
        self.tpl = (common.ROOT / "eww.yuck.in").read_text(encoding="utf-8")
        self.server_col = self.tpl.split("(defwidget server-col")[1].split("COLUMN 2")[0]

    def at(self, text):
        return self.server_col.index(text)

    def test_cpu_clock_sits_with_cpu_and_temperature(self):
        self.assertLess(self.at("(barrow :name \"CPU:\""), self.at("(row :name \"Temperature:\""))
        self.assertLess(self.at("(row :name \"Temperature:\""), self.at("server.clock"))
        self.assertLess(self.at("server.clock"), self.at("Memory & Storage"))      # ...and above the memory section
        self.assertGreater(self.at("server.clock"), self.at("server.cpu_name"))    # i.e. inside the CPU block, not under Uptime

    def test_ram_and_swap_are_in_memory_and_storage_above_the_system_disk(self):
        self.assertNotIn("CPU & Memory", self.server_col)
        ms = self.at("Memory & Storage")
        for later in ("server.ram", "server.swap", "server.system_name", "(for p in {server.storage}"):
            self.assertGreater(self.at(later), ms)
        self.assertLess(self.at("server.ram"), self.at("server.swap"))
        self.assertLess(self.at("server.swap"), self.at("server.system_name"))
        self.assertLess(self.at("server.system_name"), self.at("(for p in {server.storage}"))
        self.assertLess(ms, self.at("minibar :text \"Network\""))

    def test_height_model_follows_the_new_headings(self):
        d = copy.deepcopy(common.DEFAULTS)
        full = common._server_content(d)
        self.assertEqual(full, 430)
        d["server"].update(show_ram=False, show_swap=False, show_system=False, show_storage=False)
        self.assertEqual(full - common._server_content(d), 25 + 22 + 25 + 47 + 30)   # RAM, swap, system, pool, heading
        d2 = copy.deepcopy(common.DEFAULTS)
        d2["server"].update(show_cpu=False, show_temp=False, show_cpu_clock=False)
        self.assertEqual(full - common._server_content(d2), 25 + 22 + 22 + 30)     # CPU bar + temp + clock + heading

    def test_amd_name_comes_from_amdgpu_ids_by_revision(self):
        import pcstats
        with tempfile.TemporaryDirectory() as t:
            dev = Path(t) / "device"
            dev.mkdir()
            (dev / "device").write_text("0x744c\n")
            ids = Path(t) / "amdgpu.ids"
            ids.write_text("# comment\n1.0.0\n744C,\tC8,\tAMD Radeon RX 7900 XT\n744C,\tCC,\tAMD Radeon RX 7900 XTX\n"
                           "744C,\tCE,\tAMD Radeon RX 7900 GRE\n")
            for rev, name in (("0xce", "AMD Radeon RX 7900 GRE"), ("0xc8", "AMD Radeon RX 7900 XT"),
                              ("0xcc", "AMD Radeon RX 7900 XTX")):
                (dev / "revision").write_text(rev + "\n")
                self.assertEqual(pcstats.amd_marketing_name(str(dev), (str(ids),)), name)
            (dev / "revision").write_text("0x01\n")
            self.assertIsNone(pcstats.amd_marketing_name(str(dev), (str(ids),)))              # unknown revision
            self.assertIsNone(pcstats.amd_marketing_name(str(dev), (str(Path(t) / "nope"),)))  # no ids file

class LayoutSectionTests(unittest.TestCase):
    """[layout] show_* : server, clock, weather, calendar and pc can each be switched off."""

    def setUp(self):
        import apply_config
        self.ac = apply_config
        self.tpl = (common.ROOT / "eww.yuck.in").read_text(encoding="utf-8")
        self.facts = (1, False, False)

    def cfg(self, **off):
        c = copy.deepcopy(common.DEFAULTS)
        c["layout"].update({f"show_{k}": False for k in off})
        return c

    def render(self, **off):
        c = self.cfg(**off)
        return self.ac.render_layout(self.tpl, 800, 420, common.design_height(c, *self.facts), common.section_flags(c))

    def test_everything_is_on_by_default(self):
        self.assertEqual(common.section_flags(common.DEFAULTS), {k: True for k in common.SECTIONS})
        self.assertEqual(common.section_flags({}), {k: True for k in common.SECTIONS})   # old config without [layout]
        out = self.render()
        for part in ("(server-col)", "(middle-col)", "(pc-col)", "(weather-section)", "(calendar-section)", "clock-area"):
            self.assertIn(part, out)

    def test_default_window_is_unchanged(self):
        self.assertEqual(self.ac.window_size(common.DEFAULTS, self.facts), (800, 420))

    def test_every_combination_renders_cleanly(self):
        import itertools
        import re
        for combo in itertools.product((True, False), repeat=5):
            if not any(combo):
                continue
            c = copy.deepcopy(common.DEFAULTS)
            c["layout"].update({f"show_{k}": v for k, v in zip(common.SECTIONS, combo)})
            flags = common.section_flags(c)
            out = self.ac.render_layout(self.tpl, 800, 420, common.design_height(c, *self.facts), flags)
            code = re.sub(r'"(?:[^"\\]|\\.)*"', '""', "\n".join(l.split(";;")[0] for l in out.splitlines()))
            self.assertEqual(code.count("("), code.count(")"), flags)
            self.assertNotIn("{{", out)
            self.assertIsNone(re.search(r"^\s*;;@", out, re.M), flags)
            self.assertNotIn("@first", out)
            for var, key in (("server.", "server"), ("clock.", "clock"), ("weather.", "weather"),
                             ("cal.", "calendar"), ("pc.", "pc")):
                if not flags[key]:                       # nothing may refer to data that is no longer fetched
                    self.assertIsNone(re.search(r"[{ (!]" + re.escape(var), code), (flags, var))
                    self.assertNotIn(f"(deflisten {var[:-1]}\n", out)

    def test_switched_off_blocks_start_no_script(self):
        out = self.render(server=True, weather=True)
        self.assertNotIn("scripts/server.py", out)
        self.assertNotIn("scripts/weather.py", out)
        self.assertIn("scripts/pcstats.py", out)
        self.assertIn("scripts/calendar_grid.py", out)

    def test_middle_parts_and_dividers(self):
        divider = lambda out: out.count(':class "divider"')   # noqa: E731
        self.assertEqual(divider(self.render()), 2)
        self.assertEqual(divider(self.render(calendar=True)), 1)
        self.assertEqual(divider(self.render(clock=True)), 1)
        self.assertEqual(divider(self.render(weather=True)), 1)
        self.assertEqual(divider(self.render(clock=True, weather=True)), 0)
        self.assertEqual(divider(self.render(clock=True, calendar=True)), 0)
        out = self.render(clock=True, weather=True, calendar=True)      # the whole middle column goes
        self.assertNotIn("(middle-col)", out)
        self.assertNotIn("(deflisten clock", out)

    def test_leftmost_visible_column_has_no_separator(self):
        self.assertNotIn("col-mid first", self.render())
        self.assertNotIn("col-pc first", self.render())
        self.assertIn('col col-mid first"', self.render(server=True))
        self.assertIn('col col-pc first"', self.render(server=True, clock=True, weather=True, calendar=True))
        self.assertIn('col col-pc"', self.render(server=True))

    def test_window_shrinks_with_what_is_left(self):
        full_w, full_h = self.ac.window_size(common.DEFAULTS, self.facts)
        no_server_w, no_server_h = self.ac.window_size(self.cfg(server=True), self.facts)
        self.assertLess(no_server_w, full_w)
        self.assertEqual(no_server_h, full_h)                    # the middle column is the tallest
        only_pc_w, only_pc_h = self.ac.window_size(self.cfg(server=True, clock=True, weather=True, calendar=True), self.facts)
        self.assertLess(only_pc_w, no_server_w)
        self.assertLess(only_pc_h, full_h)                       # the PC column is shorter than the middle one
        clock_w, clock_h = self.ac.window_size(self.cfg(server=True, weather=True, calendar=True, pc=True), self.facts)
        self.assertLess(clock_h, 150)                            # a clock on its own is a small window
        self.assertEqual(clock_w, 2 * 10 + 265)                  # frame + one column at the default scale

    def test_scale_does_not_change_when_blocks_are_hidden(self):
        sx, sy, sf = self.ac.factors(800, 420, common.design_height(common.DEFAULTS, *self.facts))
        c = self.cfg(server=True)
        self.assertEqual(self.ac.factors(800, 420, common.design_height(c, *self.facts)), (sx, sy, sf))

    def test_hidden_server_does_not_squeeze_the_rest(self):
        c = copy.deepcopy(common.DEFAULTS)
        c["server"]["storage_paths"] = ["/a", "/b", "/c", "/d"]
        self.assertGreater(common.design_height(c), 475)         # four pools need room ...
        c["layout"]["show_server"] = False
        self.assertEqual(common.design_height(c), 475)           # ... unless there is no server column

    def test_all_off_falls_back_to_all_on(self):
        c = self.cfg(server=True, clock=True, weather=True, calendar=True, pc=True)
        self.assertEqual(common.section_flags(c), {k: True for k in common.SECTIONS})

    def test_switch_values_written_as_text_are_understood(self):
        c = copy.deepcopy(common.DEFAULTS)
        c["layout"].update(show_server="false", show_pc="no", show_clock="true")
        self.assertEqual(common.section_flags(c), {"server": False, "clock": True, "weather": True,
                                                   "calendar": True, "pc": False})

    def test_config_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["STATS_WIDGET_CONFIG"] = str(Path(tmp) / "config.toml")
            c = self.cfg(server=True, calendar=True)
            common.save_config(c)
            text = common.config_path().read_text(encoding="utf-8")
            self.assertIn("show_server   = false", text)
            self.assertIn("show_clock    = true", text)
            self.assertEqual(common.section_flags(common.load_config()),
                             {"server": False, "clock": True, "weather": True, "calendar": False, "pc": True})


if __name__ == "__main__":
    unittest.main()
