#!/usr/bin/env bash
# Isolated tests for ryu-clip (stubbed cliphist / rofi / wl-copy).
set -euo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT

mkdir -p "$T/bin" "$T/home/.config/rofi"
export HOME="$T/home"
export PATH="$T/bin:$PATH"
export RYU_NO_NOTIFY=0
export DB="$T/cliphist.db"
: > "$DB"
export CLIP_LOG="$T/clip.log" ROFI_LOG="$T/rofi.log" ROFI_ARGS="$T/rofi.args" ROFI_SEQ="$T/rofi.seq"
export WL_LOG="$T/wl.log" NOTIFY_LOG="$T/notify.log"
: > "$CLIP_LOG"; : > "$ROFI_LOG"; : > "$WL_LOG"; : > "$NOTIFY_LOG"

cat > "$T/bin/cliphist" <<'SH'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$CLIP_LOG"
cmd="${1:-}"
case "$cmd" in
  list)
    cat "$DB" ;;
  decode)
    line="$(cat)"
    id="${line%%$'\t'*}"
    printf 'content-%s' "$id" ;;
  delete)
    line="$(cat)"
    id="${line%%$'\t'*}"
    awk -F'\t' -v id="$id" '$1 != id' "$DB" > "$DB.new" && mv "$DB.new" "$DB" ;;
  wipe)
    : > "$DB" ;;
  *)
    echo "unexpected cliphist cmd: $cmd" >&2; exit 1 ;;
esac
SH
cat > "$T/bin/wl-copy" <<'SH'
#!/usr/bin/env bash
printf 'args=%s\n' "$*" >> "$WL_LOG"
cat >> "$WL_LOG"
printf '\n' >> "$WL_LOG"
SH
cat > "$T/bin/notify-send" <<'SH'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$NOTIFY_LOG"
SH
cat > "$T/bin/rofi" <<'SH'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$ROFI_LOG"
n=0; [ -f "$ROFI_SEQ" ] && n="$(cat "$ROFI_SEQ")"
n=$((n + 1)); printf '%s\n' "$n" > "$ROFI_SEQ"
printf '%s\n' "$@" > "$ROFI_ARGS.$n"
[ -f "$T/rofi.out.$n" ] && cat "$T/rofi.out.$n"
if [ -f "$T/rofi.rc.$n" ]; then exit "$(cat "$T/rofi.rc.$n")"; fi
exit 0
SH
chmod +x "$T/bin/"*
export T

CLIP="$ROOT/bin/ryu-clip"
reset_calls() {
  rm -f "$T/rofi.seq" "$T"/rofi.out.* "$T"/rofi.rc.* "$T"/rofi.args.*
  : > "$CLIP_LOG"; : > "$ROFI_LOG"; : > "$WL_LOG"; : > "$NOTIFY_LOG"
}
set_rofi() { # n out rc
  printf '%s\n' "$2" > "$T/rofi.out.$1"
  printf '%s\n' "$3" > "$T/rofi.rc.$1"
}

# help
"$CLIP" --help | grep -q 'usage\|ryu-clip'
! "$CLIP" --bogus >/dev/null 2>&1

# list / status
printf '1\tfirst clip\n2\tsecond clip\n' > "$DB"
[ "$("$CLIP" --list)" = "$(printf '1\tfirst clip\n2\tsecond clip')" ]
[ "$("$CLIP" --status)" = "2" ]

# empty history: no picker, friendly notification
: > "$DB"; reset_calls
"$CLIP"
[ ! -s "$ROFI_LOG" ]
grep -q 'history is empty' "$NOTIFY_LOG"

# cancel does not decode or overwrite clipboard
printf '1\tfirst clip\n2\tsecond clip\n' > "$DB"; reset_calls
set_rofi 1 "" 1
"$CLIP"
[ ! -s "$WL_LOG" ]
! grep -q 'decode' "$CLIP_LOG"

# picking a full cliphist line copies it, with the themed picker flags
reset_calls
set_rofi 1 $'2\tsecond clip' 0
"$CLIP"
grep -q '^args=$' "$WL_LOG"
grep -q 'content-2' "$WL_LOG"
grep -q -- '-kb-custom-1 Control+Delete' "$ROFI_LOG"
grep -q -- '-kb-custom-2 Control+Shift+Delete' "$ROFI_LOG"
grep -q -- '-display-columns 2' "$ROFI_LOG"

# preview-only output still resolves back to the right entry
reset_calls
set_rofi 1 "first clip" 0
"$CLIP"
grep -q 'content-1' "$WL_LOG"

# image entries are restored with the right MIME type
printf '5\t[[ binary data 68 B png 1x1 ]]\n' > "$DB"; reset_calls
set_rofi 1 $'5\t[[ binary data 68 B png 1x1 ]]' 0
"$CLIP"
grep -q -- '--type image/png' "$WL_LOG"
grep -q 'content-5' "$WL_LOG"

# ctrl-delete removes the entry and reopens the picker; next Enter copies
printf '1\tone\n2\ttwo\n3\tthree\n' > "$DB"; reset_calls
set_rofi 1 $'1\tone' 10
set_rofi 2 $'2\ttwo' 0
"$CLIP"
! grep -q '^1	' "$DB"
grep -q '^2	two$' "$DB"
grep -q 'content-2' "$WL_LOG"
[ "$(wc -l < "$ROFI_LOG")" -eq 2 ]

# ctrl-shift-delete wipes the history and exits
printf '1\tone\n2\ttwo\n' > "$DB"; reset_calls
set_rofi 1 $'1\tone' 11
"$CLIP"
[ ! -s "$DB" ]
grep -q 'history cleared' "$NOTIFY_LOG"
[ ! -s "$WL_LOG" ]

# --clear and --delete
printf '1\tone\n2\ttwo\n' > "$DB"; reset_calls
"$CLIP" --delete 1 >/dev/null
[ "$(cat "$DB")" = "$(printf '2\ttwo')" ]
! "$CLIP" --delete 999 >/dev/null 2>&1
"$CLIP" --clear >/dev/null
[ ! -s "$DB" ]
grep -q 'history cleared' "$NOTIFY_LOG"
! "$CLIP" --delete >/dev/null 2>&1

echo "clip OK"
