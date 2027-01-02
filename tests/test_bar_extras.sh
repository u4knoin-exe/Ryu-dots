#!/usr/bin/env bash
# Isolated tests for the Pulse bar extras: ryu-weather and ryu-status.
set -euo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/home/.config/ryu" "$T/home/.cache/ryu/board" "$T/run" "$T/repo/bin"   "$T/repo/theme" "$T/repo/config/hypr" "$T/home/.config/hypr"
cp "$ROOT/bin/ryu-weather" "$ROOT/bin/ryu-status" "$ROOT/bin/ryu-ws" "$ROOT/bin/ryu-ws-events" "$T/repo/bin/"
printf 'theme=mono\naccent=aabbcc\nfg=eeeeee\nmuted=777777\n' > "$T/repo/theme/palette.env"
mkdir -p "$T/stubbin"
cat > "$T/stubbin/curl" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$HOME/curl.log"
cat <<'JSON'
{"current_condition":[{"temp_C":"15","FeelsLikeC":"14","humidity":"50","windspeedKmph":"5","weatherDesc":[{"value":"Clear"}]}],"nearest_area":[{"areaName":[{"value":"Testville"}],"country":[{"value":"Atlantis"}],"latitude":[{"value":"48.2"}],"longitude":[{"value":"16.37"}]}],"weather":[]}
JSON
STUB
chmod +x "$T/stubbin/curl"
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

# --refresh forces a fetch, stores lat/lon in the cache and validates options
printf 'Testville\n' > "$T/home/.config/ryu/weather.city"
out="$(HOME="$T/home" PATH="$T/stubbin:$PATH" RYU_WEATHER_CACHE="$T/home/.cache/ryu/board/weather.json" \
  "$T/repo/bin/ryu-weather" --refresh)"
python3 - "$out" "$T/home/.cache/ryu/board/weather.json" "$T/home/curl.log" <<'PY'
import json, sys
out = json.loads(sys.argv[1])
assert "15°" in out["text"] and "⟳" not in out["text"], out
assert "Testville" in out["tooltip"] and "Clear" in out["tooltip"], out
cache = json.load(open(sys.argv[2], encoding="utf-8"))
assert cache["data"]["lat"] == "48.2" and cache["data"]["lon"] == "16.37", cache
assert "wttr.in/Testville?format=j1" in open(sys.argv[3], encoding="utf-8").read()
PY
! "$T/repo/bin/ryu-weather" --bogus >/dev/null 2>&1
"$T/repo/bin/ryu-weather" --help | grep -q -- '--refresh'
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

# layout cycle: hyprctl all next, with first-keyboard fallback when unsupported
cat > "$T/stubbin/hyprctl" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$HOME/hyprctl.log"
case "$*" in
  "switchxkblayout all next") [ "${HYPR_FAIL_ALL:-0}" = 1 ] && exit 1; exit 0 ;;
  "-j devices") printf '{"keyboards":[{"name":"kbd1"}]}\n'; exit 0 ;;
  "switchxkblayout kbd1 next") exit 0 ;;
esac
exit 0
STUB
chmod +x "$T/stubbin/hyprctl"
: > "$T/home/hyprctl.log"
HOME="$T/home" PATH="$T/stubbin:$PATH" RYU_NO_SYSTEM=0 XDG_RUNTIME_DIR="$T/run" \
  "$T/repo/bin/ryu-status" layout cycle
grep -qxF 'switchxkblayout all next' "$T/home/hyprctl.log"
: > "$T/home/hyprctl.log"
HOME="$T/home" PATH="$T/stubbin:$PATH" RYU_NO_SYSTEM=0 HYPR_FAIL_ALL=1 XDG_RUNTIME_DIR="$T/run" \
  "$T/repo/bin/ryu-status" layout cycle
