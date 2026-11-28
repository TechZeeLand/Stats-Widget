#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Column 3 - local PC stats, read straight from /proc and /sys (no extra packages).

The Windows version read these numbers from HWiNFO's registry export.
Here: CPU/RAM/network from /proc, temperatures from hwmon, GPU from the DRM driver."""
import glob
import os
import re
import shlex
import shutil
import subprocess
import time

import drives
from common import (PC_SHOW_KEYS, clock_pair, disk_hidden, disk_limit, duration, emit, fmt, load_config,
                    reload_widget, size_pair)

NA = "N/A"
GIB = 1024 ** 3


def read(path, default=None):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def read_int(path):
    try:
        return int(read(path))
    except (TypeError, ValueError):
        return None


# ───────────────────────────── CPU ─────────────────────────────
def cpu_title():
    model = ""
    for line in (read("/proc/cpuinfo", "") or "").splitlines():
        if line.startswith("model name"):
            model = line.split(":", 1)[1].strip()
            break
    model = re.sub(r"\((?:R|TM|r|tm)\)", "", model)
    model = re.sub(r"@.*$", "", model)
    model = re.sub(r"\b\d+(?:st|nd|rd|th) Gen\b", "", model)
    model = re.sub(r"\b(?:CPU|Processor|\d+-Core)\b", "", model)
    model = re.sub(r"\bwith Radeon.*$", "", model)
    model = re.sub(r"\s+", " ", model).strip(" ,") or "CPU"
    khz = read_int("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq")
    return f"{model}, {khz / 1e6:.1f}GHz" if khz else model


def cpu_clock(sys_root="/sys", proc_root="/proc"):
    """Current CPU clock in MHz (average over all cores) and the hardware maximum -> (cur, max); 0 = unknown.
    scaling_cur_freq is readable by everyone; /proc/cpuinfo is the fallback (VMs, kernels without cpufreq)."""
    cur, top = [], []
    for f in glob.glob(f"{sys_root}/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq"):
        khz = read_int(f)
        if khz and khz > 0:
            cur.append(khz / 1000)
    for f in glob.glob(f"{sys_root}/devices/system/cpu/cpu[0-9]*/cpufreq/cpuinfo_max_freq"):
        khz = read_int(f)
        if khz and khz > 0:
            top.append(khz / 1000)
    if not cur:
        for line in (read(f"{proc_root}/cpuinfo", "") or "").splitlines():
            if line.startswith("cpu MHz"):
                try:
                    mhz = float(line.split(":", 1)[1])
                except ValueError:
                    continue
                if mhz > 0:
                    cur.append(mhz)
    return (sum(cur) / len(cur) if cur else 0.0), (max(top) if top else 0.0)


def cpu_times():
    parts = [int(x) for x in read("/proc/stat").splitlines()[0].split()[1:9]]
    idle = parts[3] + parts[4]          # idle + iowait
    return sum(parts), idle


def find_cpu_temp_input():
    best, best_rank = None, 99
    ranks = {"coretemp": 0, "k10temp": 0, "zenpower": 0, "cpu_thermal": 1, "acpitz": 2}
    for hw in glob.glob("/sys/class/hwmon/hwmon*"):
        rank = ranks.get(read(hw + "/name", ""), 99)
        if rank >= best_rank:
            continue
        chosen = None
        for label in sorted(glob.glob(hw + "/temp*_label")):
            text = (read(label, "") or "").lower()
            if any(k in text for k in ("package", "tctl", "tdie")):
                chosen = label.replace("_label", "_input")
                break
        best, best_rank = chosen or hw + "/temp1_input", rank
    return best


# ───────────────────────────── GPU ─────────────────────────────
def pick_gpu():
    """Prefer a discrete GPU (NVIDIA, then AMD) over an Intel iGPU; between two AMD cards the one with more VRAM."""
    order = {"0x10de": 0, "0x1002": 1, "0x8086": 2}
    cards = []
    for card in sorted(glob.glob("/sys/class/drm/card*")):
        if not re.fullmatch(r"card\d+", os.path.basename(card)):
            continue
        vendor = read(card + "/device/vendor")
        if vendor:
            cards.append((order.get(vendor, 3), -(read_int(card + "/device/mem_info_vram_total") or 0), card, vendor))
    cards.sort()
    return (cards[0][2], cards[0][3]) if cards else (None, None)


AMDGPU_IDS = ("/usr/share/libdrm/amdgpu.ids", "/usr/local/share/libdrm/amdgpu.ids", "/usr/share/hwdata/amdgpu.ids")


def amd_marketing_name(dev, ids_files=AMDGPU_IDS):
    """The exact product name of an AMD card, e.g. 'AMD Radeon RX 7900 GRE', or None.
    The PCI database only knows the chip: one device id covers RX 7900 XT, XTX and GRE, so lspci prints all
    three. libdrm's amdgpu.ids (the file Mesa uses, so desktop tools agree) also keys on the revision id."""
    device = (read(dev + "/device", "") or "").lower().replace("0x", "").strip()
    revision = (read(dev + "/revision", "") or "").lower().replace("0x", "").strip()
    if not device or not revision:
        return None
    for path in ids_files:
        for line in (read(path, "") or "").splitlines():
            if line.startswith("#") or "," not in line:
                continue
            parts = [x.strip() for x in line.split(",", 2)]
            if len(parts) == 3 and parts[0].lower() == device and parts[1].lower() == revision:
                return parts[2]
    return None


