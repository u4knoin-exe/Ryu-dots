#!/usr/bin/env bash
# Isolated tests for wallpaper-adaptive palettes: generation, contrast, retint and stale adaptive clearing.
set -euo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT

mkdir -p "$T/home/.cache/ryu-wall" "$T/repo/bin" "$T/repo/theme/palettes" "$T/stubbin" "$T/walls" \
  "$T/check/theme/palettes" "$T/check/config" "$T/check/theme/sddm"
printf 'fake sunset\n' > "$T/walls/sunset.jpg"
printf 'fake ocean\n' > "$T/walls/ocean.jpg"

cat > "$T/stubbin/magick" <<'STUB'
#!/usr/bin/env bash
case " $* " in
  *" histogram:info:- "*)
    if [ "${STUB_PALETTE:-amber}" = blue ]; then
      printf '%s\n' '140: (70, 130, 230) #4682E6 srgb(70,130,230)' '60: (10, 14, 28) #0A0E1C srgb(10,14,28)'
    else
      printf '%s\n' '140: (236, 182, 111) #ECB66F srgb(236,182,111)' '60: (13, 15, 13) #0D0F0D srgb(13,15,13)'
    fi ;;
  *" txt:- "*)
    printf '%s\n' '0,0: (200,100,50)  #C86432  srgb(200,100,50)' ;;
  *) exit 1 ;;
esac
STUB
cat > "$T/stubbin/notify-send" <<'STUB'
#!/usr/bin/env bash
exit 0
STUB
chmod +x "$T/stubbin/magick" "$T/stubbin/notify-send"
export PATH="$T/stubbin:$PATH"
unset XDG_CONFIG_HOME WAYLAND_DISPLAY DISPLAY

# 1. ryu-palette derives adaptive dark + light palettes that pass theme/check.sh contrast floors
"$ROOT/bin/ryu-palette" "$T/walls/sunset.jpg" dark > "$T/dark.env"
"$ROOT/bin/ryu-palette" "$T/walls/sunset.jpg" light > "$T/light.env"
grep -qx 'adaptive=wall' "$T/dark.env"
grep -qx 'adaptive=wall' "$T/light.env"
grep -qx 'theme=custom-sunset-dark' "$T/dark.env"
grep -qx 'theme=custom-sunset-light' "$T/light.env"
grep -qx 'scheme=dark' "$T/dark.env"
grep -qx 'scheme=light' "$T/light.env"
cp "$T/dark.env" "$T/check/theme/palettes/custom-sunset-dark.env"
cp "$T/light.env" "$T/check/theme/palettes/custom-sunset-light.env"
cp "$ROOT/theme/check.sh" "$T/check/theme/check.sh"
cp "$ROOT/theme/defaults.env" "$T/check/theme/defaults.env"
: > "$T/check/theme/palette.env"
chmod +x "$T/check/theme/check.sh"
out="$("$T/check/theme/check.sh")"
grep -q 'templates and palettes ok (contrast ok)' <<<"$out"
echo "adaptive palette contrast OK"

# 2. ryu-theme --retint-if-wall regenerates the full palette for a new wallpaper, keeping the scheme
cp "$ROOT/bin/ryu-theme" "$ROOT/bin/ryu-palette" "$T/repo/bin/"
for f in "$ROOT"/theme/palettes/*.env; do
  case "${f##*/}" in custom-*) continue ;; esac
  cp "$f" "$T/repo/theme/palettes/"
done
cp "$ROOT/theme/defaults.env" "$T/repo/theme/defaults.env"
cp "$ROOT/theme/palettes/mono.env" "$T/repo/theme/palette.env"
cat > "$T/repo/theme/apply.sh" <<'SH'
#!/usr/bin/env bash
printf 'applied\n' >> "$HOME/apply.log"
SH
cat > "$T/repo/bin/ryu-wall" <<'SH'
#!/usr/bin/env bash
printf 'ryu-wall %s\n' "$*" >> "$HOME/wall.log"
exit 0
SH
chmod +x "$T/repo/theme/apply.sh" "$T/repo/bin/ryu-theme" "$T/repo/bin/ryu-palette" "$T/repo/bin/ryu-wall"

theme() { HOME="$T/home" RYU_THEME_NO_SNAPSHOT=1 "$T/repo/bin/ryu-theme" "$@"; }
printf '%s\n' "$T/walls/sunset.jpg" > "$T/home/.cache/ryu-wall/current"
theme wall --full dark >/dev/null
grep -qx 'theme=custom-sunset-dark' "$T/repo/theme/palette.env"
grep -qx 'scheme=dark' "$T/repo/theme/palette.env"
grep -qx 'adaptive=wall' "$T/repo/theme/palette.env"
[ -f "$T/repo/theme/palettes/custom-sunset-light.env" ]
grep -qx 'adaptive=wall' "$T/repo/theme/palettes/custom-sunset-light.env"
grep -q 'applied' "$T/home/apply.log"
amber_dark_accent="$(sed -n 's/^accent=//p' "$T/repo/theme/palette.env")"
amber_light_accent="$(sed -n 's/^accent=//p' "$T/repo/theme/palettes/custom-sunset-light.env")"

# switch active scheme to light, then change wallpaper to an ocean-blue image
theme wall --full light >/dev/null
grep -qx 'theme=custom-sunset-light' "$T/repo/theme/palette.env"
grep -qx 'scheme=light' "$T/repo/theme/palette.env"
[ "$(sed -n 's/^accent=//p' "$T/repo/theme/palette.env")" = "$amber_light_accent" ]
printf '%s\n' "$T/walls/ocean.jpg" > "$T/home/.cache/ryu-wall/current"
: > "$T/home/apply.log"
export STUB_PALETTE=blue
theme --retint-if-wall >/dev/null
unset STUB_PALETTE
grep -qx 'theme=custom-ocean-light' "$T/repo/theme/palette.env"
grep -qx 'scheme=light' "$T/repo/theme/palette.env"
grep -qx 'adaptive=wall' "$T/repo/theme/palette.env"
[ -f "$T/repo/theme/palettes/custom-ocean-dark.env" ]
[ -f "$T/repo/theme/palettes/custom-ocean-light.env" ]
grep -qx "$T/walls/ocean.jpg" "$T/home/.cache/ryu-wall/themes/custom-ocean-light"
# the old custom palette keeps its own wallpaper mapping
grep -qx "$T/walls/sunset.jpg" "$T/home/.cache/ryu-wall/themes/custom-sunset-light"
ocean_accent="$(sed -n 's/^accent=//p' "$T/repo/theme/palette.env")"
[ "$ocean_accent" != "$amber_light_accent" ]
[ "$amber_dark_accent" != "$amber_light_accent" ]
grep -q 'applied' "$T/home/apply.log"
echo "adaptive retint OK"

# 3. switching to a bundled palette clears the adaptive marker
theme mono >/dev/null
grep -qx 'theme=mono' "$T/repo/theme/palette.env"
! grep -q '^adaptive=' "$T/repo/theme/palette.env"
echo "adaptive marker cleared OK"

# 4. legacy theme=wall still falls back to accent-only retinting
printf 'theme=wall\n' > "$T/repo/theme/palette.env"
theme --retint-if-wall >/dev/null
grep -qx 'theme=wall' "$T/repo/theme/palette.env"
grep -qx 'accent=c58463' "$T/repo/theme/palette.env"
grep -qx 'accent2=e6b9a3' "$T/repo/theme/palette.env"
! grep -q '^adaptive=' "$T/repo/theme/palette.env"
echo "legacy wall tint OK"