grep -qxF 'switchxkblayout all next' "$T/home/hyprctl.log"
grep -qxF -- '-j devices' "$T/home/hyprctl.log"
grep -qxF 'switchxkblayout kbd1 next' "$T/home/hyprctl.log"
! HOME="$T/home" PATH="$T/stubbin:$PATH" RYU_NO_SYSTEM=0 XDG_RUNTIME_DIR="$T/run" \
  "$T/repo/bin/ryu-status" layout bogus >/dev/null 2>&1
echo "status layout OK"

# ryu-ws highlights the active workspace per bar output when WAYBAR_OUTPUT_NAME is set
mkdir -p "$T/wsrun"
printf 'active=3\noccupied=1 2 3\nactive.eDP-1=1\nactive.HDMI-A-1=3\n' > "$T/wsrun/ryu-ws.state"
ws() { HOME="$T/home" XDG_RUNTIME_DIR="$T/wsrun" "$T/repo/bin/ryu-ws" "$@"; }
ws 1 | grep -q '"class":"occupied"'
WAYBAR_OUTPUT_NAME=eDP-1 ws 1 | grep -q '"class":"active"'
WAYBAR_OUTPUT_NAME=eDP-1 ws 3 | grep -q '"class":"occupied"'
WAYBAR_OUTPUT_NAME=HDMI-A-1 ws 3 | grep -q '"class":"active"'
WAYBAR_OUTPUT_NAME=HDMI-A-1 ws 1 | grep -q '"class":"occupied"'
ws 3 | grep -q '"class":"active"'
ws 5 | grep -q '"class":"empty"'
ws --help | grep -q usage

# ryu-ws-events writes per-monitor active workspace state
mkdir -p "$T/wsrun2" "$T/stubbin2"
cat > "$T/stubbin2/hyprctl" <<'STUB'
#!/usr/bin/env bash
case "$*" in
  "activeworkspace -j") printf '{\n  "id": 2\n}\n' ;;
  "workspaces -j") printf '[\n  {\n    "id": 1,\n    "windows": 1\n  },\n  {\n    "id": 2,\n    "windows": 2\n  }\n]\n' ;;
  "monitors -j") printf '[\n  {\n    "name": "eDP-1",\n    "activeWorkspace": {\n      "id": 1\n    }\n  },\n  {\n    "name": "HDMI-A-1",\n    "activeWorkspace": {\n      "id": 2\n    }\n  }\n]\n' ;;
  *) exit 0 ;;
esac
STUB
cat > "$T/stubbin2/socat" <<'STUB'
#!/usr/bin/env bash
sleep 5
STUB
chmod +x "$T/stubbin2/hyprctl" "$T/stubbin2/socat"
timeout 0.6 env HOME="$T/home" PATH="$T/stubbin2:$PATH" XDG_RUNTIME_DIR="$T/wsrun2" \
  "$T/repo/bin/ryu-ws-events" >/dev/null 2>&1 || true
grep -qxF 'active=2' "$T/wsrun2/ryu-ws.state"
grep -qxF 'active.eDP-1=1' "$T/wsrun2/ryu-ws.state"
grep -qxF 'active.HDMI-A-1=2' "$T/wsrun2/ryu-ws.state"
HOME="$T/home" PATH="$T/stubbin2:$PATH" XDG_RUNTIME_DIR="$T/wsrun2" "$T/repo/bin/ryu-ws-events" --help | grep -q usage
echo "ws multi-monitor OK"

# Pulse bar wiring: weather middle-click refresh, language cycle/right-click center
python3 - "$ROOT/config/waybar/config-pulse.jsonc" <<'PY'
import json, sys
cfg = json.load(open(sys.argv[1], encoding="utf-8"))
w = cfg["custom/weather"]
assert w["signal"] == 10, w
assert "ryu-weather --refresh" in w["on-click-middle"] and "RTMIN+10" in w["on-click-middle"], w
assert w["on-click"].endswith("ryu-board") and w["on-click-right"].endswith("ryu-center"), w
lang = cfg["hyprland/language"]
assert "ryu-status layout cycle" in lang["on-click"], lang
assert lang["on-click-right"].endswith("ryu-center"), lang
PY
echo "status/pulse config OK"

