/* Floating film strip along the bottom of the screen. Colors come from theme/palette.env.
   The window itself is transparent; mainbox draws the rounded glass dock. */
* {
  bg:      #{{bg}}f5;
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
  location: south;
  anchor: south;
  width: 100%;
  background-color: transparent;
  border: 0;
  padding: 0 24px 20px 24px;
}
mainbox {
  background-color: @bg;
  border: 1px;
  border-color: #{{accent}}59;
  border-radius: 20px;
  padding: 16px 18px 14px 18px;
  spacing: 12px;
  children: [ inputbar, message, listview ];
}
inputbar {
  padding: 10px 14px;
  background-color: #{{surface}}d9;
  border: 1px;
  border-color: #{{accent}}40;
  border-radius: 14px;
  children: [ prompt, entry ];
  spacing: 10px;
}
prompt { padding: 0 2px; text-color: @accent; font: "{{font}} 12"; }
entry {
  placeholder: "search wallpapers";
  placeholder-color: @muted;
  text-color: @fg;
  font: "{{font}} 12";
}
message { padding: 0 4px; border: 0; }
textbox { text-color: @muted; font: "{{font}} 9"; }
listview {
  layout: horizontal;
  lines: 5;
  spacing: 14px;
  scrollbar: false;
  cycle: true;
  fixed-height: true;
}
element {
  orientation: vertical;
  padding: 10px 10px 8px 10px;
  spacing: 8px;
  border: 1px;
  border-color: transparent;
  border-radius: 16px;
  background-color: #{{surface}}99;
}
element selected.normal {
  background-color: #{{accent}}1a;
  border-color: @accent;
}
element-icon { size: 230px; horizontal-align: 0.5; }
element-text {
  horizontal-align: 0.5;
  text-color: #{{fg}}b3;
  font: "{{font}} 9";
}
element selected.normal element-text { text-color: @fg; }
