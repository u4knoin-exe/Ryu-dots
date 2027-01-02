/* Pills bar: unixporn-style floating liquid-glass capsules — a quiet workspace rail, a porcelain clock pill, and nested status chips. */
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
  background: transparent;
  color: @fg;
}

/* one slim ink capsule shape for every detached pill, tinted by the active wallpaper palette */
#window,
#custom-media,
#custom-weather,
#custom-activity,
#ws,
#status {
  min-height: 28px;
  margin-top: 4px;
  margin-bottom: 4px;
  border: 1px solid alpha(@accent, 0.16);
  border-radius: 999px;
  background-image: linear-gradient(160deg, alpha(@surface, 0.84), alpha(@bg, 0.90));
  box-shadow: 0 5px 14px alpha(#000000, 0.30),
              inset 0 1px 0 alpha(@accent2, 0.14);
  color: @fg;
}

/* left: minimal workspace rail — empty numerals almost vanish, occupied ones whisper, the active one is a single accent pill */
#ws {
  padding: 0 4px;
}
#custom-ws1, #custom-ws2, #custom-ws3, #custom-ws4, #custom-ws5,
#custom-ws6, #custom-ws7, #custom-ws8, #custom-ws9 {
  min-width: 18px;
  min-height: 22px;
  margin: 3px 0;
  padding: 0;
  border-radius: 999px;
  background: transparent;
  color: alpha(@muted, 0.30);
  font-size: 9pt;
  font-weight: 500;
}
#custom-ws1.occupied, #custom-ws2.occupied, #custom-ws3.occupied,
#custom-ws4.occupied, #custom-ws5.occupied, #custom-ws6.occupied,
#custom-ws7.occupied, #custom-ws8.occupied, #custom-ws9.occupied {
  background: transparent;
  color: alpha(@fg, 0.62);
  font-weight: 600;
}
#custom-ws1.active, #custom-ws2.active, #custom-ws3.active,
#custom-ws4.active, #custom-ws5.active, #custom-ws6.active,
#custom-ws7.active, #custom-ws8.active, #custom-ws9.active {
  min-width: 23px;
  min-height: 22px;
  margin: 3px 1px;
  background-image: linear-gradient(135deg, @accent, @accent2);
  color: @bg;
  font-size: 10pt;
  font-weight: 800;
  box-shadow: 0 0 10px alpha(@accent, 0.35);
}
#custom-ws1:hover, #custom-ws2:hover, #custom-ws3:hover,
#custom-ws4:hover, #custom-ws5:hover, #custom-ws6:hover,
#custom-ws7:hover, #custom-ws8:hover, #custom-ws9:hover {
  background-image: none;
  background-color: alpha(@accent, 0.16);
  color: @fg;
}

/* focused window capsule */
#window {
  margin-left: 8px;
  padding: 0 12px;
  color: alpha(@fg, 0.62);
  font-size: 10pt;
  font-weight: 500;
}
#window.empty {
  min-height: 0;
  margin: 0;
  padding: 0;
  border-color: transparent;
  background-image: none;
  box-shadow: none;
}

/* centre: inverted porcelain clock pill — time and date share the capsule */
#clockbox {
  min-height: 28px;
  margin-top: 4px;
  margin-bottom: 4px;
  padding: 0 12px;
  border: 1px solid alpha(@accent2, 0.42);
  border-radius: 999px;
  background-image: linear-gradient(135deg, @accent, @accent2);
  box-shadow: 0 5px 15px alpha(#000000, 0.32),
              0 0 16px alpha(@accent, 0.20),
              inset 0 1px 0 alpha(@accent2, 0.50);
  color: @bg;
}
#clock {
  min-height: 0;
  margin: 0;
  padding: 0;
  color: @bg;
  font-size: 12pt;
  font-weight: 700;
  letter-spacing: 0.4px;
}
#clock.date {
  margin-left: 8px;
  padding-left: 8px;
  border-left: 1px solid alpha(@bg, 0.20);
  color: alpha(@bg, 0.62);
  font-size: 9.5pt;
  font-weight: 600;
  letter-spacing: 0.30px;
}
#clock:hover {
  color: alpha(@bg, 0.70);
}

/* centre: compact now-playing capsule (hidden when nothing is playing) */
#custom-media {
  margin-left: 8px;
  padding: 0 11px;
  color: alpha(@fg, 0.88);
  font-size: 9.5pt;
}
#custom-media.paused {
  color: @muted;
}
#custom-media:hover {
  background-image: linear-gradient(160deg, alpha(@surface, 0.96), alpha(@bg, 0.96));
  border-color: alpha(@accent, 0.38);
}

/* right: weather and live telemetry capsules */
#custom-weather {
  padding: 0 11px;
  font-size: 10pt;
  font-weight: 600;
}
#custom-weather:hover {
  background-image: linear-gradient(160deg, alpha(@surface, 0.96), alpha(@bg, 0.96));
  border-color: alpha(@accent, 0.38);
}
#custom-weather.unavailable {
  min-height: 0;
  margin: 0;
  padding: 0;
  border-color: transparent;
  background-image: none;
  box-shadow: none;
}
#custom-activity {
  margin-left: 8px;
  padding: 0 10px;
  font-size: 9pt;
  font-weight: 500;
}
#custom-activity:hover {
  background-image: linear-gradient(160deg, alpha(@surface, 0.96), alpha(@bg, 0.96));
  border-color: alpha(@accent, 0.38);
}

/* right: status capsule with tiny nested micro-pills, closed by a bright battery pill */
#status {
  margin-left: 8px;
  padding: 0 4px;
}
#language, #custom-dnd, #custom-night, #network, #wireplumber, #battery {
  min-height: 22px;
  margin: 3px 1px;
  padding: 0 7px;
  border-radius: 999px;
  background-color: alpha(@fg, 0.06);
  color: alpha(@fg, 0.84);
  font-size: 9.5pt;
  font-weight: 600;
}
#language {
  min-width: 34px;
  padding: 0 8px 0 6px;
  color: alpha(@fg, 0.64);
}
#custom-dnd.off, #custom-night.off {
  color: @muted;
}
#custom-dnd.on, #custom-night.on {
  color: @accent;
  background-color: alpha(@accent, 0.14);
}
#language:hover, #custom-dnd:hover, #custom-night:hover,
#network:hover, #wireplumber:hover {
  background-color: alpha(@accent, 0.20);
  color: @fg;
}
#wireplumber.muted, #network.disconnected {
  color: @muted;
}
#battery {
  padding: 0 9px 0 8px;
  background-image: linear-gradient(135deg, @accent, @accent2);
  color: @bg;
  font-weight: 800;
}
#battery:hover {
  background-image: none;
  background-color: @accent2;
  color: @bg;
}
#battery.charging, #battery.plugged {
  background-image: linear-gradient(135deg, @accent, @accent2);
  color: @bg;
}
#battery.warning:not(.charging) {
  background-image: none;
  background-color: @yellow;
  color: @bg;
}
#battery.critical:not(.charging) {
  background-image: none;
  background-color: @red;
  color: @bg;
}
#tray {
  margin: 0 2px;
  padding: 0;
  background: transparent;
}
#tray > .passive {
  -gtk-icon-effect: dim;
}
#tray > .needs-attention {
  -gtk-icon-effect: highlight;
}

tooltip {
  background: alpha(@surface, 0.98);
  border: 1px solid alpha(@accent, 0.55);
  border-radius: 12px;
  padding: 6px 10px;
}
tooltip label {
  color: @fg;
}
