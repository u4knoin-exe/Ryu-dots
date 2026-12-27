/* Ryu-dots GTK4 / libadwaita: flat monochrome glass, one palette drives everything */

@define-color ryu_bg #{{bg}};
@define-color ryu_surface #{{surface}};
@define-color ryu_overlay #{{overlay}};
@define-color ryu_fg #{{fg}};
@define-color ryu_muted #{{muted}};
@define-color ryu_accent #{{accent}};
@define-color ryu_accent2 #{{accent2}};
@define-color ryu_accent_dim #{{accent_dim}};
@define-color ryu_red #{{red}};
@define-color ryu_green #{{green}};
@define-color ryu_yellow #{{yellow}};
@define-color ryu_blue #{{blue}};
@define-color ryu_cyan #{{cyan}};

/* libadwaita named colors */
@define-color accent_color #{{accent2}};
@define-color accent_bg_color #{{accent}};
@define-color accent_fg_color #{{bg}};
@define-color destructive_color #{{red}};
@define-color destructive_bg_color #{{red}};
@define-color destructive_fg_color #{{bg}};
@define-color success_color #{{green}};
@define-color success_bg_color #{{green}};
@define-color success_fg_color #{{bg}};
@define-color warning_color #{{yellow}};
@define-color warning_bg_color #{{yellow}};
@define-color warning_fg_color #{{bg}};
@define-color error_color #{{red}};
@define-color error_bg_color #{{red}};
@define-color error_fg_color #{{bg}};
@define-color window_bg_color #{{bg}};
@define-color window_fg_color #{{fg}};
@define-color view_bg_color #{{bg}};
@define-color view_fg_color #{{fg}};
@define-color headerbar_bg_color #{{surface}};
@define-color headerbar_fg_color #{{fg}};
@define-color headerbar_border_color #{{overlay}};
@define-color headerbar_backdrop_color #{{bg}};
@define-color headerbar_shade_color rgba(0, 0, 0, 0.36);
@define-color card_bg_color #{{surface}};
@define-color card_fg_color #{{fg}};
@define-color card_shade_color rgba(0, 0, 0, 0.36);
@define-color dialog_bg_color #{{surface}};
@define-color dialog_fg_color #{{fg}};
@define-color popover_bg_color #{{surface}};
@define-color popover_fg_color #{{fg}};
@define-color popover_shade_color rgba(0, 0, 0, 0.36);
@define-color sidebar_bg_color #{{surface}};
@define-color sidebar_fg_color #{{fg}};
@define-color sidebar_backdrop_color #{{bg}};
@define-color sidebar_shade_color rgba(0, 0, 0, 0.36);
@define-color thumbnail_bg_color #{{surface}};
@define-color thumbnail_fg_color #{{fg}};
@define-color shade_color rgba(0, 0, 0, 0.36);

* {
  border-radius: 0;
  text-shadow: none;
}

window, .background {
  background-color: @ryu_bg;
  color: @ryu_fg;
}

/* headerbar and window controls */
headerbar {
  background-image: linear-gradient(to bottom, @ryu_surface, @ryu_bg);
  background-color: @ryu_surface;
  color: @ryu_fg;
  border: none;
  border-bottom: 1px solid alpha(@ryu_accent, 0.35);
  box-shadow: none;
  min-height: 40px;
  padding: 0 6px;
}
headerbar:backdrop {
  background-image: none;
  background-color: @ryu_bg;
  color: @ryu_muted;
  border-bottom-color: @ryu_overlay;
}
headerbar .title {
  font-weight: bold;
  letter-spacing: 0.5px;
}
headerbar windowcontrols button,
windowcontrols button {
  min-width: 22px;
  min-height: 22px;
  padding: 0;
  margin: 0 3px;
  background-color: transparent;
  border: 1px solid transparent;
  color: @ryu_muted;
  box-shadow: none;
}
headerbar windowcontrols button:hover,
windowcontrols button:hover {
  background-color: alpha(@ryu_accent, 0.16);
  border-color: alpha(@ryu_accent, 0.55);
  color: @ryu_fg;
}
windowcontrols button.close:hover {
  background-color: alpha(@ryu_red, 0.30);
  border-color: @ryu_red;
}

