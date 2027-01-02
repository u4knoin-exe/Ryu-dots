#!/usr/bin/env python3
"""Model-level tests for the GTK4 wallpaper picker (no display required)."""
from __future__ import annotations

import importlib.util
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "config" / "ryu-tui" / "wallpicker.py"

spec = importlib.util.spec_from_file_location("wallpicker", MODULE)
wp = importlib.util.module_from_spec(spec)
sys.modules["wallpicker"] = wp
try:
    spec.loader.exec_module(wp)
except SystemExit as exc:  # GTK4 unavailable: skip the whole module cleanly
    raise unittest.SkipTest(f"wallpicker GTK4 unavailable: {exc}")


def tiny_png() -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00\x00"))
            + chunk(b"IEND", b""))


class FakeThumb:
    def __init__(self) -> None:
        self.texture = None

    def set_texture(self, texture) -> None:
        self.texture = texture


class FakeChild:
    def __init__(self, height: int = 244) -> None:
        self.height = height

    def get_height(self) -> int:
        return self.height


class FakeAdj:
    def __init__(self) -> None:
        self.value = 0.0
        self.page = 630.0

    def get_value(self) -> float:
        return self.value

    def get_page_size(self) -> float:
        return self.page


class FakeScroller:
    def __init__(self, adj: FakeAdj) -> None:
        self.adj = adj

    def get_vadjustment(self) -> FakeAdj:
        return self.adj


class FakeFlow:
    def get_row_spacing(self) -> int:
        return 16


class FakeApp:
    def __init__(self) -> None:
        self.quit_count = 0

    def quit(self) -> None:
        self.quit_count += 1


class WallPickerModelTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.home = self.tmp_path / "walls"
        self.cache = self.tmp_path / "cache"
        self.favs = self.cache / "favorites"
        self.home.mkdir()
        self.cache.mkdir()
        self.files = [
            str(self.home / "alpha.jpg"),
            str(self.home / "beta.png"),
            str(self.home / "wallpapers" / "honkai" / "foo.1920x1080.mp4"),
            str(self.home / "wallpapers" / "abstract" / "anim.webm"),
            str(self.home / "wallpapers" / "cool.gif"),
        ]
        self.current = self.files[2]
        self.app = FakeApp()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def picker(self, **overrides):
        opts = {
            "repo": str(ROOT),
            "wall_dir": str(self.home),
            "cache": str(self.cache),
            "current": self.current,
            "fav_file": str(self.favs),
            "filter": "all",
            "sort": "compat",
            "fav_only": False,
            "files": list(self.files),
        }
        opts.update(overrides)
        return wp.WallPicker(opts, self.app)

    def test_window_is_floating_not_fullscreen(self) -> None:
        src = MODULE.read_text(encoding="utf-8")
        self.assertNotIn(".fullscreen()", src)
        self.assertIn("set_default_size(1240, 780)", src)
        self.assertIn('GLib.set_prgname("ryu.wall")', src)
        self.assertIn("Gtk.Window()", src)
        self.assertNotIn("Gtk.Application(", src)
        rules = (ROOT / "config" / "hypr" / "rules.lua").read_text(encoding="utf-8")
        self.assertIn('name = "ryu-wall"', rules)
        self.assertIn(r'class = "^ryu\\.wall$"', rules)
        self.assertIn('size = "1240 780"', rules)

    def test_texture_window_covers_viewport_and_overscan(self) -> None:
        start, end = wp.texture_window(27, 3, 250, 16, 0, 650)
        self.assertEqual(start, 0)
        self.assertGreaterEqual(end, 9)
        self.assertLess(end, 27)
        middle_start, middle_end = wp.texture_window(27, 3, 250, 16, 6 * 266, 650)
        self.assertGreater(middle_start, 9)
        self.assertGreater(middle_end, middle_start)
        self.assertLessEqual(middle_end, 27)
        self.assertEqual(wp.texture_window(0, 3, 250, 16, 0, 650), (0, 0))
        self.assertEqual(wp.texture_window(10, 3, 250, 16, 0, 650), (0, 10))
        self.assertEqual(wp.texture_window(20, 3, 0, 16, 0, 650), (0, 9))

    def test_texture_loading_uses_gdk_and_handles_missing(self) -> None:
        self.assertIsNone(wp.load_texture(str(self.tmp_path / "missing.png")))
        thumb = self.tmp_path / "one.png"
        thumb.write_bytes(tiny_png())
        tex = wp.load_texture(str(thumb))
        self.assertIsNotNone(tex)
        self.assertEqual((tex.get_width(), tex.get_height()), (1, 1))
        p = self.picker()
        self.assertFalse(p._ensure_texture(p.cards[0]))
        self.assertIsNone(p.cards[0].texture)

        card = p.cards[0]
        Path(card.thumb).parent.mkdir(parents=True, exist_ok=True)
        Path(card.thumb).write_bytes(tiny_png())
        card.thumb_widget = FakeThumb()
        self.assertTrue(p._ensure_texture(card))
        self.assertIsNotNone(card.texture)
        self.assertIs(card.thumb_widget.texture, card.texture)
        self.assertTrue(p._ensure_texture(card))  # cached, no second decode

    def test_texture_poll_reschedules_and_resets_on_view_change(self) -> None:
        p = self.picker()
        p.columns = 3
        for card in p.cards:
            card.child = FakeChild(244)  # type: ignore[assignment]
        adj = FakeAdj()
        p.scroller = FakeScroller(adj)  # type: ignore[assignment]
        p.flow = FakeFlow()  # type: ignore[assignment]
        p._shown_cards = list(p.cards)
        next_id = 0

        def add_timeout(_ms, _cb):
            nonlocal next_id
            next_id += 1
            return next_id

        with mock.patch.object(wp, "load_texture", return_value=None), \
                mock.patch.object(wp.GLib, "timeout_add", side_effect=add_timeout), \
                mock.patch.object(wp.GLib, "source_remove", return_value=True) as remove:
            p._update_visible_textures()
            self.assertEqual(p._thumb_poll_tries, 1)
            self.assertEqual(p._thumb_poll_id, 1)
            # Same viewport: reuse the pending timer, keep the poll budget.
            p._update_visible_textures()
            self.assertEqual(p._thumb_poll_tries, 1)
            self.assertEqual(p._thumb_poll_id, 1)
            # Scrolling to another row resets the budget and replaces the timer.
            adj.value = 6 * 260
            p._update_visible_textures()
            self.assertEqual(p._thumb_poll_tries, 1)
            self.assertEqual(p._thumb_poll_id, 2)
            self.assertGreater(p._thumb_poll_key[2], 0)  # type: ignore[index]
            remove.assert_called_once_with(1)
            # Textures arrived: cancel polling.
            for card in p.cards:
                card.texture = object()  # type: ignore[assignment]
            p._update_visible_textures()
            self.assertEqual(p._thumb_poll_tries, 0)
            self.assertEqual(p._thumb_poll_id, 0)
            self.assertEqual(remove.call_count, 2)

    def test_parse_args_and_key_collision(self) -> None:
        opts = wp.parse_args([
            "--repo", "/r", "--wall-dir", "/w", "--cache", "/c", "--current", "/w/x.jpg",
            "--fav-file", "/c/fav", "--filter", "videos", "--sort", "name", "--fav-only",
            "--", "/w/x.jpg", "/w/y.mp4",
        ])
        self.assertEqual(opts["filter"], "videos")
        self.assertEqual(opts["sort"], "name")
        self.assertTrue(opts["fav_only"])
        self.assertEqual(opts["files"], ["/w/x.jpg", "/w/y.mp4"])
        self.assertNotEqual(wp.key_of("/w/a b.png"), wp.key_of("/w/a_b.png"))
        self.assertEqual(wp.key_of("/w/simple.png"), "_w_simple.png")

    def test_cards_kinds_categories_and_counts(self) -> None:
        p = self.picker()
        kinds = [c.kind for c in p.cards]
        self.assertEqual(kinds, ["image", "image", "video", "video", "gif"])
        self.assertEqual(p.cards[0].category, "wallpapers")
        self.assertEqual(p.cards[2].category, "honkai")
        self.assertEqual(p.cards[2].title, "foo.1920x1080")
        self.assertTrue(p.cards[2].current)
        self.assertEqual(p.counts(), {"all": 5, "images": 3, "videos": 2, "fav": 0})

    def test_filters_search_and_favorites(self) -> None:
        p = self.picker()
        p.filter = "videos"
        self.assertEqual([c.title for c in p.visible_cards()], ["foo.1920x1080", "anim"])
        p.filter = "images"
        self.assertEqual([c.title for c in p.visible_cards()], ["alpha", "beta", "cool"])
        p.filter = "all"
        p.query = "HONKAI foo"
        self.assertEqual([c.title for c in p.visible_cards()], ["foo.1920x1080"])
        p.query = ""
        p._toggle_fav(p.cards[0])
        self.assertTrue(p.cards[0].fav)
        self.assertEqual(self.favs.read_text().strip(), self.files[0])
        p.filter = "fav"
        self.assertEqual(p.counts()["fav"], 1)
        self.assertEqual([c.title for c in p.visible_cards()], ["alpha"])
        p._toggle_fav(p.cards[0])
        self.assertFalse(p.cards[0].fav)
        self.assertEqual(self.favs.read_text(), "")

    def test_initial_filter_and_fav_only(self) -> None:
        p = self.picker(filter="videos")
        self.assertEqual(p.filter, "videos")
        self.assertEqual(len(p.visible_cards()), 2)
        self.favs.write_text(self.files[0] + "\n")
        p2 = self.picker(filter="images", fav_only=True)
        self.assertEqual(p2.filter, "fav")
        self.assertEqual(p2.counts()["fav"], 1)
        self.assertEqual([c.title for c in p2.visible_cards()], ["alpha"])

    def test_apply_selection_and_random(self) -> None:
        p = self.picker()
        p.selected = p.cards[2]
        p.apply_selected()
        self.assertEqual(p.action, ("apply", self.current))
        self.assertEqual(self.app.quit_count, 1)
        p.action = None
        p.selected = p.cards[0]
        handled = p._on_key(None, wp.Gdk.KEY_r, 0, wp.Gdk.ModifierType.ALT_MASK)
        self.assertTrue(handled)
        self.assertEqual(p.action[0], "apply")
        self.assertIn(p.action[1], self.files)
        self.assertEqual(self.app.quit_count, 2)

    def test_keyboard_actions_and_navigation(self) -> None:
        p = self.picker()
        p.columns = 3
        p.selected = p.cards[0]
        p._move_selection(1, 0)
        self.assertEqual(p.selected, p.cards[1])
        p._move_selection(0, 1)
        self.assertEqual(p.selected, p.cards[4])
        p._refresh_ui()
        p.action = None
        self.assertTrue(p._on_key(None, wp.Gdk.KEY_v, 0, wp.Gdk.ModifierType.ALT_MASK))
        self.assertEqual(p.filter, "images")
        self.assertTrue(p._on_key(None, wp.Gdk.KEY_a, 0, wp.Gdk.ModifierType.ALT_MASK))
        self.assertEqual(p.filter, "fav")
        self.assertTrue(p._on_key(None, wp.Gdk.KEY_a, 0, wp.Gdk.ModifierType.ALT_MASK))
        self.assertEqual(p.filter, "all")
        self.assertTrue(p._on_key(None, wp.Gdk.KEY_s, 0, wp.Gdk.ModifierType.ALT_MASK))
        self.assertEqual(p.action, ("sort", "name"))
        p.action = None
        self.assertTrue(p._on_key(None, wp.Gdk.KEY_c, 0, wp.Gdk.ModifierType.ALT_MASK))
        self.assertEqual(p.action, ("palette",))
        p.action = None
        self.assertTrue(p._on_key(None, wp.Gdk.KEY_t, 0, wp.Gdk.ModifierType.ALT_MASK))
        self.assertEqual(p.action, ("auto",))
        p.action = None
        p.query = ""
        self.assertTrue(p._on_key(None, wp.Gdk.KEY_Escape, 0, wp.Gdk.ModifierType(0)))
        self.assertIsNone(p.action)
        self.assertEqual(self.app.quit_count, 4)


if __name__ == "__main__":
    unittest.main()
