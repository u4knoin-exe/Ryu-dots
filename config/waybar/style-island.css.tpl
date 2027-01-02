/* Island bar: a plush glass dynamic island floating top-centre — dot workspaces, a quiet clock, and a compact status cluster. */
@define-color bg      #{{bg}};
@define-color surface #{{surface}};
@define-color fg      #{{fg}};
@define-color muted   #{{muted}};
@define-color accent  #{{accent}};
@define-color accent2 #{{accent2}};
@define-color accent_dim #{{accent_dim}};
@define-color red     #{{red}};
@define-color yellow  #{{yellow}};

* {
  font-family: "{{font}}";
  font-size: 10pt;
  font-weight: 500;
  border: none;
  border-radius: 0;
  min-height: 0;
  text-shadow: none;
}

window#waybar {
  background-image: linear-gradient(135deg, alpha(@surface, 0.82), alpha(@bg, 0.76));
  border: 1px solid alpha(@accent, 0.26);
  border-radius: 21px;
  box-shadow: 0 10px 30px alpha(#000000, 0.46),
              0 0 18px alpha(@accent, 0.10),
              inset 0 1px 0 alpha(@accent2, 0.24);
  color: @fg;
}

.modules-left {
  padding: 0 4px 0 15px;
}
.modules-right {
  padding: 0 12px 0 4px;
}

/* workspaces: quiet dots; occupied a touch brighter; the focused one becomes a glowing accent dash */
#custom-ws1, #custom-ws2, #custom-ws3, #custom-ws4, #custom-ws5,
#custom-ws6, #custom-ws7, #custom-ws8, #custom-ws9 {
  min-width: 6px;
  min-height: 6px;
  margin: 17px 4px;
  padding: 0;
  border-radius: 3px;
  background: alpha(@muted, 0.38);
  color: transparent;
  font-size: 0pt;
  font-weight: 700;
}
#custom-ws1.occupied, #custom-ws2.occupied, #custom-ws3.occupied,
#custom-ws4.occupied, #custom-ws5.occupied, #custom-ws6.occupied,
#custom-ws7.occupied, #custom-ws8.occupied, #custom-ws9.occupied {
  background: alpha(@fg, 0.70);
}
#custom-ws1.active, #custom-ws2.active, #custom-ws3.active,
#custom-ws4.active, #custom-ws5.active, #custom-ws6.active,
#custom-ws7.active, #custom-ws8.active, #custom-ws9.active {
  min-width: 20px;
  min-height: 6px;
  margin: 17px 4px;
  padding: 0;
  border-radius: 3px;
  background-image: linear-gradient(90deg, @accent, @accent2);
  box-shadow: 0 0 10px alpha(@accent, 0.52);
}
#custom-ws1:hover, #custom-ws2:hover, #custom-ws3:hover,
#custom-ws4:hover, #custom-ws5:hover, #custom-ws6:hover,
#custom-ws7:hover, #custom-ws8:hover, #custom-ws9:hover {
  background: alpha(@accent, 0.65);
}

/* clock tucked beside the dots, after a hairline divider */
#clock {
  min-height: 28px;
  margin: 6px 0;
  padding: 0 10px 0 12px;
  border-left: 1px solid alpha(@muted, 0.20);
  color: @fg;
  font-size: 12pt;
  font-weight: 700;
  letter-spacing: 0.8px;
}
#clock:hover {
  color: @accent;
}

/* right side: media, weather chip, CPU/RAM, layout, toggles, sound, battery and app tray */
#custom-media {
  min-height: 28px;
  margin: 6px 2px 6px 0;
  padding: 0 8px;
  border-radius: 14px;
  color: @fg;
  font-size: 9.5pt;
}
#custom-media.paused {
  color: @muted;
}
#custom-media:hover {
  background: alpha(@accent, 0.10);
}
#custom-weather {
  min-height: 26px;
  margin: 6px 4px;
  padding: 0 10px;
  border: 1px solid alpha(@accent, 0.20);
  border-radius: 14px;
  background: alpha(@accent, 0.07);
  color: @fg;
  font-size: 9.5pt;
  font-weight: 600;
}
#custom-weather:hover {
  border-color: alpha(@accent, 0.45);
  background: alpha(@accent, 0.14);
}
#custom-activity {
  min-height: 28px;
  margin: 6px 3px;
  padding: 0 7px;
  border-radius: 14px;
  font-size: 9pt;
}
#custom-activity:hover {
  background: alpha(@accent, 0.10);
}
#language {
  min-width: 34px;
  min-height: 28px;
  margin: 6px 0;
  padding: 0 7px;
  border-radius: 14px;
  color: alpha(@fg, 0.66);
  font-size: 9.5pt;
  font-weight: 600;
}
#language:hover {
  color: @fg;
  background: alpha(@accent, 0.10);
}
#custom-dnd, #custom-night {
  min-height: 28px;
  margin: 6px 0;
  padding: 0 7px;
  border-radius: 14px;
  font-size: 11pt;
}
#custom-dnd:hover, #custom-night:hover {
  background: alpha(@accent, 0.10);
}
#custom-dnd.off, #custom-night.off {
  color: @muted;
}
#custom-dnd.on, #custom-night.on {
  color: @accent;
  background: alpha(@accent, 0.12);
}
#network, #wireplumber, #battery {
  min-height: 28px;
  margin: 6px 0;
  padding: 0 7px;
  border-radius: 14px;
  font-size: 11pt;
}
#network:hover, #wireplumber:hover, #battery:hover {
  background: alpha(@accent, 0.10);
}
#wireplumber.muted, #network.disconnected {
  color: @muted;
}
#battery.charging, #battery.plugged {
  color: @accent2;
}
#battery.warning:not(.charging) {
  color: @yellow;
}
#battery.critical:not(.charging) {
  color: @red;
}
#tray {
  margin: 6px 0 6px 4px;
  padding: 0 0 0 8px;
  border-left: 1px solid alpha(@muted, 0.20);
}
#tray > .passive {
  -gtk-icon-effect: dim;
}
#tray > .needs-attention {
  -gtk-icon-effect: highlight;
}

tooltip {
  background: alpha(@surface, 0.97);
  border: 1px solid alpha(@accent, 0.55);
  border-radius: 14px;
  padding: 6px 10px;
}
tooltip label {
  color: @fg;
}