/* buttons */
button {
  background-color: @ryu_surface;
  background-image: none;
  color: @ryu_fg;
  border: 1px solid @ryu_overlay;
  border-radius: 0;
  box-shadow: none;
  text-shadow: none;
  padding: 6px 12px;
  min-height: 22px;
}
button:hover {
  background-color: alpha(@ryu_accent, 0.10);
  border-color: alpha(@ryu_accent, 0.55);
  color: @ryu_fg;
}
button:active, button:checked {
  background-color: alpha(@ryu_accent, 0.20);
  border-color: @ryu_accent;
  color: @ryu_fg;
}
button:disabled {
  background-color: @ryu_bg;
  color: @ryu_muted;
  border-color: @ryu_overlay;
}
button.flat, button.image-button, button.circular {
  background-color: transparent;
  border-color: transparent;
}
button.flat:hover, button.image-button:hover, button.circular:hover {
  background-color: alpha(@ryu_accent, 0.12);
  border-color: alpha(@ryu_accent, 0.35);
}
button.suggested-action {
  background-color: @ryu_accent;
  color: @ryu_bg;
  border-color: @ryu_accent;
}
button.suggested-action:hover {
  background-color: @ryu_accent2;
  color: @ryu_bg;
  border-color: @ryu_accent2;
}
button.destructive-action {
  background-color: alpha(@ryu_red, 0.18);
  color: @ryu_fg;
  border-color: alpha(@ryu_red, 0.55);
}
button.destructive-action:hover {
  background-color: alpha(@ryu_red, 0.34);
  border-color: @ryu_red;
}
button.pill {
  border-radius: 0;
}

/* entries, search fields and spinbuttons */
entry, spinbutton, searchentry {
  background-color: @ryu_bg;
  background-image: none;
  color: @ryu_fg;
  border: 1px solid @ryu_overlay;
  border-radius: 0;
  box-shadow: none;
  padding: 6px 9px;
  min-height: 22px;
}
entry:focus-within, spinbutton:focus-within, searchentry:focus-within {
  border-color: @ryu_accent;
  box-shadow: inset 0 0 0 1px alpha(@ryu_accent, 0.35);
}
entry:disabled, spinbutton:disabled {
  background-color: @ryu_surface;
  color: @ryu_muted;
  border-color: @ryu_overlay;
}
entry selection {
  background-color: @ryu_accent;
  color: @ryu_bg;
}
entry > text > placeholder {
  color: @ryu_muted;
}
spinbutton button {
  padding: 2px 6px;
  min-height: 18px;
  border-color: transparent;
  background-color: transparent;
}

/* lists, trees, grids and sidebars */
list, listview, gridview, columnview, .view, .content-view {
  background-color: @ryu_bg;
  color: @ryu_fg;
}
listview > row, gridview > child, columnview > listview > row, row {
  background-color: transparent;
  color: @ryu_fg;
}
listview > row:hover, gridview > child:hover, columnview > listview > row:hover, row:hover {
  background-color: alpha(@ryu_accent, 0.06);
}
listview > row:selected, gridview > child:selected,
columnview > listview > row:selected, row:selected, .view:selected {
  background-color: alpha(@ryu_accent, 0.18);
  color: @ryu_fg;
}
listview > row:selected:focus, gridview > child:selected:focus,
columnview > listview > row:selected:focus {
  background-color: alpha(@ryu_accent, 0.24);
}
.sidebar, .navigation-sidebar, placessidebar {
  background-color: @ryu_surface;
  border-right: 1px solid @ryu_overlay;
  color: @ryu_fg;
}
.sidebar row, .navigation-sidebar row, placessidebar row {
  padding: 6px 10px;
  min-height: 26px;
}
.sidebar row:selected, .navigation-sidebar row:selected, placessidebar row:selected {
  background-color: alpha(@ryu_accent, 0.16);
  color: @ryu_fg;
  box-shadow: inset 2px 0 @ryu_accent;
}

