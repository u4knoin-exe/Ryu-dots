#!/usr/bin/env bash
# Isolated tests for bin/ryu-profile and bin/ryu-schedule using a fake repo and HOME.
set -euo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT

mkdir -p "$T/repo/bin" "$T/repo/theme/palettes" "$T/home/.config/ryu/profiles" \
  "$T/home/.config/hypr" "$T/home/.cache/ryu-wall" "$T/home/.cache/ryu" "$T/walls" "$T/run"
cp "$ROOT/bin/ryu-profile" "$ROOT/bin/ryu-schedule" "$T/repo/bin/"
for p in mono amoled ember light ocean; do printf 'theme=%s\n' "$p" > "$T/repo/theme/palettes/$p.env"; done
printf 'theme=mono\naccent=aaaaaa\n' > "$T/repo/theme/palette.env"
for b in ryu-theme ryu-wall ryu-bar ryu-shader ryu-anim ryu-layout ryu-snapshot; do
  cat > "$T/repo/bin/$b" <<'STUB'
#!/usr/bin/env bash
printf '%s %s\n' "$(basename "$0")" "$*" >> "$HOME/calls.log"
if [ "$(basename "$0")" = ryu-theme ] && [ -n "${1:-}" ]; then
  printf 'theme=%s\naccent=aaaaaa\n' "$1" > "$(dirname "$(dirname "$(readlink -f "$0")")")/theme/palette.env"
fi
exit 0
STUB
  chmod +x "$T/repo/bin/$b"
done
export RYU_NO_NOTIFY=1 XDG_RUNTIME_DIR="$T/run"
unset XDG_CONFIG_HOME XDG_DATA_HOME WAYLAND_DISPLAY DISPLAY

# ---- ryu-profile ----
prof() { HOME="$T/home" "$T/repo/bin/ryu-profile" "$@"; }
prof list > "$T/list.txt"
grep -q '^work .*built-in' "$T/list.txt"
grep -q '^focus .*built-in' "$T/list.txt"
grep -q '^night .*built-in' "$T/list.txt"

prof save desk >/dev/null
grep -q '^palette=mono$' "$T/home/.config/ryu/profiles/desk.conf"
grep -q '^bar_style=full$' "$T/home/.config/ryu/profiles/desk.conf"
grep -q '^animations=smooth$' "$T/home/.config/ryu/profiles/desk.conf"
grep -q '^layout=dwindle$' "$T/home/.config/ryu/profiles/desk.conf"
grep -q '^lock=hyprlock$' "$T/home/.config/ryu/profiles/desk.conf"
grep -q '^wallpaper=keep$' "$T/home/.config/ryu/profiles/desk.conf"

# custom state roundtrip
printf '/tmp/wall.png\n' > "$T/home/.cache/ryu-wall/current"
printf 'pulse\n' > "$T/home/.config/ryu/bar.style"
printf 'always\n' > "$T/home/.config/ryu/bar.mode"
printf 'glass\n' > "$T/home/.config/ryu/shader.mode"
printf 'local preset = "snappy" -- current\n' > "$T/home/.config/hypr/animations.lua"
printf 'hl.config({\n    layout = "master",\n})\n' > "$T/home/.config/hypr/layout.lua"
printf 'hl.config({\n    layout = "master",\n})\n' > "$T/home/.config/hypr/look.lua"
printf 'qylock\n' > "$T/home/.config/ryu/lock"
mkdir -p "$T/home/.config/qylock"
printf 'clockwork\n' > "$T/home/.config/qylock/theme"
: > "$T/home/calls.log"
prof save custom >/dev/null
grep -q '^palette=mono$' "$T/home/.config/ryu/profiles/custom.conf"
grep -q '^wallpaper=/tmp/wall.png$' "$T/home/.config/ryu/profiles/custom.conf"
grep -q '^bar_style=pulse$' "$T/home/.config/ryu/profiles/custom.conf"
grep -q '^bar_mode=always$' "$T/home/.config/ryu/profiles/custom.conf"
grep -q '^shader=glass$' "$T/home/.config/ryu/profiles/custom.conf"
grep -q '^animations=snappy$' "$T/home/.config/ryu/profiles/custom.conf"
grep -q '^layout=master$' "$T/home/.config/ryu/profiles/custom.conf"
grep -q '^lock=qylock:clockwork$' "$T/home/.config/ryu/profiles/custom.conf"

# apply custom profile and verify every subsystem is called
: > "$T/home/calls.log"
rm -f "$T/walls/w.png"; printf 'png\n' > "$T/walls/w.png"
sed -i "s#^wallpaper=.*#wallpaper=$T/walls/w.png#" "$T/home/.config/ryu/profiles/custom.conf"
prof apply custom >/dev/null
for line in \
  "ryu-snapshot create profile-custom" \
  "ryu-theme mono" \
  "ryu-wall --set $T/walls/w.png" \
  "ryu-bar style pulse" \
  "ryu-bar mode always" \
  "ryu-shader glass" \
  "ryu-anim snappy" \
  "ryu-layout master"; do
  grep -qxF "$line" "$T/home/calls.log"
