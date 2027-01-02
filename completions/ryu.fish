# Fish completions for Ryu-dots commands.
# Installed as ~/.config/fish/completions/<command>.fish (fish autoloads per command).

function __ryu_themes
    echo mono amoled light ember ocean sakura wall
end

function __ryu_profiles
    echo work focus night
    for f in $HOME/.config/ryu/profiles/*.conf
        test -e $f; or continue
        string replace -r '^.*/|\.conf$' '' -- $f
    end
end

function __ryu_snapshots
    echo latest
    set -l dir (set -q RYU_SNAPSHOT_DIR; and echo $RYU_SNAPSHOT_DIR; or echo $HOME/.cache/ryu/snapshots)
    for f in $dir/snap-*.tar.gz
        test -e $f; or continue
        basename $f .tar.gz
    end
end

# Simple command / option completions
complete -c ryu-anim -f -a "snappy smooth off"
complete -c ryu-layout -f -a "dwindle scrolling"
complete -c ryu-perf -f -a "on off toggle"
complete -c ryu-board -f -a "toggle on off status"
complete -c ryu-now -f -a "toggle on off status"
complete -c ryu-cava -f -a "toggle on off status"
complete -c ryu-shader -f -a "off paper crt grain bloom e-ink next menu status"
complete -c ryu-sddm -f -a "preview install remove"
complete -c ryu-splash -f -a "build preview install remove status"
complete -c ryu-doctor -f -l fix -d "repair safe issues" -l json -d "JSON report" -l summary -d "compact report"
complete -c ryu-bench -f -l save -d "save benchmark"
complete -c ryu-media -f -l compact -s c -d "compact module"
complete -c ryu-weather -f -l refresh -d "force refresh"

# ryu-bar
complete -c ryu-bar -f -n "__fish_use_subcommand" -a "idle active watch toggle mode style menu start restart reload status"
complete -c ryu-bar -f -n "__fish_seen_subcommand_from style" -a "full minimal pulse island pills toggle menu"
complete -c ryu-bar -f -n "__fish_seen_subcommand_from mode" -a "auto always hidden"
complete -c ryu-bar -f -n "__fish_seen_subcommand_from menu" -a "mode style"

# ryu-status
complete -c ryu-status -f -n "__fish_use_subcommand" -a "dnd night layout"
complete -c ryu-status -f -n "__fish_seen_subcommand_from dnd" -a "toggle"
complete -c ryu-status -f -n "__fish_seen_subcommand_from night" -a "toggle on off"
complete -c ryu-status -f -n "__fish_seen_subcommand_from layout" -a "cycle"

# ryu-theme
complete -c ryu-theme -f -n "__fish_use_subcommand" -a "(__ryu_themes) --retint-if-wall"
complete -c ryu-theme -f -n "__fish_seen_subcommand_from wall" -l full
complete -c ryu-theme -f -n "__fish_seen_subcommand_from wall; and string match -q -- '--full' (commandline -opc)[-1]" -a "dark light"

# ryu-profile
complete -c ryu-profile -f -n "__fish_use_subcommand" -a "apply save show current next delete menu list (__ryu_profiles)"
complete -c ryu-profile -f -n "__fish_seen_subcommand_from apply show delete" -a "(__ryu_profiles)"

# ryu-schedule
complete -c ryu-schedule -f -n "__fish_use_subcommand" -a "on off apply tick set start stop restart menu status"
complete -c ryu-schedule -f -n "__fish_seen_subcommand_from on" -a "(__ryu_themes)"
complete -c ryu-schedule -f -n "__fish_seen_subcommand_from set" -a "day night day-profile night-profile day-time night-time mode lat lon enabled"
complete -c ryu-schedule -f -n "__fish_seen_subcommand_from day night" -a "(__ryu_themes) off"
complete -c ryu-schedule -f -n "__fish_seen_subcommand_from day-profile night-profile" -a "work focus night off"
complete -c ryu-schedule -f -n "__fish_seen_subcommand_from mode" -a "times solar"

# ryu-wall
complete -c ryu-wall -f -n "__fish_use_subcommand" -a "--strip --grid --images --videos --sort --random --next --prev --auto --auto-menu --fav --favorites --favorite --restore --undo --history --cache --current --set --sync-palette"
complete -c ryu-wall -f -n "__fish_seen_subcommand_from --sort" -a "compat name"
complete -c ryu-wall -f -n "__fish_seen_subcommand_from --auto" -a "off 5 10 15 30 60 120 240"
complete -c ryu-wall -f -n "__fish_seen_subcommand_from --sync-palette" -a "dark light"
complete -c ryu-wall -F -n "__fish_seen_subcommand_from --favorite --set"

# ryu-snapshot
complete -c ryu-snapshot -f -n "__fish_use_subcommand" -a "create list restore diff prune delete undo"
complete -c ryu-snapshot -f -n "__fish_seen_subcommand_from restore" -a "--only (__ryu_snapshots)"
complete -c ryu-snapshot -f -n "__fish_seen_subcommand_from delete diff" -a "(__ryu_snapshots)"
complete -c ryu-snapshot -F -n "__fish_seen_subcommand_from --only"
complete -c ryu-snapshot -f -n "__fish_seen_subcommand_from prune" -a "5 10 20 50"

# ryu-qylock
complete -c ryu-qylock -f -n "__fish_use_subcommand" -a "setup pick use list opt font fonts sddm sddm-remove backend update status"
complete -c ryu-qylock -f -n "__fish_seen_subcommand_from backend" -a "qylock hyprlock"

# ryu-saver
complete -c ryu-saver -f -n "__fish_use_subcommand" -a "start scene stop list status current idle"
complete -c ryu-saver -f -n "__fish_seen_subcommand_from start scene" -a "auto clock album cava matrix countdown palette-show"

# ryu-waifu
complete -c ryu-waifu -f -n "__fish_use_subcommand" -a "--pick --random --fetch --generate --gen --set --list --current --preview"
complete -c ryu-waifu -F -n "__fish_seen_subcommand_from --set"

# ryu-clip
complete -c ryu-clip -f -n "__fish_use_subcommand" -a "pick list clear delete status --list --clear --delete --status"
complete -c ryu-clip -f -n "__fish_seen_subcommand_from delete --delete" -a "(cliphist list 2>/dev/null | cut -f1)"

# ryu-shot
complete -c ryu-shot -f -n "__fish_use_subcommand" -a "desktop launcher wallpaper lock board pulse picker"

# ryu-osd
complete -c ryu-osd -f -n "__fish_use_subcommand" -a "vol mic bright"
complete -c ryu-osd -f -n "__fish_seen_subcommand_from vol mic bright" -a "up down mute"

# ryu-palette
complete -c ryu-palette -F -n "__fish_use_subcommand"
complete -c ryu-palette -f -n "not __fish_use_subcommand" -a "dark light"

# commands with no subcommands (still expose --help)
for __ryu_cmd in ryu-center ryu-keys ryu-lock ryu-power ryu-pulse ryu-rec ryu-session ryu-spicetify ryu-update ryu-ws ryu-ws-events
    complete -c $__ryu_cmd -f -s h -l help -d "show help"
end
set -e __ryu_cmd
