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
    <td><img src="assets/preview/launcher.png" alt="launcher"></td>
  </tr>
  <tr>
    <td align="center"><sub>desktop</sub></td>
    <td align="center"><sub>launcher</sub></td>
  </tr>
  <tr>
    <td><img src="assets/preview/wallpaper.png" alt="wallpaper picker"></td>
    <td><img src="assets/preview/lock.png" alt="lockscreen"></td>
  </tr>
  <tr>
    <td align="center"><sub>wallpaper picker</sub></td>
    <td align="center"><sub>lockscreen</sub></td>
  </tr>
</table>

## What's inside

| | |
|---|---|
| **Compositor** | Hyprland (Lua config, split into small modules) |
| **Bar** | Waybar in three switchable styles: the full-width flat glass bar, a floating minimal island, or **Pulse** — three detached glass capsules with workspace chips, focused-window title, seconds clock, now-playing, and a live CPU/RAM sparkline. All have auto / always / hidden modes (`Super + B`); cycle styles anytime with `Super + Shift + B` |
| **Launcher** | Rofi compact glass panel: 440 px square window showing 7 rows, accent underline search, quiet rows with a left accent bar on the selection |
| **Terminal** | Kitty with Iosevka Nerd Font: glass opacity 0.72, quiet borders, flat separator tabs, beam cursor trail, cwd shortcuts and font zoom |
| **Fastfetch** | Minimal palette-aware text block with an inline anime waifu portrait (kitty graphics protocol); `ryu-waifu` picks, fetches or generates new logos |
| **Lock / idle** | Hyprlock (clock and a line) or any of 40+ [qylock](https://github.com/Darkkal44/qylock) lockscreens; one `ryu-lock` for Super+L, idle and the power menu. Hypridle hides the bar at 2 min idle, dims at 5, locks at 10, turns the display off at 15 and suspends at 30 |
| **Notifications** | Dunst |
| **Prompt** | Starship two-line palette prompt: muted rail, bright path, surface pills for git + language versions; cached init for fish and bash (`ff` runs the minimal fastfetch with the current waifu logo) |
| **Night light** | hyprsunset, warm from 19:00 to 06:30 |
| **Wallpapers** | `ryu-wall`: film-strip picker with live thumbnails, random transitions, next / prev, auto-change timer, restores on login. Bundled: `ink`, `glass`, `ember`, `tide` |
| **Themes** | `ryu-theme`: mono, amoled, light, ember, ocean, sakura, plus wallpaper tint `wall` (add your own in `theme/palettes/`), switch live |
| **Apps** | GTK3/4, Qt6, btop, fastfetch, zathura, cava, lazygit and Spotify (Spicetify theme `Ryu`) follow the palette too |
| **OSD** | square volume / brightness / mic popup (via Dunst) |
| **Capture** | annotated screenshots (satty), screen recording, color picker |
| **Control center** | `ryu-center`: wifi, bluetooth, night light, DND, volume, animations, layout, bar mode, bar style, visualizer, theme (`Super + X`, or right-click the clock) |
| **Cheat sheet** | `ryu-keys`: searchable list of every keybind, built from the comments in `binds.lua` (`Super + /`) |
| **Layouts** | dwindle or Niri-style scrolling (`Super + Shift + L`) |
| **Login screen** | `ryu-sddm`: matching SDDM theme, or any qylock login theme via `ryu-qylock sddm` (preview first, one command to undo) |
| **Animations** | `ryu-anim`: tuned snappy, smooth or off presets with custom easing curves and a slow rotating border |
| **Power menu** | `ryu-power`: lock, logout, suspend, reboot, shutdown |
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

Optional extras stay out of the installer and live in their own commands: `ryu-qylock` (lockscreens), `ryu-sddm` (login screen) and `ryu-spicetify` (Spotify).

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
| `Super + V` | Clipboard history |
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
| `Super + Shift + B` | Cycle bar style (full-width / minimal island / pulse) |
| `Super + M` | Music visualizer (cava strip) |
| `Super + /` | Keybind cheat sheet |
| `Super + X` | Control center |
| `Super + Shift + L` | Layout: dwindle / scrolling |
| `Super + Shift + P` | Performance mode (no blur / animations) |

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

Ryu-dots ships four generated wallpapers in `wallpapers/` — `ryu-ink.jpg` (monochrome ink wash), `ryu-glass.jpg` (soft grey glass), `ryu-ember.jpg` (warm vermilion glow) and `ryu-tide.jpg` (deep teal). The installer copies them into `~/Pictures/Wallpapers`; drop in your own alongside them.

```sh
ryu-wall                 # film strip, current one preselected; Enter applies, Alt+R picks random
ryu-wall --grid          # grid layout instead
ryu-wall --next          # or --prev, --random
ryu-wall --auto 20       # change every 20 minutes (remembered); ryu-wall --auto off to stop
```

## Themes

```sh
ryu-theme              # menu (or Super + Shift + T)
ryu-theme ocean        # direct: mono, amoled, light, ember, ocean, sakura
ryu-theme wall         # tint the accents from the current wallpaper
```

Each palette has its own character: `mono` is silver glass, `amoled` is true black, `light` is paper daylight, `ember` is ink warmed by vermilion, `ocean` is deep teal and `sakura` is plum with blossom pink. `ryu-theme wall` keeps the mono base and tints the accent from your current wallpaper (it re-tints automatically when you pick a new one).

Wallpapers follow the theme: `ryu-wall` remembers the last wallpaper you used with each palette, and a palette you have not paired yet falls back to a matching bundled wallpaper (`ember` → ember, `ocean` → tide, `amoled` → ink, `mono` / `sakura` / `light` → glass). Switching back to a palette restores your own wallpaper for it (`wall` tint mode leaves the wallpaper alone).

Palettes live in `theme/palettes/*.env`. Copy one, change the colors, and it shows up in the menu. Switching re-renders Hyprland, Waybar, Kitty (live), Rofi, Dunst, Hyprlock, Starship, GTK, Qt, btop and flips the system dark/light setting.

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

Now playing is a custom Waybar module (`custom/media`) driven by `ryu-media`: it shows a play/pause icon, bold track title, muted artist, a thin progress bar and elapsed/total time. Paused players stay visible but dimmed, and the whole module disappears when nothing is playing. The tooltip has full track details, album, player name and controls; click toggles play/pause, right-click skips next, middle-click goes back and scrolling seeks ±5 seconds. It follows whichever player is active (`playerctld`), picks up palette changes without a bar restart, and has a compact variant for the minimal and pulse bars.

`ryu-cava` (or `Super + M`) toggles the upgraded visualizer: a wide 1120×220 translucent glass strip floating above the bottom of the screen with dense stereo bars, palette-matched vertical + horizontal gradients, monstercat smoothing and waves, and auto-sensitivity. It closes itself after about 20 seconds of silence (`RYU_CAVA_IDLE_SECS` overrides this). Tuning lives in `config/cava/config.tpl`.

## Bar modes & styles

`ryu-bar` hides Waybar (moving it out of the way and reclaiming its space) when a fullscreen window is active, and hypridle hides it after 2 minutes without input; the next input or exiting fullscreen brings it straight back. A Waybar restart is detected automatically. It also runs all three bar styles, so session start, theme reloads and `ryu-doctor --fix` always bring back whichever style is selected.

```sh
ryu-bar toggle           # hide / always show (Super + B)
ryu-bar mode auto        # hide in fullscreen and when idle (default)
ryu-bar mode always      # keep the bar visible
ryu-bar mode hidden      # keep the bar hidden until toggled
ryu-bar menu             # pick a mode in rofi (Control center → Bar)

ryu-bar style full       # full-width flat glass bar (default)
ryu-bar style minimal    # floating centred minimal island
ryu-bar style pulse      # split glass capsules · live telemetry + seconds clock
ryu-bar style toggle     # cycle full → minimal → pulse (Super + Shift + B)
ryu-bar style menu       # pick a style in rofi (Control center → Bar style)

ryu-bar status           # tracked style, mode, fullscreen, idle and visibility
ryu-bar start|restart|reload
```

The mode is saved in `~/.config/ryu/bar.mode` and the style in `~/.config/ryu/bar.style`; `ryu-bar idle` and `ryu-bar active` are what hypridle calls. The full style lives in `config/waybar/config.jsonc` + `style.css.tpl`; the minimal island lives in `config/waybar/config-minimal.jsonc` + `style-minimal.css.tpl`; Pulse lives in `config/waybar/config-pulse.jsonc` + `style-pulse.css.tpl` and gets its live CPU sparkline and memory readout from `bin/ryu-pulse`. All three use the same palette and workspace listener. Change the idle timeout in `config/hypr/hypridle.conf`.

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
├── theme/
│   ├── palette.env     active colors + fonts
│   ├── palettes/       mono, amoled, light, ember, ocean, sakura
│   ├── apply.sh        link static files, render *.tpl
│   └── check.sh        lint templates and palettes
├── config/             -> ~/.config   (hypr, waybar, kitty, rofi, dunst, fish, gtk, qt6ct, btop, fastfetch, zathura, cava, lazygit, spicetify, starship)
├── home/               -> ~ (bashrc, themes/Ryu for GTK3/GTK4, waifus/alya.png + CREDITS.md)
├── bin/                -> ~/.local/bin (ryu-session, ryu-wall, ryu-bar, ryu-theme, ryu-cava, ryu-media, ryu-pulse, ryu-perf, ryu-doctor, ryu-bench, ryu-update, ryu-center, ryu-keys, ryu-layout, ryu-sddm, ryu-power, ryu-lock, ryu-qylock, ryu-anim, ryu-waifu, ryu-osd, ryu-rec, wifi-menu, nightlight, ryu-spicetify, ryu-shot)
├── wallpapers/         bundled ryu-{ink,glass,ember,tide} + your wallpapers
└── assets/             avatar + README previews
```

Files ending in `.tpl` are rendered from the palette; everything else is symlinked, so editing the repo changes your live config.

## Updating the previews

```sh
ryu-shot desktop          # arrange your windows first (3s delay)
ryu-shot launcher 5       # open the launcher during the 5s
ryu-shot wallpaper 5      # open the picker during the 5s
ryu-shot lock             # locks, captures, then unlock as normal
```

## Speed and memory

Hyprland itself is already light; the wins here are in everything around it.

| What | Change |
|---|---|
| Login | `ryu-session` starts wallpaper, bar and notifications first and defers polkit, idle, night light and clipboard by 2 s |
| Terminal | `Super + Return` uses one shared kitty process: new windows open instantly and share memory; lower input latency settings |
| Shell | starship's init is cached; nothing heavy runs when a terminal opens (type `ff` for fastfetch) |
| Wallpaper picker | thumbnails cached and rebuilt in parallel only when an image changes; no process spawned per image |
| Bar | Waybar wakes less often (network 10 s, battery 60 s) |
| Installer | two bulk package queries instead of one per package |
| Re-render | `apply.sh` spawns no process per file, writes atomically, and only calls `gsettings` when the theme changed (about 3x faster on re-runs) |
| Bar buttons | workspace buttons use shell builtins only (about 3x cheaper) and one workspace switch triggers one state refresh |
| Control center | probes network, bluetooth, audio and notifications in parallel; opens after the slowest, not the sum |
| Launcher | Rofi loads only the modes you use and a fixed icon theme |
| Wallpapers | thumbnails are pre-built in the background after login, so the first picker open is instant |
| Battery | `Super + Shift + P` toggles performance mode: no blur, shadows or animations |

Measure it yourself:

```sh
ryu-bench --save      # RAM used by the rice, shell and terminal startup; compares with your last saved run
ryu-doctor            # health check: packages, fonts, services, links, config errors
ryu-doctor --fix      # also repair what is safe to auto-fix and re-check
ryu-update            # git pull, re-render, health check
```

## Troubleshooting

- **Lua API names:** `/usr/share/hypr/stubs/hl.meta.lua` is the source of truth for your Hyprland version.
- **Config errors:** `hyprctl configerrors`
- **Something stopped working:** run `ryu-doctor --fix` (read-only without `--fix`). It relinks scripts, re-renders templates, restarts dead listeners and services (Waybar, dunst, hypridle, workspace and bar watchers), resets stale workspace state and restores a missing wallpaper, then re-checks.
- **Blur missing on bar or launcher:** check layer names with `hyprctl layers`.
- **Two bars or old styling:** the installer moves old folders to `~/.config/<name>.old-*`; check that nothing else autostarts a bar.
- **Lockscreen preview:** run `hyprlock` inside the session.
- **qylock lockscreen shows hyprlock instead:** `ryu-doctor` (lock section) says what is missing. Run `ryu-lock` from a terminal to see the error. Videos need the GStreamer plugins and `qt6-multimedia-ffmpeg`.
- **qylock login screen not applied:** `/etc/sddm.conf` with its own `Current=` overrides conf.d, so delete that line. Virtual keyboard popping up: set `InputMethod=` (empty) under `[General]` in `/etc/sddm.conf.d/virtualkeyboard.conf`.
- **Workspace numbers in Waybar:** 1–9 are small custom buttons (`ryu-ws`, fed by `ryu-ws-events`) because Waybar's own workspace module cannot click-switch under Hyprland's Lua config in 0.15.0. Empty ones stay dim, occupied ones brighter, and the active one gets the accent underline (or a filled accent chip in Pulse). They need `socat`; `ryu-doctor` checks it.
- **Admin prompts do nothing:** check `systemctl --user status hyprpolkitagent`.
- **GTK app still light:** restart the app; libadwaita reads settings at launch.
- **Lint locally:** `shellcheck -x -S warning install.sh theme/*.sh bin/*` and `./theme/check.sh` (CI runs both).

---

<div align="center"><sub>made by <a href="https://github.com/u4knoin-exe">u4knoin</a></sub></div>
