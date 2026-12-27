#!/usr/bin/env bash
# Ryu-dots installer: your whole setup, on any distro.
#   ./install.sh                  GUI installer (whiptail) with plain fallback
#   ./install.sh --dry-run        preview only, changes nothing
#   ./install.sh --yes            unattended defaults (packages + backup + deploy)
#   ./install.sh --no-pkgs        deploy configs only
#   ./install.sh --uninstall      remove what it linked and offer a backup restore
set -Eeuo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONF="${XDG_CONFIG_HOME:-$HOME/.config}"
OSREL="${RYU_OS_RELEASE:-/etc/os-release}"
STAMP="$(date +%Y%m%d-%H%M%S)"
YES=0; DRY=0; DO_PKGS=1; DO_BACKUP=1; UNINSTALL=0
UI=plain; GUI_EXEC=0; WAIT_AT_END=0; NIX_HINT=0
STEP=0; TOTAL=5
MANAGED_DIRS=(hypr waybar kitty rofi dunst)
SHARED_DIRS=(gtk-3.0 gtk-4.0 btop fastfetch qt6ct zathura cava lazygit spicetify)   # backed up, never moved aside (they hold user data)
MIN_HYPR="0.55.0"
FAMILY=unknown; DISTRO_NAME="unknown"
AUR_HELPER=""; MISSING=()
LOG="${TMPDIR:-/tmp}/ryu-install-${STAMP}-$$.log"

# ---------- package lists ----------
PKGS_ARCH=(hyprland hyprlock hypridle hyprsunset xdg-desktop-portal-hyprland xdg-desktop-portal-gtk
  waybar kitty rofi dunst libnotify libnewt thunar fastfetch starship btop socat python3 ffmpeg
  playerctl brightnessctl wireplumber networkmanager
  wl-clipboard cliphist grim slurp imagemagick swaybg
  ttf-jetbrains-mono-nerd ttf-iosevka-nerd awww
  hyprpolkitagent satty wf-recorder hyprpicker
  papirus-icon-theme gnome-themes-extra qt6ct
  zathura zathura-pdf-mupdf cava lazygit bluez bluez-utils)
PKGS_FEDORA=(hyprland hyprlock hypridle hyprsunset xdg-desktop-portal-hyprland xdg-desktop-portal-gtk
  waybar kitty dunst libnotify newt Thunar fastfetch starship btop socat python3 ffmpeg-free
  playerctl brightnessctl wireplumber NetworkManager
  wl-clipboard cliphist grim slurp ImageMagick swaybg
  hyprpolkitagent satty wf-recorder hyprpicker
  papirus-icon-theme gnome-themes-extra qt6ct
  zathura zathura-pdf-mupdf cava lazygit bluez)
PKGS_DEBIAN=(hyprland hyprlock hypridle xdg-desktop-portal-hyprland xdg-desktop-portal-gtk
  waybar kitty rofi dunst libnotify-bin whiptail thunar fastfetch btop socat python3 ffmpeg
  playerctl brightnessctl wireplumber network-manager
  wl-clipboard grim slurp imagemagick swaybg
  wf-recorder papirus-icon-theme gnome-themes-extra qt6ct
  zathura zathura-pdf-poppler cava bluez)

# ---------- ui ----------
if [ -t 1 ] && command -v tput >/dev/null 2>&1 && [ "$(tput colors 2>/dev/null || echo 0)" -ge 8 ]; then
  B=$(tput bold); D=$(tput dim); R=$(tput sgr0)
  RED=$(tput setaf 1); GRN=$(tput setaf 2); YEL=$(tput setaf 3)
else
  B=""; D=""; R=""; RED=""; GRN=""; YEL=""
