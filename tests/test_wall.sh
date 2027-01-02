#!/usr/bin/env bash
# Isolated tests for ryu-wall favorites, slideshow presets and palette sync.
set -euo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT

mkdir -p "$T/home" "$T/walls" "$T/repo/bin" "$T/repo/theme" "$T/stubbin" "$T/snaps"
printf 'fake-a\n' > "$T/walls/alpha.png"
printf 'fake-b\n' > "$T/walls/beta.png"
mkdir -p "$T/walls/sub/deep" "$T/walls/.previews/sub"
printf 'fake-c\n' > "$T/walls/sub/deep/gamma.png"
printf 'fake-v\n' > "$T/walls/sub/clip.mp4"
printf 'fake-p\n' > "$T/walls/.previews/sub/preview.jpg"
cat > "$T/stubbin/mpvpaper" <<'STUB'
#!/usr/bin/env bash
exit 0
STUB
chmod +x "$T/stubbin/mpvpaper"
printf 'theme=mono\n' > "$T/repo/theme/palette.env"
cp "$ROOT/bin/ryu-wall" "$T/repo/bin/ryu-wall"
cat > "$T/repo/bin/ryu-theme" <<'STUB'
#!/usr/bin/env bash
printf 'ryu-theme %s\n' "$*" >> "$HOME/calls.log"
exit 0
STUB
chmod +x "$T/repo/bin/ryu-theme"
printf '#!/bin/sh\nexit 1\n' > "$T/stubbin/magick"
chmod +x "$T/stubbin/magick"
export PATH="$T/stubbin:$T/repo/bin:$PATH"
unset XDG_CONFIG_HOME WAYLAND_DISPLAY DISPLAY

wall() { HOME="$T/home" WALL_DIR="$T/walls" "$T/repo/bin/ryu-wall" "$@"; }

wall --favorite "$T/walls/alpha.png" | grep -q 'starred alpha.png'
[ -f "$T/home/.cache/ryu-wall/favorites" ]
grep -Fxq "$T/walls/alpha.png" "$T/home/.cache/ryu-wall/favorites"
wall --favorites | grep -Fxq "$T/walls/alpha.png"
wall --favorite "$T/walls/alpha.png" | grep -q 'unstarred alpha.png'
[ ! -s "$T/home/.cache/ryu-wall/favorites" ] || ! grep -Fq alpha.png "$T/home/.cache/ryu-wall/favorites"
! wall --favorite "$T/walls/missing.png" >/dev/null 2>&1

# cache build refreshes all thumbnails so picker tabs stay complete; reported count follows the filter
wall --favorite "$T/walls/alpha.png" >/dev/null
out="$(wall --fav --cache)"
echo "$out" | grep -q 'thumbnails ready (1 images'
wall --favorite "$T/walls/alpha.png" >/dev/null
out="$(wall --fav --cache)"
echo "$out" | grep -q 'thumbnails ready (0 images'
! grep -q 'thumbnails ready' <<<"$out"

# wallpapers in nested folders are included (images + videos with mpvpaper)
out="$(wall --cache)"
echo "$out" | grep -q 'thumbnails ready (4 images'
grep -q 'folder/name' <(wall --help)
grep -q -- '--strip' <(wall --help)
grep -q -- '--images' <(wall --help)
grep -q -- '--videos' <(wall --help)
out="$(wall --images --cache)"
echo "$out" | grep -q 'thumbnails ready (3 images'
out="$(wall --videos --cache)"
echo "$out" | grep -q 'thumbnails ready (1 images'
out="$(wall --videos --fav --cache)"
echo "$out" | grep -q 'thumbnails ready (0 images'

# picker keybindings must not collide with rofi's built-in bindings
if command -v rofi >/dev/null 2>&1; then
  python3 - "$ROOT/bin/ryu-wall" <<'PY'
