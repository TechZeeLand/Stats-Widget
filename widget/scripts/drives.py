# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every drive that is mounted on this PC (PC Stats column) - internal disks, USB sticks, data partitions.

How a drive is recognised
  * /proc/self/mountinfo lists every mount. Only mounts backed by a real block device (or a ZFS pool) count;
    tmpfs, proc, overlay, squashfs, loop devices, network shares ... are skipped. (A dead NFS/SMB share can
    freeze statvfs() for minutes, which would freeze the whole widget - so network mounts are never touched.)
  * One physical filesystem is shown once, however often it is mounted: btrfs subvolumes (/ and /home on
    Fedora), bind mounts and Docker's /etc/hosts-style file mounts collapse into a single row.
  * Boot/EFI partitions, container storage and snap images are skipped - they are noise, not "drives".
  * The name is the volume label when there is one (/dev/disk/by-label), else the folder name of the mount.

Only the standard library is used."""
import os
import re

GIB = 1024 ** 3

# Mount points that are part of the OS plumbing, not something to look at.
SKIP_MOUNTS = ("/boot", "/boot/efi", "/efi", "/boot/firmware", "/boot/grub", "/recovery")
SKIP_PREFIXES = ("/var/lib/docker", "/var/lib/containers", "/var/lib/kubelet", "/var/lib/flatpak",
                 "/var/snap", "/snap", "/run/snapd", "/run/host", "/sysroot", "/proc", "/sys", "/dev")
# Block devices that are not storage you would put on a dashboard.
SKIP_DEVICE = re.compile(r"^/dev/(loop|ram|zram|sr|nbd|fd)\d*")
# Filesystems that are never a drive even when they sit on a block device.
SKIP_FS = {"squashfs", "iso9660", "udf", "erofs", "swap", "crypto_LUKS", "LVM2_member"}

NAME_MAX = 11          # characters of a drive name that fit next to its numbers in the column


def _unescape(text):
    """mountinfo writes a space as \\040, a tab as \\011 ..."""
    return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), text)


def read_mounts(path="/proc/self/mountinfo"):
    """-> [{mount, fs, source, root}] for every mount line."""
    out = []
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return out
    for line in lines:
        left, sep, right = line.partition(" - ")
        parts, tail = left.split(), right.split()
        if not sep or len(parts) < 5 or len(tail) < 2:
            continue
        out.append({"root": _unescape(parts[3]), "mount": _unescape(parts[4]),
                    "fs": tail[0], "source": _unescape(tail[1])})
    return out


def volume_labels(by_label="/dev/disk/by-label"):
    """{'/dev/sdb1': 'Backup', ...} from the udev symlinks (readable by everybody)."""
    labels = {}
    try:
        names = os.listdir(by_label)
    except OSError:
        return labels
    for name in names:
        try:
            dev = os.path.realpath(os.path.join(by_label, name))
        except OSError:
            continue
        # udev escapes odd characters as \x20
        labels[dev] = re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), name)
    return labels


def _is_candidate(m):
    mount, fs, source = m["mount"], m["fs"], m["source"]
    if fs in SKIP_FS or mount in SKIP_MOUNTS:
        return False
    if any(mount == p or mount.startswith(p + "/") for p in SKIP_PREFIXES):
        return False
    if fs == "zfs":
        return True
    if not source.startswith("/dev/") or SKIP_DEVICE.match(os.path.realpath(source)):
        return False
    return os.path.isdir(mount)             # a file mount (Docker's /etc/hosts) is not a drive


def _identity(m):
    """What makes two mounts 'the same drive': the device (btrfs subvolumes share one), or the ZFS pool."""
    if m["fs"] == "zfs":
        return "zfs:" + m["source"].split("/")[0]
    return os.path.realpath(m["source"])


def _usage(mount):
    """(used_gb, total_gb) like `df` (reserved blocks count as used), or None when the mount can't be read."""
    try:
        st = os.statvfs(mount)
    except OSError:
        return None
    if not st.f_blocks:
        return None
    total = st.f_blocks * st.f_frsize / GIB
    used = total - st.f_bavail * st.f_frsize / GIB
    return used, total


def short_name(text, limit=NAME_MAX):
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def find_drives(mounts=None, labels=None, hidden=(), usage=_usage):
    """All drives, system disk first -> [{mount, source, fs, label, used, total}]. `hidden` = mount points to skip."""
    mounts = read_mounts() if mounts is None else mounts
    labels = volume_labels() if labels is None else labels
    hide = {str(h).rstrip("/") or "/" for h in hidden if str(h).strip()}
    chosen = {}                                          # identity -> best mount for that drive
    for m in mounts:
        if m["mount"].rstrip("/") in hide or not _is_candidate(m):
            continue
        key = _identity(m)
        old = chosen.get(key)
        # prefer "/", then the shortest path (the most "official" place of the drive)
        if old is None or (m["mount"] == "/") or (old["mount"] != "/" and len(m["mount"]) < len(old["mount"])):
            chosen[key] = m
    drives, seen = [], set()
    for key, m in chosen.items():
        u = usage(m["mount"])
        if not u:
            continue
        # a multi-device btrfs / ZFS pool shows up once per member: same numbers = same pool
        sig = (m["fs"], round(u[1], 3), round(u[0], 3)) if m["fs"] in ("btrfs", "zfs") else None
        if sig and sig in seen:
            continue
        seen.add(sig)
        drives.append({"mount": m["mount"], "source": m["source"], "fs": m["fs"],
                       "label": labels.get(os.path.realpath(m["source"]), ""), "used": u[0], "total": u[1]})
    drives.sort(key=lambda d: (d["mount"] != "/", d["mount"].lower()))
    return drives


def display_name(d, only_one):
    if only_one:
        return "Disk"                                     # the label this widget always used for a single disk
    if d["mount"] == "/":
        return "System"
    name = d["label"] or os.path.basename(d["mount"].rstrip("/")) or os.path.basename(d["source"]) or "Drive"
    return short_name(name[:1].upper() + name[1:])


def rows(drives, size_pair, limit=4):
    """Drives -> the rows the widget draws: [{name, val, pct, mount}], at most `limit`, names made unique."""
    shown = drives[:max(1, limit)]
    out, used_names = [], {}
    for d in shown:
        name = display_name(d, len(shown) == 1 and len(drives) == 1)
        used_names[name] = used_names.get(name, 0) + 1
        if used_names[name] > 1:                          # two drives called "Data" -> "Data 2"
            name = short_name(f"{name} {used_names[name]}")
        pct = 100 * d["used"] / d["total"] if d["total"] else 0
        out.append({"name": name + ":", "val": size_pair(d["used"], d["total"]), "pct": round(pct),
                    "mount": d["mount"]})
    return out


def count(hidden=(), limit=4):
    """How many rows the layout must reserve right now (at least 1)."""
    return max(1, min(len(find_drives(hidden=hidden)), max(1, limit)))


def fallback_root():
    """Containers and odd systems have no block device to show; the root filesystem still tells something."""
    u = _usage("/")
    return {"mount": "/", "source": "", "fs": "", "label": "", "used": u[0], "total": u[1]} if u else None
