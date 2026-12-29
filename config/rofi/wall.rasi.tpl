/* Minimal wallpaper gallery: floating panel, clean card grid, thin accent selection.
   Colors come from theme/palette.env; ryu-wall sizes the panel and cards for the monitor. */
* {
  bg:      #{{bg}}f7;
  surface: #{{surface}}f2;
  overlay: #{{overlay}};
  accent:  #{{accent}};
  accent2: #{{accent2}};
  fg:      #{{fg}};
  muted:   #{{muted}};
  background-color: transparent;
  text-color: @fg;
  font: "{{font}} 11";
}
window {
  location: center;
  anchor: center;
  width: 1520px;
  background-color: transparent;
  border: 0;
  padding: 0;
}
mainbox {
  background-color: @bg;
  border: 1px;
  border-color: #{{fg}}1f;
  border-radius: 18px;
  padding: 20px 24px 18px 24px;
  spacing: 12px;
  children: [ inputbar, message, listview ];
}
inputbar {
  padding: 6px 2px 10px 2px;
  background-color: transparent;
  border: 0 0 1px 0;
  border-color: #{{fg}}26;
  children: [ prompt, entry ];
  spacing: 10px;
}
prompt { padding: 0; text-color: @accent; font: "{{font}} 12"; }
entry {
  placeholder: "search";
  placeholder-color: @muted;
  text-color: @fg;
  font: "{{font}} 12";
}
message { padding: 0 2px; border: 0; }
textbox { text-color: @muted; font: "{{font}} 9"; }
listview {
  columns: 5;
  lines: 3;
  fixed-columns: true;
  spacing: 14px;
  scrollbar: false;
}
element {
  orientation: vertical;
  padding: 8px 8px 6px 8px;
  spacing: 7px;
  border: 1px;
  border-color: transparent;
  border-radius: 12px;
  background-color: transparent;
}
element selected.normal {
  background-color: #{{fg}}0d;
  border-color: #{{accent}}cc;
}
element-icon { size: 248px; horizontal-align: 0.5; }
element-text {
  horizontal-align: 0.5;
  text-color: #{{fg}}99;
  font: "{{font}} 9";
}
element selected.normal element-text { text-color: @fg; }
