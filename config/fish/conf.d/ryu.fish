# Ryu-dots fish integration: PATH, a tiny alias and a cached starship prompt.
# CachyOS ships a fastfetch greeting; it picks up the Ryu fastfetch theme automatically.
if status is-interactive
    if not contains -- "$HOME/.local/bin" $PATH
        fish_add_path --prepend "$HOME/.local/bin"
    end

    alias ff='fastfetch'

    if type -q starship
        set -l cache "$HOME/.cache/ryu/starship.fish"
        set -l bin (command -s starship)
        if not test -s "$cache"; or test "$bin" -nt "$cache"
            mkdir -p (dirname "$cache")
            starship init fish --print-full-init > "$cache"
        end
        if test -s "$cache"
            source "$cache"
        end
    end
end