import re, subprocess, sys
src = open(sys.argv[1], encoding="utf-8").read()
custom = re.findall(r'-kb-custom-\d+\s+"([^"]+)"', src)
assert custom, "no custom keybindings found"
assert len(custom) == len(set(custom)), f"duplicate custom bindings: {custom}"
# keybindings ryu-wall explicitly moves to a different key (e.g. word-forward)
overrides = dict(re.findall(r'-kb-((?!custom-)[a-z0-9-]+)\s+"([^"]*)"', src))
assert "move-word-forward" in overrides, "Alt+f clashes with rofi word-forward unless moved"
out = subprocess.run(["rofi", "-list-keybindings"], capture_output=True, text=True).stdout
default = {}
for line in out.splitlines():
    if " - " not in line:
        continue
    left, _, keys = line.partition(" - ")
    name = left.strip()
    if name.startswith("kb-custom-"):
        continue  # custom slots are meant to be overridden
    default[name[3:]] = [k.strip() for k in keys.split(",") if k.strip()]
active = set()
for name, keys in default.items():
    active.update(k.strip() for k in overrides.get(name, ",".join(keys)).split(",") if k.strip())
clash = [k for k in custom if k in active]
assert not clash, f"rofi keybindings already bound: {clash}"
PY
fi

# slideshow presets / auto state (no display -> status only)
wall --auto-menu | grep -q '^auto-change: off$'
wall --auto off | grep -q 'auto-change off'
[ ! -f "$T/home/.cache/ryu-wall/auto" ]

# palette sync calls ryu-theme wall --full with the chosen scheme
mkdir -p "$T/home/.cache/ryu-wall"
printf '%s\n' "$T/walls/alpha.png" > "$T/home/.cache/ryu-wall/current"
: > "$T/home/calls.log"
wall --sync-palette dark >/dev/null
grep -qxF 'ryu-theme wall --full dark' "$T/home/calls.log"
: > "$T/home/calls.log"
wall --sync-palette light >/dev/null
grep -qxF 'ryu-theme wall --full light' "$T/home/calls.log"
: > "$T/home/calls.log"
wall --sync-palette >/dev/null
grep -qxF 'ryu-theme wall --full dark' "$T/home/calls.log"
rm -f "$T/home/.cache/ryu-wall/current"
! wall --sync-palette dark >/dev/null 2>&1

# history and --undo with a stub awww
cat > "$T/stubbin/awww" <<'STUB'
#!/usr/bin/env bash
if [ "${1:-}" = img ]; then
  printf '%s\n' "${2:-}" >> "$HOME/awww.log"
fi
exit 0
STUB
chmod +x "$T/stubbin/awww"
wall --help | grep -q -- '--undo'
wall --help | grep -q -- '--history'
: > "$T/home/awww.log"
rm -f "$T/home/.cache/ryu-wall/current" "$T/home/.cache/ryu-wall/history"
wall --set "$T/walls/alpha.png" >/dev/null
[ ! -s "$T/home/.cache/ryu-wall/history" ]
# wallpaper apply asks ryu-theme to refresh the active wallpaper palette
grep -qxF 'ryu-theme --retint-if-wall' "$T/home/calls.log"
# adaptive palettes regenerate for the new image; they must not pin the old custom theme to it
printf 'theme=custom-test-dark\nadaptive=wall\n' > "$T/repo/theme/palette.env"
rm -rf "$T/home/.cache/ryu-wall/themes"
: > "$T/home/calls.log"
wall --set "$T/walls/beta.png" >/dev/null
[ ! -e "$T/home/.cache/ryu-wall/themes/custom-test-dark" ]
grep -qxF 'ryu-theme --retint-if-wall' "$T/home/calls.log"
printf 'theme=mono\n' > "$T/repo/theme/palette.env"
wall --set "$T/walls/beta.png" >/dev/null
wall --history | grep -Fxq "$T/walls/alpha.png"
wall --set "$T/walls/alpha.png" >/dev/null
wall --history > "$T/hist.txt"
[ "$(head -1 "$T/hist.txt")" = "$T/walls/beta.png" ]
[ "$(sed -n '2p' "$T/hist.txt")" = "$T/walls/alpha.png" ]
out="$(wall --undo)"
echo "$out" | grep -q 'restored beta.png'
grep -Fxq "$T/walls/beta.png" "$T/home/.cache/ryu-wall/current"
grep -Fxq "$T/walls/alpha.png" "$T/home/.cache/ryu-wall/history"
! grep -Fxq "$T/walls/beta.png" "$T/home/.cache/ryu-wall/history"
tail -n 1 "$T/home/awww.log" | grep -Fxq "$T/walls/beta.png"
out="$(wall --undo)"
echo "$out" | grep -q 'restored alpha.png'
grep -Fxq "$T/walls/alpha.png" "$T/home/.cache/ryu-wall/current"
! wall --undo >/dev/null 2>&1
# native GTK picker wiring: gets the full sorted list + filter, applies selection, handles sort/fallback
mkdir -p "$T/repo/config/ryu-tui"
cat > "$T/repo/config/ryu-tui/wallpicker.py" <<'STUB'
import os, sys
from pathlib import Path
args = sys.argv[1:]
Path(os.environ["HOME"], "picker.args").write_text("\n".join(args))
mode = os.environ.get("WALLPICKER_STUB_MODE", "apply")
if mode == "apply":
    watch = os.environ.get("WALLPICKER_STUB_WATCH_GLOB", "")
    if watch:
        thumbs = Path(os.environ["HOME"], ".cache", "ryu-wall", "thumbs-v2")
        seen = any(thumbs.glob(watch))
        Path(os.environ["HOME"], "picker.watch").write_text("present" if seen else "missing")
    print("apply\t" + os.environ["WALLPICKER_STUB_PICK"])
