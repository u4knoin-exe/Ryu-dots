#!/usr/bin/env python3
"""Fast GTK4 wallpaper picker for ryu-wall.

Reads the wallpaper list from ryu-wall, renders a clean thumbnail grid with
search + All/Images/Videos/Favorites tabs, and prints one action line on exit:
    apply<TAB>/path/to/wallpaper
    sort<TAB>compat|name
    palette
    auto
Thumbnails are loaded lazily as cards scroll into view, and missing ones are
generated in the background by ryu-wall, so opening the picker never waits on
image decoding or cache generation.
Exit code 2 means GTK4 could not start (ryu-wall falls back to rofi).
"""
from __future__ import annotations

import hashlib
import os
import random
import re
import sys
from pathlib import Path

try:
    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    gi.require_version("Graphene", "1.0")
    gi.require_version("Gsk", "4.0")
    from gi.repository import Gdk, GLib, Graphene, Gsk, Gtk, Pango
except Exception as exc:  # pragma: no cover - fallback path
    print(f"wallpicker: GTK4 unavailable: {exc}", file=sys.stderr)
    sys.exit(2)

VIDEO_EXTS = {".mp4", ".webm", ".mkv", ".mov", ".m4v"}
STATIC_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
GIF_EXTS = {".gif"}
THUMB_W, THUMB_H = 320, 180
MAX_CONTENT_W = 1800
THUMB_POLL_INTERVAL_MS = 500
THUMB_POLL_LIMIT = 600


def parse_args(argv: list[str]) -> dict:
    opts: dict = {
        "repo": None,
        "wall_dir": None,
        "cache": None,
        "current": "",
        "fav_file": None,
        "filter": "all",
        "sort": "compat",
        "fav_only": False,
        "files": [],
    }
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--":
            opts["files"].extend(argv[i + 1 :])
            break
        if arg in ("--repo", "--wall-dir", "--cache", "--current", "--fav-file", "--filter", "--sort"):
            if i + 1 >= len(argv):
                raise SystemExit(2)
            key = arg[2:].replace("-", "_")
            opts[key] = argv[i + 1]
            i += 2
            continue
        if arg == "--fav-only":
            opts["fav_only"] = True
            i += 1
            continue
        i += 1
    return opts


