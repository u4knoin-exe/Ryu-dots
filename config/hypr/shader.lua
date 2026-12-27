-- ryu-shader: persisted screen shader (Super + Shift + R, or the control center).
-- The chosen mode lives in ~/.config/ryu/shader.mode so reloads keep it.
-- Shader files: config/hypr/shaders/*.glsl (static shaders: no time uniform, so
-- damage tracking can stay enabled and the GPU does not redraw the whole screen).
local home = os.getenv("HOME") or ""
local config = os.getenv("XDG_CONFIG_HOME") or (home .. "/.config")
local shaderDir = config .. "/hypr/shaders/"

local files = {
  paper = "paper.glsl",   -- e-ink / dithered monochrome
  crt   = "crt.glsl",     -- scanlines, curvature, chromatic fringe
  grain = "grain.glsl",   -- static film grain
  bloom = "bloom.glsl",   -- soft highlight glow
}

local mode = "off"
local f = io.open(config .. "/ryu/shader.mode", "r")
if f then
  mode = (f:read("*l") or "off"):gsub("%s+", "")
  f:close()
end

local file = files[mode]
hl.config({
  decoration = {
    screen_shader = file and (shaderDir .. file) or "",
  },
})
