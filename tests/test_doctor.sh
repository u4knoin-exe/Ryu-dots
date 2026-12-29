#!/usr/bin/env bash
# Isolated tests for ryu-doctor deeper checks and --json output.
set -euo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT

mkdir -p "$T/repo/bin" "$T/repo/theme/palettes" "$T/repo/config/hypr" "$T/repo/config/ryu-tui" \
  "$T/home/.local/bin" "$T/home/.config/ryu-tui" "$T/home/.config/waybar" \
  "$T/home/.config/hypr" "$T/home/.cache/ryu-wall" "$T/home/Pictures/Wallpapers"
cp "$ROOT/bin/ryu-doctor" "$T/repo/bin/ryu-doctor"
ln -s "$T/repo/bin/ryu-doctor" "$T/home/.local/bin/ryu-doctor"

cat > "$T/repo/theme/palette.env" <<'ENV'
theme=mono
desc=test
scheme=dark
gtk_theme=Ryu
icon_theme=Papirus-Dark
bg=0a0a0a
surface=141414
overlay=262626
fg=e8e8e8
muted=7a7a7a
accent=d4d4d4
accent2=ffffff
accent_dim=5a5a5a
red=c97b7b
green=9bb59b
yellow=c9b98a
blue=8fa3b8
cyan=8fb5b0
ENV
cp "$T/repo/theme/palette.env" "$T/repo/theme/palettes/mono.env"
: > "$T/repo/theme/defaults.env"
printf '#!/usr/bin/env bash\nexit 0\n' > "$T/repo/theme/check.sh"
chmod +x "$T/repo/theme/check.sh"
cat > "$T/repo/theme/apply.sh" <<'SH'
#!/usr/bin/env bash
echo applied >> "$HOME/apply.log"
SH
chmod +x "$T/repo/theme/apply.sh"
cat > "$T/repo/config/hypr/binds.lua" <<'LUA'
-- apps
hl.bind("SUPER + A", hl.dsp.exec_cmd("true")) -- @ app a
LUA
printf 'KEYS = ("ctrl-t",)\n' > "$T/repo/config/ryu-tui/board.py"
for f in common.py now.py board.py saver.py wallpicker.py; do printf 'x = 1\n' > "$T/home/.config/ryu-tui/$f"; done
printf 'KEYS = ("ctrl-t",)\n' > "$T/home/.config/ryu-tui/board.py"
printf 'x = 1\n' > "$T/home/.config/waybar/config.jsonc"
printf 'x = 1\n' > "$T/home/.config/waybar/style.css"
printf 'png\n' > "$T/home/Pictures/Wallpapers/w.png"
mkdir -p "$T/home/Pictures/Wallpapers/sub" "$T/home/Pictures/Wallpapers/.previews"
printf 'png\n' > "$T/home/Pictures/Wallpapers/sub/nested.png"
printf 'png\n' > "$T/home/Pictures/Wallpapers/.previews/skip.png"
printf '%s\n' "$T/home/Pictures/Wallpapers/w.png" > "$T/home/.cache/ryu-wall/current"

unset HYPRLAND_INSTANCE_SIGNATURE XDG_CONFIG_HOME XDG_DATA_HOME WAYLAND_DISPLAY DISPLAY
doctor() {
  HOME="$T/home" PATH="$T/home/.local/bin:$PATH" env -u HYPRLAND_INSTANCE_SIGNATURE \
    "$T/repo/bin/ryu-doctor" --json 2>/dev/null || true
}
check_out() { # file python-expr where results is list of dicts, d is report
  python3 - "$1" "$2" <<'PY'
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
res = d["results"]
assert isinstance(res, list) and res, d
assert d["problems"] == sum(1 for r in res if r["status"] == "fail"), d
assert d["warnings"] == sum(1 for r in res if r["status"] == "warn"), d
assert d["healthy"] == (d["problems"] == 0), d
bad = [r for r in res if r["status"] == "fail"]
warn = [r for r in res if r["status"] == "warn"]
ok = [r for r in res if r["status"] == "ok"]
ns = {"res": res, "bad": bad, "warn": warn, "ok": ok, "d": d,
      "has": lambda items, sub, sec=None: any(sub in r["message"] and (sec is None or r["section"] == sec) for r in items)}
exec(sys.argv[2], ns)
PY
}