def read_env(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    try:
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.strip().split("=", 1)
                data[k] = v
    except OSError:
        pass
    return data


def hex_rgb(value: str, fallback: tuple[int, int, int] = (128, 128, 128)) -> tuple[int, int, int]:
    h = (value or "").strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except (ValueError, IndexError):
        return fallback


def rgba(value: str, alpha: float) -> str:
    r, g, b = hex_rgb(value)
    return f"rgba({r}, {g}, {b}, {alpha:.2f})"


def key_of(path: str) -> str:
    k = re.sub(r"[^A-Za-z0-9._-]", "_", path)
    if len(k) > 170:
        return k[:120] + "_" + hashlib.sha1(os.fsencode(path)).hexdigest()[:10]
    if k != path.replace("/", "_"):
        return k + "_" + hashlib.sha1(os.fsencode(path)).hexdigest()[:10]
    return k


def load_texture(thumb: str) -> "Gdk.Texture | None":
    """Decode one cached thumbnail, or return None if it is missing/unreadable."""
    try:
        if os.path.getsize(thumb) <= 0:
            return None
        return Gdk.Texture.new_from_filename(thumb)
    except Exception:
        return None


def texture_window(count: int, columns: int, row_height: float, row_spacing: float,
                   top: float, page: float, overscan_rows: int = 1) -> tuple[int, int]:
    """Index slice [start, end) of cards near the visible scroll viewport.

    Cards are laid out in a uniform grid (FlowBox homogeneous rows), so the
    visible range is pure arithmetic and needs no per-card bounds queries.
    """
    if count <= 0 or columns <= 0 or page <= 0:
        return 0, 0
    if row_height <= 0:
        return 0, min(count, columns * 3)
    stride = row_height + max(0.0, row_spacing)
    margin = max(0.0, row_height) * max(0, overscan_rows)
    first_row = max(0, int((top - margin) // stride))
    last_row = max(first_row, int((top + page + margin) // stride))
    start = min(count, first_row * columns)
    end = min(count, (last_row + 1) * columns)
    if end <= start:
        end = min(count, start + columns)
    return start, end


class RoundedThumb(Gtk.Widget):
    """Lightweight image widget: rounded corners, cover crop, no cairo round-trip."""

    __gtype_name__ = "RyuWallRoundedThumb"

    def __init__(self, bg: str):
        super().__init__()
        self.texture: Gdk.Texture | None = None
        self.bg = Gdk.RGBA()
        if not self.bg.parse(bg):
            self.bg.parse("#141414")
        self.set_hexpand(True)
        self.set_size_request(THUMB_W, THUMB_H)
        self.add_css_class("thumb")

    def set_texture(self, texture: Gdk.Texture) -> None:
        self.texture = texture
        self.queue_draw()

    def do_snapshot(self, snapshot: Gtk.Snapshot) -> None:  # pragma: no cover - needs a display
        w = self.get_width()
        h = self.get_height()
        if w <= 0 or h <= 0:
            return
        rect = Graphene.Rect()
        rect.init(0, 0, w, h)
        clip = Gsk.RoundedRect()
        clip.init_from_rect(rect, 11.0)
        snapshot.push_rounded_clip(clip)
        snapshot.append_color(self.bg, rect)
        tex = self.texture
        if tex is not None:
            tw, th = tex.get_width(), tex.get_height()
            if tw > 0 and th > 0:
                # The cached composite is 16:9 art on top plus a 30px swatch strip.
                crop_h = min(th, max(1, round(tw * 9 / 16)))
                scale = max(w / tw, h / crop_h)
                dw, dh = tw * scale, th * scale
                bounds = Graphene.Rect()
                bounds.init((w - dw) / 2.0, (h - crop_h * scale) / 2.0, dw, dh)
                snapshot.append_scaled_texture(tex, Gsk.ScalingFilter.TRILINEAR, bounds)
        snapshot.pop()


class Card:
    __slots__ = ("path", "rel", "title", "category", "kind", "thumb", "current", "fav", "search",
                 "child", "box", "star", "texture", "thumb_widget")

    def __init__(self, path: str, wall_dir: str, cache: str, current: str, fav: bool):
        self.path = path
        try:
            self.rel = os.path.relpath(path, wall_dir)
        except ValueError:
            self.rel = os.path.basename(path)
        p = Path(self.rel)
        self.title = p.stem or p.name
        parts = p.parts[:-1]
        if parts and parts[0] == "wallpapers" and len(parts) > 1:
            parts = parts[1:]
        self.category = " / ".join(parts) if parts else "wallpapers"
        ext = p.suffix.lower()
        if ext in VIDEO_EXTS:
            self.kind = "video"
        elif ext in GIF_EXTS:
            self.kind = "gif"
        elif ext in STATIC_EXTS:
            self.kind = "image"
        else:
            self.kind = "image"
        self.thumb = os.path.join(cache, "thumbs-v2", key_of(path) + ".png")
        self.current = path == current
        self.fav = fav
        self.search = (self.rel + " " + self.title).casefold()
        self.child: Gtk.FlowBoxChild | None = None
        self.box: Gtk.Box | None = None
        self.star: Gtk.Label | None = None
        self.texture: Gdk.Texture | None = None
        self.thumb_widget: RoundedThumb | None = None


class WallPicker:
    def __init__(self, opts: dict, app: Gtk.Application):
        self.opts = opts
        self.app = app
        self.action: tuple[str, ...] | None = None
        self.palette = read_env(Path(opts["repo"]) / "theme" / "palette.env")
        self.bg = "#" + self.palette.get("bg", "0a0a0a")
        self.surface = "#" + self.palette.get("surface", "141414")
        self.overlay = "#" + self.palette.get("overlay", "262626")
        self.fg = "#" + self.palette.get("fg", "e8e8e8")
        self.muted = "#" + self.palette.get("muted", "7a7a7a")
        self.accent = "#" + self.palette.get("accent", "d4d4d4")
        self.font = self.palette.get("font", "JetBrainsMono Nerd Font")
        self.fav_path = Path(opts["fav_file"] or (Path(opts["cache"]) / "favorites"))
        self.favs = self._load_favs()
        wall_dir = opts["wall_dir"] or ""
        cache = opts["cache"] or ""
        current = opts.get("current", "")
        self.cards: list[Card] = [Card(path, wall_dir, cache, current, path in self.favs) for path in opts["files"]]
        self.filter = opts["filter"] if opts["filter"] in ("all", "images", "videos") else "all"
        if opts.get("fav_only"):
            self.filter = "fav"
        self.sort_mode = opts["sort"] if opts["sort"] in ("compat", "name") else "compat"
        self.query = ""
        self.selected: Card | None = None
        self.columns = 5
        self.win: Gtk.Window | None = None
        self.root: Gtk.Box | None = None
        self.subtitle: Gtk.Label | None = None
        self.search: Gtk.SearchEntry | None = None
        self.flow: Gtk.FlowBox | None = None
        self.scroller: Gtk.ScrolledWindow | None = None
        self.empty: Gtk.Label | None = None
        self.buttons: dict[str, Gtk.Button] = {}
        self.card_by_child: dict[Gtk.FlowBoxChild, Card] = {}
        self._shown_cards: list[Card] = []
        self._tex_idle_id = 0
        self._thumb_poll_id = 0
        self._thumb_poll_tries = 0
        self._thumb_poll_key: tuple | None = None

    def _load_favs(self) -> set[str]:
        try:
            return {line.strip() for line in self.fav_path.read_text(encoding="utf-8").splitlines() if line.strip()}
        except OSError:
            return set()

    def _save_favs(self) -> None:
        try:
            self.fav_path.parent.mkdir(parents=True, exist_ok=True)
            self.fav_path.write_text("\n".join(sorted(self.favs)) + ("\n" if self.favs else ""), encoding="utf-8")
        except OSError:
            pass

    # ---- model filters ----
    def kind_matches(self, card: Card) -> bool:
        if self.filter == "images":
            return card.kind in ("image", "gif")
        if self.filter == "videos":
            return card.kind == "video"
        if self.filter == "fav":
            return card.fav
        return True

    def matches(self, card: Card) -> bool:
        if not self.kind_matches(card):
            return False
        if not self.query:
            return True
        return all(token in card.search for token in self.query.casefold().split())

    def visible_cards(self) -> list[Card]:
        return [c for c in self.cards if self.matches(c)]

    def counts(self) -> dict[str, int]:
        return {
            "all": len(self.cards),
            "images": sum(1 for c in self.cards if c.kind in ("image", "gif")),
            "videos": sum(1 for c in self.cards if c.kind == "video"),
            "fav": sum(1 for c in self.cards if c.fav),
        }

    def filter_label(self, key: str) -> str:
        names = {"all": "All", "images": "Images", "videos": "Videos", "fav": "Favorites"}
        return f"{names[key]} {self.counts()[key]}"

    # ---- CSS ----
    def css(self) -> str:
        return f"""
        window {{
            background-color: {self.bg};
            color: {self.fg};
            font-family: "{self.font}";
            font-size: 13px;
        }}
        .title {{ font-size: 28px; font-weight: 700; color: {self.fg}; }}
        .subtitle {{ font-size: 11px; color: {self.muted}; }}
        entry.wall-search, searchentry.wall-search {{
            background-color: {self.surface};
            background-image: none;
            color: {self.fg};
            border: 1px solid {self.overlay};
            border-radius: 11px;
            padding: 9px 14px;
            min-height: 24px;
            font-size: 12px;
            box-shadow: none;
            outline-width: 0;
        }}
        entry.wall-search:focus-within, searchentry.wall-search:focus-within {{
            border-color: {rgba(self.accent, 0.80)};
            box-shadow: inset 0 0 0 1px {rgba(self.accent, 0.22)};
            outline-width: 0;
        }}
        entry.wall-search > text > placeholder,
        searchentry.wall-search > text > placeholder {{ color: {self.muted}; }}
        searchentry.wall-search image {{ color: {self.muted}; }}
        .pills {{
            background-color: {self.surface};
            border: 1px solid {self.overlay};
            border-radius: 11px;
            padding: 3px;
        }}
        button.pill {{
            background-color: transparent;
            background-image: none;
            border-width: 0;
            border-style: solid;
            border-color: transparent;
            box-shadow: none;
            padding: 7px 13px;
            border-radius: 8px;
            color: {self.muted};
            font-size: 11px;
            font-weight: 600;
            min-height: 0;
            outline-width: 0;
        }}
        button.pill:hover {{ color: {self.fg}; background-color: {rgba(self.fg, 0.07)}; border-color: transparent; }}
        button.pill.active {{ background-color: {self.accent}; color: {self.bg}; border-color: transparent; }}
        button.pill.active:hover {{ background-color: {self.accent}; color: {self.bg}; border-color: transparent; }}
        scrolledwindow, viewport, flowbox {{ background-color: transparent; border-width: 0; }}
        flowboxchild {{
            padding: 0;
            background-color: transparent;
            border-width: 0;
            outline-width: 0;
        }}
        .card {{
            padding: 9px;
            border-radius: 14px;
            border: 1px solid transparent;
            background-color: transparent;
        }}
        .card:hover {{ background-color: {rgba(self.fg, 0.04)}; }}
        .card.active {{
            background-color: {rgba(self.fg, 0.07)};
            border-color: {rgba(self.accent, 0.85)};
        }}
        .name {{ color: {self.fg}; font-size: 12px; font-weight: 600; }}
        .cat {{ color: {self.muted}; font-size: 10px; }}
        .badge {{
            background-color: {rgba(self.bg, 0.82)};
            color: {self.fg};
            border-radius: 6px;
            padding: 3px 7px;
            font-size: 9px;
            font-weight: 700;
        }}
        .badge-current {{ background-color: {self.accent}; color: {self.bg}; }}
        .star {{ color: {self.accent}; font-size: 12px; }}
        .footer {{ color: {self.muted}; font-size: 10px; }}
        .empty {{ color: {self.muted}; font-size: 14px; }}
        scrollbar {{ background-color: transparent; border-width: 0; }}
        scrollbar slider {{
            background-color: {rgba(self.fg, 0.16)};
            border-radius: 3px;
            min-width: 6px;
            min-height: 28px;
        }}
        """

    # ---- widget building ----
    def build(self) -> Gtk.Window:
        win = Gtk.Window()
        win.set_title("Wallpapers")
        win.set_decorated(False)
        win.set_default_size(1240, 780)
        win.add_css_class("wallpicker")
        provider = Gtk.CssProvider()
        provider.load_from_data(self.css().encode("utf-8"))
        display = Gdk.Display.get_default()
        if display is not None:
            # Above the user gtk.css priority so the picker keeps its own look on every theme.
            priority = int(Gtk.STYLE_PROVIDER_PRIORITY_USER) + 10
            Gtk.StyleContext.add_provider_for_display(display, provider, priority)
        self.win = win

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        root.set_margin_top(28)
        root.set_margin_bottom(18)
        root.set_margin_start(34)
        root.set_margin_end(34)
        self.root = root
        win.set_child(root)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        title_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        title_wrap.set_valign(Gtk.Align.CENTER)
        title = Gtk.Label(label="Wallpapers")
        title.set_halign(Gtk.Align.START)
        title.add_css_class("title")
        self.subtitle = Gtk.Label(label="")
        self.subtitle.set_halign(Gtk.Align.START)
        self.subtitle.add_css_class("subtitle")
        title_wrap.append(title)
        title_wrap.append(self.subtitle)
        header.append(title_wrap)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        header.append(spacer)

        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text("Search name or folder...")
        self.search.set_size_request(320, -1)
        self.search.set_valign(Gtk.Align.CENTER)
        self.search.add_css_class("wall-search")
        self.search.connect("search-changed", self._on_search_changed)
        header.append(self.search)

        pills = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        pills.set_valign(Gtk.Align.CENTER)
        pills.add_css_class("pills")
        for key in ("all", "images", "videos", "fav"):
            btn = Gtk.Button()
            btn.add_css_class("pill")
            btn.connect("clicked", self._on_filter_clicked, key)
            pills.append(btn)
            self.buttons[key] = btn
        header.append(pills)
        root.append(header)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_vexpand(True)
        scroller.set_hexpand(True)
        self.scroller = scroller
        vadj = scroller.get_vadjustment()
        vadj.connect("value-changed", self._on_scroll_changed)
        vadj.connect("changed", self._on_scroll_changed)
        self.flow = Gtk.FlowBox()
        self.flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.flow.set_homogeneous(True)
        self.flow.set_can_focus(False)
        self.flow.set_valign(Gtk.Align.START)
        self.flow.set_halign(Gtk.Align.FILL)
        self.flow.set_min_children_per_line(3)
        self.flow.set_max_children_per_line(5)
        self.flow.set_column_spacing(16)
        self.flow.set_row_spacing(16)
        scroller.set_child(self.flow)

        overlay = Gtk.Overlay()
        overlay.set_vexpand(True)
        overlay.set_hexpand(True)
        overlay.set_child(scroller)
        self.empty = Gtk.Label(label="No wallpapers match")
        self.empty.add_css_class("empty")
        self.empty.set_halign(Gtk.Align.CENTER)
        self.empty.set_valign(Gtk.Align.CENTER)
        self.empty.set_can_target(False)
        self.empty.set_visible(False)
        overlay.add_overlay(self.empty)
        root.append(overlay)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        hint = Gtk.Label(
            label="enter apply  ·  esc close  ·  right-click star  ·  alt+v filter  ·  alt+r random  ·  "
                  "alt+s sort  ·  alt+c palette  ·  alt+t slideshow"
        )
        hint.set_halign(Gtk.Align.START)
        hint.add_css_class("footer")
        footer.append(hint)
        root.append(footer)

        for card in self.cards:
            self._add_card(card)
        self.flow.set_filter_func(self._filter_func)
        self._shown_cards = self.visible_cards()
        # Warm only the first screenful; the rest load lazily as they scroll in.
        for card in self._shown_cards[:9]:
            self._ensure_texture(card)

        key = Gtk.EventControllerKey()
        key.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        key.connect("key-pressed", self._on_key)
        win.add_controller(key)

        win.connect("map", self._on_map)
        win.connect("close-request", self._on_close_request)
        return win

    def _add_card(self, card: Card) -> None:
        child = Gtk.FlowBoxChild()
        child.set_can_focus(False)
        child.set_hexpand(True)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        box.add_css_class("card")
        box.set_hexpand(True)

        overlay = Gtk.Overlay()
        overlay.set_hexpand(True)
        thumb = RoundedThumb(self.bg)
        overlay.set_child(thumb)

        badges = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        badges.set_halign(Gtk.Align.START)
        badges.set_valign(Gtk.Align.START)
        badges.set_margin_top(8)
        badges.set_margin_start(8)
        badges.set_can_target(False)
        if card.kind == "video":
            b = Gtk.Label(label="▶ VIDEO")
            b.add_css_class("badge")
            badges.append(b)
        elif card.kind == "gif":
            b = Gtk.Label(label="GIF")
            b.add_css_class("badge")
            badges.append(b)
        if card.current:
            b = Gtk.Label(label="CURRENT")
            b.add_css_class("badge")
            b.add_css_class("badge-current")
            badges.append(b)
        overlay.add_overlay(badges)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        name = Gtk.Label(label=card.title)
        name.set_xalign(0.0)
        name.set_halign(Gtk.Align.START)
        name.set_hexpand(True)
        name.set_ellipsize(Pango.EllipsizeMode.END)
        name.add_css_class("name")
        star = Gtk.Label(label="★" if card.fav else "")
        star.set_valign(Gtk.Align.CENTER)
        star.add_css_class("star")
        row.append(name)
        row.append(star)

        cat = Gtk.Label(label=card.category)
        cat.set_xalign(0.0)
        cat.set_halign(Gtk.Align.START)
        cat.set_ellipsize(Pango.EllipsizeMode.END)
        cat.add_css_class("cat")

        box.append(overlay)
        box.append(row)
        box.append(cat)
        child.set_child(box)
        self.flow.append(child)

        card.child = child
        card.box = box
        card.star = star
        card.thumb_widget = thumb
        self.card_by_child[child] = card
        if card.texture is not None:
            thumb.set_texture(card.texture)

        click = Gtk.GestureClick()
        click.set_button(0)
        click.connect("pressed", self._on_card_pressed, card)
        box.add_controller(click)

    # ---- UI updates ----
    def _on_map(self, *_args) -> None:
        GLib.idle_add(self._after_map)

    def _on_close_request(self, *_args) -> bool:
        self.app.quit()
        return False

    def _after_map(self) -> bool:
        self._update_layout()
        if self.selected is None:
            current = next((c for c in self.cards if c.current), None)
            if current is not None and self.matches(current):
                self.selected = current
        self._refresh_ui()
        self.search.grab_focus()
        if self.selected is not None:
            self.select_card(self.selected, scroll=True, align="start")
        self._schedule_visible_textures()
        return False

    def _update_layout(self) -> None:
        width = (self.win.get_width() if self.win is not None else 0) or 1920
        if width >= 1830:
            cols = 5
        elif width >= 1480:
            cols = 4
        elif width >= 1114:
            cols = 3
        else:
            cols = 2
        self.columns = cols
        self.flow.set_min_children_per_line(cols)
        self.flow.set_max_children_per_line(cols)
        side = max(34, (width - MAX_CONTENT_W) // 2)
        self.root.set_margin_start(side)
        self.root.set_margin_end(side)

    # ---- lazy thumbnail loading ----
    def _ensure_texture(self, card: Card) -> bool:
        if card.texture is not None:
            return True
        tex = load_texture(card.thumb)
        if tex is None:
            return False
        card.texture = tex
        if card.thumb_widget is not None:
            card.thumb_widget.set_texture(tex)
        return True

    def _on_scroll_changed(self, _adj) -> None:
        self._schedule_visible_textures()

    def _schedule_visible_textures(self) -> None:
        if self._tex_idle_id:
            return
        self._tex_idle_id = GLib.idle_add(self._idle_visible_textures)

    def _idle_visible_textures(self) -> bool:
        self._tex_idle_id = 0
        self._update_visible_textures()
        return False

    def _update_visible_textures(self) -> None:
        if self.scroller is None or self.flow is None:
            return
        shown = self._shown_cards or self.visible_cards()
        if not shown:
            return
        adj = self.scroller.get_vadjustment()
        top = adj.get_value()
        page = adj.get_page_size()
        cell_h = 0
        for card in shown:
            if card.child is not None:
                cell_h = card.child.get_height()
                if cell_h > 0:
                    break
        start, end = texture_window(
            len(shown), self.columns, cell_h, self.flow.get_row_spacing(), top, page
        )
        targets = shown[start:end] if end > start else shown[: max(9, self.columns * 2)]
        key = (self.filter, self.query, start, end, len(shown), tuple(c.path for c in targets))
        if key != self._thumb_poll_key:
            # New viewport/filter: give its missing thumbnails a fresh poll budget.
            self._thumb_poll_key = key
            self._thumb_poll_tries = 0
            if self._thumb_poll_id:
                GLib.source_remove(self._thumb_poll_id)
                self._thumb_poll_id = 0
        missing = 0
        for card in targets:
            if not self._ensure_texture(card):
                missing += 1
        if missing:
            self._schedule_thumb_poll()
        else:
            self._thumb_poll_tries = 0
            if self._thumb_poll_id:
                GLib.source_remove(self._thumb_poll_id)
                self._thumb_poll_id = 0

    def _schedule_thumb_poll(self) -> None:
        if self._thumb_poll_id or self._thumb_poll_tries >= THUMB_POLL_LIMIT:
            return
        self._thumb_poll_tries += 1
        self._thumb_poll_id = GLib.timeout_add(THUMB_POLL_INTERVAL_MS, self._poll_missing_thumbs)

    def _poll_missing_thumbs(self) -> bool:
        self._thumb_poll_id = 0
        self._update_visible_textures()
        return False

    def _refresh_ui(self) -> None:
        for key, btn in self.buttons.items():
            btn.set_label(self.filter_label(key))
            if key == self.filter:
                btn.add_css_class("active")
            else:
                btn.remove_css_class("active")
        visible = self.visible_cards()
        self._shown_cards = visible
        total = len(self.cards)
        sort_label = "compat order" if self.sort_mode == "compat" else "name order"
        if self.subtitle is not None:
            if self.query or self.filter != "all":
                self.subtitle.set_label(f"{len(visible)} of {total} wallpapers · {sort_label}")
            else:
                self.subtitle.set_label(f"{total} wallpapers · {sort_label}")
        if self.flow is not None:
            self.flow.invalidate_filter()
        if self.empty is not None:
            if visible:
                empty_msg = ""
            elif self.query:
                empty_msg = f'No wallpapers match "{self.query}"'
            elif self.filter == "videos":
                empty_msg = "No video wallpapers found"
            elif self.filter == "fav":
                empty_msg = "No starred wallpapers yet — right-click a card to star it"
            elif self.filter == "images":
                empty_msg = "No static image wallpapers found"
            else:
                empty_msg = "No wallpapers found"
            self.empty.set_label(empty_msg)
            self.empty.set_visible(len(visible) == 0)
        if self.selected not in visible:
            if visible:
                self.select_card(visible[0], scroll=False)
            else:
                self.selected = None
                for c in self.cards:
                    if c.box is not None:
                        c.box.remove_css_class("active")
        self._schedule_visible_textures()

    def _filter_func(self, child: Gtk.FlowBoxChild) -> bool:
        card = self.card_by_child.get(child)
        return bool(card and self.matches(card))

    def select_card(self, card: Card | None, scroll: bool = False, align: str | None = None) -> None:
        if self.selected is not None and self.selected.box is not None:
            self.selected.box.remove_css_class("active")
        self.selected = card
        if card is None or card.box is None:
            return
        card.box.add_css_class("active")
        if scroll and self.flow is not None and card.child is not None:
            GLib.idle_add(self._scroll_to, card.child, align, 0)

    def _scroll_to(self, child: Gtk.FlowBoxChild, align: str | None = None, tries: int = 0) -> bool:
        try:
            if child.get_height() <= 0:
                raise RuntimeError("not allocated")
            ok, rect = child.compute_bounds(self.flow)
            if not ok:
                raise RuntimeError("no bounds")
            adj = self.scroller.get_vadjustment()
            page = adj.get_page_size()
            upper = max(page, adj.get_upper())
            y, h = rect.get_y(), rect.get_height()
            cur = adj.get_value()
            visible = y >= cur + 8 and y + h <= cur + page - 8
            target = cur
            if align == "start" and not visible:
                # Jump to the selected row cleanly at the top instead of leaving clipped rows above.
                target = y
            elif y < cur + 8:
                target = y - 12
            elif y + h > cur + page - 8:
                target = y + h - page + 12
            target = max(0.0, min(upper - page, target))
            if abs(target - cur) > 0.5:
                adj.set_value(target)
            return False
        except Exception:
            if tries < 20:
                GLib.timeout_add(40, self._scroll_to, child, align, tries + 1)
            return False

    def _on_filter_clicked(self, _btn: Gtk.Button, key: str) -> None:
        self.filter = key
        self._refresh_ui()
        if self.search is not None:
            self.search.grab_focus()
        if self.selected is not None:
            self.select_card(self.selected, scroll=True)

    def _on_search_changed(self, entry: Gtk.SearchEntry) -> None:
        self.query = entry.get_text().strip()
        self._refresh_ui()
        if self.selected is not None:
            self.select_card(self.selected, scroll=True)

    def _move_selection(self, dx: int, dy: int) -> None:
        visible = self.visible_cards()
        if not visible:
            return
        if self.selected not in visible:
            self.select_card(visible[0], scroll=True)
            return
        idx = visible.index(self.selected)
        step = dx + dy * self.columns
        nidx = max(0, min(len(visible) - 1, idx + step))
        if nidx != idx:
            self.select_card(visible[nidx], scroll=True)

    def apply_card(self, card: Card | None) -> None:
        if card is None:
            return
        self.action = ("apply", card.path)
        self.app.quit()

    def apply_selected(self) -> None:
        if self.selected is not None and self.matches(self.selected):
            self.apply_card(self.selected)
        else:
            visible = self.visible_cards()
            if visible:
                self.apply_card(visible[0])

    def _toggle_fav(self, card: Card | None) -> None:
        if card is None:
            return
        if card.path in self.favs:
            self.favs.remove(card.path)
            card.fav = False
        else:
            self.favs.add(card.path)
            card.fav = True
        self._save_favs()
        if card.star is not None:
            card.star.set_label("★" if card.fav else "")
        self._refresh_ui()

    def _on_card_pressed(self, gesture, _n_press, _x, _y, card: Card) -> None:
        button = gesture.get_current_button()
        if button == Gdk.BUTTON_PRIMARY:
            self.select_card(card, scroll=False)
            self.apply_card(card)
        elif button == Gdk.BUTTON_SECONDARY:
            self.select_card(card, scroll=False)
            self._toggle_fav(card)

    def _cycle_filter(self) -> None:
        order = ["all", "images", "videos"]
        idx = order.index(self.filter) if self.filter in order else -1
        self.filter = order[(idx + 1) % len(order)]
        self._refresh_ui()
        if self.search is not None:
            self.search.grab_focus()
        if self.selected is not None:
            self.select_card(self.selected, scroll=True)

    def _on_key(self, _controller, keyval, _keycode, state) -> bool:
        alt = bool(state & Gdk.ModifierType.ALT_MASK)
        if alt:
            name = Gdk.keyval_name(keyval) or ""
            low = name.lower()
            if low in ("r", "s", "f", "a", "v", "c", "t"):
                if low == "r":
                    visible = self.visible_cards()
                    if visible:
                        pool = [c for c in visible if not c.current] or visible
                        self.apply_card(random.choice(pool))
                elif low == "s":
                    self.action = ("sort", "name" if self.sort_mode == "compat" else "compat")
                    self.app.quit()
                elif low == "f":
                    self._toggle_fav(self.selected)
                elif low == "a":
                    self.filter = "all" if self.filter == "fav" else "fav"
                    self._refresh_ui()
                    if self.search is not None:
                        self.search.grab_focus()
                    if self.selected is not None:
                        self.select_card(self.selected, scroll=True)
                elif low == "v":
                    self._cycle_filter()
                elif low == "c":
                    self.action = ("palette",)
                    self.app.quit()
                elif low == "t":
                    self.action = ("auto",)
                    self.app.quit()
                return True
        if keyval == Gdk.KEY_Escape:
            if self.query:
                self.search.set_text("")
                return True
            self.app.quit()
            return True
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.apply_selected()
            return True
        if keyval in (Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Up, Gdk.KEY_Down):
            if self.search.has_focus() and keyval in (Gdk.KEY_Left, Gdk.KEY_Right):
                return False
            if keyval == Gdk.KEY_Left:
                self._move_selection(-1, 0)
            elif keyval == Gdk.KEY_Right:
                self._move_selection(1, 0)
            elif keyval == Gdk.KEY_Up:
                self._move_selection(0, -1)
            else:
                self._move_selection(0, 1)
            return True
        return False


class PickerApp:
    """Minimal app handle for WallPicker; plain Gtk.Window avoids Gtk.Application startup cost."""

    def __init__(self) -> None:
        self.loop = GLib.MainLoop()

    def quit(self) -> None:
        if self.loop.is_running():
            self.loop.quit()


def main() -> int:
    opts = parse_args(sys.argv[1:])
    if not opts["repo"] or not opts["wall_dir"] or not opts["cache"]:
        print("wallpicker: missing required arguments", file=sys.stderr)
        return 2
    # Wayland app_id/class used by Hyprland's floating rule.
    GLib.set_prgname("ryu.wall")
    try:
        if not Gtk.init_check():
            print("wallpicker: GTK4 display unavailable", file=sys.stderr)
            return 2
    except Exception as exc:  # pragma: no cover - fallback path
        print(f"wallpicker: GTK4 unavailable: {exc}", file=sys.stderr)
        return 2
    app = PickerApp()
    picker = WallPicker(opts, app)
    win = picker.build()
    win.present()
    app.loop.run()
    if picker.action:
        print("\t".join(picker.action))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:  # pragma: no cover - fallback path
        print(f"wallpicker: failed: {exc}", file=sys.stderr)
        raise SystemExit(2)