def gpu_title(card, vendor):
    fallback = {"0x10de": "NVIDIA Graphics", "0x1002": "AMD Graphics", "0x8086": "Intel Graphics"}
    if vendor == "0x10de" and shutil.which("nvidia-smi"):
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                                 capture_output=True, text=True, timeout=5).stdout.strip()
            if out:
                return out.splitlines()[0]
        except Exception:
            pass
    if vendor == "0x1002":
        exact = amd_marketing_name(card + "/device")
        if exact:
            return exact
    slot = os.path.basename(os.path.realpath(card + "/device"))
    if shutil.which("lspci"):
        try:
            out = subprocess.run(["lspci", "-s", slot, "-mm"], capture_output=True,
                                 text=True, timeout=5).stdout.strip()
            tok = shlex.split(out)
            vendor_name, device = tok[2], tok[3]
            short = ("AMD" if "Advanced Micro" in vendor_name else
                     "NVIDIA" if "NVIDIA" in vendor_name else
                     "Intel" if "Intel" in vendor_name else vendor_name)
            bracket = re.search(r"\[(.*)\]", device)
            if bracket and "/" in bracket.group(1):          # one chip, several products (XT / XTX / GRE): don't guess
                return f"{short} {device[:bracket.start()].strip() or bracket.group(1)}"
            return f"{short} {bracket.group(1) if bracket else device}"
        except Exception:
            pass
    return fallback.get(vendor, "GPU")


