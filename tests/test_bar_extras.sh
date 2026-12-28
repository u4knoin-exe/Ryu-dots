#!/usr/bin/env bash
# Isolated tests for the Pulse bar extras: ryu-weather and ryu-status.
set -euo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/home/.config/ryu" "$T/home/.cache/ryu/board" "$T/run" "$T/repo/bin"   "$T/repo/theme" "$T/repo/config/hypr" "$T/home/.config/hypr"
cp "$ROOT/bin/ryu-weather" "$ROOT/bin/ryu-status" "$T/repo/bin/"
printf 'theme=mono\naccent=aabbcc\nfg=eeeeee\nmuted=777777\n' > "$T/repo/theme/palette.env"
# ryu-weather resolves REPO through the hypr config symlink location
: > "$T/repo/config/hypr/animations.lua"
ln -s "$T/repo/config/hypr/animations.lua" "$T/home/.config/hypr/animations.lua"
unset XDG_CONFIG_HOME XDG_DATA_HOME WAYLAND_DISPLAY DISPLAY

weather() { HOME="$T/home" RYU_WEATHER_NO_FETCH=1 RYU_WEATHER_CACHE="$T/home/.cache/ryu/board/weather.json" "$T/repo/bin/ryu-weather"; }

# missing cache -> hidden chip
out="$(weather)"
python3 - "$out" <<'PY'
import json, sys
d = json.loads(sys.argv[1])
assert d["text"] == "" and "unavailable" in d["tooltip"], d
PY

# cached weather -> glyph + temperature + palette colors + tooltip
cat > "$T/home/.cache/ryu/board/weather.json" <<'JSON'
{"at": 9999999999, "data": {"city": "Testville", "temp": "21", "feels": "20", "desc": "Sunny", "humidity": "40", "wind": "12"}}
JSON
out="$(weather)"
python3 - "$out" <<'PY'
import json, sys
d = json.loads(sys.argv[1])
assert "☀" in d["text"] and "21°" in d["text"], d
assert "#aabbcc" in d["text"] and "#eeeeee" in d["text"], d
assert d["class"] == "weather"
assert "Testville" in d["tooltip"] and "Sunny" in d["tooltip"] and "20°C" in d["tooltip"], d
PY
cat > "$T/home/.cache/ryu/board/weather.json" <<'JSON'
{"at": 9999999999, "data": {"city": "Rainy", "temp": "9", "feels": "7", "desc": "Light rain", "humidity": "80", "wind": "20"}}
JSON
weather | grep -q '☂'
echo "weather OK"

# ryu-status: DND + night light state machine without touching the live desktop
export RYU_NO_SYSTEM=1 XDG_RUNTIME_DIR="$T/run"
status() { HOME="$T/home" RYU_NO_SYSTEM=1 XDG_RUNTIME_DIR="$T/run" "$T/repo/bin/ryu-status" "$@"; }
jsoncheck() { python3 - "$1" "$2" "${3:-}" <<'PY'
import json, sys
d = json.loads(sys.argv[1])
assert d["class"] == sys.argv[2], d
if len(sys.argv) > 3 and sys.argv[3]:
    assert sys.argv[3] in d["text"], d
PY
}
jsoncheck "$(status dnd)" off "󰂚"
jsoncheck "$(status dnd toggle)" on "󰂛"
grep -q '^on$' "$T/home/.config/ryu/dnd.state"
jsoncheck "$(status dnd)" on
jsoncheck "$(status dnd toggle)" off
grep -q '^off$' "$T/home/.config/ryu/dnd.state"
jsoncheck "$(status night)" off "󰖙"
jsoncheck "$(status night toggle)" on
[ -f "$T/run/nightlight-on" ]
jsoncheck "$(status night toggle)" off
[ ! -f "$T/run/nightlight-on" ]
jsoncheck "$(status night on)" on
[ -f "$T/run/nightlight-on" ]
jsoncheck "$(status night off)" off
[ ! -f "$T/run/nightlight-on" ]
! status nope >/dev/null 2>&1
! status dnd nope >/dev/null 2>&1
status --help | grep -q usage
echo "status OK"
