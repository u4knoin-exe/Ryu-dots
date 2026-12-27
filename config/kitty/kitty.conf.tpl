# Ryu-dots Kitty: minimal glass, palette-driven, Iosevka Nerd Font.
font_family      {{kitty_font}}
font_size        {{font_size}}
window_padding_width 14
confirm_os_window_close 0
enable_audio_bell no
copy_on_select yes
sync_to_monitor yes
scrollback_lines 4000
allow_remote_control no

# Glass: Hyprland does the blur, kitty only supplies alpha.
background_opacity 0.72
dynamic_background_opacity yes

# Thin border and a calm beam cursor with a short trail.
window_border_width 1pt
draw_minimal_borders yes
active_border_color #{{accent}}
inactive_border_color #{{overlay}}
cursor_shape beam
cursor_trail 1
cursor_trail_decay 0.12 0.42

# Quiet flat tabs, only shown once there is more than one.
tab_bar_edge bottom
tab_bar_style separator
tab_separator "  "
tab_bar_min_tabs 2
tab_title_template " {index} · {title} "
active_tab_font_style bold
inactive_tab_font_style normal
active_tab_foreground #{{bg}}
active_tab_background #{{accent}}
inactive_tab_foreground #{{muted}}
inactive_tab_background #{{surface}}

# New windows and tabs open in the current directory; quick font zoom.
map ctrl+shift+enter new_window_with_cwd
map ctrl+shift+t new_tab_with_cwd
map ctrl+shift+equal change_font_size all +1
map ctrl+shift+minus change_font_size all -1
map ctrl+shift+backspace change_font_size all 0

# Latency and idle cost
repaint_delay 6
input_delay 1

foreground #{{fg}}
background #{{bg}}
selection_foreground #{{bg}}
selection_background #{{accent}}
cursor #{{accent2}}
url_color #{{accent2}}
color0  #{{overlay}}
color8  #{{muted}}
color1  #{{red}}
color9  #{{red}}
color2  #{{green}}
color10 #{{green}}
color3  #{{yellow}}
color11 #{{yellow}}
color4  #{{blue}}
color12 #{{blue}}
color5  #{{accent}}
color13 #{{accent2}}
color6  #{{cyan}}
color14 #{{cyan}}
color7  #{{fg}}
color15 #{{fg}}