class GPU:
    """Reads one graphics card. stats() -> use / temp / clock, and vram = "used / total" ONLY for cards that
    have memory of their own (NVIDIA, AMD). Integrated Intel graphics share the RAM, so vram stays None there
    and the widget hides the VRAM row."""

    def __init__(self):
        self.card, self.vendor = pick_gpu()
        self.title = gpu_title(self.card, self.vendor) if self.card else "No GPU found"
        self.last_rc6 = None  # (timestamp, residency_ms) for Intel utilisation
        self.nv_cache = (0.0, None)   # nvidia-smi is a whole process: ask it every 2 s at most

    def stats(self):
        out = {"use": NA, "temp": NA, "vram": None, "clock": NA}
        if not self.card:
            return out
        dev = self.card + "/device"
        if self.vendor == "0x1002":
            self._amd(dev, out)
        elif self.vendor == "0x10de":
            self._nvidia(dev, out)
        elif self.vendor == "0x8086":
            self._intel(out)
        return out

    @staticmethod
    def amd_has_dedicated_vram(dev):
        """True for a graphics card with its own memory, False for an APU that borrows system RAM.
        amdgpu names the memory maker only on real cards; as a fallback, 2 GB or more counts as dedicated."""
        total = read_int(dev + "/mem_info_vram_total") or 0
        maker = (read(dev + "/mem_info_vram_vendor", "") or "").strip().lower()
        if maker and maker != "unknown":
            return total > 0
        return total >= 2 * GIB

    @staticmethod
    def _amd(dev, out):
        busy = read_int(dev + "/gpu_busy_percent")
        if busy is not None:
            out["use"] = f"{busy}%"
        if GPU.amd_has_dedicated_vram(dev):
            used, total = read_int(dev + "/mem_info_vram_used"), read_int(dev + "/mem_info_vram_total")
            out["vram"] = f"{used / GIB:.2f} GB / {fmt(total / GIB, 0)} GB" if used is not None and total else NA
        for hw in glob.glob(dev + "/hwmon/hwmon*"):
            t = read_int(hw + "/temp1_input")
            if t is not None:
                out["temp"] = f"{t / 1000:.0f}°C"
                break
        m = re.search(r"(\d+)\s*[Mm][Hh]z\s*\*", read(dev + "/pp_dpm_sclk", "") or "")
        if m:
            out["clock"] = f"{m.group(1)} MHz"

    def _nvidia(self, dev, out):
        out["vram"] = NA                       # NVIDIA cards have their own memory (row stays, N/A if unreadable)
        # Don't poke a sleeping laptop dGPU - it would wake it up and drain the battery.
        if read(dev + "/power/runtime_status") == "suspended":
            out.update(use="Asleep", temp="Asleep", vram="Asleep", clock="Asleep")
            return
        if not shutil.which("nvidia-smi"):
            return
        now = time.monotonic()
        if now - self.nv_cache[0] < 2 and self.nv_cache[1]:
            out.update(self.nv_cache[1])
            return
        try:
            line = subprocess.run(
                ["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu,memory.used,memory.total,clocks.gr",
                 "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=3).stdout.strip()
            use, temp, used, total, clock = [x.strip() for x in line.splitlines()[0].split(",")]
        except Exception:
            return

        def number(text):                      # nvidia-smi prints "[N/A]" for what a card can't report
            try:
                return float(text)
            except ValueError:
                return None
        got = {}
        if number(use) is not None:
            got["use"] = f"{number(use):.0f}%"
        if number(temp) is not None:
            got["temp"] = f"{number(temp):.0f}°C"
        if number(used) is not None and number(total):
            got["vram"] = f"{number(used) / 1024:.2f} GB / {fmt(number(total) / 1024, 0)} GB"
        if number(clock) is not None:
            got["clock"] = f"{number(clock):.0f} MHz"
        self.nv_cache = (now, got)
        out.update(got)

    def _intel(self, out):
        # Integrated: no own memory -> vram stays None (row hidden).
        base = self.card
        for p in (base + "/gt_cur_freq_mhz", base + "/gt/gt0/rps_cur_freq_mhz",
                  base + "/device/tile0/gt0/freq0/cur_freq"):
            mhz = read_int(p)
            if mhz is not None:
                out["clock"] = f"{mhz} MHz"
                break
        # Intel exposes no "busy %" file. Time spent OUT of the RC6 sleep state is
        # a good approximation, so we show that (marked with ~).
        for p in (base + "/gt/gt0/rc6_residency_ms", base + "/power/rc6_residency_ms",
                  base + "/device/tile0/gt0/gtidle/idle_residency_ms"):
            rc6 = read_int(p)
            if rc6 is not None:
                now = time.monotonic()
                if self.last_rc6 and now > self.last_rc6[0]:
                    asleep = (rc6 - self.last_rc6[1]) / ((now - self.last_rc6[0]) * 1000)
                    out["use"] = f"~{max(0, min(100, round(100 * (1 - asleep))))}%"
                self.last_rc6 = (now, rc6)
                break


def gpu_use_text(g):
    """'37% · 1350 MHz' - utilisation and clock share one row; 'Asleep' stands alone."""
    if g["use"] == "Asleep":
        return "Asleep"
    parts = [x for x in (g["use"], g["clock"]) if x != NA]
    return " · ".join(parts) or NA


# ─────────────────────────── RAM / network ───────────────────────────
def ram_info():
    info = {}
    for line in (read("/proc/meminfo", "") or "").splitlines():
        key, _, rest = line.partition(":")
        info[key] = int(rest.split()[0])          # kB
    total, avail = info.get("MemTotal", 0), info.get("MemAvailable", 0)
    used = total - avail
    text = f"{used / 1048576:.1f} / {fmt(total / 1048576, 1)} GB"
    return text, (100 * used / total if total else 0)


def disk_rows(hidden=(), limit=4):
    """One row per mounted drive: [{name, val, pct, mount}]. Always at least one row (the root filesystem)."""
    found = drives.find_drives(hidden=hidden) or [d for d in [drives.fallback_root()] if d]
    if not found:
        return [{"name": "Disk:", "val": NA, "pct": 0, "mount": "/"}]
    return drives.rows(found, size_pair, limit)


def has_battery():
    return any(read_int(b + "/capacity") is not None for b in glob.glob("/sys/class/power_supply/BAT*"))


def has_vram():
    """Does the graphics card have memory of its own (so the VRAM row exists)? Reads sysfs only - never wakes a
    sleeping laptop GPU. NVIDIA: yes. AMD: only real cards, not APUs. Intel: shares the RAM."""
    card, vendor = pick_gpu()
    if not card:
        return False
    if vendor == "0x10de":
        return True
    if vendor == "0x1002":
        return GPU.amd_has_dedicated_vram(card + "/device")
    return False


def battery():
    for bat in sorted(glob.glob("/sys/class/power_supply/BAT*")):
        cap, status = read_int(bat + "/capacity"), read(bat + "/status", "")
        if cap is not None:
            icon = {"Charging": "charging", "Full": "full"}.get(status, "on battery")
            return f"{cap}% · {icon}", cap
    return "", 0


def net_totals():
    rx = tx = 0
    for iface in glob.glob("/sys/class/net/*"):
        if not os.path.exists(iface + "/device"):   # skips lo, docker, veth, VPNs, bridges...
            continue
        rx += read_int(iface + "/statistics/rx_bytes") or 0
        tx += read_int(iface + "/statistics/tx_bytes") or 0
    return rx, tx


def pc_flags(pcfg):
    """{'show_cpu': True, ...} for every switch in [pc]."""
    return {f"show_{k}": bool(pcfg.get(f"show_{k}", True)) for k in PC_SHOW_KEYS}


def relayout():
    """Rebuild the window for the new number of drives, then let eww restart this script."""
    from apply_config import apply
    try:
        apply()
        reload_widget()
    except Exception as exc:                          # never let a layout problem take the stats down
        print(f"pcstats: relayout failed: {exc}", flush=True)


def main():
    cfg = load_config()
    flags = pc_flags(cfg.get("pc", {}))
    hidden, limit = disk_hidden(cfg), disk_limit(cfg)
    layout_rows, changed_since = drives.count(hidden, limit), None     # drive rows the current layout has room for
    disks, disks_at = [], -99.0                                       # drive list, re-read every few seconds only
    # A hidden GPU block is not even read: no nvidia-smi calls, no waking of a sleeping laptop GPU.
    need_gpu = flags["show_gpu_use"] or flags["show_gpu_temp"] or flags["show_vram"]
    cpu_name, gpu = cpu_title(), GPU()
    temp_path = find_cpu_temp_input()
    prev_cpu, prev_net, prev_t = cpu_times(), net_totals(), time.monotonic()
    time.sleep(1)

    while True:
        started = time.monotonic()
        total, idle = cpu_times()
        d_total, d_idle = total - prev_cpu[0], idle - prev_cpu[1]
        usage = 100 * (1 - d_idle / d_total) if d_total > 0 else 0
        prev_cpu = (total, idle)

        temp_raw = read_int(temp_path) if temp_path else None
        rx, tx = net_totals()
        dt = max(started - prev_t, 0.001)
        down = max(0, rx - prev_net[0]) / 1048576 / dt
        up = max(0, tx - prev_net[1]) / 1048576 / dt
        prev_net, prev_t = (rx, tx), started

        g = gpu.stats() if need_gpu else {"use": NA, "temp": NA, "vram": None, "clock": NA}
        ram, ram_p = ram_info()
        if started - disks_at >= 3:
            disks, disks_at = disk_rows(hidden, limit), started
        if len(disks) != layout_rows and flags["show_disk"]:
            # A drive was plugged in or removed: the layout has to grow or shrink to fit. Wait a few seconds so a
            # drive that is only passing through (or still mounting) does not trigger a redraw.
            changed_since = changed_since or started
            if started - changed_since >= 4:
                relayout()                               # eww normally restarts this script right here
                layout_rows, changed_since = len(disks), None   # ...and if it did not, carry on and try only once
        else:
            changed_since = None
        bat, _ = battery()
        mhz, mhz_max = cpu_clock()
        uptime = duration(float((read("/proc/uptime", "0") or "0").split()[0]))
        emit({
            "cpu_title": cpu_name,
            "cpu_use": f"{usage:.0f}%", "cpu_p": round(usage),
            "cpu_clock": clock_pair(mhz, mhz_max),
            "cpu_temp": f"{temp_raw / 1000:.0f}°C" if temp_raw is not None else NA,
            "uptime": uptime,
            "gpu_title": gpu.title,
            "gpu_use": gpu_use_text(g), "gpu_temp": g["temp"],
            "has_vram": g["vram"] is not None, "vram": g["vram"] or NA,
            "ram": ram, "ram_p": round(ram_p),
            "disks": disks,
            "has_battery": bool(bat), "battery": bat,
            "down": f"{down:.2f} MB/s",
            "up": f"{up:.2f} MB/s",
            **flags,
        })
        time.sleep(max(0.2, 1 - (time.monotonic() - started)))


if __name__ == "__main__":
    main()
