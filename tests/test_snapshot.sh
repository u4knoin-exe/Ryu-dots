#!/usr/bin/env bash
# Round-trip test for bin/ryu-snapshot in an isolated fake repo and HOME.
set -euo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT

mkdir -p "$T/repo/bin" "$T/repo/theme/palettes" \
  "$T/home/.config/ryu" "$T/home/.config/hypr" "$T/home/.local/share/ryu"
cp "$ROOT/bin/ryu-snapshot" "$T/repo/bin/ryu-snapshot"
printf 'theme=mono\naccent=aaaaaa\n' > "$T/repo/theme/palette.env"
printf 'theme=custom\n' > "$T/repo/theme/palettes/custom-foo.env"
cat > "$T/repo/theme/apply.sh" <<'EOF'
#!/usr/bin/env bash
echo applied > "$HOME/applied"
EOF
chmod +x "$T/repo/theme/apply.sh"
printf 'hypr old\n' > "$T/home/.config/hypr/old.conf"
printf 'oldcity\n' > "$T/home/.config/ryu/weather.city"

run() { HOME="$T/home" RYU_SNAPSHOT_DIR="$T/snaps" "$T/repo/bin/ryu-snapshot" "$@"; }

run create test >/dev/null
run list > "$T/list.txt"
grep -q 'test.tar.gz' "$T/list.txt"

# mutate config, palette and palettes
printf 'theme=ocean\naccent=cccccc\n' > "$T/repo/theme/palette.env"
printf 'newcity\n' > "$T/home/.config/ryu/weather.city"
printf 'newhypr\n' > "$T/home/.config/hypr/old.conf"
printf 'new file\n' > "$T/home/.config/hypr/extra.conf"
rm -f "$T/repo/theme/palettes/custom-foo.env"
printf 'theme=custom2\n' > "$T/repo/theme/palettes/custom-bar.env"
printf 'my notes\n' > "$T/home/.local/share/ryu/board-notes.txt"

run undo >/dev/null
grep -q 'theme=mono' "$T/repo/theme/palette.env"
grep -q oldcity "$T/home/.config/ryu/weather.city"
grep -q 'hypr old' "$T/home/.config/hypr/old.conf"
[ ! -e "$T/home/.config/hypr/extra.conf" ]
[ -e "$T/repo/theme/palettes/custom-foo.env" ]
[ ! -e "$T/repo/theme/palettes/custom-bar.env" ]
grep -q 'my notes' "$T/home/.local/share/ryu/board-notes.txt"
[ -f "$T/home/applied" ]
run list > "$T/list.txt"
grep -q 'pre-restore' "$T/list.txt"
# undo is idempotent: latest still points at the user snapshot
run undo >/dev/null
grep -q 'theme=mono' "$T/repo/theme/palette.env"
echo "snapshot roundtrip OK"