/* cards, dialogs and popovers */
.card, .boxed-list {
  background-color: @ryu_surface;
  color: @ryu_fg;
  border: 1px solid @ryu_overlay;
  border-radius: 0;
  box-shadow: none;
}
dialog, messagedialog, window.dialog {
  background-color: @ryu_bg;
  color: @ryu_fg;
}
popover > contents, popover.background > contents {
  background-color: @ryu_surface;
  color: @ryu_fg;
  border: 1px solid alpha(@ryu_accent, 0.35);
  border-radius: 0;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.55);
  padding: 4px;
}
popover modelbutton, popover menuitem, modelbutton {
  padding: 6px 12px;
  color: @ryu_fg;
  border: 1px solid transparent;
  border-radius: 0;
}
popover modelbutton:hover, popover menuitem:hover, modelbutton:hover {
  background-color: alpha(@ryu_accent, 0.14);
  border-color: alpha(@ryu_accent, 0.45);
  color: @ryu_fg;
}
popover separator, separator {
  background-color: @ryu_overlay;
  min-height: 1px;
  min-width: 1px;
}
menubutton > button, dropdown > button {
  padding: 5px 10px;
}

/* panes and scrollbars */
paned > separator {
  background-color: @ryu_overlay;
  background-image: none;
  min-width: 1px;
  min-height: 1px;
}
scrollbar {
  background-color: transparent;
  border: none;
  background-image: none;
}
scrollbar trough {
  background-color: transparent;
  border: none;
}
scrollbar slider {
  background-color: alpha(@ryu_muted, 0.35);
  border: none;
  border-radius: 0;
  min-width: 6px;
  min-height: 6px;
  margin: 2px;
}
scrollbar slider:hover {
  background-color: alpha(@ryu_accent, 0.65);
}
scrollbar slider:active {
  background-color: @ryu_accent;
}

/* checks, radios and switches */
check, radio, checkbutton check {
  background-color: @ryu_bg;
  background-image: none;
  border: 1px solid @ryu_overlay;
  color: @ryu_fg;
  min-width: 16px;
  min-height: 16px;
}
check:hover, radio:hover {
  border-color: alpha(@ryu_accent, 0.65);
}
check:checked, radio:checked, checkbutton check:checked {
  background-color: @ryu_accent;
  border-color: @ryu_accent;
  color: @ryu_bg;
}
check:disabled, radio:disabled {
  background-color: @ryu_surface;
  border-color: @ryu_overlay;
  color: @ryu_muted;
}
switch {
  background-color: @ryu_surface;
  border: 1px solid @ryu_overlay;
  border-radius: 0;
  color: @ryu_muted;
  min-width: 40px;
  min-height: 20px;
}
switch:checked {
  background-color: alpha(@ryu_accent, 0.35);
  border-color: @ryu_accent;
  color: @ryu_fg;
}
switch > slider {
  background-color: @ryu_fg;
  border: none;
  border-radius: 0;
  min-width: 18px;
  min-height: 18px;
}

/* progress, levels, scales and spinners */
progressbar trough {
  background-color: @ryu_surface;
  border: 1px solid @ryu_overlay;
  min-height: 8px;
}
progressbar progress {
  background-color: @ryu_accent;
  border: none;
  min-height: 8px;
}
levelbar trough {
  background-color: @ryu_surface;
  border: 1px solid @ryu_overlay;
  padding: 0;
}
levelbar block, levelbar block.filled {
  background-color: @ryu_accent;
  border: none;
}
scale trough {
  background-color: @ryu_surface;
  border: 1px solid @ryu_overlay;
  min-height: 4px;
}
scale highlight {
  background-color: @ryu_accent;
  border: none;
}
scale slider {
  background-color: @ryu_fg;
  border: 1px solid @ryu_accent;
  border-radius: 0;
  min-width: 14px;
  min-height: 14px;
}
textview text {
  background-color: @ryu_bg;
  color: @ryu_fg;
}
textview text selection {
  background-color: @ryu_accent;
  color: @ryu_bg;
}
spinner {
  color: @ryu_accent;
}

/* tooltips and infobars */
tooltip, tooltip.background {
  background-color: @ryu_surface;
  color: @ryu_fg;
  border: 1px solid alpha(@ryu_accent, 0.55);
  border-radius: 0;
  padding: 4px 8px;
}
tooltip * {
  color: @ryu_fg;
}
infobar, .infobar {
  background-color: @ryu_surface;
  border: 1px solid @ryu_overlay;
  color: @ryu_fg;
}
