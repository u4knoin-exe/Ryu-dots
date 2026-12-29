hl.window_rule({
  name = "suppress-maximize-events",
  match = { class = ".*" },
  suppress_event = "maximize",
})

hl.window_rule({
  name = "fix-xwayland-drags",
  match = { class = "^$", title = "^$", xwayland = true, float = true, fullscreen = false, pin = false },
  no_focus = true,
})

hl.window_rule({
  name = "float-utils",
  match = { class = "^(pavucontrol|nm-connection-editor|blueman-manager)$" },
  float = true,
})

-- Compact cava strip: floating, bottom-centre, never steals focus.
hl.window_rule({
  name = "ryu-cava",
  match = { class = "^ryu-cava$" },
  float = true,
  no_focus = true,
  size = "1120 220",
  move = "monitor_w/2-560 monitor_h-280",
})

-- Ryu terminal overlays: float, centred, glass kitty windows.
hl.window_rule({
  name = "ryu-now",
  match = { class = "^ryu-now$" },
  float = true,
  center = true,
  size = "1040 660",
  rounding = 0,
})

hl.window_rule({
  name = "ryu-board",
  match = { class = "^ryu-board$" },
  float = true,
  center = true,
  size = "1280 820",
  rounding = 0,
})

-- Wallpaper picker: floating centred panel, never fullscreen.
hl.window_rule({
  name = "ryu-wall",
  match = { class = "^ryu\\.wall$" },
  float = true,
  center = true,
  size = "1240 780",
  rounding = 14,
})

-- Idle screensaver: fullscreen, undecorated, no blur/shadow/glow (it paints its own palette bg).
hl.window_rule({
  name = "ryu-saver",
  match = { class = "^ryu-saver$" },
  float = true,
  fullscreen = true,
  decorate = false,
  rounding = 0,
  border_size = 0,
  no_anim = true,
  no_blur = true,
  no_shadow = true,
  no_glow = true,
})

-- Liquid glass: blur behind bar / launcher / notifications.
-- If blur does not show, check key names in /usr/share/hypr/stubs/hl.meta.lua
hl.layer_rule({
  name = "glass-layers",
  match = { namespace = "^(waybar|minimal|rofi|notifications|dunst)$" },
  blur = true,
  ignore_alpha = 0.15,
})