done
grep -q '^qylock$' "$T/home/.config/ryu/lock"
grep -q '^clockwork$' "$T/home/.config/qylock/theme"
grep -q '^palette=mono$' "$T/home/.config/ryu/profiles/custom.conf"
[ "$(prof current)" = custom ]

# builtin profile and name override
: > "$T/home/calls.log"
prof apply focus >/dev/null
grep -qxF "ryu-theme amoled" "$T/home/calls.log"
grep -qxF "ryu-shader paper" "$T/home/calls.log"
grep -qxF "ryu-bar style minimal" "$T/home/calls.log"
grep -qxF "ryu-anim off" "$T/home/calls.log"
[ "$(prof current)" = focus ]

# next cycles work -> focus -> night -> work
: > "$T/home/calls.log"
prof next >/dev/null
[ "$(prof current)" = night ]
grep -qxF "ryu-theme ember" "$T/home/calls.log"
prof next >/dev/null
[ "$(prof current)" = work ]
grep -qxF "ryu-theme mono" "$T/home/calls.log"
prof next >/dev/null
[ "$(prof current)" = focus ]
grep -qxF "ryu-theme amoled" "$T/home/calls.log"
grep -qxF "ryu-snapshot create profile-night" "$T/home/calls.log"

# NO_SNAPSHOT env guards skip the pre-apply snapshot
: > "$T/home/calls.log"
RYU_PROFILE_NO_SNAPSHOT=1 prof apply custom >/dev/null
[ "$(prof current)" = custom ]
! grep -q 'ryu-snapshot' "$T/home/calls.log"
: > "$T/home/calls.log"
RYU_THEME_NO_SNAPSHOT=1 prof apply focus >/dev/null
[ "$(prof current)" = focus ]
! grep -q 'ryu-snapshot' "$T/home/calls.log"
! prof --bogus >/dev/null 2>&1

prof save focus >/dev/null
prof list > "$T/list2.txt"
grep -q '^focus .*custom' "$T/list2.txt"
prof show custom > "$T/show.txt"
grep -q '^lock=qylock:clockwork$' "$T/show.txt"
grep -q '^name=custom$' "$T/show.txt"
! prof apply missing-name >/dev/null 2>&1
printf 'palette=doesnotexist\n' > "$T/home/.config/ryu/profiles/bad.conf"
! prof apply bad >/dev/null 2>&1
! prof save '../bad' >/dev/null 2>&1
prof delete custom >/dev/null
! prof delete custom >/dev/null 2>&1
! prof delete ../etc >/dev/null 2>&1
prof --help >/dev/null

# ---- ryu-schedule ----
sched() { HOME="$T/home" "$T/repo/bin/ryu-schedule" "$@"; }
printf 'theme=mono\naccent=aaaaaa\n' > "$T/repo/theme/palette.env"
sched status > "$T/st.txt"
grep -q '^enabled=no$' "$T/st.txt"
grep -q '^mode=times$' "$T/st.txt"
grep -q '^daemon=stopped$' "$T/st.txt"
sched tick >/dev/null
grep -q '^theme=mono$' "$T/repo/theme/palette.env"

sched set day ocean >/dev/null
sched set night amoled >/dev/null
grep -q '^day_palette=ocean$' "$T/home/.config/ryu/schedule.conf"
! sched set day nope >/dev/null 2>&1
! sched set day-time 25:00 >/dev/null 2>&1
! sched set night-time abc >/dev/null 2>&1
! sched set mode weird >/dev/null 2>&1
! sched set lat 91 >/dev/null 2>&1
! sched set lon 181 >/dev/null 2>&1
! sched set unknown 1 >/dev/null 2>&1
sched set day-time 00:00 >/dev/null
sched set night-time 23:59 >/dev/null

: > "$T/home/calls.log"
RYU_SCHEDULE_INTERVAL=1 sched on light amoled >/dev/null
sched status > "$T/st.txt"
grep -q '^enabled=yes$' "$T/st.txt"
period="$(sed -n 's/^period=//p' "$T/st.txt")"
case "$period" in day) target=light ;; night) target=amoled ;; *) target="";; esac
[ -n "$target" ]
grep -qxF "ryu-theme $target" "$T/home/calls.log"
grep -qxF "ns=1 theme=$target" "$T/home/calls.log" || grep -q "ryu-theme $target" "$T/home/calls.log"
grep -q "^theme=$target$" "$T/repo/theme/palette.env"
! grep -q 'ryu-snapshot' "$T/home/calls.log"

