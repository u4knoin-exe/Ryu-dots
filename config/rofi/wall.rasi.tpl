* {
  bg:      #{{bg}}e6;
  surface: #{{surface}}f0;
  overlay: #{{overlay}};
  accent:  #{{accent}};
  fg:      #{{fg}};
  muted:   #{{muted}};
  background-color: transparent;
  text-color: @fg;
}
window {
  width: 1100px;
  background-color: @bg;
  border: 1px;
  border-color: #{{accent}}80;
  border-radius: 0;
}
mainbox { padding: 16px; spacing: 14px; children: [ inputbar, message, listview ]; }
inputbar {
  padding: 10px 12px;
  background-color: @surface;
  border: 1px;
  border-color: @overlay;
  border-radius: 0;
  children: [ prompt, entry ];
  spacing: 10px;
}
prompt { text-color: @accent; }
entry { placeholder: "search wallpapers"; placeholder-color: @muted; }
message { padding: 0; border: 0; }
textbox { text-color: @muted; }
listview {
  columns: 4;
  lines: 3;
  fixed-columns: true;
  spacing: 10px;
  scrollbar: false;
}
element {
  orientation: vertical;
  padding: 8px;
  spacing: 6px;
  border: 1px;
  border-color: transparent;
  border-radius: 0;
}
element selected.normal {
  background-color: @surface;
  border-color: @accent;
}
element-icon { size: 200px; horizontal-align: 0.5; }
element-text { horizontal-align: 0.5; text-color: @muted; }
element selected.normal element-text { text-color: @fg; }
