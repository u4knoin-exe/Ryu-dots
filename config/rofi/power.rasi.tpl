* {
  bg:      #{{bg}}e6;
  surface: #{{surface}};
  accent:  #{{accent}};
  fg:      #{{fg}};
  muted:   #{{muted}};
  background-color: transparent;
  text-color: @fg;
}
window {
  width: 300px;
  background-color: @bg;
  border: 1px;
  border-color: #{{accent}}80;
  border-radius: 0;
}
mainbox { padding: 10px; children: [ listview ]; }
listview { lines: 10; spacing: 2px; scrollbar: false; dynamic: true; fixed-height: false; }
element { padding: 10px 14px; border-radius: 0; }
element selected.normal { background-color: @accent; text-color: #{{bg}}; }
