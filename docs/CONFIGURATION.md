# Configuration

Easiest: **`stats-widget config`** (settings window). Everything below is what it edits:
`~/.config/stats-widget/config.toml` (created on first start). After hand-editing run `stats-widget restart`.

```toml
[general]
use_24h = false
week_start = "sun"            # mon tue wed thu fri sat sun
weekend    = ["fri", "sat"]   # drawn red; any days, [] = none

[layout]                      # which blocks exist - all true by default
show_server   = true          # left column: Server Stats (false if you have no server)
show_clock    = true          # middle column, top: time and date
show_weather  = true          # middle column, middle
show_calendar = true          # middle column, bottom
show_pc       = true          # right column: PC Stats

[server]
urls   = ["http://192.168.0.123/stats.php", "http://rayaz.netbird.cloud/stats.php"]
labels = ["Home network", "Remote (NetBird)"]
token  = ""
interval = 1.0
timeout = 1.5
retry_primary = 20
name           = ""                 # shown instead of the server's hostname
system_label   = "System"
system_path    = ""                 # "" = the server's own setting (normally "/")
storage_paths  = []                 # e.g. ["/raids", "/mnt/media"]; [] = what the server is set up for / detects
storage_labels = []                 # names for those paths, same order ("" = automatic)
net_interfaces = []                 # e.g. ["enp3s0"]; [] = all physical network cards
show_uptime = true                  # also show_cpu_clock, show_cpu, show_temp, show_ram, show_swap, show_system, show_storage, show_network

[pc]                                # PC Stats column: true / false per row
show_cpu = true                     # CPU usage bar
show_cpu_clock = true
show_cpu_temp = true
show_uptime = true
show_gpu_use = true                 # GPU utilisation + clock
show_gpu_temp = true
show_vram = true                    # only cards with their own memory have this row anyway
show_ram = true
show_disk = true                    # every mounted drive: internal disks, data partitions, USB sticks
disk_max = 4                        # most drives listed (1-8); more drives make the layout a little smaller
disk_hide = []                      # mount points to leave out, e.g. ["/mnt/backup", "/mnt/old"]
show_battery = true                 # only laptops have this row anyway
show_network = true

[weather]
display_name = "Dhaka, Bangladesh"
latitude = 23.7643863
longitude = 90.3890144
units = "metric"
refresh_minutes = 10

[position]
anchor = "top left"
x = 40
y = 40
monitor = 0
layer = "bottom"

[appearance]
background_opacity = 100
width  = 800
height = 420
theme      = "classic"        # 38 looks, see THEMES.md (stats-widget theme)
font       = ""               # "" = the theme's font
title_font = ""
font_scale = 100              # % on top of the theme
icons      = ""               # "" | "material" | "tzl"

[colors]                      # optional per-colour overrides, e.g. bg = "#101820"
```

