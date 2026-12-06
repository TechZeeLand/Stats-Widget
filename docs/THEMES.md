# Themes

Pick one in `stats-widget config` → **Theme**, with `stats-widget theme <name>`, or in `config.toml`:

```toml
[appearance]
theme = "nord"
```

38 themes. Fonts marked ◦ come from [fonts.rayaz.org](https://fonts.rayaz.org): run `stats-widget fonts` once (the bundled Alata shows until then).

| Key | Name | Mode | Font (heading + text) | Colours (bg · bar · text · accent) | Note |
|---|---|---|---|---|---|
| `classic` | Classic | dark | Alata | `#000000` `#ffffff` `#ffffff` `#ffffff` | The original: black with white bars. |
| `classic-light` | Classic Light | light | Alata | `#ffffff` `#000000` `#000000` `#000000` | The original, inverted: white with black bars. |
| `outline` | Outline | dark | Alata | `#000000` `#000000` `#ffffff` `#ffffff` | No filled bars: thin lines on black, everything in white. |
| `ink` | Ink on Paper | light | ◦ Young Serif + Source Sans Pro | `#f4ecd8` `#2b2118` `#2b2118` `#2b2118` | Warm paper, black ink, serif headings. |
| `midnight` | Midnight | dark | ◦ Metropolis | `#0b1220` `#22d3ee` `#e6edf7` `#22d3ee` | Deep navy with a cyan accent. |
| `nord` | Nord | dark | ◦ Roboto | `#2e3440` `#88c0d0` `#eceff4` `#88c0d0` | Cool arctic blues and greys. |
| `dracula` | Dracula | dark | ◦ Open Sans | `#282a36` `#bd93f9` `#f8f8f2` `#bd93f9` | Purple and pink on charcoal. |
| `solarized-dark` | Solarized Dark | dark | ◦ Source Sans Pro | `#002b36` `#268bd2` `#eee8d5` `#2aa198` | Ethan Schoonover's classic, dark side. |
| `gruvbox` | Gruvbox Dark | dark | ◦ Roboto Slab | `#282828` `#d79921` `#ebdbb2` `#d79921` | Warm retro browns and oranges. |
| `catppuccin-mocha` | Catppuccin Mocha | dark | ◦ Montserrat | `#1e1e2e` `#cba6f7` `#cdd6f4` `#cba6f7` | Soft pastel on a dark mocha base. |
| `catppuccin-macchiato` | Catppuccin Macchiato | dark | ◦ Montserrat | `#24273a` `#8aadf4` `#cad3f5` `#8aadf4` | The slightly lighter Catppuccin, in blue. |
| `tokyo-night` | Tokyo Night | dark | ◦ Open Sans | `#1a1b26` `#7aa2f7` `#c0caf5` `#7aa2f7` | Neon city after dark. |
| `rose-pine` | Rosé Pine | dark | ◦ Metropolis | `#191724` `#ebbcba` `#e0def4` `#c4a7e7` | All natural pine, faux fur and a bit of soho vibes. |
| `one-dark` | One Dark | dark | ◦ Roboto | `#282c34` `#61afef` `#abb2bf` `#61afef` | Atom's evergreen dark theme. |
| `monokai` | Monokai | dark | ◦ Source Sans Pro | `#272822` `#a6e22e` `#f8f8f2` `#a6e22e` | High-contrast classic: lime, orange and pink. |
| `everforest` | Everforest | dark | ◦ Aileron | `#2d353b` `#a7c080` `#d3c6aa` `#a7c080` | Green forest tones, easy on the eyes. |
| `kanagawa` | Kanagawa | dark | ◦ Young Serif + Caladea | `#1f1f28` `#7e9cd8` `#dcd7ba` `#7e9cd8` | Colours of Hokusai's Great Wave. |
| `github-dark` | GitHub Dark | dark | ◦ Open Sans | `#0d1117` `#1f6f30` `#e6edf3` `#2f81f7` | Familiar, calm and readable. |
| `material-ocean` | Material Ocean | dark | ◦ Roboto | `#0f111a` `#82aaff` `#eeffff` `#82aaff` | Deep sea blue with candy accents. |
| `ayu-mirage` | Ayu Mirage | dark | ◦ Source Sans Pro | `#1f2430` `#ffcc66` `#cccac2` `#73d0ff` | Dusky blue-grey with golden highlights. |
| `solarized-light` | Solarized Light | light | ◦ Source Sans Pro | `#fdf6e3` `#2075b3` `#073642` `#2aa198` | Ethan Schoonover's classic, light side. |
| `catppuccin-latte` | Catppuccin Latte | light | ◦ Montserrat | `#eff1f5` `#8839ef` `#4c4f69` `#8839ef` | The light Catppuccin: creamy pastel. |
| `rose-pine-dawn` | Rosé Pine Dawn | light | ◦ Metropolis | `#faf4ed` `#d7827e` `#575279` `#907aa9` | The light Rosé Pine: warm and gentle. |
| `github-light` | GitHub Light | light | ◦ Open Sans | `#ffffff` `#0969da` `#1f2328` `#0969da` | Clean white with a blue accent. |
| `sakura` | Sakura | light | ◦ Coolvetica | `#fff1f5` `#c4305a` `#4a2540` `#e0607e` | Pale cherry-blossom pink with plum text. |
| `terminal` | Terminal Green | dark | DejaVu Sans Mono | `#050805` `#050805` `#33ff66` `#33ff66` | Green phosphor on black, monospace. |
| `amber-crt` | Amber CRT | dark | DejaVu Sans Mono | `#120a00` `#120a00` `#ffb000` `#ffb000` | Old-school amber monitor, monospace. |
| `blueprint` | Blueprint | dark | ◦ Expressway | `#0b3d91` `#0b3d91` `#e8f1ff` `#e8f1ff` | White technical lines on drawing-board blue. |
| `retro-70s` | Retro 70s | dark | ◦ TeX Gyre Adventor | `#2b1a10` `#e8871e` `#f6e3c4` `#e8871e` | Brown, orange and mustard with a geometric face. |
| `neon-night` | Neon Night | dark | ◦ Good Times + Expressway | `#07050f` `#07050f` `#e8e6ff` `#00f0ff` | Cyan and magenta glow on near-black. |
| `vice-city` | Vice City | dark | ◦ Pricedown + Open Sans | `#1b0f3a` `#ff4fa8` `#fff0fa` `#27e6d4` | Pink and turquoise sunset with a poster headline face. |
| `cyber-grid` | Cyber Grid | dark | ◦ Ethnocentric + Expressway | `#0a0e14` `#fcee0a` `#d7e3f0` `#fcee0a` | Sci-fi yellow and teal with a wide display face. |
| `comic-pop` | Comic Pop | light | ◦ Luckiest Guy + Open Sans | `#fff6c9` `#d62a1a` `#1a1a1a` `#ff3d2e` | Chunky headlines on bright yellow. |
| `gothic` | Gothic | dark | ◦ UnifrakturMaguntia + Amiri | `#140a0c` `#7a1620` `#ecdcc8` `#b3202e` | Blackletter headings on a candle-lit dark red. |
| `glass` | Glass | dark | ◦ Montserrat | `#0e1116` `#ffffff26` `#ffffff` `#ffffff` | See-through dark panels with soft round bars. |
| `frosted` | Frosted | light | ◦ Montserrat | `#f5f8ff` `#10203a1f` `#10203a` `#2f6fed` | Light, airy frosted glass with dark text. |
| `mono-slate` | Mono Slate | dark | ◦ Roboto | `#1c1e21` `#3a3e44` `#d9dce0` `#9aa3ad` | Calm grey on grey. Nothing shouts. |
| `forest-light` | Meadow | light | ◦ Aileron | `#f3f8ee` `#257a43` `#1d3a26` `#2f8f4e` | Fresh greens on a light, sunny base. |

## Tuning a theme

```toml
[appearance]
theme      = "catppuccin-mocha"
font       = "Roboto"      # any installed family; "" = the theme's own
title_font = ""            # headings, clock, big temperature
font_scale = 100           # text size in %, on top of the theme's (wide fonts are already shrunk)
icons      = "tzl"         # "" = theme default | "material" (bundled) | "tzl" (icons.rayaz.org, cached after first download)

[colors]                   # override single colours (hex: #rgb, #rrggbb, #rrggbbaa)
bg   = "#101820"
fill = "#ff8800"
```

Colour keys: `bg frame sep bar on_bar fg dim grey weekend weekend_bar ok warn track fill fill_end hot today icon`.
`background_opacity` multiplies the theme's own background transparency. After editing by hand run `stats-widget reload`.

## Fonts and icons

* `stats-widget fonts` downloads the current theme's fonts (`all` = every theme's, `list` = status) into
  `~/.local/share/fonts/stats-widget-themes`. Updates of the widget keep them.
* `stats-widget icons` caches the icons.rayaz.org pack in `~/.cache/stats-widget/icons`. If a download fails the widget uses the
  bundled Material icons for that start.
* If a font looks wrong, tune `font_scale`; if it shows the bundled font after install, check `fc-list | grep -i <name>` and use that exact name in `font`.
