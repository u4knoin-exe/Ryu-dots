-- Ryu-dots animations. Switch with Super+Shift+A (ryu-anim) or edit the two lines below.
local preset      = "smooth"   -- snappy | smooth | off
local spin_border = true       -- slow rotating border gradient on the focused window

-- Motion curves: quick out, calm settle.
hl.curve("easeOutExpo",  { type = "bezier", points = { {0.16, 1},    {0.3, 1}   } })
hl.curve("easeOutQuint", { type = "bezier", points = { {0.22, 1},    {0.36, 1}  } })
hl.curve("easeOutQuart", { type = "bezier", points = { {0.25, 1},    {0.5, 1}   } })
hl.curve("easeOutBack",  { type = "bezier", points = { {0.34, 1.12}, {0.64, 1}  } })
hl.curve("inOutCubic",   { type = "bezier", points = { {0.65, 0},    {0.35, 1}  } })
hl.curve("quick",        { type = "bezier", points = { {0.15, 0},    {0.1, 1}   } })
hl.curve("linear",       { type = "bezier", points = { {0, 0},       {1, 1}     } })

-- { leaf, speed (x100ms, lower = faster), curve, style }
local presets = {
  snappy = {
    { "global",              10,  "default" },
    { "windowsIn",           3.4, "easeOutQuint", "popin 90%" },
    { "windowsOut",          2.4, "easeOutQuart", "popin 90%" },
    { "windowsMove",         4.2, "easeOutQuint" },
    { "fade",                2.4, "quick" },
    { "layers",              3.0, "easeOutQuint", "popin 94%" },
    { "border",              4,   "easeOutQuint" },
    { "workspaces",          2.2, "easeOutQuart", "slide" },
    { "workspacesIn",        2.2, "easeOutQuart", "slide" },
    { "workspacesOut",       2.2, "easeOutQuart", "slide" },
    { "specialWorkspace",    2.4, "easeOutQuart", "slidefadevert 12%" },
    { "specialWorkspaceIn",  2.4, "easeOutQuart", "slidefadevert 12%" },
    { "specialWorkspaceOut", 2.4, "easeOutQuart", "slidefadevert 12%" },
  },
  smooth = {
    { "global",              10,  "default" },
    { "windowsIn",           5.0, "easeOutQuint", "popin 86%" },
    { "windowsOut",          4.0, "easeOutQuart", "popin 88%" },
    { "windowsMove",         5.5, "easeOutQuint" },
    { "fade",                3.8, "inOutCubic" },
    { "layers",              4.4, "easeOutExpo",  "popin 92%" },
    { "border",              5.5, "easeOutQuint" },
    { "workspaces",          3.2, "inOutCubic",   "slide" },
    { "workspacesIn",        3.2, "inOutCubic",   "slide" },
    { "workspacesOut",       3.2, "inOutCubic",   "slide" },
    { "specialWorkspace",    3.0, "inOutCubic",   "slidefadevert 14%" },
    { "specialWorkspaceIn",  3.0, "inOutCubic",   "slidefadevert 14%" },
    { "specialWorkspaceOut", 3.0, "inOutCubic",   "slidefadevert 14%" },
  },
}

if preset == "off" then
  hl.config({ animations = { enabled = false } })
else
  hl.config({ animations = { enabled = true } })
  for _, a in ipairs(presets[preset] or presets.snappy) do
    hl.animation({ leaf = a[1], enabled = true, speed = a[2], bezier = a[3], style = a[4] })
  end
  if spin_border then
    hl.animation({ leaf = "borderangle", enabled = true, speed = 50, bezier = "linear", style = "loop" })
  end
end
