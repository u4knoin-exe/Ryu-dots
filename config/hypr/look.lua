local c = require("colors")

hl.config({
  general = {
    gaps_in = 4,
    gaps_out = 8,
    border_size = 2,
    col = {
      active_border = { colors = { c.rgba(c.accent, "f2"), c.rgba(c.accent2, "f2") }, angle = 45 },
      inactive_border = c.rgba(c.overlay, "cc"),
    },
    resize_on_border = true,
    allow_tearing = false,
    layout = "dwindle",
  },

  decoration = {
    rounding = 0,
    rounding_power = 2,
    active_opacity = 1.0,
    inactive_opacity = 1.0,
    shadow = { enabled = false },
    -- a soft halo around the focused window; ryu-perf turns this off with blur
    glow = {
      enabled = true,
      range = 9,
      render_power = 2,
      color = c.rgba(c.accent, "38"),
      color_inactive = c.rgba(c.overlay, "18"),
    },
    blur = {
      enabled = true,
      size = 8,
      passes = 3,
      vibrancy = 0.22,
      noise = 0.012,
      new_optimizations = true,
      popups = true,
      special = true,
    },
  },

  -- Tab groups: square glass tabs, monochrome silver gradient for the active tab.
  group = {
    auto_group = false,
    insert_after_current = true,
    focus_removed_window = true,
    drag_into_group = 1,
    group_on_movetoworkspace = false,
    merge_groups_on_drag = true,
    merge_groups_on_groupbar = true,
    col = {
      border_active = { colors = { c.rgba(c.accent, "f2"), c.rgba(c.accent2, "f2") }, angle = 45 },
      border_inactive = c.rgba(c.overlay, "cc"),
      border_locked_active = c.rgba(c.accent2, "ff"),
      border_locked_inactive = c.rgba(c.muted, "aa"),
    },
    groupbar = {
      enabled = true,
      blur = true,
      height = 18,
      font_family = "JetBrainsMono Nerd Font",
      font_size = 10,
      font_weight_active = "bold",
      font_weight_inactive = "normal",
      render_titles = true,
      scrolling = true,
      stacked = false,
      disable_when_only = false,
      gaps_in = 3,
      gaps_out = 4,
      rounding = 0,
      gradients = true,
      indicator_height = 2,
      indicator_gap = 0,
      text_color = c.rgba(c.bg, "ff"),
      text_color_inactive = c.rgba(c.muted, "ff"),
      text_color_locked_active = c.rgba(c.bg, "ff"),
      text_color_locked_inactive = c.rgba(c.muted, "ff"),
      col = {
        active = { colors = { c.rgba(c.accent, "f2"), c.rgba(c.accent2, "f2") }, angle = 45 },
        inactive = c.rgba(c.surface, "e6"),
        locked_active = c.rgba(c.accent2, "ff"),
        locked_inactive = c.rgba(c.overlay, "e6"),
      },
    },
  },

  dwindle = { preserve_split = true },
  binds = {
    movefocus_cycles_groupfirst = true,
  },
  misc = {
    force_default_wallpaper = 0,
    disable_hyprland_logo = true,
  },
})

-- scrolling layout (switch with Super+Shift+L, or ryu-layout)
hl.config({
  scrolling = {
    fullscreen_on_one_column = true,
    column_width = 0.5,
    focus_fit_method = 1,
    follow_focus = true,
  },
})
