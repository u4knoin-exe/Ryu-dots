#!/usr/bin/env bash
# Checks --help for every bin script and the bash/zsh/fish completions coverage.
set -euo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"

# every script supports --help with a non-empty description and exit 0
for f in "$ROOT"/bin/*; do
  [ -f "$f" ] || continue
  name="$(basename "$f")"
  out="$(timeout 4 "$f" --help 2>&1)" || { echo "$name --help failed" >&2; exit 1; }
  [ -n "$out" ] || { echo "$name --help printed nothing" >&2; exit 1; }
  grep -qi 'usage\|ryu-\|nightlight\|wifi' <<<"$out" || { echo "$name --help has no usage text: $out" >&2; exit 1; }
done

# completion files exist and parse
bash -n "$ROOT/completions/ryu.bash"
if command -v zsh >/dev/null 2>&1; then zsh -n "$ROOT/completions/_ryu"; fi
if command -v fish >/dev/null 2>&1; then fish -n "$ROOT/completions/ryu.fish"; fi

# every ryu-* command is covered by each shell's completions
for f in "$ROOT"/bin/ryu-*; do
  name="$(basename "$f")"
  grep -q "\b$name\b" "$ROOT/completions/ryu.bash" || { echo "bash completion missing $name" >&2; exit 1; }
  grep -q "\b$name\b" "$ROOT/completions/_ryu" || { echo "zsh completion missing $name" >&2; exit 1; }
  grep -q "\b$name\b" "$ROOT/completions/ryu.fish" || { echo "fish completion missing $name" >&2; exit 1; }
done

# functional bash completion smoke test
bash -c '
  set -e
  HOME="$(mktemp -d)"
  trap "rm -rf \"$HOME\"" EXIT
  source "$1/completions/ryu.bash"
  COMP_WORDS=(ryu-theme ""); COMP_CWORD=1; _ryu_complete
  for t in mono amoled light ember ocean sakura wall; do case " ${COMPREPLY[*]} " in *" $t "*) ;; *) echo "theme missing $t"; exit 1;; esac; done
  COMP_WORDS=(ryu-schedule set mode ""); COMP_CWORD=3; _ryu_complete
  [ "${COMPREPLY[*]}" = "times solar" ]
  COMP_WORDS=(ryu-snapshot ""); COMP_CWORD=1; _ryu_complete
  case " ${COMPREPLY[*]} " in *" prune "*) ;; *) echo "snapshot prune missing"; exit 1;; esac
  COMP_WORDS=(ryu-doctor ""); COMP_CWORD=1; _ryu_complete
  case " ${COMPREPLY[*]} " in *" --summary "*) ;; *) echo "doctor --summary missing"; exit 1;; esac
  COMP_WORDS=(ryu-wall --sort ""); COMP_CWORD=2; _ryu_complete
  [ "${COMPREPLY[*]}" = "compat name" ]
  COMP_WORDS=(ryu-bar style ""); COMP_CWORD=2; _ryu_complete
  for t in island pills full minimal pulse toggle menu; do
    case " ${COMPREPLY[*]} " in *" $t "*) ;; *) echo "bar style $t missing"; exit 1;; esac
  done
' _ "$ROOT"

# ryu-bar help advertises the pills style
"$ROOT/bin/ryu-bar" --help | grep -q 'full|minimal|pulse|island|pills'

# apply.sh deploys completions and .bashrc loads them
grep -q '\.local/share/ryu/completions' "$ROOT/theme/apply.sh"
grep -q 'completions/ryu.bash' "$ROOT/theme/apply.sh"
grep -q 'share/ryu/completions/ryu.bash' "$ROOT/home/.bashrc"
grep -q 'COMP_FISH' "$ROOT/theme/apply.sh"
grep -q 'COMP_ZSH' "$ROOT/theme/apply.sh"
echo "cli help + completions OK"
