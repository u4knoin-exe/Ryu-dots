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
| **Bar** | Waybar, flat and full width |
| **Launcher** | Rofi, square and blurred |
| **Terminal** | Kitty with Iosevka Nerd Font, glass opacity |
| **Lock / idle** | Hyprlock (clock and a line) or any of 40+ [qylock](https://github.com/Darkkal44/qylock) lockscreens; one `ryu-lock` for Super+L, idle and the power menu. Hypridle |
| **Notifications** | Dunst |
| **Prompt** | Starship |
| **Night light** | hyprsunset, warm from 19:00 to 06:30 |
| **Wallpapers** | `ryu-wall`: film-strip picker with live thumbnails, random transitions, next / prev, auto-change timer, restores on login |
| **Themes** | `ryu-theme`: mono, amoled, light (add your own in `theme/palettes/`), switch live |
| **Apps** | GTK3/4, Qt6, btop, fastfetch, zathura, cava, lazygit and Spotify (Spicetify theme `Ryu`) follow the palette too |
| **OSD** | square volume / brightness / mic popup (via Dunst) |
| **Capture** | annotated screenshots (satty), screen recording, color picker |
| **Control center** | `ryu-center`: wifi, bluetooth, night light, DND, volume, animations, layout, theme (`Super + X`, or right-click the clock) |
| **Cheat sheet** | `ryu-keys`: searchable list of every keybind, built from the comments in `binds.lua` (`Super + /`) |
| **Layouts** | dwindle or Niri-style scrolling (`Super + Shift + L`) |
| **Login screen** | `ryu-sddm`: matching SDDM theme, or any qylock login theme via `ryu-qylock sddm` (preview first, one command to undo) |
| **Animations** | `ryu-anim`: snappy, smooth or off, plus an optional slow spinning border |
| **Power menu** | `ryu-power`: lock, logout, suspend, reboot, shutdown |
| **Wi-Fi** | `wifi-menu`: Rofi picker on top of NetworkManager |

One palette drives everything. Change a color in `theme/palette.env`, run `./theme/apply.sh`, and Hyprland, Waybar, Kitty, Rofi, Dunst, Hyprlock and Starship all follow.

## Install

```sh
git clone https://github.com/u4knoin-exe/Ryu-dots ~/Ryu-dots
cd ~/Ryu-dots
./install.sh --dry-run          # preview, changes nothing
./install.sh                    # interactive
./install.sh --yes --all        # distro-hop mode: everything, no questions
```

The installer backs up your old configs (`~/ryu-backup-*.tar.gz`), moves old folders aside, installs only what is missing, and deploys. Re-running is safe.

| Distro | Packages | Notes |
|---|---|---|
| Arch / CachyOS / EndeavourOS | pacman + AUR (paru built if missing) | fully supported |
| Fedora | dnf + COPR `solopasha/hyprland` | best effort, failures are listed |
| Debian / Ubuntu | apt | Hyprland 0.55+ usually needs a separate install |
| NixOS / other | skipped | configs still deploy; NixOS prints the packages to add |

<details>
<summary><b>Extras and flags</b></summary>

| Flag | Does |
|---|---|
| `--brave` | Brave Origin (AUR `brave-origin-bin`, or Brave's apt/dnf repos, or its install script) |
| `--spotify` | Spotify, then Spicetify + Marketplace (log into Spotify once, then `ryu-spicetify`) |
| `--flatpak` | Flatpak + Flathub |
| `--sddm` | Ryu login screen (preview first; never part of `--all`) |
| `--qylock[=theme]` | qylock lockscreen (Quickshell). Fetches only the theme you pick; hyprlock stays as fallback |
| `--qylock-sddm` | a qylock theme as the login screen (never part of `--all`) |
| `--all` / `--no-extras` | all extras (includes `--qylock`, not the login screens) / none |
| `--yes` | no questions |
| `--dry-run` | print what would happen |
| `--no-pkgs` / `--no-backup` | skip packages / backup |
| `--uninstall` | remove everything it linked and offer to restore your backup |

</details>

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
| `Super + Arrows` | Move focus |
| `Super + 1..9` | Go to workspace (`+ Shift` moves the window) |
| `Super + S` | Scratchpad (`+ Shift` sends the window) |
| `Super + Mouse L/R` | Drag / resize |
| `Super + Shift + M` | Exit Hyprland |

</details>

## Wallpapers

```sh
ryu-wall                 # film strip, current one preselected; Enter applies, Alt+R picks random
ryu-wall --grid          # grid layout instead
ryu-wall --next          # or --prev, --random
ryu-wall --auto 20       # change every 20 minutes (remembered); ryu-wall --auto off to stop
```

## Themes

```sh
ryu-theme              # menu (or Super + Shift + T)
ryu-theme light        # direct
```

`ryu-theme wall` keeps the mono base and tints the accent from your current wallpaper (it re-tints automatically when you pick a new one).

Palettes live in `theme/palettes/*.env`. Copy one, change the colors, and it shows up in the menu. Switching re-renders Hyprland, Waybar, Kitty (live), Rofi, Dunst, Hyprlock, Starship, GTK, Qt, btop and flips the system dark/light setting.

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
./install.sh --qylock                  # or: ./install.sh --qylock=nier-automata
ryu-qylock pick                        # choose a theme (rofi), applies at the next lock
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
│   ├── palettes/       mono, amoled, light
│   ├── apply.sh        link static files, render *.tpl
│   └── check.sh        lint templates and palettes
├── config/             -> ~/.config   (hypr, waybar, kitty, rofi, dunst, gtk, qt6ct, btop, fastfetch, zathura, cava, lazygit, spicetify, starship)
├── home/               -> ~
├── bin/                -> ~/.local/bin (ryu-session, ryu-wall, ryu-theme, ryu-perf, ryu-doctor, ryu-bench, ryu-update, ryu-center, ryu-keys, ryu-layout, ryu-sddm, ryu-power, ryu-lock, ryu-qylock, ryu-anim, ryu-osd, ryu-rec, wifi-menu, nightlight, ryu-spicetify, ryu-shot)
├── wallpapers/         your wallpapers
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
ryu-update            # git pull, re-render, health check
```

## Troubleshooting

- **Lua API names:** `/usr/share/hypr/stubs/hl.meta.lua` is the source of truth for your Hyprland version.
- **Config errors:** `hyprctl configerrors`
- **Blur missing on bar or launcher:** check layer names with `hyprctl layers`.
- **Two bars or old styling:** the installer moves old folders to `~/.config/<name>.old-*`; check that nothing else autostarts a bar.
- **Lockscreen preview:** run `hyprlock` inside the session.
- **qylock lockscreen shows hyprlock instead:** `ryu-doctor` (lock section) says what is missing. Run `ryu-lock` from a terminal to see the error. Videos need the GStreamer plugins and `qt6-multimedia-ffmpeg`.
- **qylock login screen not applied:** `/etc/sddm.conf` with its own `Current=` overrides conf.d, so delete that line. Virtual keyboard popping up: set `InputMethod=` (empty) under `[General]` in `/etc/sddm.conf.d/virtualkeyboard.conf`.
- **Workspace numbers in Waybar:** they are small custom buttons (`ryu-ws`, fed by `ryu-ws-events`) because Waybar's own workspace module cannot click-switch under Hyprland's Lua config in 0.15.0. They need `socat`; `ryu-doctor` checks it.
- **Admin prompts do nothing:** check `systemctl --user status hyprpolkitagent`.
- **GTK app still light:** restart the app; libadwaita reads settings at launch.
- **Lint locally:** `shellcheck -x -S warning install.sh theme/*.sh bin/*` and `./theme/check.sh` (CI runs both).

---

<div align="center"><sub>made by <a href="https://github.com/u4knoin-exe">u4knoin</a></sub></div>