| Key | Meaning |
|---|---|
| `server.urls` | stats.php addresses in order of preference. The first that answers is used. |
| `server.labels` | name shown for each address (`rayaz · Home network`). |
| `server.retry_primary` | while on a fallback address, how often (seconds) to test the first one again. |
| `server.timeout` | seconds before an address counts as down (probes of the preferred address use at most 1 s). |
| `server.token` | sent as `?key=…`; must match `token` in the server's `stats.config.php`. |
| `general.week_start` / `general.weekend` | First calendar column and the red days. Countries differ: `["sat", "sun"]`, `["fri"]`, `[]` all work. |
| `server.storage_paths` | Folders on the **server** to show as storage bars (up to 4). Sent to `stats.php` with every request. Empty = the server's own `raid_paths` / auto-detect. An unreachable path is shown as *Not reachable*. |
| `server.storage_labels` | Names for those rows. Empty = automatic (*RAID*, *ZFS*, folder name). |
| `server.system_path` / `system_label` | Which disk the *System* row measures, and its name. |
| `server.net_interfaces` | Network cards whose traffic is summed. Empty = all physical cards. |
| `server.name` | Text shown in the first title bar instead of the server's hostname. |
| `server.show_*` | Hide any row you do not want: `uptime`, `cpu_clock`, `cpu`, `temp`, `ram`, `swap`, `system`, `storage`, `network`. A block with nothing left disappears with its heading. |
| `pc.show_*` | The same for the PC Stats column: `cpu`, `cpu_clock`, `cpu_temp`, `uptime`, `gpu_use`, `gpu_temp`, `vram`, `ram`, `disk`, `battery`, `network`. Also in `stats-widget config` → *PC data*. A hidden GPU block is not read at all (no `nvidia-smi` calls, a sleeping laptop GPU is left alone). |
| `pc.disk_max` / `pc.disk_hide` | The PC column lists **every mounted drive** (not just `/`): internal disks, data partitions, USB sticks. One row per filesystem (btrfs subvolumes and bind mounts count once). Skipped: boot/EFI partitions, network shares, Docker/snap/loop mounts, tmpfs. Names come from the volume label, else the folder name; `/` is *System* (a single drive keeps the name *Disk*). `disk_max` caps the list (1-8); `disk_hide` lists mount points to leave out. When a drive is plugged in or removed the layout resizes itself after a few seconds. |
| `weather.*` | Open-Meteo, no key. `stats-widget config` → Weather has a city search that fills in the coordinates. |
| `position.anchor` | `top left`, `top center`, `top right`, `center left`, `center`, `center right`, `bottom left`, `bottom center`, `bottom right`. |
| `position.x / y` | pixels from the anchored edge. |
| `position.monitor` | `0` = first screen, `1` = second, or a name such as `"DP-1"`. |
| `position.layer` | Wayland only: `bottom` (above wallpaper, below windows), `bg`, `fg`, `overlay`. X11 ignores it. |
| `appearance.background_opacity` | 0-100 %. |
| `appearance.width / height` | Widget size in pixels (default 800 × 420; allowed 50-300 % of the 795 × 475 design, i.e. 398-2385 × 238-1425). All text, icons and spacing scale with it. With different proportions the text follows the smaller side. Easiest: `stats-widget size 120%`. |

> Python < 3.11 uses a small built-in TOML reader: keep arrays on **one line**.

> Extra storage rows and extra drives need vertical room: with more than one the whole layout is shrunk a little so it still fits the window
> (raise *Size %* to compensate). Hidden rows give the room back.
> The server may refuse widget-chosen paths (`allow_client_config = false` in `stats.config.php`); then the server's own settings apply.

## Turning blocks off

Set any `[layout]` switch to `false` (or use the **Sections** tab in `stats-widget config`) and run `stats-widget restart`.
The block is not drawn and its data is not fetched: no server requests without a server, no weather lookups without
weather. The separators close up, and the window shrinks to fit what is left: a missing column takes its width away, and
when the remaining columns are shorter the window gets shorter too. `width` / `height` under `[appearance]` are the size
with every block on, so the scale of everything stays the same. If you switch every block off, all of them stay on
(use `stats-widget stop` to stop the widget).

## Moving the widget
Right-click the widget → drag the ghost → **Enter** (or double-click) to save, **Esc** to cancel, arrow keys nudge (Shift = 10 px).
Same thing: `stats-widget move`, or *Position → Drag to place* in the settings window.
On Wayland the tool is a layer-shell surface so coordinates match your panels exactly; on X11 it is a full-screen window.

## Themes, colours, fonts
Choose a look with `stats-widget theme` / `stats-widget config` → *Theme* (full list and options: [THEMES.md](THEMES.md)).
Single colours: `[colors]` in `config.toml`. Shapes and fonts of the themes live in `scripts/themes.py`; the stylesheet is `eww.scss`
(it reads the generated `theme.scss`) and the layout `eww.yuck.in`. Sizes in those files are written for the 795 × 475 design size
and scaled automatically (`sx() sy() sf()` in scss, `{{x:249}}` in the layout). Updating replaces these files - keep changes in a fork, or copy them elsewhere.

## Which files are generated
`window.yuck`, `theme.scss` and `eww.yuck` are written from `config.toml` every time the widget starts. Do not edit them.
