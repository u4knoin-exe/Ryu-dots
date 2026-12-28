#!/usr/bin/env bash
# Deploy: config/ -> ~/.config, home/ -> ~, bin/ -> ~/.local/bin
# *.tpl files are rendered with theme/palette.env ({{key}} placeholders, plus {{home}}).
# Everything else is symlinked, so edits in the repo go live instantly.
# Written to be cheap on re-runs: no process per file for links, dirs or checks.
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PALETTE="$REPO/theme/palette.env"
SEDFILE="$(mktemp)"; trap 'rm -f "$SEDFILE"' EXIT
declare -A P   # palette values, palette.env first so it wins over defaults.env

# keep sed replacements safe when a value contains &, | or a backslash (e.g. a home path)
sed_escape() { printf '%s' "$1" | sed 's/[\\&|]/\\&/g'; }

# "|| [ -n "$k" ]" keeps a last line that has no trailing newline.
for src in "$PALETTE" "$REPO/theme/defaults.env"; do
  [ -f "$src" ] || continue
  while IFS='=' read -r k v || [ -n "$k" ]; do
    [[ -z "$k" || "$k" == \#* ]] && continue
    [[ "$k" =~ ^[a-z_0-9]+$ ]] || continue
    [[ -n "${P[$k]+x}" ]] && continue
    P[$k]="$v"
    printf 's|{{%s}}|%s|g\n' "$k" "$(sed_escape "$v")" >> "$SEDFILE"
  done < "$src"
done
# decimal "r;g;b" versions of the colors, e.g. {{accent_rgb}} -> 212;212;212 (pure bash, no processes)
for k in bg surface overlay fg muted accent accent2 accent_dim red green yellow blue cyan; do
  h="${P[$k]-}"
  [[ "$h" =~ ^[0-9a-fA-F]{6}$ ]] || continue
  printf 's|{{%s_rgb}}|%d;%d;%d|g\n' "$k" "0x${h:0:2}" "0x${h:2:2}" "0x${h:4:2}" >> "$SEDFILE"
done
printf 's|{{home}}|%s|g\n' "$(sed_escape "$HOME")" >> "$SEDFILE"

declare -A made
ensure_dir() { [[ -n "${made[$1]+x}" ]] || { mkdir -p "$1"; made[$1]=1; }; }

deploy_tree() {
  local src="$1" dst="$2" f rel out tmp content
  [ -d "$src" ] || return 0
  while IFS= read -r -d '' f; do
    rel="${f#"$src"/}"
    if [[ "$f" == *.tpl ]]; then
      out="$dst/${rel%.tpl}"; ensure_dir "${out%/*}"
      # render beside the target and move into place: atomic, and a broken render never replaces a working file
      tmp="$out.ryu-tmp"
      sed -f "$SEDFILE" "$f" > "$tmp"
      content="$(<"$tmp")"
      if [[ "$content" =~ \{\{[a-z_0-9]+\}\} ]]; then
        echo "apply.sh: kept the old ${out#"$HOME"/}, unresolved: $(grep -oE '\{\{[a-z_0-9]+\}\}' "$tmp" | sort -u | tr '\n' ' ')" >&2
        rm -f "$tmp"
      else
        [ -L "$out" ] && rm -f "$out"
        mv -f "$tmp" "$out"
      fi
    else
      out="$dst/$rel"; ensure_dir "${out%/*}"
      [ -L "$out" ] && [ "$out" -ef "$f" ] && continue    # already linked to the right file
      ln -sfn "$f" "$out"
    fi
  done < <(find "$src" -type f -print0)
}

CONF="${XDG_CONFIG_HOME:-$HOME/.config}"
deploy_tree "$REPO/config" "$CONF"
deploy_tree "$REPO/home"   "$HOME"
deploy_tree "$REPO/bin"    "$HOME/.local/bin"

# shell completions for every ryu-* command (bash, zsh, fish)
if [ -d "$REPO/completions" ]; then
  COMP_BASH="$HOME/.local/share/bash-completion/completions"
  COMP_SHARE="$HOME/.local/share/ryu/completions"
  COMP_ZSH="$HOME/.local/share/zsh/site-functions"
  COMP_FISH="$CONF/fish/completions"
  ensure_dir "$COMP_BASH"
  ensure_dir "$COMP_SHARE"
  ensure_dir "$COMP_ZSH"
  ensure_dir "$COMP_FISH"
  ln -sfn "$REPO/completions/ryu.bash" "$COMP_SHARE/ryu.bash"
  ln -sfn "$REPO/completions/_ryu" "$COMP_ZSH/_ryu"
  ln -sfn "$REPO/completions/ryu.fish" "$COMP_FISH/ryu.fish"
  for cmd in "$REPO"/bin/ryu-*; do
    [ -e "$cmd" ] || continue
    name="${cmd##*/}"
    ln -sfn "$REPO/completions/ryu.bash" "$COMP_BASH/$name"
    ln -sfn "$REPO/completions/ryu.fish" "$COMP_FISH/$name.fish"
  done
  if [ -f "$HOME/.zshrc" ] && ! grep -q 'ryu completions' "$HOME/.zshrc" 2>/dev/null; then
    printf '\n# ryu completions\nfpath=("%s" $fpath)\nautoload -Uz compinit && compinit -C\n' "$COMP_ZSH" >> "$HOME/.zshrc"
  fi
fi

# waifu fastfetch logo: seed the active-logo cache with the bundled default once
waifu_cache="$HOME/.cache/ryu/waifu"
if [ ! -f "$waifu_cache/current.png" ]; then
  for f in "$HOME/.local/share/ryu/waifus"/*.{png,jpg,jpeg,webp}; do
    [ -f "$f" ] || continue
    mkdir -p "$waifu_cache"
    cp -f "$f" "$waifu_cache/current.png"
    printf '%s\n' "$f" > "$waifu_cache/current.source"
    break
  done
fi

# btop: point at the ryu theme, keep its background transparent (glass); only touch the file when needed
ensure_dir "$CONF/btop"
if [ -f "$CONF/btop/btop.conf" ]; then
  content="$(<"$CONF/btop/btop.conf")"
  if [[ "$content" != *'color_theme = "ryu"'* || "$content" != *'theme_background = False'* ]]; then
    sed -i -E 's/^color_theme *=.*/color_theme = "ryu"/; s/^theme_background *=.*/theme_background = False/' "$CONF/btop/btop.conf"
  fi
else
  printf 'color_theme = "ryu"\ntheme_background = False\n' > "$CONF/btop/btop.conf"
fi

# GTK / desktop settings: only when they changed since the last run (each gsettings call is a process)
if command -v gsettings >/dev/null 2>&1 && [ -n "${DBUS_SESSION_BUS_ADDRESS:-}" ]; then
  want="${P[scheme]-}|${P[gtk_theme]-}|${P[icon_theme]-}|${P[font]-}|22"
  stamp="$HOME/.cache/ryu/gsettings.stamp"
  have=""; [ -f "$stamp" ] && have="$(<"$stamp")"
  if [ "$have" != "$want" ]; then
    [ "${P[scheme]-}" = light ] && cs="prefer-light" || cs="prefer-dark"
    gsettings set org.gnome.desktop.interface color-scheme "$cs" 2>/dev/null || true
    gsettings set org.gnome.desktop.interface gtk-theme "${P[gtk_theme]-}" 2>/dev/null || true
    gsettings set org.gnome.desktop.interface icon-theme "${P[icon_theme]-}" 2>/dev/null || true
    gsettings set org.gnome.desktop.interface cursor-theme "Bibata-Modern-Classic" 2>/dev/null || true
    gsettings set org.gnome.desktop.interface cursor-size 22 2>/dev/null || true
    gsettings set org.gnome.desktop.interface font-name "${P[font]-} 10" 2>/dev/null || true
    ensure_dir "${stamp%/*}"; printf '%s' "$want" > "$stamp"
  fi
fi

echo "applied."
if command -v hyprctl >/dev/null 2>&1 && [ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ]; then
  hyprctl reload >/dev/null 2>&1 || true
  if [ -x "$REPO/bin/ryu-bar" ]; then
    "$REPO/bin/ryu-bar" reload >/dev/null 2>&1 || true
  else
    pkill -SIGUSR2 waybar 2>/dev/null || true
  fi
  pkill -USR1 -x kitty 2>/dev/null || true      # live-reload kitty colors
  pkill -x dunst 2>/dev/null || true
  (setsid dunst >/dev/null 2>&1 &) || true
fi
