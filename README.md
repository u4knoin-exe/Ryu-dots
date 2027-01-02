<div align="center">

```
   ┌─┐┬ ┬┬ ┬   ┌┬┐┌─┐┌┬┐┌─┐
   ├┬┘└┬┘│ │─── │││ │ │ └─┐
   ┴└─ ┴ └─┘  ─┴┘└─┘ ┴ └─┘
```

**minimal · monochrome · glass**

A Hyprland rice written in Lua, themed from one palette file, restorable on any distro with one command.

![Hyprland](https://img.shields.io/badge/Hyprland-0.55%2B-e8e8e8?style=flat-square&labelColor=0a0a0a)
![Config](https://img.shields.io/badge/config-Lua-e8e8e8?style=flat-square&labelColor=0a0a0a)
![Theme](https://img.shields.io/badge/theme-monochrome-e8e8e8?style=flat-square&labelColor=0a0a0a)
![Stars](https://img.shields.io/github/stars/u4knoin-exe/Ryu-dots?style=flat-square&labelColor=0a0a0a&color=e8e8e8)

</div>

---

## Preview

<table>
  <tr>
    <td><img src="assets/preview/desktop.png" alt="desktop"></td>
    <td><img src="assets/preview/board.png" alt="dashboard (ryu-board)"></td>
  </tr>
  <tr>
    <td align="center"><sub>desktop</sub></td>
    <td align="center"><sub>dashboard (ryu-board)</sub></td>
  </tr>
  <tr>
    <td><img src="assets/preview/pulse.png" alt="Pulse bar"></td>
    <td><img src="assets/preview/wallpaper.png" alt="wallpaper picker"></td>
  </tr>
  <tr>
    <td align="center"><sub>Pulse bar</sub></td>
    <td align="center"><sub>wallpaper picker</sub></td>
  </tr>
  <tr>
    <td><img src="assets/preview/launcher.png" alt="launcher"></td>
    <td><img src="assets/preview/lock.png" alt="lockscreen"></td>
  </tr>
  <tr>
    <td align="center"><sub>launcher</sub></td>
    <td align="center"><sub>lockscreen</sub></td>
  </tr>
</table>

## What's inside

| | |
|---|---|
| **Compositor** | Hyprland (Lua config, split into small modules) |
| **Bar** | Waybar in five switchable styles: the full-width flat glass bar, a floating minimal island, **Pulse** — three detached glass capsules — **Island** — a compact, fully-rounded dynamic-island pill floating top-centre: workspaces are tiny dots with the active one as a glowing accent dash, a small clock tucked beside them, and a full right-hand cluster of compact media, weather, CPU/RAM sparkline, keyboard layout, DND/night toggles, network, volume, battery and app tray — or **Pills** — floating liquid-glass capsules: a minimal numeric workspace rail where the active workspace becomes a single accent pill, a focused-window capsule, an inverted accent clock + date pill, compact now-playing/weather/telemetry capsules, and a grouped status capsule of nested micro-pills (keyboard layout, DND, night light, network, volume, tray and an accent battery pill). Pulse has workspace chips (each bar tracks its own monitor on multi-monitor setups), focused-window title, seconds clock, now-playing, a live CPU/RAM sparkline, a weather chip (glyph + temperature; left-click opens the board, right-click opens the control center, middle-click refreshes from wttr.in), keyboard-layout badge (click cycles layouts through `ryu-status layout cycle`, right-click opens the control center) and DND/night-light toggles; Island and Pills reuse the weather chip, media module and status controls. Every style follows the active palette, so wallpaper-derived palettes tint the capsules, borders and accents to match the current wallpaper. All have auto / always / hidden modes (`Super + B`); cycle styles anytime with `Super + Shift + B` |
| **Launcher** | Rofi compact glass panel: 440 px square window showing 7 rows, accent underline search, quiet rows with a left accent bar on the selection |
| **Terminal** | Kitty with Iosevka Nerd Font: glass opacity 0.72, quiet borders, flat separator tabs, beam cursor trail, cwd shortcuts and font zoom |
| **Fastfetch** | Minimal palette-aware text block with an inline anime waifu portrait (kitty graphics protocol); `ryu-waifu` picks, fetches or generates new logos |
| **Lock / idle** | Hyprlock (clock and a line) or any of 40+ [qylock](https://github.com/Darkkal44/qylock) lockscreens; one `ryu-lock` for Super+L, idle and the power menu. Hypridle hides the bar at 1 min idle, starts the `ryu-saver` idle scenes at 1.5, locks at 2, dims at 5, turns the display off at 15 and suspends at 30 |
| **Notifications** | Dunst |
| **Clipboard** | `ryu-clip`: themed clipboard history picker (`Super + V`) with live search, `Ctrl + Del` to delete an entry, `Ctrl + Shift + Del` to clear the history, MIME-aware image restore, and cancel-safe copying; `--list`, `--clear`, `--delete <id>` and `--status` for scripts, watcher health check in `ryu-doctor` |
| **Prompt** | Starship two-line palette prompt: muted rail, bright path, surface pills for git + language versions; cached init for fish and bash (`ff` runs the minimal fastfetch with the current waifu logo) |
| **Night light** | hyprsunset, warm from 19:00 to 06:30 |
| **Wallpapers** | `ryu-wall`: fast GTK4 gallery picker with lazy thumbnail loading, background thumbnail builds, live search and **All / Images / Videos / Favorites** tabs (rofi fallback + `--strip` film strip). Clean 16:9 previews cropped from thumbnails that include a 6-swatch palette strip, sorted by compatibility with the active palette (`Alt + S` toggles name sort), favorites/starred filter (`Alt + F` / `Alt + A`), palette sync prompt from the current wallpaper (`Alt + C`), slideshow interval presets (`Alt + T`: 5m/15m/30m/1h/2h/4h/off), random transitions, next / prev, `--undo` / `--history` wallpaper history, animated gifs via awww and videos via optional `mpvpaper`, restores on login. Bundled: `ink`, `glass`, `ember`, `tide` |
| **Themes** | `ryu-theme`: mono, amoled, light, ember, ocean, sakura, plus wallpaper tint `wall`, wallpaper full palette `wall --full` (dark / light, live swatch preview, saved as `custom-*.env` with contrast-fitted text and accents) and your own palettes in `theme/palettes/`, switch live. Wallpaper-derived palettes are marked `adaptive=wall`, so `ryu-wall` automatically rebuilds them (keeping the active dark/light scheme) and re-renders every `.tpl` when you change wallpaper |
| **Scenes & schedule** | `ryu-profile` applies a whole desk scene in one shot (palette, wallpaper, bar style + mode, shader, animations, layout, lock); built-ins work / focus / night plus save/apply/delete of your own, `current` / `next` and a `Super + Alt + P` quick-switch. `ryu-schedule` switches palettes and optional work/night profiles automatically for day/night at fixed times or sunrise/sunset (coordinates auto-detected from the weather cache when lat/lon are empty), keeps snapshots clean, and runs a background daemon started at login |
| **Apps** | GTK3/4, Qt6, btop, fastfetch, zathura, cava, lazygit and Spotify (Spicetify theme `Ryu`) follow the palette too |
| **OSD** | square volume / brightness / mic popup (via Dunst) |
| **Capture** | annotated screenshots (satty), screen recording, color picker |
| **Now playing overlay** | `ryu-now`: a glass kitty overlay with crisp album art (kitty graphics placeholders, half-block fallback), large progress bar, controls, live cava bars and cached LRCLIB lyrics when available (`Super + Alt + M`) |
| **Dashboard** | `ryu-board`: keyboard-first overlay with filled cards, clock/calendar, weather + 3-day forecast, now playing, CPU/GPU/temp system probes, a Pomodoro with cycles, long breaks, auto-start, task-aware focus sessions (with per-task stats and a break-start action in the finish notification), a focus-history 7-day strip + streak and in-board settings, zen mode, focus desk controls (DND / night light / mute), quick notes (multi-note, checklists via `Ctrl + D` or right-click, Markdown preview, rename/delete/export, search), a command palette (`:` with fuzzy action suggestions, `:help`, history and `:focus <task>` picker), and a full searchable all-keybinds sheet (`?`) parsed live from `binds.lua`; switch between glass and brutal card themes (`Super + Tab`) |
| **Idle screensaver** | `ryu-saver`: full-screen idle scenes — clock, album art, cava, matrix, countdown and palette show; auto rotates, any key or click wakes it, the lock still fires on schedule |
| **Screen shaders** | `ryu-shader`: static Hyprland `screen_shader` modes — paper/e-ink, CRT, film grain, bloom — picked from rofi or the control center and remembered across reloads (`Super + Shift + R`) |
| **Boot splash** | `ryu-splash`: palette-matched Plymouth theme (script module, live password dialog, progress bar) plus a generated GRUB theme; preview or install with sudo |
| **Control center** | `ryu-center`: wifi, bluetooth, night light, DND, volume, animations, layout, bar mode, bar style, visualizer, now playing, board, screensaver, screen shader, boot splash preview, theme, palette schedule (with day/night profiles), active profile, wallpaper (`Super + X`, or right-click the clock) |
| **Cheat sheet** | `ryu-keys`: searchable list of every keybind, built from the comments in `binds.lua` (`Super + /`) |
| **Layouts** | dwindle or Niri-style scrolling (`Super + Shift + L`) |
| **Login screen** | `ryu-sddm`: matching SDDM theme, or any qylock login theme via `ryu-qylock sddm` (preview first, one command to undo) |
| **Animations** | `ryu-anim`: tuned snappy, smooth or off presets with custom easing curves and a slow rotating border |
| **Power menu** | `ryu-power`: lock, logout, suspend, reboot, shutdown |
| **Diagnostics** | `ryu-doctor`: packages, fonts, services, links, config errors, keybind duplicates/descriptions, plus deeper checks for stale symlinks, missing palette keys / template colors, broken palettes, missing or stale wallpaper state, board/Hyprland key conflicts and cache hygiene (stale weather cache, stale board temp files, oversized or orphaned wallpaper thumbnails); `--summary` prints compact counts, `--json` emits a machine-readable report, `--fix` repairs safe issues including hypridle |
| **Wi-Fi** | `wifi-menu`: Rofi picker on top of NetworkManager |

One palette drives everything. Change a color in `theme/palette.env`, run `./theme/apply.sh`, and Hyprland, Waybar, Kitty, Rofi, Dunst, Hyprlock and Starship all follow.

## Install

```sh
git clone https://github.com/u4knoin-exe/Ryu-dots ~/Ryu-dots
cd ~/Ryu-dots
./install.sh                    # GUI installer (whiptail); plain prompts if unavailable
./install.sh --dry-run          # preview, changes nothing
./install.sh --yes              # unattended: packages + backup + deploy
```

The installer opens a small whiptail GUI: install/repair, preview a dry run, or uninstall. A checklist lets you skip packages or the backup. It backs up your old configs (`~/ryu-backup-*.tar.gz`), moves old folders aside, installs only what is missing, and deploys to `~/.config` and `~/.local/bin`. Re-running is safe.

| Flag | Does |
|---|---|
| `--yes` | no questions (packages + backup + deploy) |
| `--dry-run` | print what would happen, change nothing |
| `--no-pkgs` | deploy configs only |
| `--uninstall` | remove linked configs and offer to restore a backup |
| `--help` | show usage |

Optional extras stay out of the installer and live in their own commands: `ryu-qylock` (lockscreens), `ryu-sddm` (login screen), `ryu-splash` (boot splash, installs with sudo) and `ryu-spicetify` (Spotify). Video wallpapers also use the optional `mpvpaper` package; everything else works without it.

Every script answers `--help` with a short usage header. `./theme/apply.sh` also installs bash, zsh and fish tab completions for all `ryu-*` commands (`~/.local/bin` links, `~/.local/share/ryu/completions/ryu.bash`, `~/.local/share/zsh/site-functions/_ryu` and `~/.config/fish/completions/ryu.fish`); bash picks them up through `~/.bashrc`, zsh gets the `fpath` block added to `~/.zshrc` once, and fish autoloads them per command.

| Distro | Packages | Notes |
|---|---|---|
| Arch / CachyOS / EndeavourOS | pacman + AUR (paru built if missing) | fully supported |
| Fedora | dnf + COPR `solopasha/hyprland` | best effort, failures are listed |
| Debian / Ubuntu | apt | Hyprland 0.55+ usually needs a separate install |
| NixOS / other | skipped | configs still deploy; NixOS prints the packages to add |

## Keybinds

<details open>
<summary><b>Everyday</b></summary>

| Key | Action |
|---|---|
| `Super + Return` | Terminal |
| `Super + Space` | Launcher |
| `Super + W` | Wallpaper picker (`+ Ctrl` for random) |
| `Super + [` / `Super + ]` | Previous / next wallpaper |
| `Super + Shift + W` | Wi-Fi menu |
| `Super + N` | Night light toggle |
| `Super + V` | Clipboard history (`Ctrl + Del` delete entry, `Ctrl + Shift + Del` clear all) |
| `Super + E` | File manager |
| `Super + L` | Lock |
| `Super + Shift + Q` | Power menu |
| `Super + Shift + A` | Animation preset (snappy, smooth, off) |
| `Print` / `Shift + Print` | Screenshot to clipboard / file |
| `Ctrl + Print` | Screenshot, then annotate |
| `Super + R` | Record a region (press again to stop) |
| `Super + Shift + C` | Color picker (copies hex) |
| `Super + Shift + T` | Theme switcher |
| `Super + B` | Toggle bar (hide / always show) |
| `Super + Shift + B` | Cycle bar style (full-width / minimal / pulse / dynamic island / pills) |
| `Super + M` | Music visualizer (cava strip) |
| `Super + Alt + M` | Now playing overlay (`ryu-now`) |
| `Super + Tab` | Dashboard: timers, notes, weather, system (`ryu-board`) |
| `Super + Shift + R` | Screen shader picker (`ryu-shader`) |
| `Super + /` | Keybind cheat sheet |
| `Super + X` | Control center |
| `Super + Shift + L` | Layout: dwindle / scrolling |
| `Super + Shift + P` | Performance mode (no blur / animations) |
| `Super + Alt + P` | Quick-switch profile (work → focus → night) |

</details>

<details>
<summary><b>Windows and workspaces</b></summary>

| Key | Action |
|---|---|
| `Super + Q` | Close window |
| `Super + F` | Fullscreen |
| `Super + Shift + F` | Toggle float |
| `Super + J` | Toggle split |
| `Super + G` | Group / ungroup window (tab group) |
| `Super + Shift + G` | Lock / unlock group |
| `Super + Alt + Arrows` | Move window into group in that direction |
| `Super + Ctrl + G` | Move window out of group |
| `Super + Alt + G` / `+ Shift` | Next / previous window in group |
| `Super + Arrows` | Move focus |
| `Super + 1..9` | Go to workspace (`+ Shift` moves the window; scroll over the bar's numbers to cycle) |
| `Super + S` | Scratchpad (`+ Shift` sends the window) |
| `Super + Mouse L/R` | Drag / resize |
| `Super + Shift + M` | Exit Hyprland |

</details>

## Wallpapers

Ryu-dots ships four generated wallpapers in `wallpapers/` — `ryu-ink.jpg` (monochrome ink wash), `ryu-glass.jpg` (soft grey glass), `ryu-ember.jpg` (warm vermilion glow) and `ryu-tide.jpg` (deep teal). The installer copies them into `~/Pictures/Wallpapers`; drop in your own alongside them. Subfolders under `~/Pictures/Wallpapers` are scanned recursively (hidden folders such as `.git` and pack preview caches are skipped), so downloaded packs can keep their category folders — nested wallpapers appear as `folder/name` in the picker and can be searched by folder name. Videos (`.mp4`, `.webm`, `.mkv`, `.mov`, `.m4v`) appear when `mpvpaper` is installed.

```sh
ryu-wall                 # open the minimal GTK4 gallery: search + All/Images/Videos/Favorites tabs
ryu-wall --strip         # legacy rofi bottom film strip instead
ryu-wall --grid          # alias for the default gallery
ryu-wall --images        # open on the Images tab (static wallpapers)
ryu-wall --videos        # open on the Videos tab
ryu-wall --sort compat   # sort by compatibility with the active palette (default)
ryu-wall --sort name     # sort by file name
ryu-wall --cache         # rebuild all thumbnails + palette swatches now
ryu-wall --next          # or --prev, --random
ryu-wall --auto 20       # change every 20 minutes (remembered); ryu-wall --auto off to stop
ryu-wall --auto-menu     # slideshow interval presets: 5m / 15m / 30m / 1h / 2h / 4h / off
ryu-wall --favorite art.png   # star/unstar a wallpaper (Alt + F in the picker)
ryu-wall --favorites          # list starred wallpapers
ryu-wall --fav                # picker filtered to starred wallpapers only (Alt + A toggles)
ryu-wall --sync-palette       # prompt: derive dark/light palette from the current wallpaper
ryu-wall --sync-palette dark  # skip the prompt and build the dark palette
ryu-wall --undo               # go back to the previous wallpaper (multi-step history)
ryu-wall --history            # print the wallpaper history, newest first
```

`ryu-wall` opens a floating, centred GTK4 gallery panel (Hyprland rule `ryu-wall`, 1240×780, never fullscreen) with a live search box, responsive thumbnail cards and tabs for **All / Images / Videos / Favorites**. The current wallpaper is centered and badged, videos carry a `▶ VIDEO` badge, and clicking a card applies it. Keyboard: `Enter` apply, `Esc` close, arrows move, `Alt + V` cycles All/Images/Videos, `Alt + R` random, `Alt + S` sort, `Alt + F` star the selection, `Alt + A` toggles favorites-only, right-click also toggles a star, `Alt + C` syncs the palette from the current wallpaper (dark/light) and `Alt + T` picks a slideshow interval. The picker uses your active palette and a plain window startup for a fast open; thumbnails load lazily as cards scroll into view, and new wallpapers render in the background after the window opens. If Python/GTK4 is unavailable it falls back to the rofi picker, and `RYU_WALL_PICKER=rofi ryu-wall` forces that fallback (or use `--strip` for the bottom film strip).

Each picker thumbnail is a 480×300 composite: the wallpaper plus a strip of its six derived palette swatches (accent, accent 2, background, surface, foreground, muted) so you can judge the theme before applying it; the gallery crops the swatch strip and shows a clean 16:9 rounded preview. Swatch/preview metadata is cached in `~/.cache/ryu-wall/{thumbs-v2,meta-v2}` as compact 8-bit PNGs (about 80–250 KB each instead of ~540 KB for the old 16-bit cache; legacy caches are converted once automatically) and built in parallel only when an image changes; `ryu-wall --cache` rebuilds or converts them synchronously. By default the picker puts wallpapers whose derived palette is closest to the active `theme/palette.env` first; `Alt + S` inside the picker (or `--sort`) toggles between compatibility and name order, and the choice is remembered. Starred wallpapers carry a `★` marker and the favorites list lives in `~/.cache/ryu-wall/favorites`.

Animated wallpapers: `.gif` files play through `awww` like static images. `.mp4`, `.webm`, `.mkv`, `.mov` and `.m4v` files appear in the picker only when `mpvpaper` is installed (AUR on Arch); they loop muted full-screen through `mpvpaper`, and their picker thumbnails come from `ffmpeg`. Switching back to an image stops `mpvpaper` and restores the awww/swaybg wallpaper.

## Themes

```sh
ryu-theme                   # menu (or Super + Shift + T): palettes + wall tint + wall full
ryu-theme ocean             # direct: mono, amoled, light, ember, ocean, sakura, custom-*
ryu-theme wall              # tint the accents from the current wallpaper (keeps the mono base)
ryu-theme wall --full       # full palette from the wallpaper, dark or light (preview + save)
ryu-theme wall --full dark  # skip the scheme picker
ryu-theme wall --full light
```

`ryu-theme wall --full` runs `ryu-palette` on the active wallpaper, shows a rofi preview with live color swatches for both the dark and light derivation, and saves the chosen palette as `theme/palettes/custom-<wallpaper>-dark.env` / `custom-<wallpaper>-light.env` (ignored by git, local to your machine). The saved palette gets a complete set of colors, scheme, GTK/icon themes and appears in the theme picker like any bundled palette. `ryu-theme wall` (non-full) keeps its lighter touch: it only tints the accent colors and remembers your wallpaper per theme.

Each palette has its own character: `mono` is silver glass, `amoled` is true black, `light` is paper daylight, `ember` is ink warmed by vermilion, `ocean` is deep teal and `sakura` is plum with blossom pink. `ryu-theme wall` keeps the mono base and tints the accent from your current wallpaper (it re-tints automatically when you pick a new one).

Wallpapers follow the theme: `ryu-wall` remembers the last wallpaper you used with each palette, and a palette you have not paired yet falls back to a matching bundled wallpaper (`ember` → ember, `ocean` → tide, `amoled` → ink, `mono` / `sakura` / `light` → glass). Switching back to a palette restores your own wallpaper for it (`wall` tint mode leaves the wallpaper alone).

Palettes live in `theme/palettes/*.env`. Copy one, change the colors, and it shows up in the menu. Switching re-renders Hyprland, Waybar, Kitty (live), Rofi, Dunst, Hyprlock, Starship, GTK, Qt, btop and flips the system dark/light setting.

### Profiles (scenes)

A profile bundles one snapshot's worth of desk state so you can jump between setups in one shot:

```sh
ryu-profile                  # list built-ins + saved profiles (active marked ●)
ryu-profile apply focus      # or simply: ryu-profile focus
ryu-profile next             # cycle work → focus → night (Super + Alt + P)
ryu-profile current          # print the active profile name
ryu-profile save desk        # save the current palette, wallpaper, bar, shader, animations, layout, lock
ryu-profile show desk
ryu-profile delete desk
ryu-profile menu             # rofi picker
```

Profiles capture palette, wallpaper (path or `keep`), bar style + visibility mode, screen shader, animation preset, layout and lock backend (`hyprlock` or `qylock:<theme>`). Built-ins are `work` (mono, full bar, snappy), `focus` (amoled, minimal bar, paper shader, animations off) and `night` (ember, pulse bar, smooth); saving a profile with a built-in name overrides it. They live in `~/.config/ryu/profiles/<name>.conf`, and applying one takes a `ryu-snapshot` first (suppressed by `RYU_PROFILE_NO_SNAPSHOT=1` / `RYU_THEME_NO_SNAPSHOT=1`), then updates each subsystem with snapshot creation suppressed for the palette step so you get one clean rollback point. The active profile is stored in `~/.config/ryu/profile.current`; `ryu-center` shows it alongside the profile and schedule rows. Profiles and `ryu-snapshot` share the same managed config tree, so save/restore includes them automatically.

### Palette schedule

`ryu-schedule` switches palettes (and optionally whole profiles) automatically for day and night:

```sh
ryu-schedule on light amoled         # enable: day palette, night palette
ryu-schedule off
ryu-schedule set mode times          # fixed times (default 07:00 / 21:00)
ryu-schedule set day-time 06:30
ryu-schedule set night-time 20:00
ryu-schedule set mode solar          # use sunrise/sunset instead
ryu-schedule set lat 48.2            # optional manual coordinates
ryu-schedule set lon 16.37           # leave empty to use the weather cache's lat/lon
ryu-schedule set day-profile work    # optional profile applied in the day block
ryu-schedule set night-profile night # optional profile applied in the night block
ryu-schedule set day-profile off     # disable profile switching for that block
ryu-schedule apply                   # force the current period now
ryu-schedule status | start | stop | restart | menu
```

The configuration is saved in `~/.config/ryu/schedule.conf` (captured by snapshots) and the daemon is started at login by `ryu-session`. In solar mode, empty `lat`/`lon` fall back to the coordinates cached by `ryu-weather` in the board weather cache (`solar_source=weather` in `status`); manual coordinates always win (`solar_source=manual`). Optional day/night profiles are applied alongside the palette with snapshots suppressed (`RYU_PROFILE_NO_SNAPSHOT=1`, `RYU_THEME_NO_SNAPSHOT=1`), so scheduled switches never create or prune manual snapshots. `ryu-center` shows the active schedule, its profiles and solar source, and opens its menu.

### Snapshots & rollback

`ryu-snapshot` saves the Ryu-managed config trees (Hyprland, Waybar, Kitty, Rofi, Dunst, board/overlay config, palettes) plus `~/.local/share/ryu` and the active `theme/palette.env` into `~/.cache/ryu/snapshots/` (newest 10 kept, `RYU_SNAPSHOT_KEEP` overrides). `ryu-theme` snapshots automatically before a palette change and `ryu-update` snapshots before pulling and re-rendering, so a bad theme or update is one command away from being undone:

```sh
ryu-snapshot                 # save a snapshot now
ryu-snapshot create before-x # same, with a label
ryu-snapshot list            # show saved snapshots (* = latest)
ryu-snapshot undo            # restore the latest snapshot and re-apply
ryu-snapshot restore <id>    # restore a specific snapshot (id prefix works)
ryu-snapshot restore --only .config/ryu/weather.city <id>  # restore one file or folder
ryu-snapshot diff <a> <b>    # compare two snapshots (palette keys, file list + unified text diffs)
ryu-snapshot prune [keep]    # keep the newest [keep] snapshots (default: RYU_SNAPSHOT_KEEP)
ryu-snapshot delete <id>     # remove a snapshot (updates latest when needed)
```

A restore first saves the current state as `pre-restore-*`, replaces the managed config and palette files, and re-runs `theme/apply.sh`; notes (`board-notes*.txt`) and focus history (`board-stats.json`) written after the snapshot are never overwritten. `undo` stays idempotent because `pre-restore-*` snapshots do not move the `latest` pointer. `restore --only` accepts `home/...`, `repo/...` or `theme/...`-relative paths (path traversal is refused) and still makes a pre-restore snapshot; `diff` lines up palette keys and managed files between any two snapshots and, for changed/added/removed text files up to 64 KB, prints a `unified diffs:` section with standard `--- a/...` / `+++ b/...` hunks. `prune` removes older snapshots while always keeping the newest `latest` snapshot.

GTK3, GTK4 and libadwaita apps use the installed `Ryu` theme: an Adwaita base layer plus palette-driven styling in `config/gtk-{3,4}.0/gtk.css.tpl` for square glass headers, tinted lists, accent hairlines, menus and dialogs. The pointer is Bibata-Modern-Classic at 22 px (a slight step down from the usual 24).

## Fastfetch & waifu logo

`ff` (or `fastfetch`) opens a small palette-colored info block next to a square anime portrait. The bundled default is Alya — sourced from Safebooru (artwork by karadynn, Pixiv 133784368); attribution lives in `home/.local/share/ryu/waifus/CREDITS.md`. The portrait is rendered with kitty's graphics protocol, so use kitty for pixel-perfect output; fastfetch falls back to a block-art approximation in other terminals.

```sh
ryu-waifu                  # film-strip picker of local images (Enter applies, Alt+R random)
ryu-waifu --random         # switch to a random local logo
ryu-waifu --fetch          # fetch a random SFW portrait from nekos.best
ryu-waifu --generate "silver hair, blue eyes, winter night"   # generate one with Pollinations
ryu-waifu --set alya       # or any image path / library name
ryu-waifu --list           # show the library, ● marks the active logo
ryu-waifu --current        # print the active source file
ryu-waifu --preview        # fastfetch with the current logo
```

Fetched and generated images are saved in `~/Pictures/Waifus` (generation needs network access; Pollinations may add a small watermark). Drop your own images in that folder or in `~/.local/share/ryu/waifus` and they appear in the picker automatically. Fastfetch uses a max-512 px PNG cache at `~/.cache/ryu/waifu/current.png` and preserves aspect ratio in the 22×11 logo cell.

## Animations

```sh
ryu-anim            # menu (Super + Shift + A)
ryu-anim snappy     # quick clean full-width workspace slide, crisp pop-in
ryu-anim smooth     # eased workspace slide and calmer settle (default)
ryu-anim off        # disable animations
```

Workspace switches use a matching full-width horizontal `slide` for `workspacesIn` / `workspacesOut` instead of a crossfade, so the bright wallpaper never flashes through mid-switch: `smooth` runs a 320 ms `inOutCubic` glide and `snappy` a 220 ms `easeOutQuart` slide. Scratchpad toggles use a short vertical `slidefadevert` (`specialWorkspaceIn` / `specialWorkspaceOut`). The bar shows workspace buttons 1–9 so every `Super + 1..9` workspace has an active underline; occupied workspaces are muted, empty ones faint.

Curves and per-leaf timings live in `config/hypr/animations.lua`; tweak the `preset`, `spin_border` or the bezier points there. Border rotation is separate from the presets (`spin_border = false` turns it off), and `Super + Shift + P` performance mode still disables blur and animations wholesale.

## Tab groups

Grouped windows share one tile with a square glass tab bar: the active tab is a silver gradient with dark text, inactive tabs sit on dark glass with muted text, and group borders follow the accent gradient. Grouping is manual (`auto_group = false`): `Super + G` starts or dissolves a group, `Super + Alt + Arrows` adds the focused window to the group on that side (or drag a window onto a group bar), `Super + Ctrl + G` pulls it back out, and `Super + Alt + G` cycles tabs. Arrow focus moves inside the group first.

## Now playing & visualizer

Now playing is a custom Waybar module (`custom/media`) driven by `ryu-media`: it shows a play/pause icon, bold track title, muted artist, a thin progress bar and elapsed/total time. Paused players stay visible but dimmed, and the whole module disappears when nothing is playing. The tooltip has full track details, album, player name and controls; click toggles play/pause, right-click skips next, middle-click goes back and scrolling seeks ±5 seconds. It follows whichever player is active (`playerctld`), picks up palette changes without a bar restart, and has a compact variant for the minimal, pulse, island and pills bars.

`ryu-now` (or `Super + Alt + M`) opens the glass now-playing overlay: crisp album art rendered through the kitty graphics protocol with Unicode placeholders (half-block characters in other terminals, falling back to a palette tile or the wallpaper), a large progress bar with elapsed/total time, play state and source, background LRCLIB lyrics when a match is cached, and live cava spectrum bars. Keys inside: `space` play/pause, `n` / `p` next / previous, `←` / `→` seek ±5s, `c` toggle the spectrum, `q` or `Esc` close. It never pauses or restarts your player just by opening. `ryu-now on|off|toggle|status` works from scripts too.

`ryu-cava` (or `Super + M`) toggles the upgraded visualizer: a wide 1120×220 translucent glass strip floating above the bottom of the screen with dense stereo bars, palette-matched vertical + horizontal gradients, monstercat smoothing and waves, and auto-sensitivity. It closes itself after about 20 seconds of silence (`RYU_CAVA_IDLE_SECS` overrides this). Tuning lives in `config/cava/config.tpl`.

## Dashboard (ryu-board)

`ryu-board` (or `Super + Tab`) opens a keyboard-first glass overlay with four pages, switched with `Tab` / `Shift + Tab` (or `?` from the dashboard / focus page, `Ctrl + K` in notes):

- **dashboard** — opaque palette backdrop (glass mode adds a soft accent glow across the top rows) with filled cards and a keycap footer; a header with `◆ ryu / board`, page pills, theme chip and live clock; clock and month calendar with today highlighted; weather with a condition glyph and 3-day forecast strip (wttr.in, cached 15 min; `c` opens the city prompt and saves to `~/.config/ryu/weather.city`, `RYU_WEATHER_CITY` still overrides, `w` refreshes); now playing card with crisp album art (kitty graphics placeholders, half-block fallback), status pill and controls; a system card with aligned CPU/GPU/memory/swap/temperature/battery/load gauges; and a checklist-aware notes preview.
- **focus** — a redesigned Pomodoro, stopwatch and countdown on one screen. `1` / `2` / `3` choose the timer, `space` starts or pauses, `r` resets the current phase, and `+` / `-` change that phase's length by one minute. In Pomodoro: `s` skips to the next phase, `a` toggles auto-start (the next phase begins on its own), and after every 4 focus sessions you get a long break instead of a short one; `c` opens the focus-settings modal to adjust work / short break / long break lengths (1–180 min), sessions until the long break (2–12) and auto-start with `↑`/`↓` + `←`/`→` or `space`. **Task-aware focus**: `t` cycles the active checklist task from your notes between sessions, or `:focus <task>` fuzzy-matches open checklist tasks (starting the single match, or opening a picker when several match); `:focus [min]` keeps the plain timer form. The focus card shows the active task, completed sessions are counted per task in `board-stats.json`, and the dashboard "today" stats card lists the top two tasks by focus. Finishing a work phase includes the task name in the notification and offers a **start break** action (also available as `ryu-board --start-break`). **Desk controls** stay in reach: `d` toggles Do Not Disturb, `n` toggles night light and `v` toggles mute; starting a work phase turns DND on automatically and restores your previous DND state on breaks, pauses or exit. `f` enters **zen mode**: header, footer and cards disappear, leaving tall digits, progress and a `focus session in progress` line (plus task and desk status) on the palette backdrop (`f` or `Esc` exits, timer keys still work). The timer card shows tall block digits, a phase pill, the finish time, an elapsed-fill progress bar, elapsed / total time and cycle dots; on wide terminals a side column shows the cycle plan (`next`, phase `lengths`, `auto-start`), today's `sessions` and `focus time`, a 7-day focus-history bar strip with a day **streak** (history in `~/.local/share/ryu/board-stats.json`), and a quick key list. Timer state lives in `~/.cache/ryu/board/timers.json`, keeps running across restarts, and old state files are migrated automatically; finishing sends a notification and terminal bell and records the session in the history.
- **notes** — a multi-note quick-notes editor. Note 1 is saved to `~/.local/share/ryu/board-notes.txt`, extra notes to `board-notes-2.txt`, `board-notes-3.txt`, … (`Ctrl + N` new note, `Ctrl + O` / `Ctrl + P` next / previous, active slot remembered in `~/.config/ryu/notes.tab`). Type, move with arrows / Home / End / PageUp / PageDown, `Ctrl + S` saves, and edits auto-save after 2 seconds or when you leave the page. `Ctrl + L` or `Ctrl + D` (or right-clicking a line in note view) turns the current line into a checklist item (`- [ ]` / `- [x]`, rendered as `☐` / `☑` in the dashboard preview); `Ctrl + G` toggles a live **Markdown preview** (headings, bold/italic, inline code, lists and checklists) alongside the editor; `Ctrl + R` renames the current note slot (shown in the header/footer), `Ctrl + X` deletes it (with confirmation, shifting later slots down), and `Ctrl + E` exports all notes to `~/.local/share/ryu/board-notes-export.md`. `Ctrl + F` searches the note live with match highlighting, `Enter` jumps to the next match and `Esc` closes the search. `Esc` returns to the dashboard.
- **keys** — the full keybind sheet: every board key, all overlays, and every described bind in `config/hypr/binds.lua` grouped by section (apps, windows, tab groups, focus, scrolling layout, workspaces, scratchpad, mouse, capture, media). Press `/` to search by chord or description (substring or fuzzy subsequence), `Enter` applies the filter, `Esc` clears it; duplicate chords are flagged with `⚠ conflict`. It re-reads `binds.lua` when the file changes, so new binds appear automatically. Scroll with `↑`/`↓` or `j`/`k`, `PageUp`/`PageDown`, `Home`/`End`; `Esc`, `q` or `?` returns to the previous page.

`Ctrl + T` toggles the card theme between **glass** (filled translucent palette cards, rounded thin borders, soft accents) and **brutal** (square heavy borders, solid palette blocks, high contrast) anywhere in the board; plain `t` also works on the dashboard and keys page (on focus `t` cycles the active task). The choice is stored in `~/.config/ryu/board.theme`. On the dashboard, `space` / `n` / `p` / `←` / `→` control the player. Press `:` on any page except notes, zen, settings or a prompt to open the **command palette**: an empty `:` lists actions as you type (fuzzy-matched suggestions with `↑`/`↓` + `Tab`), `:help` / `?` lists every command, and accepted commands are remembered in `~/.local/share/ryu/board-palette-history.txt` (recalled with `↑`/`↓` when the prompt is not empty). Commands include `=2+2` or any expression for quick math, `focus [min]`, `focus <task>` (fuzzy task picker), `pomo`, `break [min]`, `stopwatch`, `countdown 10m`, `pause`, `resume`, `skip`, `reset`, `theme <name>`, `bar <style>`, `shader <mode>`, `snapshot`, `profile <name>`, `export`, `dnd`, `night`, `mute`, or any `ryu-*` command with arguments — all without leaving the board. `q`, `Ctrl + Q`, `Ctrl + C` or `Esc` quit (on the keys page `Esc` / `q` / `?` only goes back). Configuration and weather/timer/art caches are under `~/.config/ryu` and `~/.cache/ryu/board`; nothing leaves your machine except the weather and lyrics lookups.

## Idle screensaver (ryu-saver)

`ryu-saver` starts after 1.5 minutes of idle from `config/hypr/hypridle.conf` (it skips fullscreen windows and does nothing if a lock screen is already up), and stops on any activity or when `ryu-lock` runs. The session locks at 2 minutes idle, and `ryu-lock` closes the saver before showing the lockscreen. Full-screen scenes:

```sh
ryu-saver                    # toggle the saver (last scene, default auto)
ryu-saver start clock        # start a specific scene and remember it
ryu-saver scene matrix       # switch/restart with a scene
ryu-saver list               # auto clock album cava matrix countdown palette-show
ryu-saver stop | status | current
```

- **clock** — giant block digits, date, minute and day progress.
- **album** — crisp album art (kitty graphics placeholders, half-block fallback), title / artist / album and progress for the active player.
- **cava** — full-screen palette gradient spectrum bars with floating reflections and level meter.
- **matrix** — palette-tinted glyph rain with a framed block clock in the middle.
- **countdown** — days/hours/minutes/seconds with progress and a desktop notification at zero. Target defaults to next midnight; override with `RYU_SAVER_COUNTDOWN` or `~/.config/ryu/saver.countdown`: minutes as a number (`45`), a clock time (`07:30`), or a date-time (`2027-01-01 00:00`).
- **palette-show** — current wallpaper, palette name/scheme, animated colour swatches with hex values and a ribbon.
- **auto** — rotates every scene every 45 seconds (`RYU_SAVER_ROTATE` overrides).

Every scene paints its own palette background and shows "press any key or click to wake"; any key press or mouse click closes it.

## Screen shaders (ryu-shader)

`ryu-shader` (or `Super + Shift + R`, or Control center → Screen shader) picks a static full-screen GLSL shader for Hyprland's `decoration.screen_shader`:

| Mode | Look |
|---|---|
| `paper` | e-ink style 4-level ordered-dither monochrome on warm paper |
| `crt` | gentle CRT barrel curve, scanlines, chromatic fringe, phosphor glow, vignette and coarse static |
| `grain` | static film grain with contrast lift, highlight roll-off and vignette |
| `bloom` | soft highlight glow from a wide + tight blur with highlight shoulder |
| `off` | no shader |

```sh
ryu-shader              # rofi menu (also in ryu-center)
ryu-shader crt          # apply directly; also paper, grain, bloom, off
ryu-shader next         # cycle modes
ryu-shader status       # active mode
```

The choice is saved in `~/.config/ryu/shader.mode`; `config/hypr/shader.lua` reads it at reload so it persists across restarts. Applying validates the shader with `glslangValidator` when available, writes the mode, reloads Hyprland, checks `hyprctl configerrors`, and rolls back on failure. The shaders are deliberately **static** (no `time` uniform), so Hyprland's damage tracking stays enabled and the GPU does not have to redraw the whole screen every frame. To add a mode, drop `my.glsl` in `config/hypr/shaders/`, add it to the `files` table in `config/hypr/shader.lua` and the mode list in `bin/ryu-shader`.

## Boot splash (ryu-splash)

`ryu-splash` renders a palette-matched boot experience from the active `theme/palette.env`:

```sh
ryu-splash build         # render Plymouth assets + GRUB theme into ~/.cache/ryu/splash
ryu-splash preview       # build a 1920x1080 preview PNG and open it
ryu-splash status        # built / installed / active Plymouth theme / GRUB state
ryu-splash install       # install Plymouth theme + set default (sudo); GRUB if present
ryu-splash remove        # restore the previous Plymouth theme and GRUB config (sudo)
```

The Plymouth theme (`ryu-splash`) is a self-contained `script` module with generated images: palette gradient background, `ryu` wordmark with a gentle pulse, subtitle, accent gradient progress bar, and matching password dialog assets. `install` copies it to `/usr/share/plymouth/themes/ryu-splash`, saves the previous theme name, and runs `plymouth-set-default-theme -R ryu-splash` so the initramfs is rebuilt. For GRUB it also writes `/boot/grub/themes/ryu-splash`, sets `GRUB_THEME` in `/etc/default/grub` (backup: `/etc/default/grub.ryu-bak`) and regenerates `grub.cfg` when GRUB tools are present. On bootloaders that do not use GRUB or Plymouth (for example Limine), `build` still creates both themes in `~/.cache/ryu/splash/` for manual use; `install` reports what it found. Test without root with `RYU_NO_SUDO=1 RYU_ROOT=/tmp/ryu-root ryu-splash install`.

## Bar modes & styles

`ryu-bar` hides Waybar (moving it out of the way and reclaiming its space) when a fullscreen window is active, and hypridle hides it after 1 minute without input; the next input or exiting fullscreen brings it straight back. A Waybar restart is detected automatically. It also runs all five bar styles, so session start, theme reloads and `ryu-doctor --fix` always bring back whichever style is selected.

```sh
ryu-bar toggle           # hide / always show (Super + B)
ryu-bar mode auto        # hide in fullscreen and when idle (default)
ryu-bar mode always      # keep the bar visible
ryu-bar mode hidden      # keep the bar hidden until toggled
ryu-bar menu             # pick a mode in rofi (Control center → Bar)

ryu-bar style full       # full-width flat glass bar (default)
ryu-bar style minimal    # floating centred minimal island
ryu-bar style pulse      # split glass capsules · live telemetry + seconds clock
ryu-bar style island     # dynamic-island pill · dot workspaces + bold clock
ryu-bar style pills      # unixporn floating capsules · workspace rail + nested chips
ryu-bar style toggle     # cycle full → minimal → pulse → island → pills (Super + Shift + B)
ryu-bar style menu       # pick a style in rofi (Control center → Bar style)

ryu-bar status           # tracked style, mode, fullscreen, idle and visibility
ryu-bar start|restart|reload
```

The mode is saved in `~/.config/ryu/bar.mode` and the style in `~/.config/ryu/bar.style`; `ryu-bar idle` and `ryu-bar active` are what hypridle calls. The full style lives in `config/waybar/config.jsonc` + `style.css.tpl`; the minimal island lives in `config/waybar/config-minimal.jsonc` + `style-minimal.css.tpl`; Pulse lives in `config/waybar/config-pulse.jsonc` + `style-pulse.css.tpl`; Island lives in `config/waybar/config-island.jsonc` + `style-island.css.tpl` (a 960px-wide, 42px-tall floating pill with full round corners: dot workspaces where the active one becomes a glowing accent dash, a small clock on the left, and media/weather/CPU/layout/DND/night/network/volume/battery/tray on the right); Pills lives in `config/waybar/config-pills.jsonc` + `style-pills.css.tpl` (floating liquid-glass capsules with a minimal numeric workspace rail whose active workspace is a single accent pill, a focused-window capsule, an inverted accent clock + date pill, compact media/weather/activity capsules, and a status capsule of nested micro-pills plus an accent battery). Pulse gets its live CPU sparkline and memory readout from `bin/ryu-pulse`, its weather chip (condition glyph + temperature, sharing the board weather cache and refreshing it from wttr.in) from `bin/ryu-weather`, a `hyprland/language` keyboard-layout badge, and DND / night-light icons from `bin/ryu-status`. In Pulse, Island and Pills, left-clicking the weather chip opens `ryu-board`, right-clicking opens `ryu-center` and middle-clicking forces a refresh (`ryu-weather --refresh`) then nudges the bar; the clock and status chips open the control center / board; clicking the keyboard-layout badge cycles layouts via `ryu-status layout cycle` (right-click opens `ryu-center`) and the DND and night-light icons toggle directly (right-click opens `ryu-center`). All five bar styles use the same palette and workspace listener; on multi-monitor setups Waybar exports `WAYBAR_OUTPUT_NAME`, `ryu-ws-events` records `active.<monitor>=` from `hyprctl monitors -j`, and `ryu-ws` highlights each bar's own active workspace. When the active palette is adaptive (`adaptive=wall`), `ryu-wall` calls `ryu-theme --retint-if-wall`, which regenerates the full dark/light palette for the new wallpaper (keeping the current scheme), re-renders the templates and reloads the bars so their capsule tints, borders and accent pills follow the wallpaper. Change the idle timeout in `config/hypr/hypridle.conf`.

## Scrolling layout

`Super + Shift + L` switches between dwindle and a Niri-style scrolling layout. In scrolling mode: `Super + .` and `Super + ,` scroll columns, `Super + = / -` resize the column, `Super + Ctrl + arrows` swap, split out or merge columns.

## Login screen

```sh
ryu-sddm preview      # test window, changes nothing
ryu-sddm install      # needs sudo, takes effect at next login screen
ryu-sddm remove       # undo
```

## Lockscreens (qylock)

[#lockscreens-qylock](#lockscreens-qylock)

[qylock](https://github.com/Darkkal44/qylock) is a collection of 40+ Quickshell lockscreens and SDDM login themes (NieR, Material You, pixel art, Genshin, osu!, Clockwork and more). Ryu-dots does not copy it (1.3 GB, GPL-3.0). `ryu-qylock` fetches it on demand and downloads only the themes you pick.

```
ryu-qylock setup                       # fetch qylock, install the lockscreen backend
ryu-qylock pick                        # choose a theme (rofi), applies at the next lock
ryu-qylock use nier-automata           # switch to a specific theme
ryu-qylock list                        # everything available upstream
ryu-qylock opt terraria background_mode=time   # theme options, kept across updates
ryu-qylock font nier-automata ~/Downloads/'FOT-Rodin Pro DB.otf'   # fonts upstream cannot bundle
ryu-qylock sddm material-you-dark      # same theme on the login screen (sudo)
ryu-qylock sddm-remove                 # undo
ryu-qylock backend hyprlock            # go back to hyprlock
ryu-qylock update                      # also runs from ryu-update
```

`Super + L`, idle and the power menu all call `ryu-lock`. If the qylock lockscreen fails to start, hyprlock takes over, so the session is never left unlocked or stuck. qylock themes have their own colors and do not follow `theme/palette.env`. Needs Quickshell (not in the Debian/Ubuntu repos). On KDE Plasma only the login screen part works.

## Make it yours

```sh
$EDITOR theme/palette.env       # colors and fonts, one place
./theme/apply.sh                # re-render everything
```

Drop wallpapers in `wallpapers/` and a square `assets/face.png` for the lockscreen avatar. Both travel with the repo to your next machine.

## Layout

```
Ryu-dots
├── install.sh          installer (multi-distro)
├── completions/        bash, zsh and fish completions for every ryu-* command
├── theme/
│   ├── palette.env     active colors + fonts
│   ├── palettes/       mono, amoled, light, ember, ocean, sakura (+ local custom-*.env)
│   ├── apply.sh        link static files, render *.tpl
│   └── check.sh        lint templates, palettes and contrast floors
├── config/             -> ~/.config   (hypr + shaders, ryu-tui Python overlays, waybar, kitty, rofi, dunst, fish, gtk, qt6ct, btop, fastfetch, zathura, cava, lazygit, spicetify, starship)
├── home/               -> ~ (bashrc, themes/Ryu for GTK3/GTK4, waifus/alya.png + CREDITS.md)
├── bin/                -> ~/.local/bin (ryu-session, ryu-wall, ryu-bar, ryu-theme, ryu-palette, ryu-profile, ryu-schedule, ryu-cava, ryu-media, ryu-pulse, ryu-weather, ryu-status, ryu-perf, ryu-doctor, ryu-bench, ryu-update, ryu-snapshot, ryu-center, ryu-keys, ryu-layout, ryu-sddm, ryu-power, ryu-lock, ryu-qylock, ryu-anim, ryu-waifu, ryu-osd, ryu-rec, ryu-now, ryu-board, ryu-saver, ryu-shader, ryu-splash, ryu-clip, wifi-menu, nightlight, ryu-spicetify, ryu-shot)
├── tests/              unit/render/PTY tests + snapshot, profile/schedule, wall, doctor, bar, cli/completions and theme-contrast tests (run in CI)
├── wallpapers/         bundled ryu-{ink,glass,ember,tide} + your wallpapers
└── assets/             avatar + README previews
```

Files ending in `.tpl` are rendered from the palette; everything else is symlinked, so editing the repo changes your live config.

## Updating the previews

```sh
ryu-shot desktop          # arrange your windows first (3s delay)
ryu-shot board 5          # open the dashboard during the 5s (Super + Tab or ryu-board on)
ryu-shot pulse 5          # run `ryu-bar style pulse` during the 5s, restore afterwards
ryu-shot wallpaper 5      # open the picker during the 5s (ryu-wall)
ryu-shot launcher 5       # open the launcher during the 5s
ryu-shot lock             # locks, captures, then unlock as normal
```

The README previews are 1280×720 captures stored in `assets/preview/` (`desktop.png`, `board.png`, `pulse.png`, `wallpaper.png`, `launcher.png`, `lock.png`); `ryu-shot` saves the raw screen to `assets/preview/<name>.png`.

## Speed and memory

Hyprland itself is already light; the wins here are in everything around it.

| What | Change |
|---|---|
| Login | `ryu-session` starts wallpaper, bar and notifications first and defers polkit, idle, night light and clipboard by 2 s |
| Terminal | `Super + Return` uses one shared kitty process: new windows open instantly and share memory; lower input latency settings |
| Shell | starship's init is cached; nothing heavy runs when a terminal opens (type `ff` for fastfetch) |
| Wallpaper picker | plain `Gtk.Window` startup (skips ~250 ms `Gtk.Application` init), lazy viewport-only thumbnail decoding, and compact 8-bit composite thumbnails + palette swatches cached (v2); missing thumbnails build in the background after the picker opens instead of blocking it |
| Bar | Waybar wakes less often (network 10 s, battery 60 s) |
| Installer | two bulk package queries instead of one per package |
| Re-render | `apply.sh` spawns no process per file, writes atomically, and only calls `gsettings` when the theme changed (about 3x faster on re-runs) |
| Bar buttons | workspace buttons use shell builtins only (about 3x cheaper) and one workspace switch triggers one state refresh |
| Control center | probes network, bluetooth, audio and notifications in parallel; opens after the slowest, not the sum |
| Launcher | Rofi loads only the modes you use and a fixed icon theme |
| Wallpapers | thumbnails are pre-built in the background after login, legacy 16-bit caches are re-encoded once to 8-bit, and missing ones render in the background after opening the picker, so it appears without waiting on the cache |
| Battery | `Super + Shift + P` toggles performance mode: no blur, shadows or animations |

Measure it yourself:

```sh
ryu-bench --save      # RAM used by the rice, shell and terminal startup; compares with your last saved run
ryu-doctor            # health check: packages, fonts, services, links, config errors, keybind conflicts, palettes, wallpapers, caches
ryu-doctor --summary  # one-line counts plus only problems and warnings
ryu-doctor --json     # machine-readable report (problems, warnings, section results)
ryu-doctor --fix      # also repair what is safe to auto-fix (services, hypridle, links, state) and re-check
ryu-update            # snapshot, git pull, re-render, health check
ryu-snapshot undo     # roll back the last automatic or manual config snapshot
```

`ryu-doctor` also reports cache hygiene: stale weather caches (>7 days; refresh with `ryu-weather --refresh`), stale `*.tmp` files in `~/.cache/ryu/board`, and oversized (`RYU_DOCTOR_THUMB_MB`, default 512 MB) or orphaned wallpaper thumbnail/meta entries in `~/.cache/ryu-wall`. `theme/check.sh` lints templates and palettes and enforces contrast floors on every palette (fg/bg ≥ 7.0, fg/surface ≥ 4.5, accent/bg ≥ 4.5, muted/bg ≥ 4.5 light / ≥ 3.0 dark).

## Troubleshooting

- **Lua API names:** `/usr/share/hypr/stubs/hl.meta.lua` is the source of truth for your Hyprland version.
- **Config errors:** `hyprctl configerrors`
- **Something stopped working:** run `ryu-doctor --fix` (read-only without `--fix`). It relinks scripts, re-renders templates, restarts dead listeners and services (Waybar, dunst, hypridle, workspace and bar watchers), resets stale workspace state and restores a missing wallpaper, then re-checks.
- **Blur missing on bar or launcher:** check layer names with `hyprctl layers`.
- **Two bars or old styling:** the installer moves old folders to `~/.config/<name>.old-*`; check that nothing else autostarts a bar.
- **Lockscreen preview:** run `hyprlock` inside the session.
- **qylock lockscreen shows hyprlock instead:** `ryu-doctor` (lock section) says what is missing. Run `ryu-lock` from a terminal to see the error. Videos need the GStreamer plugins and `qt6-multimedia-ffmpeg`.
- **qylock login screen not applied:** `/etc/sddm.conf` with its own `Current=` overrides conf.d, so delete that line. Virtual keyboard popping up: set `InputMethod=` (empty) under `[General]` in `/etc/sddm.conf.d/virtualkeyboard.conf`.
- **Workspace numbers in Waybar:** 1–9 are small custom buttons (`ryu-ws`, fed by `ryu-ws-events`) because Waybar's own workspace module cannot click-switch under Hyprland's Lua config in 0.15.0. Empty ones stay dim, occupied ones brighter, and the active one gets the accent underline (or a filled accent chip in Pulse; in Island they appear as dots and the active one expands into an accent capsule). They need `socat`; `ryu-doctor` checks it.
- **Admin prompts do nothing:** check `systemctl --user status hyprpolkitagent`.
- **GTK app still light:** restart the app; libadwaita reads settings at launch.
- **Lint and test locally:** `shellcheck -x -S warning install.sh theme/*.sh bin/* home/.bashrc tests/*.sh completions/ryu.bash`, `python3 -m py_compile config/ryu-tui/*.py`, `luac -p config/hypr/*.lua`, `./theme/check.sh`, `python3 -m unittest discover -s tests -p 'test_*.py'`, `bash tests/test_snapshot.sh`, `bash tests/test_profile_schedule.sh`, `bash tests/test_wall.sh`, `bash tests/test_adaptive.sh`, `bash tests/test_doctor.sh`, `bash tests/test_clip.sh`, `bash tests/test_bar_extras.sh`, `bash tests/test_idle.sh`, `bash tests/test_cli_help.sh` and `bash tests/test_theme_contrast.sh` (CI runs all of these; remove `config/ryu-tui/__pycache__` and `tests/__pycache__` afterwards). Every script supports `--help`; completions live in `completions/` and deploy with `./theme/apply.sh`.
- **Bad theme switch or update:** `ryu-snapshot list` then `ryu-snapshot undo` (or `ryu-snapshot restore <id>`) restores the managed config and active palette, re-applies, and leaves your notes/focus history intact.
- **Broken keybind sheet or duplicate shortcut:** `ryu-doctor` checks `config/hypr/binds.lua` for duplicate chords, binds without a section, missing `-- @ description` comments and loop binds without `-- keys:` markers, and flags board shortcuts (`Ctrl + …`) that collide with a global Hyprland bind; the board key sheet also flags duplicate chords with `⚠ conflict`.
- **Hyprland emergency mode after editing Lua configs live:** Hyprland watches open config files and reloads immediately when one changes. If you add a new `require("module")`, create/deploy the module before adding the require (or run `./theme/apply.sh` and then `hyprctl reload`). `hyprctl configerrors` shows what failed; fix it and run `hyprctl reload` to clear emergency mode.

---

<div align="center"><sub>made by <a href="https://github.com/u4knoin-exe">u4knoin</a></sub></div>