fi
wt() { whiptail --backtitle "Ryu-dots installer" --title "Ryu-dots" "$@"; }
begin_log() { : >"$LOG"; printf 'Ryu-dots installer log · %s\n' "$STAMP" >"$LOG"; }
log_line() { printf '%s\n' "$*" >>"$LOG"; }
usage() { sed -n '2,7p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0; }
step() {
  STEP=$((STEP+1))
  if [ "$GUI_EXEC" -eq 1 ]; then
    wt --infobox "Step $STEP of $TOTAL · $*\n\nWorking… this can take a few minutes.\nDetails: $LOG" 9 68 || true
    log_line ""
    log_line "== [$STEP/$TOTAL] $* =="
  else
    printf '\n%s[%s/%s]%s %s%s%s\n' "$D" "$STEP" "$TOTAL" "$R" "$B" "$*" "$R"
  fi
}
ok() {
  if [ "$GUI_EXEC" -eq 1 ]; then log_line "  ✔ $*"; else printf '  %s✔%s %s\n' "$GRN" "$R" "$*"; fi
}
info() {
  if [ "$GUI_EXEC" -eq 1 ]; then log_line "  • $*"; else printf '  %s•%s %s\n' "$D" "$R" "$*"; fi
}
warn() {
  if [ "$GUI_EXEC" -eq 1 ]; then log_line "  ! $*"; else printf '  %s!%s %s\n' "$YEL" "$R" "$*"; fi
}
die() {
  if [ "$GUI_EXEC" -eq 1 ]; then
    log_line "  ✘ $*"
    wt --msgbox "$*" 10 68 || true
  else
    printf '  %s✘%s %s\n' "$RED" "$R" "$*" >&2
  fi
  exit 1
}
run() {
  if [ "$DRY" -eq 1 ]; then
    printf '  %s$ %s%s\n' "$D" "$*" "$R"
  elif [ "$GUI_EXEC" -eq 1 ]; then
    printf '+ %s\n' "$*" >>"$LOG"
    "$@" >>"$LOG" 2>&1
  else
    "$@"
  fi
}
ask() { # default yes
  if [ "$YES" -eq 1 ]; then return 0; fi
  if [ "$UI" = whiptail ]; then
    wt --yesno "$1" 13 68
  else
    local a
    read -r -p "  ? $1 [Y/n] " a </dev/tty || return 1
    [[ -z "$a" || "$a" =~ ^[Yy] ]]
  fi
}
banner() {
  if [ "$GUI_EXEC" -eq 1 ]; then return 0; fi
  printf '%s\n' "$B" "   ┌─┐┬ ┬┬ ┬   ┌┬┐┌─┐┌┬┐┌─┐" "   ├┬┘└┬┘│ │─── │││ │ │ └─┐" "   ┴└─ ┴ └─┘  ─┴┘└─┘ ┴ └─┘" "$R"
  if [ "$DRY" -eq 1 ]; then warn "dry-run: nothing will be changed"; fi
  return 0
}
on_err() {
  local rc="$1" line="$2" tail_txt=""
  trap - ERR
  if [ "$GUI_EXEC" -eq 1 ]; then
    printf '\n✘ failed at line %s (exit %s)\n' "$line" "$rc" >>"$LOG" 2>/dev/null || true
    tail_txt="$(tail -n 12 "$LOG" 2>/dev/null || true)"
    wt --msgbox "Installation failed at line $line.\n\n$tail_txt\n\nFull log: $LOG\nBackups (if any): ~/ryu-backup-*.tar.gz" 20 72 || true
  else
    printf '\n  %s✘%s failed at line %s. Backups (if any): ~/ryu-backup-*.tar.gz\n' "$RED" "$R" "$line" >&2
  fi
  exit "$rc"
}
trap 'on_err "$?" "$LINENO"' ERR

# ---------- args ----------
for a in "$@"; do
  case "$a" in
    -y|--yes) YES=1 ;;
    -n|--dry-run) DRY=1 ;;
    --no-pkgs) DO_PKGS=0 ;;
    --uninstall) UNINSTALL=1 ;;
    -h|--help) usage ;;
    *) die "unknown option: $a (try --help)" ;;
  esac
done
if [ "$(id -u)" -eq 0 ]; then die "do not run as root"; fi

# interactive GUI uses whiptail when available, otherwise plain prompts
if [ "$YES" -eq 0 ] && [ "$DRY" -eq 0 ] && [ -t 0 ] && [ -t 1 ] && command -v whiptail >/dev/null 2>&1; then
  UI=whiptail
  export NEWT_COLORS='root=,black:window=white,black:border=white,black:shadow=black,black:title=white,black:button=black,white:actbutton=white,black:checkbox=white,black:actcheckbox=black,white:entry=white,black:listbox=white,black:actlistbox=black,white:textbox=white,black:label=white,black'
