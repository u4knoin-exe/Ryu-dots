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

# diff, restore --only and delete
run2() { HOME="$T/home" RYU_SNAPSHOT_DIR="$T/snaps2" "$T/repo/bin/ryu-snapshot" "$@"; }
printf 'theme=mono\naccent=aaaaaa\n' > "$T/repo/theme/palette.env"
printf 'oldcity\n' > "$T/home/.config/ryu/weather.city"
printf 'hypr old\n' > "$T/home/.config/hypr/old.conf"
rm -f "$T/home/.config/hypr/extra.conf" "$T/repo/theme/palettes/custom-bar.env"
run2 create base >/dev/null
printf 'theme=ocean\naccent=cccccc\n' > "$T/repo/theme/palette.env"
printf 'newcity\n' > "$T/home/.config/ryu/weather.city"
printf 'hypr new\n' > "$T/home/.config/hypr/old.conf"
printf 'extra\n' > "$T/home/.config/hypr/extra.conf"
run2 create changed >/dev/null
run2 diff base changed > "$T/diff.txt"
grep -q 'palette keys:' "$T/diff.txt"
grep -q '~ theme: mono -> ocean' "$T/diff.txt"
grep -q '~ accent: aaaaaa -> cccccc' "$T/diff.txt"
grep -q 'changed .config/ryu/weather.city' "$T/diff.txt"
grep -q 'added   .config/hypr/extra.conf' "$T/diff.txt"
! grep -q 'repo/theme/palette.env' "$T/diff.txt"
# unified text diffs for changed and added small config files
grep -q '^unified diffs:$' "$T/diff.txt"
grep -q '^--- a/\.config/ryu/weather\.city$' "$T/diff.txt"
grep -q '^+++ b/\.config/ryu/weather\.city$' "$T/diff.txt"
grep -q '^-oldcity$' "$T/diff.txt"
grep -q '^+newcity$' "$T/diff.txt"
grep -q '^--- a/\.config/hypr/old\.conf$' "$T/diff.txt"
grep -q '^-hypr old$' "$T/diff.txt"
grep -q '^+hypr new$' "$T/diff.txt"
grep -q '^--- a/\.config/hypr/extra\.conf$' "$T/diff.txt"
grep -q '^+extra$' "$T/diff.txt"
run2 diff base > "$T/diff2.txt"
grep -q '~ theme: mono -> ocean' "$T/diff2.txt"

# restore --only touches just the selected file
printf 'mutated\n' > "$T/home/.config/ryu/weather.city"
run2 restore --only .config/ryu/weather.city base >/dev/null
grep -q oldcity "$T/home/.config/ryu/weather.city"
grep -q 'theme=ocean' "$T/repo/theme/palette.env"
[ -e "$T/home/.config/hypr/extra.conf" ]
printf 'mutated2\n' > "$T/home/.config/ryu/weather.city"
run2 restore --only theme/palette.env base >/dev/null
grep -q 'theme=mono' "$T/repo/theme/palette.env"
grep -q mutated2 "$T/home/.config/ryu/weather.city"
! run2 restore --only ../etc/passwd base >/dev/null 2>&1
! run2 restore --only /etc/passwd base >/dev/null 2>&1
! run2 restore --only repo/bin/ryu-snapshot base >/dev/null 2>&1
! run2 restore --only .config/ryu/missing.txt base >/dev/null 2>&1

# delete removes one snapshot and updates latest when needed
run3() { HOME="$T/home" RYU_SNAPSHOT_DIR="$T/snaps3" "$T/repo/bin/ryu-snapshot" "$@"; }
run3 create one >/dev/null
run3 delete one >/dev/null
run3 list > "$T/list3.txt"
grep -q 'no snapshots yet' "$T/list3.txt"
[ ! -e "$T/snaps3/latest" ]
! run3 delete nope >/dev/null 2>&1
[ ! -e "$T/snaps3/latest" ]

# prune keeps newest N (and latest) and validates the keep count
run4() { HOME="$T/home" RYU_SNAPSHOT_DIR="$T/snaps4" "$T/repo/bin/ryu-snapshot" "$@"; }
for n in one two three four; do
  run4 create "$n" >/dev/null
  sleep 0.05
done
[ "$(find "$T/snaps4" -maxdepth 1 -name 'snap-*.tar.gz' | wc -l)" -eq 4 ]
run4 prune 2 > "$T/prune.txt"
grep -q '^removed snap-' "$T/prune.txt"
grep -q '^pruned 2 snapshot(s), kept 2$' "$T/prune.txt"
[ "$(find "$T/snaps4" -maxdepth 1 -name 'snap-*.tar.gz' | wc -l)" -eq 2 ]
[ -f "$T/snaps4/latest" ]
run4 prune 1 > "$T/prune2.txt"
grep -q '^pruned 1 snapshot(s), kept 1$' "$T/prune2.txt"
[ "$(find "$T/snaps4" -maxdepth 1 -name 'snap-*.tar.gz' | wc -l)" -eq 1 ]
! run4 prune 0 >/dev/null 2>&1
! run4 prune abc >/dev/null 2>&1
run4 --help | grep -q prune
echo "snapshot diff/--only/delete/prune OK"
