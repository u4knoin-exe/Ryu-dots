/* Ryu-dots GTK3: flat monochrome glass, one palette drives everything */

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

/* Adwaita named colors, remapped to the palette */
@define-color theme_bg_color #{{bg}};
@define-color theme_fg_color #{{fg}};
@define-color theme_base_color #{{bg}};
@define-color theme_text_color #{{fg}};
@define-color theme_selected_bg_color #{{accent}};
@define-color theme_selected_fg_color #{{bg}};
@define-color insensitive_bg_color #{{surface}};
@define-color insensitive_fg_color #{{muted}};
@define-color borders #{{overlay}};
@define-color theme_unfocused_bg_color #{{bg}};
@define-color theme_unfocused_base_color #{{bg}};
@define-color theme_unfocused_fg_color #{{muted}};
@define-color theme_unfocused_text_color #{{muted}};
@define-color theme_unfocused_selected_bg_color #{{accent_dim}};
@define-color theme_unfocused_selected_fg_color #{{bg}};

* {
  border-radius: 0;
  text-shadow: none;
}

window, .background {
  background-color: @ryu_bg;
  color: @ryu_fg;
}
window.csd {
  box-shadow: none;
}

/* headerbar: the same glass strip as the bar, with a hairline accent under it */
headerbar, .titlebar {
  background-image: linear-gradient(to bottom, @ryu_surface, @ryu_bg);
  background-color: @ryu_surface;
  color: @ryu_fg;
  border: none;
  border-bottom: 1px solid alpha(@ryu_accent, 0.35);
  box-shadow: none;
  min-height: 40px;
  padding: 0 6px;
}
headerbar:backdrop, .titlebar:backdrop {
  background-image: none;
  background-color: @ryu_bg;
  color: @ryu_muted;
  border-bottom-color: @ryu_overlay;
}
headerbar .title, .titlebar .title {
  font-weight: bold;
  letter-spacing: 0.5px;
}
headerbar button.titlebutton, .titlebar button.titlebutton {
  min-width: 22px;
  min-height: 22px;
  padding: 0;
  margin: 0 3px;
  background-color: transparent;
  border: 1px solid transparent;
  color: @ryu_muted;
  box-shadow: none;
}
headerbar button.titlebutton:hover, .titlebar button.titlebutton:hover {
  background-color: alpha(@ryu_accent, 0.16);
  border-color: alpha(@ryu_accent, 0.55);
  color: @ryu_fg;
}
headerbar button.titlebutton.close:hover, .titlebar button.titlebutton.close:hover {
  background-color: alpha(@ryu_red, 0.30);
  border-color: @ryu_red;
  color: @ryu_fg;
}

/* menubar and popup menus */
menubar, .menubar {
  background-color: @ryu_bg;
  color: @ryu_fg;
  border-bottom: 1px solid @ryu_overlay;
  padding: 2px 4px;
}
menubar > menuitem {
  padding: 5px 10px;
  color: @ryu_muted;
  border: none;
  border-bottom: 2px solid transparent;
}
menubar > menuitem:hover {
  color: @ryu_fg;
  background-color: alpha(@ryu_accent, 0.08);
  border-bottom-color: @ryu_accent;
}
menu, .menu, .context-menu {
  background-color: @ryu_surface;
  border: 1px solid alpha(@ryu_accent, 0.35);
  padding: 4px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.55);
}
menu menuitem {
  padding: 6px 12px;
  color: @ryu_fg;
  border: 1px solid transparent;
}
menu menuitem:hover {
  background-color: alpha(@ryu_accent, 0.14);
  border-color: alpha(@ryu_accent, 0.45);
  color: @ryu_fg;
}
menu menuitem:disabled {
  color: @ryu_muted;
}
menu separator {
  margin: 4px 6px;
  background-color: @ryu_overlay;
}

