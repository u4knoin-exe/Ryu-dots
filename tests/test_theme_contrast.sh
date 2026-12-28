#!/usr/bin/env bash
# Isolated tests for theme/check.sh contrast validation.
set -euo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"

# the real repo passes, including contrast
out="$("$ROOT/theme/check.sh")"
grep -q 'templates and palettes ok (contrast ok)' <<<"$out"

T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/repo/theme/palettes" "$T/repo/config" "$T/repo/theme/sddm"
cp "$ROOT/theme/check.sh" "$T/repo/theme/check.sh"
chmod +x "$T/repo/theme/check.sh"
: > "$T/repo/theme/defaults.env"
: > "$T/repo/theme/palette.env"

write_palette() { # name scheme bg surface fg muted accent
  cat > "$T/repo/theme/palettes/$1.env" <<ENV
theme=$1
desc=test
scheme=$2
gtk_theme=Ryu
icon_theme=Papirus-Dark
bg=$3
surface=$4
overlay=262626
fg=$5
muted=$6
accent=$7
accent2=ffffff
accent_dim=5a5a5a
red=c97b7b
green=9bb59b
yellow=c9b98a
blue=8fa3b8
cyan=8fb5b0
ENV
}

# dark palette with unreadable text fails all four contrast floors
write_palette dark-bad dark 101010 141414 202020 202020 202020
if "$T/repo/theme/check.sh" > "$T/out.txt" 2>&1; then
  echo "dark-bad palette should fail contrast" >&2
  exit 1
fi
grep -q 'contrast: dark-bad.env: fg/bg .* < 7.0' "$T/out.txt"
grep -q 'contrast: dark-bad.env: fg/surface .* < 4.5' "$T/out.txt"
grep -q 'contrast: dark-bad.env: muted/bg .* < 3.0' "$T/out.txt"
grep -q 'contrast: dark-bad.env: accent/bg .* < 4.5' "$T/out.txt"
! grep -q 'templates and palettes ok' "$T/out.txt"
rm -f "$T/repo/theme/palettes/dark-bad.env"

# light palettes require 4.5:1 muted text (muted 999999 on white fails)
write_palette light-bad light ffffff f0f0f0 000000 999999 767676
if "$T/repo/theme/check.sh" > "$T/out.txt" 2>&1; then
  echo "light-bad palette should fail muted contrast" >&2
  exit 1
fi
grep -q 'contrast: light-bad.env: muted/bg .* < 4.5' "$T/out.txt"
! grep -q 'fg/bg' "$T/out.txt"
rm -f "$T/repo/theme/palettes/light-bad.env"

# a high-contrast light palette passes
write_palette light-ok light ffffff f0f0f0 111111 555555 444444
out="$("$T/repo/theme/check.sh")"
grep -q 'templates and palettes ok (contrast ok)' <<<"$out"
echo "theme contrast OK"
