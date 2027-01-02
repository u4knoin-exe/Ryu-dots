#!/usr/bin/env bash
# Idle-lock schedule checks for config/hypr/hypridle.conf.
set -euo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
CONF="$ROOT/config/hypr/hypridle.conf"

[ -f "$CONF" ] || { echo "missing $CONF" >&2; exit 1; }
grep -q 'lock_cmd *= *\$HOME/\.local/bin/ryu-lock' "$CONF" || { echo "lock_cmd should call ryu-lock" >&2; exit 1; }

# Flatten listener blocks into "<timeout>|<on-timeout>" lines.
listeners="$(awk '
  /^[[:space:]]*listener[[:space:]]*\{/ { in_l=1; t=""; cmd=""; next }
  in_l && /^[[:space:]]*\}/ { print t "|" cmd; in_l=0; next }
  in_l && $0 ~ /^[[:space:]]*timeout[[:space:]]*=/ {
    sub(/^[^=]*=[[:space:]]*/, ""); gsub(/[[:space:]]/, ""); t=$0
  }
  in_l && $0 ~ /^[[:space:]]*on-timeout[[:space:]]*=/ {
    sub(/^[^=]*=[[:space:]]*/, ""); cmd=$0
  }
' "$CONF")"

fail=0
check() {
  local desc="$1" pattern="$2"
  if ! grep -Eq "$pattern" <<<"$listeners"; then
    echo "idle check failed: $desc" >&2
    fail=1
  fi
}

# The session must lock about two minutes after input stops, via ryu-lock.
check "locks at 120s with ryu-lock" '^120\|.*ryu-lock$'
# Nothing else needs to fire at 120s or earlier except bar hide / saver.
check "hides bar when idle" '^60\|.*ryu-bar idle$'
check "starts saver before locking" '^90\|.*ryu-saver idle$'
check "dims at 5 min" '^300\|brightnessctl .*set 10%$'
check "turns display off at 15 min" '^900\|hyprctl dispatch dpms off$'
check "suspends at 30 min" '^1800\|systemctl suspend$'
# Old 10-minute lock timeout must be gone.
if grep -Eq '^600\|.*(lock-session|ryu-lock)' <<<"$listeners"; then
  echo "idle check failed: stale 600s lock listener remains" >&2
  fail=1
fi
# The lock must happen at or before 120 seconds.
first_lock="$(awk -F'|' '$2 ~ /(ryu-lock|lock-session)/ { print $1; exit }' <<<"$listeners")"
if [ -z "$first_lock" ] || [ "$first_lock" -gt 120 ]; then
  echo "idle check failed: lock timeout is '${first_lock:-none}', expected <= 120s" >&2
  fail=1
fi
# Documented timings should match the shipped config.
README="$ROOT/README.md"
grep -q 'locks at 2' "$README" || { echo "README idle timing not updated" >&2; fail=1; }
grep -q 'starts the `ryu-saver` idle scenes at 1.5' "$README" || { echo "README saver timing not updated" >&2; fail=1; }

[ "$fail" = 0 ] || exit 1
echo "idle lock schedule OK (locks at ${first_lock}s)"