# baseline report is valid JSON with the new checks
doctor > "$T/out.json"
check_out "$T/out.json" 'assert has(ok, "palette.env has all required keys", "config"); assert has(ok, "palettes valid (1)", "config"); assert has(ok, "templates and palettes", "config"); assert has(ok, "wallpaper state: w.png", "config"); assert has(ok, "no stale symlinks", "files"); assert has(ok, "binds.lua:", "keybinds")'

# stale symlink
ln -s "$T/repo/bin/ryu-gone" "$T/home/.local/bin/ryu-stale"
doctor > "$T/out.json"
check_out "$T/out.json" 'assert has(bad, "stale symlinks: .local/bin/ryu-stale", "files")'
rm -f "$T/home/.local/bin/ryu-stale"

# missing palette key and invalid hex
cp "$T/repo/theme/palette.env" "$T/pal.bak"
sed -i '/^accent=/d' "$T/repo/theme/palette.env"
doctor > "$T/out.json"
check_out "$T/out.json" 'assert has(bad, "palette.env missing keys: accent", "config")'
sed -i 's/^bg=.*/bg=zzzzzz/' "$T/repo/theme/palette.env"
doctor > "$T/out.json"
check_out "$T/out.json" 'assert has(bad, "invalid colors: bg=zzzzzz", "config")'
cp "$T/pal.bak" "$T/repo/theme/palette.env"

# broken custom palette
printf 'theme=custom-bad\nbg=xyz\n' > "$T/repo/theme/palettes/custom-bad.env"
doctor > "$T/out.json"
check_out "$T/out.json" 'assert has(bad, "broken palettes: custom-bad", "config"); assert has(bad, "missing accent", "config")'
rm -f "$T/repo/theme/palettes/custom-bad.env"

# template check failure shows the reason
printf '#!/usr/bin/env bash\necho "unknown key {{nope}} in config/x.tpl"\nexit 1\n' > "$T/repo/theme/check.sh"
doctor > "$T/out.json"
check_out "$T/out.json" 'assert has(bad, "template check failed: unknown key {{nope}} in config/x.tpl", "config")'
printf '#!/usr/bin/env bash\nexit 0\n' > "$T/repo/theme/check.sh"

# cache section: stale weather cache, stale temp files, orphaned/large thumbnail cache
mkdir -p "$T/home/.cache/ryu/board" "$T/home/.cache/ryu-wall/thumbs-v2" "$T/home/.cache/ryu-wall/meta-v2"
printf '{"at": 1, "data": {}}\n' > "$T/home/.cache/ryu/board/weather.json"
touch -d '8 days ago' "$T/home/.cache/ryu/board/weather.json"
: > "$T/home/.cache/ryu/board/timers.tmp"
touch -d '2 days ago' "$T/home/.cache/ryu/board/timers.tmp"
printf 'png\n' > "$T/home/.cache/ryu-wall/thumbs-v2/orphan.png"
printf 'x\n' > "$T/home/.cache/ryu-wall/meta-v2/orphan.env"
wallf="$T/home/Pictures/Wallpapers/w.png"
wallkey="${wallf//[^A-Za-z0-9._-]/_}"
printf 'png\n' > "$T/home/.cache/ryu-wall/thumbs-v2/$wallkey.png"
nestedf="$T/home/Pictures/Wallpapers/sub/nested.png"
nestedkey="${nestedf//[^A-Za-z0-9._-]/_}"
printf 'png\n' > "$T/home/.cache/ryu-wall/thumbs-v2/$nestedkey.png"
doctor > "$T/out.json"
check_out "$T/out.json" '
assert has(warn, "weather cache is stale", "cache")
assert has(warn, "1 stale board temp file", "cache")
assert has(warn, "2 orphaned wallpaper cache entries (1 thumbs, 1 meta)", "cache")
assert not has(bad, "weather cache", "cache")
'
# fresh weather cache + clean thumbs are ok
rm -f "$T/home/.cache/ryu-wall/thumbs-v2/orphan.png" "$T/home/.cache/ryu-wall/meta-v2/orphan.env"
rm -f "$T/home/.cache/ryu/board/timers.tmp"
touch "$T/home/.cache/ryu/board/weather.json"
doctor > "$T/out.json"
check_out "$T/out.json" 'assert has(ok, "weather cache fresh", "cache"); assert has(ok, "wallpaper thumbnail cache clean", "cache")'
# oversized thumbnail cache against a tiny limit
RYU_DOCTOR_THUMB_MB=0 doctor > "$T/out.json"
check_out "$T/out.json" 'assert has(warn, "wallpaper thumbnail cache is large", "cache")'
rm -rf "$T/home/.cache/ryu-wall/thumbs-v2" "$T/home/.cache/ryu-wall/meta-v2" "$T/home/.cache/ryu/board/weather.json"

