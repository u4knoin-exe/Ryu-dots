-- Ryu-dots :: Hyprland 0.55+ Lua config. Edit modules, not this file.
-- API ground truth on your machine: /usr/share/hypr/stubs/hl.meta.lua
require("colors")      -- generated from theme/palette.env
require("env")
require("monitors")
require("look")
-- persisted decoration.screen_shader (ryu-shader). pcall keeps a missing/broken
-- optional shader module from aborting the whole config (which would trip emergency mode).
local okShader = pcall(require, "shader")
if not okShader then hl.config({ decoration = { screen_shader = "" } }) end
require("animations")
require("perf")
require("input")
require("binds")
require("rules")
require("autostart")
