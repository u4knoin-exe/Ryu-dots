/* Pulse bar: three floating glass capsules with live telemetry, ticking clock and workspace chips. */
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
  font-size: {{font_size}}pt;
  border: none;
  border-radius: 0;
  min-height: 0;
  text-shadow: none;
}

window#waybar {
  background: transparent;
  color: @fg;
}

/* three detached glass capsules */
.modules-left, .modules-center, .modules-right {
  min-height: 40px;
  margin: 3px 0;
  padding: 0 6px;
  border: 1px solid alpha(@accent, 0.42);
  border-radius: 16px;
  background-image: linear-gradient(to bottom, alpha(@bg, 0.93), alpha(@surface, 0.80));
  box-shadow: 0 8px 24px alpha(#000000, 0.42), inset 0 1px 0 alpha(@accent2, 0.16);
}

/* workspace chips: tiny rounded tiles, active is filled with the accent */
#custom-ws1, #custom-ws2, #custom-ws3, #custom-ws4, #custom-ws5,
#custom-ws6, #custom-ws7, #custom-ws8, #custom-ws9 {
  min-width: 22px;
  min-height: 26px;
  margin: 7px 2px;
  padding: 0 4px;
  border-radius: 9px;
  color: alpha(@muted, 0.45);
  font-size: 10pt;
  font-weight: 600;
}
#custom-ws1.occupied, #custom-ws2.occupied, #custom-ws3.occupied,
#custom-ws4.occupied, #custom-ws5.occupied, #custom-ws6.occupied,
#custom-ws7.occupied, #custom-ws8.occupied, #custom-ws9.occupied {
  color: @fg;
  background: alpha(@accent, 0.09);
}
#custom-ws1.active, #custom-ws2.active, #custom-ws3.active,
#custom-ws4.active, #custom-ws5.active, #custom-ws6.active,
#custom-ws7.active, #custom-ws8.active, #custom-ws9.active {
  color: @bg;
  background: @accent;
  font-weight: 800;
  box-shadow: 0 0 12px alpha(@accent, 0.45);
}
#custom-ws1:hover, #custom-ws2:hover, #custom-ws3:hover,
#custom-ws4:hover, #custom-ws5:hover, #custom-ws6:hover,
#custom-ws7:hover, #custom-ws8:hover, #custom-ws9:hover {
  color: @fg;
  background: alpha(@accent, 0.22);
}

/* focused window, quiet context beside the workspace chips */
#window {
  margin-left: 2px;
  padding: 0 10px;
  color: @muted;
  font-size: 10pt;
}

/* centre capsule: live seconds clock + compact now playing */
#clock {
  min-height: 28px;
  margin: 6px 0;
  padding: 0 12px;
  border-radius: 11px;
  color: @fg;
  font-weight: 700;
  letter-spacing: 0.6px;
}
#clock:hover {
  background: alpha(@accent, 0.12);
}
#custom-media {
  min-height: 28px;
  margin: 6px 0 6px 4px;
  padding: 0 12px 0 14px;
  border-left: 1px solid alpha(@muted, 0.24);
  border-radius: 0 11px 11px 0;
  color: @fg;
  font-size: 10pt;
}
#custom-media.paused {
  color: @muted;
}
#custom-media:hover {
  background: alpha(@accent, 0.12);
}

/* right capsule: weather, keyboard layout, DND/night toggles, CPU/RAM, status and tray */
#custom-weather, #language, #custom-dnd, #custom-night {
  min-height: 28px;
  margin: 6px 1px;
  padding: 0 8px;
  border-radius: 11px;
  font-size: 10pt;
}
#custom-weather:hover, #language:hover, #custom-dnd:hover, #custom-night:hover {
  background: alpha(@accent, 0.13);
}
#language {
  color: @muted;
  font-weight: 600;
}
#custom-dnd.off, #custom-night.off {
  color: @muted;
}
#custom-dnd.on, #custom-night.on {
  color: @accent;
}
#custom-activity {
  min-height: 28px;
  margin: 6px 2px;
  padding: 0 10px;
  border-radius: 11px;
  font-size: 10pt;
}
#custom-activity:hover {
  background: alpha(@accent, 0.12);
}
#network, #wireplumber, #battery {
  min-height: 28px;
  margin: 6px 1px;
  padding: 0 9px;
  border-radius: 11px;
}
#network:hover, #wireplumber:hover, #battery:hover {
  background: alpha(@accent, 0.13);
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
  padding: 0 8px 0 4px;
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
  border-radius: 10px;
  padding: 6px 10px;
}
tooltip label {
  color: @fg;
}
