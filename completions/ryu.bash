# Bash completions for Ryu-dots commands.
# Sourced from ~/.bashrc and installed in ~/.local/share/bash-completion/completions/.

_ryu_repo() {
  local self
  self="$(readlink -f "${COMP_WORDS[0]}" 2>/dev/null || true)"
  if [ -n "$self" ]; then
    (cd "$(dirname "$self")/.." 2>/dev/null && pwd) || printf ''
  fi
}

_ryu_themes() {
  local repo out="mono amoled light ember ocean sakura wall" f
  repo="$(_ryu_repo)"
  if [ -n "$repo" ]; then
    for f in "$repo"/theme/palettes/*.env; do
      [ -e "$f" ] || continue
      f="${f##*/}"
      out="$out ${f%.env}"
    done
  fi
  printf '%s' "$out"
}

_ryu_profiles() {
  local repo out="work focus night" f
  repo="$(_ryu_repo)"
  if [ -n "$repo" ]; then
    for f in "$HOME"/.config/ryu/profiles/*.conf; do
      [ -e "$f" ] || continue
      f="${f##*/}"
      out="$out ${f%.conf}"
    done
    for f in "$repo"/config/ryu/profiles/*.conf; do
      [ -e "$f" ] || continue
      f="${f##*/}"
      out="$out ${f%.conf}"
    done
  fi
  printf '%s' "$out"
}

_ryu_snapshots() {
  local dir="${RYU_SNAPSHOT_DIR:-$HOME/.cache/ryu/snapshots}" f out="latest"
  for f in "$dir"/snap-*.tar.gz; do
    [ -e "$f" ] || continue
    f="${f##*/}"
    out="$out ${f%.tar.gz}"
  done
  printf '%s' "$out"
}

