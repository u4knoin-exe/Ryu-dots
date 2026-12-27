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

/* old flat bar, polished: full-width glass strip with a soft accent hairline */
window#waybar {
  background: linear-gradient(to bottom, alpha(@bg, 0.86), alpha(@bg, 0.68));
  border-bottom: 1px solid alpha(@accent, 0.55);
  box-shadow: 0 2px 10px alpha(#000000, 0.22);
  color: @fg;
}

/* workspace numbers 1-9: accent underline on focus, quiet on empty */
#custom-ws1, #custom-ws2, #custom-ws3, #custom-ws4, #custom-ws5,
#custom-ws6, #custom-ws7, #custom-ws8, #custom-ws9 {
  min-width: 22px;
  padding: 0 10px;
  color: alpha(@muted, 0.42);
  border-bottom: 2px solid transparent;
}
#custom-ws1.occupied, #custom-ws2.occupied, #custom-ws3.occupied,
#custom-ws4.occupied, #custom-ws5.occupied, #custom-ws6.occupied,
#custom-ws7.occupied, #custom-ws8.occupied, #custom-ws9.occupied {
  color: @muted;
}
#custom-ws1.active, #custom-ws2.active, #custom-ws3.active,
#custom-ws4.active, #custom-ws5.active, #custom-ws6.active,
#custom-ws7.active, #custom-ws8.active, #custom-ws9.active {
  color: @fg;
  font-weight: 700;
  background: alpha(@accent, 0.09);
  border-bottom: 2px solid @accent;
}
#custom-ws1:hover, #custom-ws2:hover, #custom-ws3:hover,
#custom-ws4:hover, #custom-ws5:hover, #custom-ws6:hover,
#custom-ws7:hover, #custom-ws8:hover, #custom-ws9:hover {
  color: @fg;
  background: alpha(@accent, 0.18);
}

/* now playing: bold title, artist, thin progress bar, time; hidden when stopped */
#custom-media {
  margin-left: 14px;
  padding: 0 10px;
  color: @fg;
}
#custom-media.paused {
  color: @muted;
}
#custom-media:hover {
  background: alpha(@accent, 0.10);
}

/* centre: clock, date on click, control centre on right click */
#clock {
  color: @fg;
  font-weight: 600;
  letter-spacing: 0.6px;
  padding: 0 14px;
}
#clock:hover {
  background: alpha(@accent, 0.10);
}

/* right side: quiet text indicators, hairline hover tint */
#network, #wireplumber, #battery, #tray {
  padding: 0 10px;
}
#network:hover, #wireplumber:hover, #battery:hover {
  background: alpha(@accent, 0.12);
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
  padding: 0 8px 0 6px;
}
#tray > .passive {
  -gtk-icon-effect: dim;
}
#tray > .needs-attention {
  -gtk-icon-effect: highlight;
}

tooltip {
  background: @surface;
  border: 1px solid alpha(@accent, 0.55);
  border-radius: 0;
  padding: 4px 8px;
}
tooltip label {
  color: @fg;
}