# Island bar wiring: compact floating top-centre pill, dot workspaces / clock / compact status
python3 - "$ROOT/config/waybar/config-island.jsonc" <<'PY'
import json, sys
island = json.load(open(sys.argv[1], encoding="utf-8"))
assert island["position"] == "top", island
assert island["width"] == 960, island
assert island["height"] == 42, island
assert island["margin"] == "8 0 0 0", island
assert island["modules-left"] == [f"custom/ws{i}" for i in range(1, 10)] + ["clock"], island["modules-left"]
assert island["modules-center"] == [], island["modules-center"]
assert island["modules-right"] == ["custom/media", "custom/weather", "custom/activity", "hyprland/language", "custom/dnd", "custom/night", "network", "wireplumber", "battery", "tray"], island["modules-right"]
assert "tray" in island, island
assert island["wireplumber"]["format"] == "󰕾", island["wireplumber"]
assert island["battery"]["format"] == "󰁹", island["battery"]
assert "hyprland/window" not in island, island
assert island["clock"]["on-click"].endswith("ryu-board")
assert "ryu-board" in island["custom/weather"]["on-click"]
PY
python3 - "$ROOT/config/waybar/style-island.css.tpl" <<'PY'
import sys
css = open(sys.argv[1], encoding="utf-8").read()
assert "#language {" in css and "min-width: 34px;" in css, "island language badge can collapse"
assert "border-radius: 21px;" in css and "min-height: 28px;" in css, "island module sizing regressed"
PY
echo "island config OK"

# Pills bar wiring: floating capsules, workspace rail, accent clock+date, nested status chips
python3 - "$ROOT/config/waybar/config-pills.jsonc" <<'PY'
import json, sys
pills = json.load(open(sys.argv[1], encoding="utf-8"))
assert pills["layer"] == "top" and pills["position"] == "top", pills
assert pills["height"] == 38, pills
assert pills["margin"] == "8 16 0 16", pills
assert pills["modules-left"] == ["group/ws", "hyprland/window"], pills["modules-left"]
assert pills["modules-center"] == ["group/clockbox", "custom/media"], pills["modules-center"]
assert pills["modules-right"] == ["custom/weather", "custom/activity", "group/status"], pills["modules-right"]
assert pills["group/ws"]["modules"] == [f"custom/ws{i}" for i in range(1, 10)], pills["group/ws"]
assert pills["group/clockbox"]["modules"] == ["clock", "clock#date"], pills["group/clockbox"]
assert pills["group/status"]["modules"] == ["hyprland/language", "custom/dnd", "custom/night", "network", "wireplumber", "tray", "battery"], pills["group/status"]
assert pills["custom/media"]["exec"].endswith("ryu-media --compact"), pills["custom/media"]
assert pills["custom/media"]["hide-empty-text"] is True, pills["custom/media"]
w = pills["custom/weather"]
assert w["signal"] == 10 and "ryu-weather --refresh" in w["on-click-middle"] and "RTMIN+10" in w["on-click-middle"], w
assert w["on-click"].endswith("ryu-board") and w["on-click-right"].endswith("ryu-center"), w
lang = pills["hyprland/language"]
assert "ryu-status layout cycle" in lang["on-click"] and lang["on-click-right"].endswith("ryu-center"), lang
assert pills["clock"]["format"] == "{:%H:%M}" and "clock#date" in pills, pills["clock"]
PY
python3 - "$ROOT/config/waybar/style-pills.css.tpl" <<'PY'
import sys
css = open(sys.argv[1], encoding="utf-8").read()
assert "#language {" in css and "min-width: 34px;" in css, "pills language badge can collapse"
assert "alpha(@surface, 0.84)" in css and "alpha(@accent, 0.16)" in css, "pills capsules should use adaptive palette tint"
assert "linear-gradient(135deg, @accent, @accent2)" in css, "accent pills should follow the adaptive palette"
PY
echo "pills config OK"