# apply forces a switch when the palette drifted
I=0; while [ ! -f "$T/run/ryu-schedule.pid" ] && [ "$I" -lt 20 ]; do sleep 0.05; I=$((I + 1)); done
printf 'theme=mono\naccent=aaaaaa\n' > "$T/repo/theme/palette.env"
: > "$T/home/calls.log"
sched apply >/dev/null
grep -qxF "ryu-theme $target" "$T/home/calls.log"
grep -q "^theme=$target$" "$T/repo/theme/palette.env"
sched off >/dev/null
grep -q '^enabled=0$' "$T/home/.config/ryu/schedule.conf"
sched status > "$T/st.txt"
grep -q '^enabled=no$' "$T/st.txt"

# solar mode uses lat/lon and produces valid times
sched set mode solar >/dev/null
sched set lat 48.2 >/dev/null
sched set lon 16.37 >/dev/null
sched status > "$T/st.txt"
grep -q '^mode=solar$' "$T/st.txt"
grep -q '^solar=48.2,16.37$' "$T/st.txt"
grep -Eq '^day_time=([01][0-9]|2[0-3]):[0-5][0-9]$' "$T/st.txt"
grep -Eq '^night_time=([01][0-9]|2[0-3]):[0-5][0-9]$' "$T/st.txt"
sched apply >/dev/null
sched menu > "$T/menu.txt"
grep -q '^enabled=no$' "$T/menu.txt"

# solar mode falls back to the weather cache coordinates when lat/lon are empty
sed -i 's/^lat=.*/lat=/; s/^lon=.*/lon=/' "$T/home/.config/ryu/schedule.conf"
mkdir -p "$T/home/.cache/ryu/board"
printf '{"at": 1, "data": {"city": "Graz", "lat": "47.07", "lon": "15.44"}}\n' > "$T/home/.cache/ryu/board/weather.json"
sched status > "$T/st.txt"
grep -q '^solar=47.07,15.44$' "$T/st.txt"
grep -q '^solar_source=weather$' "$T/st.txt"
grep -Eq '^day_time=([01][0-9]|2[0-3]):[0-5][0-9]$' "$T/st.txt"
sched set lat 48.2 >/dev/null
sched set lon 16.37 >/dev/null
sched status > "$T/st.txt"
grep -q '^solar=48.2,16.37$' "$T/st.txt"
grep -q '^solar_source=manual$' "$T/st.txt"

# daemon lifecycle can restart at login
! RYU_SCHEDULE_INTERVAL=1 sched start >/dev/null 2>&1
RYU_SCHEDULE_INTERVAL=1 sched on light amoled >/dev/null
I=0; while [ ! -f "$T/run/ryu-schedule.pid" ] && [ "$I" -lt 20 ]; do sleep 0.05; I=$((I + 1)); done
sched stop >/dev/null
[ ! -f "$T/run/ryu-schedule.pid" ]
RYU_SCHEDULE_INTERVAL=1 sched start >/dev/null
I=0; while [ ! -f "$T/run/ryu-schedule.pid" ] && [ "$I" -lt 20 ]; do sleep 0.05; I=$((I + 1)); done
[ -f "$T/run/ryu-schedule.pid" ]
sched off >/dev/null
[ ! -f "$T/run/ryu-schedule.pid" ]

# scheduled profiles switch together with the palette, without snapshots
sched set mode times >/dev/null
sched set day-time 00:00 >/dev/null
sched set night-time 23:59 >/dev/null
sched set day ocean >/dev/null
sched set night ocean >/dev/null
! sched set day-profile nope >/dev/null 2>&1
! sched set night-profile nope >/dev/null 2>&1
sched set day-profile work >/dev/null
sched set night-profile work >/dev/null
grep -q '^day_profile=work$' "$T/home/.config/ryu/schedule.conf"
grep -q '^night_profile=work$' "$T/home/.config/ryu/schedule.conf"
sched status > "$T/st.txt"
grep -q '^day_profile=work$' "$T/st.txt"
grep -q '^night_profile=work$' "$T/st.txt"
rm -f "$T/home/.config/ryu/profile.current" "$T/home/.cache/ryu/schedule.state"
: > "$T/home/calls.log"
RYU_SCHEDULE_INTERVAL=1 sched on ocean ocean >/dev/null
I=0; while [ ! -f "$T/home/.cache/ryu/schedule.state" ] && [ "$I" -lt 40 ]; do sleep 0.05; I=$((I + 1)); done
[ "$(cat "$T/home/.config/ryu/profile.current" 2>/dev/null)" = work ]
grep -q '^profile=work$' "$T/home/.cache/ryu/schedule.state"
grep -qxF "ryu-theme mono" "$T/home/calls.log"
! grep -q 'ryu-snapshot' "$T/home/calls.log"
sched off >/dev/null
[ ! -f "$T/run/ryu-schedule.pid" ]
sched set day-profile off >/dev/null
sched set night-profile off >/dev/null
sched status > "$T/st.txt"
grep -q '^day_profile=off$' "$T/st.txt"
grep -q '^night_profile=off$' "$T/st.txt"
sched --help >/dev/null
echo "profile + schedule OK"