_ryu_complete() {
  local cmd="${COMP_WORDS[0]}" cur="${COMP_WORDS[COMP_CWORD]}" prev=""
  [ "$COMP_CWORD" -gt 0 ] && prev="${COMP_WORDS[COMP_CWORD - 1]}"
  local words=""

  case "$cmd" in
    ryu-anim)
      words="snappy smooth off --help" ;;
    ryu-layout)
      words="dwindle scrolling --help" ;;
    ryu-perf)
      words="on off toggle --help" ;;
    ryu-bar)
      if [ "$COMP_CWORD" -eq 1 ]; then
        words="idle active watch toggle mode style menu start restart reload status --help"
      elif [ "$prev" = style ]; then
        words="full minimal pulse island pills toggle menu"
      elif [ "$prev" = mode ]; then
        words="auto always hidden"
      elif [ "$prev" = menu ]; then
        words="mode style"
      fi ;;
    ryu-board)
      words="toggle on off status --help" ;;
    ryu-now)
      words="toggle on off status --help" ;;
    ryu-cava)
      words="toggle on off status --help" ;;
    ryu-status)
      if [ "$COMP_CWORD" -eq 1 ]; then
        words="dnd night layout --help"
      elif [ "$prev" = dnd ]; then
        words="toggle"
      elif [ "$prev" = night ]; then
        words="toggle on off"
      elif [ "$prev" = layout ]; then
        words="cycle"
      fi ;;
    ryu-shader)
      words="off paper crt grain bloom e-ink next menu status --help" ;;
    ryu-theme)
      if [ "$COMP_CWORD" -eq 1 ]; then
        words="$(_ryu_themes) --retint-if-wall --help"
      elif [ "$prev" = wall ]; then
        words="--full"
      elif [ "$prev" = --full ]; then
        words="dark light"
      fi ;;
    ryu-profile)
      if [ "$COMP_CWORD" -eq 1 ]; then
        words="apply save show current next delete menu list --help $(_ryu_profiles)"
      elif [ "$prev" = apply ] || [ "$prev" = show ] || [ "$prev" = delete ]; then
        words="$(_ryu_profiles)"
      fi ;;
    ryu-schedule)
      if [ "$COMP_CWORD" -eq 1 ]; then
        words="on off apply tick set start stop restart menu status --help"
      elif [ "$prev" = on ]; then
        words="$(_ryu_themes)"
      elif [ "$prev" = set ]; then
        words="day night day-profile night-profile day-time night-time mode lat lon enabled"
      elif [ "$prev" = day ] || [ "$prev" = night ]; then
        words="$(_ryu_themes) off"
      elif [ "$prev" = day-profile ] || [ "$prev" = night-profile ]; then
        words="work focus night off"
      elif [ "$prev" = mode ]; then
        words="times solar"
      fi ;;
    ryu-wall)
      if [ "$COMP_CWORD" -eq 1 ]; then
        words="--strip --grid --images --videos --sort --random --next --prev --auto --auto-menu --fav --favorites --favorite --restore --undo --history --cache --current --set --sync-palette --help"
      elif [ "$prev" = --sort ]; then
        words="compat name"
      elif [ "$prev" = --auto ]; then
        words="off 5 10 15 30 60 120 240"
      elif [ "$prev" = --sync-palette ]; then
        words="dark light"
      elif [ "$prev" = --favorite ] || [ "$prev" = --set ]; then
        mapfile -t COMPREPLY < <(compgen -f -- "$cur")
        return 0
      fi ;;
    ryu-snapshot)
      if [ "$COMP_CWORD" -eq 1 ]; then
        words="create list restore diff prune delete undo --help"
      elif [ "$prev" = restore ]; then
        words="--only $(_ryu_snapshots)"
      elif [ "$prev" = delete ]; then
        words="$(_ryu_snapshots)"
      elif [ "$prev" = diff ]; then
        words="$(_ryu_snapshots)"
      elif [ "$prev" = --only ]; then
        mapfile -t COMPREPLY < <(compgen -f -- "$cur")
        return 0
      elif [ "$prev" = prune ]; then
        words="5 10 20 50"
      fi ;;
    ryu-doctor)
      words="--fix --json --summary --help" ;;
    ryu-qylock)
      if [ "$COMP_CWORD" -eq 1 ]; then
        words="setup pick use list opt font fonts sddm sddm-remove backend update status --help"
      elif [ "$prev" = backend ]; then
        words="qylock hyprlock"
      fi ;;
    ryu-sddm)
      words="preview install remove --help" ;;
    ryu-splash)
      words="build preview install remove status --help" ;;
    ryu-saver)
      if [ "$COMP_CWORD" -eq 1 ]; then
        words="start scene stop list status current idle --help"
      elif [ "$prev" = start ] || [ "$prev" = scene ]; then
        words="auto clock album cava matrix countdown palette-show"
      fi ;;
    ryu-waifu)
      if [ "$COMP_CWORD" -eq 1 ]; then
        words="--pick --random --fetch --generate --gen --set --list --current --preview --help"
      elif [ "$prev" = --set ]; then
        mapfile -t COMPREPLY < <(compgen -f -- "$cur")
        return 0
      fi ;;
    ryu-clip)
      if [ "$COMP_CWORD" -eq 1 ]; then
        words="pick list clear delete status --list --clear --delete --status --help"
      elif [ "$prev" = delete ] || [ "$prev" = --delete ]; then
        words="$(cliphist list 2>/dev/null | cut -f1 | tr '\n' ' ')"
      fi ;;
    ryu-shot)
      if [ "$COMP_CWORD" -eq 1 ]; then
        words="desktop launcher wallpaper lock board pulse picker --help"
      fi ;;
    ryu-weather)
      words="--refresh --help" ;;
    ryu-palette)
      if [ "$COMP_CWORD" -eq 1 ]; then
        mapfile -t COMPREPLY < <(compgen -f -- "$cur")
        return 0
      elif [ "$COMP_CWORD" -eq 2 ]; then
        words="dark light"
      fi ;;
    ryu-media)
      words="--compact --help" ;;
    ryu-bench)
      words="--save --help" ;;
    ryu-osd)
      if [ "$COMP_CWORD" -eq 1 ]; then
        words="vol mic bright --help"
      elif [ "$prev" = vol ] || [ "$prev" = mic ] || [ "$prev" = bright ]; then
        words="up down mute"
      fi ;;
    ryu-keys|ryu-lock|ryu-center|ryu-pulse|ryu-rec|ryu-power|ryu-session|ryu-spicetify|ryu-update|ryu-ws|ryu-ws-events|nightlight|wifi-menu)
      words="--help" ;;
    *)
      words="--help" ;;
  esac

  mapfile -t COMPREPLY < <(compgen -W "$words" -- "$cur")
}

complete -F _ryu_complete ryu-anim ryu-bar ryu-bench ryu-board ryu-cava ryu-center ryu-clip \
  ryu-doctor ryu-keys ryu-layout ryu-lock ryu-media ryu-now ryu-osd ryu-palette \
  ryu-perf ryu-power ryu-profile ryu-pulse ryu-qylock ryu-rec ryu-saver ryu-schedule \
  ryu-sddm ryu-session ryu-shader ryu-shot ryu-snapshot ryu-spicetify ryu-splash \
  ryu-status ryu-theme ryu-update ryu-waifu ryu-wall ryu-weather ryu-ws ryu-ws-events \
  nightlight wifi-menu
