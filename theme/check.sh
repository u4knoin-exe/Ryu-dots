#!/usr/bin/env bash
# Verifies every {{key}} used in a *.tpl exists in palette.env, and every palette defines the same colors.
set -u
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
bad=0
keys="$(sed -n 's/^\([a-z_0-9]*\)=.*/\1/p' "$REPO/theme/palette.env" "$REPO/theme/defaults.env") home"
while IFS= read -r -d '' f; do
  for k in $(grep -o '{{[a-z_0-9]*}}' "$f" | tr -d '{}' | sort -u); do
    base="${k%_rgb}"
    grep -qx "$k" <<<"$(tr ' ' '\n' <<<"$keys")" || { [ "$base" != "$k" ] && grep -qx "$base" <<<"$(tr ' ' '\n' <<<"$keys")"; } || { echo "unknown key {{$k}} in ${f#"$REPO"/}"; bad=1; }
  done
done < <(find "$REPO/config" "$REPO/theme/sddm" -name '*.tpl' -print0)
for p in "$REPO"/theme/palettes/*.env; do
  for k in bg surface overlay fg muted accent accent2 accent_dim red green yellow blue cyan scheme gtk_theme icon_theme; do
    grep -q "^$k=" "$p" || { echo "$(basename "$p") is missing $k"; bad=1; }
  done
  for k in bg surface overlay fg muted accent accent2 accent_dim red green yellow blue cyan; do
    grep -qE "^$k=[0-9a-fA-F]{6}$" "$p" || { echo "$(basename "$p"): $k must be a 6-digit hex color"; bad=1; }
  done
  grep -qE '^scheme=(dark|light)$' "$p" || { echo "$(basename "$p"): scheme must be dark or light"; bad=1; }
done
if ! python3 - "$REPO"/theme/palettes/*.env <<'PY'
import sys

def lum(h):
    h = h.lstrip("#")
    vals = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        vals.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]

def ratio(a, b):
    la, lb = lum(a), lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)

bad = False
for path in sorted(sys.argv[1:]):
    env = {}
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if "=" in line and not line.lstrip().startswith("#"):
                    k, v = line.strip().split("=", 1)
                    env[k] = v
    except OSError as exc:
        print(f"contrast: cannot read {path}: {exc}")
        bad = True
        continue
    name = path.rsplit("/", 1)[-1]
    scheme = env.get("scheme", "dark")
    fg, bg, surface = env.get("fg", ""), env.get("bg", ""), env.get("surface", "")
    muted, accent = env.get("muted", ""), env.get("accent", "")
    invalid = [key for key in ("fg", "bg", "surface", "muted", "accent") if len(env.get(key, "")) != 6]
    for key in invalid:
        print(f"contrast: {name}: missing/invalid {key}")
    if invalid:
        bad = True
        continue
    fg_bg = ratio(fg, bg)
    fg_surface = ratio(fg, surface)
    muted_bg = ratio(muted, bg)
    accent_bg = ratio(accent, bg)
    # WCAG-inspired floors: primary text should reach AAA (7:1) on the base
    # background and AA (4.5:1) on raised cards; muted/accent metadata is
    # allowed the 3:1 large/UI floor on dark palettes and 4.5:1 on light ones.
    muted_floor = 4.5 if scheme == "light" else 3.0
    checks = (
        ("fg/bg", fg_bg, 7.0),
        ("fg/surface", fg_surface, 4.5),
        ("muted/bg", muted_bg, muted_floor),
        ("accent/bg", accent_bg, 4.5),
    )
    for label, value, floor in checks:
        if value < floor:
            print(f"contrast: {name}: {label} {value:.2f} < {floor:.1f} ({fg if label.startswith('fg') else muted if label.startswith('muted') else accent} on {surface if label.endswith('surface') else bg})")
            bad = True
sys.exit(1 if bad else 0)
PY
then
  bad=1
fi
[ "$bad" -eq 0 ] && echo "templates and palettes ok (contrast ok)"
exit "$bad"