elif mode == "sort":
    sort_file = Path(os.environ["HOME"], ".cache", "ryu-wall", "sort")
    if not (sort_file.exists() and sort_file.read_text().strip() == "name"):
        print("sort\tname")
elif mode == "fail":
    sys.exit(2)
STUB
cat > "$T/stubbin/rofi" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" > "$HOME/rofi.args"
cat > "$HOME/rofi.stdin"
exit 1
STUB
chmod +x "$T/stubbin/rofi"
native_wall() {
  local mode="${1:-apply}" pick="${2:-}"
  shift; shift || true
  HOME="$T/home" WALL_DIR="$T/walls" DISPLAY=:99 \
    WALLPICKER_STUB_MODE="$mode" WALLPICKER_STUB_PICK="$pick" "$T/repo/bin/ryu-wall" "$@"
}
printf '%s\n' "$T/walls/alpha.png" > "$T/home/.cache/ryu-wall/current"
rm -f "$T/home/.cache/ryu-wall/sort" "$T/home/rofi.args"
native_wall apply "$T/walls/beta.png" --images >/dev/null
grep -Fxq "$T/walls/beta.png" "$T/home/.cache/ryu-wall/current"
grep -q '^--filter$' "$T/home/picker.args"
grep -A1 '^--filter$' "$T/home/picker.args" | grep -qx 'images'
grep -Fxq "$T/walls/sub/clip.mp4" "$T/home/picker.args"
! grep -q 'previews' "$T/home/picker.args"
[ ! -f "$T/home/rofi.args" ]
# native picker launches immediately while missing thumbnails build in the background
printf 'fake-e\n' > "$T/walls/epsilon.png"
cat > "$T/stubbin/magick" <<'STUB'
#!/usr/bin/env bash
sleep 0.5
exit 1
STUB
chmod +x "$T/stubbin/magick"
rm -f "$T/home/picker.watch" "$T/home/.cache/ryu-wall/thumbs-v2"/*epsilon.png.png
HOME="$T/home" WALL_DIR="$T/walls" DISPLAY=:99 \
  WALLPICKER_STUB_MODE=apply WALLPICKER_STUB_PICK="$T/walls/beta.png" \
  WALLPICKER_STUB_WATCH_GLOB='*epsilon.png.png' \
  "$T/repo/bin/ryu-wall" >/dev/null
grep -qx 'missing' "$T/home/picker.watch"
for _ in $(seq 1 50); do
  compgen -G "$T/home/.cache/ryu-wall/thumbs-v2/*epsilon.png.png" >/dev/null && break
  sleep 0.1
done
compgen -G "$T/home/.cache/ryu-wall/thumbs-v2/*epsilon.png.png" >/dev/null
printf '#!/bin/sh\nexit 1\n' > "$T/stubbin/magick"
chmod +x "$T/stubbin/magick"
native_wall sort >/dev/null
grep -qx 'name' "$T/home/.cache/ryu-wall/sort"
# if the native picker fails (exit 2), wait for deferred thumbs before rofi opens
printf 'fake-z\n' > "$T/walls/zeta.png"
cat > "$T/stubbin/magick" <<'STUB'
#!/usr/bin/env bash
sleep 0.5
out="${!#}"
case "$out" in PNG24:*) out="${out#PNG24:}" ;; esac
printf 'img\n' > "$out"
STUB
chmod +x "$T/stubbin/magick"
rm -f "$T/home/rofi.args" "$T/home/picker.args" "$T/home/.cache/ryu-wall/thumbs-v2"/*zeta.png.png \
  "$T/home/.cache/ryu-wall/meta-v2"/*zeta.png.env
native_wall fail >/dev/null
[ -f "$T/home/rofi.args" ]
compgen -G "$T/home/.cache/ryu-wall/thumbs-v2/*zeta.png.png" >/dev/null
grep -q 'wallpaper' "$T/home/rofi.args"
! grep -q 'previews' "$T/home/rofi.stdin"
printf '#!/bin/sh\nexit 1\n' > "$T/stubbin/magick"
chmod +x "$T/stubbin/magick"
rm -f "$T/home/rofi.args" "$T/home/picker.args"
native_wall apply "$T/walls/beta.png" --strip >/dev/null
[ -f "$T/home/rofi.args" ]
[ ! -f "$T/home/picker.args" ]
echo "wall native picker wiring OK"
echo "wall favorites/presets/sync/undo OK"

# legacy 16-bit thumbnail cache is converted once to compact 8-bit PNGs
M="$T/migrate"
mkdir -p "$M/home/.cache/ryu-wall/thumbs-v2" "$M/home/.cache/ryu-wall/meta-v2" "$M/walls"
printf 'fake-w\n' > "$M/walls/w.png"
touch -d '2 minutes ago' "$M/walls/w.png"
wallkey="${M}/walls/w.png"
wallkey="${wallkey//[^A-Za-z0-9._-]/_}"
printf 'legacy\n' > "$M/home/.cache/ryu-wall/thumbs-v2/old.png"
printf 'fresh\n' > "$M/home/.cache/ryu-wall/thumbs-v2/$wallkey.png"
printf 'ok=0\n' > "$M/home/.cache/ryu-wall/meta-v2/$wallkey.env"
touch "$M/home/.cache/ryu-wall/thumbs-v2/$wallkey.png" "$M/home/.cache/ryu-wall/meta-v2/$wallkey.env"
cat > "$T/stubbin/magick" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$HOME/magick.log"
out="${!#}"
case "$out" in PNG24:*) out="${out#PNG24:}" ;; esac
printf 'converted\n' > "$out"
exit 0
STUB
chmod +x "$T/stubbin/magick"
out="$(HOME="$M/home" WALL_DIR="$M/walls" "$T/repo/bin/ryu-wall" --cache)"
echo "$out" | grep -q 'thumbnails ready (1 images'
[ -f "$M/home/.cache/ryu-wall/thumbs-v2/.8bit" ]
grep -q 'old.png -strip -depth 8 PNG24:.*old.png.ryu-tmp' "$M/home/magick.log"
grep -qx 'converted' "$M/home/.cache/ryu-wall/thumbs-v2/old.png"
! compgen -G "$M/home/.cache/ryu-wall/thumbs-v2/*.ryu-tmp*" >/dev/null
: > "$M/home/magick.log"
HOME="$M/home" WALL_DIR="$M/walls" "$T/repo/bin/ryu-wall" --cache >/dev/null
! grep -q 'old.png' "$M/home/magick.log"
echo "wall 8-bit thumbnail migration OK"