fi

# ---------- distro ----------
osval() { sed -n "s/^$1=//p" "$OSREL" 2>/dev/null | head -1 | tr -d '"'; }
detect_family() {
  local id like
  id="$(osval ID)"; like="$(osval ID_LIKE)"; DISTRO_NAME="$(osval PRETTY_NAME)"; [ -n "$DISTRO_NAME" ] || DISTRO_NAME="$id"
  case " $id $like " in
    *" arch "*|*" cachyos "*|*" endeavouros "*|*" manjaro "*|*" garuda "*) FAMILY=arch ;;
    *" fedora "*|*" rhel "*|*" nobara "*) FAMILY=fedora ;;
    *" debian "*|*" ubuntu "*) FAMILY=debian ;;
    *" nixos "*) FAMILY=nix ;;
    *)
      if command -v pacman >/dev/null 2>&1; then FAMILY=arch
      elif command -v dnf >/dev/null 2>&1; then FAMILY=fedora
      elif command -v apt-get >/dev/null 2>&1; then FAMILY=debian
      fi ;;
  esac
}

# ---------- uninstall ----------
walk_targets() {
  local pair src dst f rel
  for pair in "$REPO/config:$CONF" "$REPO/home:$HOME" "$REPO/bin:$HOME/.local/bin"; do
    src="${pair%%:*}"; dst="${pair#*:}"
    [ -d "$src" ] || continue
    while IFS= read -r -d '' f; do
      rel="${f#"$src"/}"
      printf '%s\t%s\n' "$f" "$dst/${rel%.tpl}"
    done < <(find "$src" -type f -print0)
  done
}
do_uninstall() {
  banner
  TOTAL=2; STEP=0
  if [ "$UI" = whiptail ] && [ "$YES" -eq 0 ] && [ "$DRY" -eq 0 ]; then
    if ! wt --yesno "Uninstall Ryu-dots?\n\nRemoves the symlinks and generated files it deployed.\nYour wallpapers and qylock data are kept." 12 68; then exit 0; fi
  fi
  step "Removing Ryu-dots files"
  local n=0 src dst
  while IFS=$'\t' read -r src dst; do
    if [ -L "$dst" ] && [[ "$(readlink "$dst")" == "$REPO"/* ]]; then run rm -f "$dst"; n=$((n+1))
    elif [[ "$src" == *.tpl ]] && [ -f "$dst" ] && [ ! -L "$dst" ]; then run rm -f "$dst"; n=$((n+1)); fi
  done < <(walk_targets)
  for d in "${MANAGED_DIRS[@]}" "${SHARED_DIRS[@]}"; do run rm -f "$CONF/$d/.ryu-managed"; done
  ok "removed $n files"
  step "Restore previous setup"
  local latest
  latest="$(ls -1t "$HOME"/ryu-backup-*.tar.gz 2>/dev/null | head -1 || true)"
  if [ -n "$latest" ] && ask "restore $(basename "$latest")?"; then
    run tar -xzf "$latest" -C "$HOME"; ok "restored $latest"
  else
    info "no backup restored. Moved-aside folders look like ~/.config/<name>.old-*"
  fi
  info "qylock data is left alone (~/.local/share/qylock, ~/.config/qylock, ~/.config/ryu/lock). Remove it if you do not want it."
  if [ "$GUI_EXEC" -eq 1 ]; then wt --msgbox "Ryu-dots uninstalled.\n\nLog: $LOG" 10 66 || true; fi
  exit 0
}

# ---------- packages ----------
ensure_aur_helper() {
  [ -n "$AUR_HELPER" ] && return 0
  local h
  for h in paru yay; do command -v "$h" >/dev/null 2>&1 && { AUR_HELPER="$h"; return 0; }; done
  if ! ask "no AUR helper found. Build paru-bin?"; then return 1; fi
  run sudo pacman -S --needed git base-devel
  local tmp
  tmp="$(mktemp -d)"
  run git clone https://aur.archlinux.org/paru-bin.git "$tmp/paru-bin"
  if [ "$DRY" -eq 1 ]; then
    info "(makepkg -si in $tmp/paru-bin)"
  else
    if [ "$GUI_EXEC" -eq 1 ]; then wt --infobox "Building AUR helper (paru-bin)…\n\nDetails: $LOG" 8 68 || true; fi
    run bash -c "cd '$tmp/paru-bin' && makepkg -si --noconfirm"
  fi
  AUR_HELPER=paru
}
arch_install() {
  # two bulk queries (installed / available in repos) instead of one pacman call per package
  local p repo=() aur=() flags=(--needed) installed avail
  if [ "$YES" -eq 1 ] || [ "$GUI_EXEC" -eq 1 ]; then flags+=(--noconfirm); fi
  installed=" $( { pacman -Qq 2>/dev/null || true; } | tr '\n' ' ') "
  avail=" $( { pacman -Slq 2>/dev/null || true; } | tr '\n' ' ') "
  for p in "$@"; do
    [[ "$installed" == *" $p "* ]] && continue
    if [[ "$avail" == *" $p "* ]]; then repo+=("$p"); else aur+=("$p"); fi
  done
  if [ ${#repo[@]} -gt 0 ]; then run sudo pacman -S "${flags[@]}" "${repo[@]}"; fi
  if [ ${#aur[@]} -gt 0 ]; then
    if ensure_aur_helper; then run "$AUR_HELPER" -S "${flags[@]}" "${aur[@]}"
    else MISSING+=("${aur[@]}"); fi
  fi
  return 0
}
best_effort_install() { # fedora / debian: one by one, collect failures
  if [ "$DRY" -eq 1 ]; then info "would install (best effort): $*"; return 0; fi
  local p
  for p in "$@"; do
    case "$FAMILY" in
      fedora) rpm -q "$p" >/dev/null 2>&1 && continue
              run sudo dnf install -y "$p" >/dev/null 2>&1 || MISSING+=("$p") ;;
      debian) dpkg -s "$p" >/dev/null 2>&1 && continue
              run sudo apt-get install -y "$p" >/dev/null 2>&1 || MISSING+=("$p") ;;
    esac
  done
  return 0
}
nerd_font_fallback() { # distros without Nerd Font packages: user-level download
  local f
  for f in JetBrainsMono Iosevka; do
    fc-list 2>/dev/null | grep -qi "$f.*Nerd" && continue
    info "installing $f Nerd Font (user)"
    run bash -c "mkdir -p ~/.local/share/fonts/${f}Nerd && curl -fL https://github.com/ryanoasis/nerd-fonts/releases/latest/download/${f}.tar.xz | tar -xJ -C ~/.local/share/fonts/${f}Nerd && fc-cache -f" \
      || MISSING+=("$f-Nerd-Font")
  done
  return 0
}
install_core() {
  case "$FAMILY" in
    arch)
      local list=("${PKGS_ARCH[@]}")
      pacman -Qq 2>/dev/null | grep -qi '^bibata' || list+=(bibata-cursor-theme-bin)
      info "checking ${#list[@]} packages"
      arch_install "${list[@]}" ;;
    fedora)
      run sudo dnf install -y dnf-plugins-core
      run sudo dnf copr enable -y solopasha/hyprland
      local rofi_pkg="rofi"
      if dnf info rofi-wayland >/dev/null 2>&1; then rofi_pkg="rofi-wayland"; fi
      best_effort_install "${PKGS_FEDORA[@]}" "$rofi_pkg" ;;
    debian)
      run sudo apt-get update
      best_effort_install "${PKGS_DEBIAN[@]}" ;;
    *) info "packages skipped on this distro" ;;
  esac
  if [ "$FAMILY" != arch ]; then
    nerd_font_fallback
    command -v starship >/dev/null 2>&1 || run bash -c 'curl -fsSL https://starship.rs/install.sh | sh -s -- -y -b ~/.local/bin' || MISSING+=(starship)
  fi
  return 0
}
nix_hint() {
  local f="$HOME/ryu-nix-packages.txt"
  if [ "$DRY" -eq 1 ]; then info "(would save the NixOS package list to $f)"; return 0; fi
  cat >"$f" <<'NIX'
# Add to your NixOS configuration, rebuild, then deploy configs with: ./install.sh --no-pkgs
programs.hyprland.enable = true;
environment.systemPackages = with pkgs; [
  hyprlock hypridle hyprsunset hyprpolkitagent hyprpicker xdg-desktop-portal-hyprland
  waybar kitty rofi dunst libnotify newt xfce.thunar fastfetch starship btop socat python3 ffmpeg
  playerctl brightnessctl wireplumber networkmanager wl-clipboard cliphist grim slurp
  imagemagick swaybg awww satty wf-recorder papirus-icon-theme gnome-themes-extra
  zathura cava lazygit bibata-cursors bluez
  nerd-fonts.jetbrains-mono nerd-fonts.iosevka
];
# names follow nixos-unstable; adjust if your channel differs
NIX
  info "NixOS package list saved to $f"
}

# ---------- install steps ----------
backup() {
  local items=() d
  for d in "${MANAGED_DIRS[@]}"; do
    if [ -d "$CONF/$d" ] && [ ! -L "$CONF/$d" ] && [ ! -e "$CONF/$d/.ryu-managed" ]; then items+=(".config/$d"); fi
  done
  for d in "${SHARED_DIRS[@]}"; do
    if [ -d "$CONF/$d" ] && [ ! -L "$CONF/$d" ] && [ ! -e "$CONF/$d/.ryu-managed" ]; then items+=(".config/$d"); fi
  done
  if [ -f "$CONF/starship.toml" ] && [ ! -L "$CONF/starship.toml" ] && ! grep -q 'generated by Ryu-dots' "$CONF/starship.toml"; then
    items+=(".config/starship.toml")
  fi
  if [ -f "$HOME/.bashrc" ] && [ ! -L "$HOME/.bashrc" ]; then items+=(".bashrc"); fi
  if [ ${#items[@]} -eq 0 ]; then ok "nothing to back up (already managed or fresh)"; return 0; fi
  local out="$HOME/ryu-backup-$STAMP.tar.gz"
  [ -e "$out" ] && out="$HOME/ryu-backup-$STAMP-$$.tar.gz"
  run tar -czf "$out" -C "$HOME" "${items[@]}"
  ok "backup: $out"
  for d in "${MANAGED_DIRS[@]}"; do
    if [ -d "$CONF/$d" ] && [ ! -L "$CONF/$d" ] && [ ! -e "$CONF/$d/.ryu-managed" ]; then
      run mv "$CONF/$d" "$CONF/$d.old-$STAMP"; info "moved aside: ~/.config/$d -> $d.old-$STAMP"
    fi
  done
  return 0
}
deploy() {
  run chmod +x "$REPO"/bin/* "$REPO"/theme/apply.sh
  run "$REPO/theme/apply.sh"
  local d f
  for d in "${MANAGED_DIRS[@]}" "${SHARED_DIRS[@]}"; do if [ "$DRY" -eq 0 ] && [ -d "$CONF/$d" ]; then touch "$CONF/$d/.ryu-managed"; fi; done
  ok "linked and rendered (colors from theme/palette.env)"
  # your wallpapers + avatar travel with the repo
  run mkdir -p "$HOME/Pictures/Wallpapers"
  if compgen -G "$REPO/wallpapers/*.*" >/dev/null 2>&1; then
    for f in "$REPO"/wallpapers/*.*; do [ -e "$HOME/Pictures/Wallpapers/$(basename "$f")" ] || run cp "$f" "$HOME/Pictures/Wallpapers/"; done
    ok "wallpapers copied from repo"
    run "$REPO/bin/ryu-wall" --cache
    # when re-running inside a Hyprland session, show the wallpaper right away
    if [ "$DRY" -eq 0 ] && [ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ] && command -v hyprctl >/dev/null 2>&1; then
      run "$REPO/bin/ryu-wall" --restore || true
    fi
  fi
  if [ -f "$REPO/assets/face.png" ] && [ ! -e "$HOME/.face" ]; then run cp "$REPO/assets/face.png" "$HOME/.face"; ok "avatar installed (~/.face)"; fi
}
final_touches() {
  local hv="" bin
  for bin in Hyprland hyprland; do
    if command -v "$bin" >/dev/null 2>&1; then hv="$("$bin" --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1 || true)"; break; fi
  done
  if [ -n "$hv" ]; then
    if [ "$(printf '%s\n%s\n' "$MIN_HYPR" "$hv" | sort -V | head -1)" = "$MIN_HYPR" ]; then ok "Hyprland $hv (Lua config supported)"
    else warn "Hyprland $hv is older than $MIN_HYPR. The Lua config needs $MIN_HYPR+."; fi
  else info "Hyprland not found yet"; fi
  if command -v systemctl >/dev/null 2>&1 && ! systemctl is-enabled NetworkManager >/dev/null 2>&1; then
    if ask "enable NetworkManager (Wi-Fi menu needs it)?"; then run sudo systemctl enable --now NetworkManager; fi
  fi
  if getent group video >/dev/null 2>&1 && ! id -nG | tr ' ' '\n' | grep -qx video; then
    if ask "add $(id -un) to the 'video' group (brightness keys)?"; then
      run sudo usermod -aG video "$(id -un)"; warn "log out and back in for the group to apply"
    fi
  fi
  if [ ! -e "$HOME/.face" ]; then info "tip: put a square image at ~/.face (lockscreen avatar), or in the repo at assets/face.png"; fi
  if [ ${#MISSING[@]} -gt 0 ]; then
    warn "could not install automatically: ${MISSING[*]}"
    info "install those manually, then re-run ./install.sh (it only does what is missing)"
  fi
}
finish_install() {
  if [ "$GUI_EXEC" -eq 1 ]; then
    local extra=""
    if [ "$NIX_HINT" -eq 1 ]; then extra="Nix package list: ~/ryu-nix-packages.txt\n"; fi
    wt --msgbox "Done. Ryu-dots is installed.\n\nLog out and choose Hyprland (or run: Hyprland).\n\nRecolor: edit theme/palette.env, then ./theme/apply.sh\nHealth:  ryu-doctor\nUndo:    ./install.sh --uninstall\n\nKeys: Super+Space launcher · Super+W wallpapers\n      Super+X control center · Super+B bar mode\n      Super+Shift+B bar style · Super+M visualizer\n${extra}\nFull log: $LOG" 19 72 || true
  else
    printf '\n%sDone.%s\n' "$B" "$R"
    cat <<MSG
  Start:      log out, pick Hyprland   (or run: Hyprland)
  Recolor:    edit theme/palette.env, then ./theme/apply.sh
  Health:     ryu-doctor   ·   Speed: ryu-bench --save   ·   Battery: Super+Shift+P
  Optional:   ryu-qylock setup (lockscreens) · ryu-sddm preview (login screen) · ryu-spicetify (Spotify)
  Undo:       ./install.sh --uninstall
  Keys:       Super+Return term · Super+Space launcher · Super+W wallpapers
              Super+Shift+W wifi · Super+N night light · Super+L lock
              Super+Shift+T theme · Super+Shift+A animations · Super+Shift+Q power
              Super+B bar mode · Super+Shift+B bar style · Super+M visualizer
              Super+/ all keybinds · Super+X control center · Super+Shift+L layout
MSG
    if [ "$NIX_HINT" -eq 1 ]; then printf '  NixOS:      package list saved to ~/ryu-nix-packages.txt\n'; fi
  fi
}
run_install() {
  banner
  STEP=0
  step "Preflight"
  [ -f "$REPO/theme/apply.sh" ] || die "run this from the Ryu-dots repo"
  ok "repo: $REPO"
  case "$FAMILY" in
    arch|fedora) ok "distro: $DISTRO_NAME (family: $FAMILY)" ;;
    debian) ok "distro: $DISTRO_NAME (family: debian)"; warn "Hyprland 0.55+ is usually not in Debian/Ubuntu repos. Install it separately." ;;
    nix) warn "NixOS: packages must come from your Nix config. Configs will still deploy."; DO_PKGS=0; NIX_HINT=1 ;;
    *) warn "unknown distro: packages skipped, configs will still deploy"; DO_PKGS=0 ;;
  esac
  if [ "$NIX_HINT" -eq 1 ]; then nix_hint; fi
  if [ "$DO_PKGS" -eq 1 ] && [ "$DRY" -eq 0 ] && ! command -v sudo >/dev/null 2>&1; then
    die "sudo is required for packages (or run with --no-pkgs)"
  fi

  step "Core packages"
  if [ "$DO_PKGS" -eq 1 ]; then
    install_core; ok "core step done"
  else
    info "skipped. Needed: hyprland hyprlock hypridle hyprsunset waybar kitty rofi dunst thunar fastfetch starship btop playerctl brightnessctl wireplumber networkmanager wl-clipboard cliphist grim slurp imagemagick swaybg libnotify python3 ffmpeg, JetBrainsMono + Iosevka Nerd Fonts, Bibata cursor (optional: mpvpaper for video wallpapers)"
  fi

  step "Backup"
  if [ "$DO_BACKUP" -eq 1 ]; then backup; else info "skipped"; fi

  step "Deploy configs"
  deploy

  step "Final touches"
  final_touches
  finish_install
}

gui_options() {
  local sel pkg_state=on
  if [ "$FAMILY" = nix ] || [ "$FAMILY" = unknown ]; then pkg_state=off; fi
  sel="$(wt --checklist "Choose what the installer should do" 15 66 4 \
    "pkgs" "Install missing packages" "$pkg_state" \
    "backup" "Back up existing configs" "on" \
    3>&1 1>&2 2>&3)" || return 1
  sel="$(printf '%s' "$sel" | tr -d '"')"
  DO_PKGS=0; DO_BACKUP=0
  case " $sel " in *" pkgs "*) DO_PKGS=1 ;; esac
  case " $sel " in *" backup "*) DO_BACKUP=1 ;; esac
  return 0
}

# ---------- main ----------
detect_family
if [ ! -f "$REPO/theme/apply.sh" ]; then die "run this from the Ryu-dots repo"; fi

if [ "$UI" = whiptail ]; then
  if [ "$UNINSTALL" -eq 1 ]; then
    begin_log; GUI_EXEC=1; do_uninstall
  fi
  while true; do
    choice="$(wt --menu "Distro: $DISTRO_NAME ($FAMILY)\n\nminimal · monochrome · glass" 16 66 6 \
      "install"   "Install or repair Ryu-dots" \
      "preview"   "Preview the install (dry run)" \
      "uninstall" "Remove Ryu-dots and restore backup" \
      "quit"      "Exit" 3>&1 1>&2 2>&3)" || exit 0
    case "$choice" in
      install)
        if ! gui_options; then continue; fi
        pkg_txt="no"; if [ "$DO_PKGS" -eq 1 ]; then pkg_txt="yes"; fi
        bak_txt="no"; if [ "$DO_BACKUP" -eq 1 ]; then bak_txt="yes"; fi
        if wt --yesno "Install Ryu-dots?\n\nDistro: $DISTRO_NAME ($FAMILY)\nPackages: $pkg_txt\nBackup: $bak_txt\n\nConfigs deploy to ~/.config and ~/.local/bin." 15 68; then
          if command -v sudo >/dev/null 2>&1; then
            printf '  Administrator authentication (packages / system tweaks).\n'
            sudo -v || die "sudo authentication failed"
          fi
          begin_log; GUI_EXEC=1; run_install
          break
        fi
        continue ;;
      preview)
        DRY=1; YES=1; UI=plain; WAIT_AT_END=1; run_install; break ;;
      uninstall)
        begin_log; GUI_EXEC=1; do_uninstall ;;
      *) exit 0 ;;
    esac
  done
  if [ "$WAIT_AT_END" -eq 1 ]; then
    printf '\n'
    read -r -p "  Press Enter to close..." _ </dev/tty || true
  fi
  exit 0
fi

if [ "$UNINSTALL" -eq 1 ]; then do_uninstall; fi
run_install
exit 0