# --summary prints compact counts + only problems/warnings, with exit status
RYU_DOCTOR_THUMB_MB=0 HOME="$T/home" PATH="$T/home/.local/bin:$PATH" env -u HYPRLAND_INSTANCE_SIGNATURE \
  "$T/repo/bin/ryu-doctor" --summary > "$T/sum.txt" 2>/dev/null || true
grep -q '^healthy' "$T/sum.txt"
grep -q '\[warn\]' "$T/sum.txt"
! grep -q '\[ok\]' "$T/sum.txt"
! grep -q '✔' "$T/sum.txt"
! grep -q '^files$' "$T/sum.txt"
cp "$T/repo/theme/palette.env" "$T/pal.bak"
sed -i '/^accent=/d' "$T/repo/theme/palette.env"
! HOME="$T/home" PATH="$T/home/.local/bin:$PATH" env -u HYPRLAND_INSTANCE_SIGNATURE \
  "$T/repo/bin/ryu-doctor" --summary > "$T/sum2.txt" 2>/dev/null
grep -q ' problem(s), .* warning(s)' "$T/sum2.txt"
grep -q '\[fail\].*palette.env missing keys' "$T/sum2.txt"
cp "$T/pal.bak" "$T/repo/theme/palette.env"

# missing and stale wallpaper state
rm -f "$T/home/.cache/ryu-wall/current"
doctor > "$T/out.json"
check_out "$T/out.json" 'assert has(warn, "wallpaper state missing (2 wallpapers available", "config")'
printf '%s\n' "$T/home/Pictures/Wallpapers/gone.png" > "$T/home/.cache/ryu-wall/current"
doctor > "$T/out.json"
check_out "$T/out.json" 'assert has(warn, "wallpaper state stale: gone.png", "config")'
printf '%s\n' "$T/home/Pictures/Wallpapers/w.png" > "$T/home/.cache/ryu-wall/current"

# board/Hyprland chord conflict and duplicate Hyprland chord
cat >> "$T/repo/config/hypr/binds.lua" <<'LUA'
hl.bind("CTRL + T", hl.dsp.exec_cmd("true")) -- @ theme
hl.bind("SUPER + A", hl.dsp.exec_cmd("true")) -- @ duplicate
LUA
doctor > "$T/out.json"
check_out "$T/out.json" 'assert has(bad, "board key '\''CTRL + T'\'' conflicts with Hyprland bind at line 3", "keybinds"); assert has(bad, "duplicate chord '\''SUPER + A'\''", "keybinds")'
head -2 "$T/repo/config/hypr/binds.lua" > "$T/binds.bak" && mv "$T/binds.bak" "$T/repo/config/hypr/binds.lua"
doctor > "$T/out.json"
check_out "$T/out.json" 'assert not has(bad, "conflicts", "keybinds"); assert not has(bad, "duplicate chord", "keybinds")'

# CLI edge cases
"$T/repo/bin/ryu-doctor" --help | grep -q usage
! "$T/repo/bin/ryu-doctor" --bogus >/dev/null 2>&1

# --fix --json still returns a clean JSON report (apply.sh stub called when a link is missing)
rm -f "$T/home/.local/bin/ryu-doctor"
H_OUT="$(HOME="$T/home" PATH="$T/home/.local/bin:$PATH" env -u HYPRLAND_INSTANCE_SIGNATURE "$T/repo/bin/ryu-doctor" --fix --json 2>/dev/null || true)"
printf '%s\n' "$H_OUT" > "$T/out.json"
check_out "$T/out.json" 'assert has(bad, "scripts not linked", "files")'
grep -q applied "$T/home/apply.log"
echo "doctor OK"