/* toolbar / action bar */
toolbar, .toolbar, .action-bar, .toolbar-container {
  background-color: @ryu_surface;
  background-image: none;
  color: @ryu_fg;
  border-bottom: 1px solid @ryu_overlay;
  padding: 4px 6px;
}
toolbar button, .toolbar button {
  background-color: transparent;
  border: 1px solid transparent;
  color: @ryu_muted;
  padding: 5px;
  min-width: 26px;
  min-height: 26px;
}
toolbar button:hover, .toolbar button:hover {
  color: @ryu_fg;
  background-color: alpha(@ryu_accent, 0.12);
  border-color: alpha(@ryu_accent, 0.4);
}
toolbar button:checked, .toolbar button:active {
  color: @ryu_fg;
  background-color: alpha(@ryu_accent, 0.18);
  border-color: alpha(@ryu_accent, 0.55);
}
toolbar separator {
  background-color: @ryu_overlay;
  margin: 4px 4px;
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
button:backdrop {
  background-color: @ryu_bg;
  color: @ryu_muted;
  border-color: @ryu_overlay;
}
button:disabled {
  background-color: @ryu_bg;
  color: @ryu_muted;
  border-color: @ryu_overlay;
}
button.flat, button.image-button, button.text-button.flat {
  background-color: transparent;
  border-color: transparent;
}
button.flat:hover, button.image-button:hover {
  background-color: alpha(@ryu_accent, 0.12);
  border-color: alpha(@ryu_accent, 0.35);
}
button.flat:checked, button.flat:active {
  background-color: alpha(@ryu_accent, 0.18);
  border-color: alpha(@ryu_accent, 0.55);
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
button.link {
  background-color: transparent;
  border-color: transparent;
  color: @ryu_accent2;
}
button.link:hover {
  color: @ryu_fg;
  background-color: transparent;
  border-color: transparent;
}

/* entries, search fields, spinbuttons */
entry, .entry, spinbutton entry, searchbar entry {
  background-color: @ryu_bg;
  background-image: none;
  color: @ryu_fg;
  border: 1px solid @ryu_overlay;
  border-radius: 0;
  box-shadow: none;
  padding: 6px 9px;
  min-height: 22px;
}
entry:focus, .entry:focus, spinbutton entry:focus {
  border-color: @ryu_accent;
  box-shadow: inset 0 0 0 1px alpha(@ryu_accent, 0.35);
}
entry:disabled, .entry:disabled {
  background-color: @ryu_surface;
  color: @ryu_muted;
  border-color: @ryu_overlay;
}
entry image, .entry image {
  color: @ryu_muted;
}
entry selection {
  background-color: @ryu_accent;
  color: @ryu_bg;
}
spinbutton button {
  padding: 2px 6px;
  min-height: 18px;
  border-color: transparent;
  background-color: transparent;
}

/* breadcrumb / path bar */
.path-bar button, .path-bar button.text-button {
  padding: 5px 10px;
  background-color: transparent;
  border: 1px solid transparent;
  color: @ryu_muted;
}
.path-bar button:hover {
  color: @ryu_fg;
  background-color: alpha(@ryu_accent, 0.10);
  border-color: alpha(@ryu_accent, 0.35);
}
.path-bar button:checked {
  color: @ryu_fg;
  background-color: alpha(@ryu_accent, 0.14);
  border-color: alpha(@ryu_accent, 0.45);
}

/* views: file lists, icon grids, trees */
.view, treeview.view, iconview.view, list, list.view, .content-view {
  background-color: @ryu_bg;
  color: @ryu_fg;
}
treeview.view:selected, iconview.view:selected, list row:selected, .view:selected, row:selected {
  background-color: alpha(@ryu_accent, 0.18);
  color: @ryu_fg;
}
treeview.view:selected:focus, iconview.view:selected:focus, .view:selected:focus {
  background-color: alpha(@ryu_accent, 0.24);
  color: @ryu_fg;
}
treeview.view:hover, iconview.view:hover {
  background-color: alpha(@ryu_accent, 0.05);
}
treeview.view header button {
  background-color: @ryu_surface;
  color: @ryu_muted;
  border: none;
  border-bottom: 1px solid @ryu_overlay;
  border-right: 1px solid alpha(@ryu_overlay, 0.6);
  padding: 6px 10px;
  font-weight: bold;
}
treeview.view header button:hover {
  color: @ryu_fg;
  background-color: alpha(@ryu_accent, 0.10);
}

/* places sidebar */
placessidebar, .sidebar, .places-sidebar, scrolledwindow.sidebar {
  background-color: @ryu_surface;
  border-right: 1px solid @ryu_overlay;
  color: @ryu_fg;
}
placessidebar list, placessidebar row, .sidebar row {
  background-color: transparent;
  color: @ryu_fg;
  border-radius: 0;
}
placessidebar row, .sidebar row {
  padding: 6px 10px;
  min-height: 26px;
}
placessidebar row:hover, .sidebar row:hover {
  background-color: alpha(@ryu_accent, 0.08);
}
placessidebar row:selected, .sidebar row:selected {
  background-color: alpha(@ryu_accent, 0.16);
  color: @ryu_fg;
  box-shadow: inset 2px 0 @ryu_accent;
}

/* panes, separators and scrollbars */
paned > separator {
  background-color: @ryu_overlay;
  background-image: none;
  min-width: 1px;
  min-height: 1px;
}
separator {
  background-color: @ryu_overlay;
  min-height: 1px;
  min-width: 1px;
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

/* notebook tabs */
notebook {
  background-color: @ryu_bg;
}
notebook header {
  background-color: @ryu_surface;
  border-bottom: 1px solid @ryu_overlay;
}
notebook tab {
  padding: 7px 14px;
  color: @ryu_muted;
  background-color: transparent;
  border: none;
  border-bottom: 2px solid transparent;
}
notebook tab:hover {
  color: @ryu_fg;
  background-color: alpha(@ryu_accent, 0.08);
}
notebook tab:checked {
  color: @ryu_fg;
  border-bottom: 2px solid @ryu_accent;
  background-color: alpha(@ryu_accent, 0.10);
}

/* statusbar */
statusbar {
  background-color: @ryu_surface;
  color: @ryu_muted;
  border-top: 1px solid @ryu_overlay;
  padding: 2px 6px;
  font-size: 0.9em;
}
statusbar frame, statusbar box {
  border: none;
  background-color: transparent;
}

/* popovers, model buttons, comboboxes */
popover, popover.background {
  background-color: @ryu_surface;
  border: 1px solid alpha(@ryu_accent, 0.35);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.55);
  padding: 4px;
}
popover modelbutton, modelbutton {
  padding: 6px 12px;
  color: @ryu_fg;
  border: 1px solid transparent;
}
popover modelbutton:hover, modelbutton:hover {
  background-color: alpha(@ryu_accent, 0.14);
  border-color: alpha(@ryu_accent, 0.45);
  color: @ryu_fg;
}
combobox button {
  padding: 5px 10px;
}
combobox arrow {
  color: @ryu_muted;
  min-width: 12px;
  min-height: 12px;
}

/* checks, radios and switches */
check, radio, checkbutton check, radiobutton radio {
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
check:checked, radio:checked {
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
  color: @ryu_muted;
  min-width: 40px;
  min-height: 20px;
}
switch:checked {
  background-color: alpha(@ryu_accent, 0.35);
  border-color: @ryu_accent;
  color: @ryu_fg;
}
switch slider {
  background-color: @ryu_fg;
  border: none;
  border-radius: 0;
  min-width: 18px;
  min-height: 18px;
}

/* progress, scales, spinners, text views */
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

/* dialogs, infobars and tooltips */
dialog, messagedialog {
  background-color: @ryu_bg;
}
.dialog-action-area button {
  min-width: 80px;
}
infobar {
  background-color: @ryu_surface;
  border: 1px solid @ryu_overlay;
  color: @ryu_fg;
}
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
