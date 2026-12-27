/* Ryu-dots launcher theme: compact square glass panel, accent hairline, quiet rows. */
* {
  bg:      #{{bg}}d9;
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
  width: 440px;
  background-color: @bg;
  border: 1px 1px 2px 1px;
  border-color: #{{accent}}73;
  border-radius: 0;
  children: [ mainbox ];
}
mainbox {
  padding: 12px;
  spacing: 8px;
}
inputbar {
  padding: 4px 2px 8px 2px;
  background-color: transparent;
  border: 0 0 1px 0;
  border-color: #{{accent}}59;
  children: [ prompt, entry ];
  spacing: 10px;
}
prompt {
  text-color: @accent;
  font: "{{font}} 12";
  padding: 0 1px;
}
entry {
  placeholder: "search";
  placeholder-color: #{{muted}}bf;
  text-color: @fg;
  font: "{{font}} 12";
}
listview {
  lines: 7;
  spacing: 1px;
  scrollbar: false;
  fixed-height: false;
  dynamic: true;
}
element {
  padding: 6px 9px;
  spacing: 10px;
  border: 0 0 0 2px;
  border-color: transparent;
  border-radius: 0;
}
element selected.normal {
  background-color: #{{accent}}1f;
  text-color: @fg;
  border: 0 0 0 2px;
  border-color: @accent;
}
element-text {
  vertical-align: 0.5;
  font: "{{font}} 11";
}
element-text selected.normal {
  text-color: @fg;
}
element-icon {
  size: 1.3em;
}
