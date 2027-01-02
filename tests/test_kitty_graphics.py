#!/usr/bin/env python3
"""Tests for crisp album art via kitty graphics Unicode placeholders."""
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "config" / "ryu-tui") not in sys.path:
    sys.path.insert(0, str(ROOT / "config" / "ryu-tui"))
import common as C  # noqa: E402


class FakeTerm:
    def __init__(self):
        self.out = ""
        self.sent_images: set[int] = set()

    def write(self, data, flush=True):
        self.out += data


def test_palette():
    return {
        "bg": "000000", "surface": "101010", "overlay": "202020", "fg": "ffffff",
        "muted": "888888", "accent": "abcdef", "accent2": "ffffff", "accent_dim": "555555",
        "red": "ff0000", "yellow": "ffff00",
    }


class KittyProtocolTests(unittest.TestCase):
    def test_placeholder_rows_encode_id_and_diacritics(self):
        rows = C.kitty_placeholder_rows(0x0A0B0C, 3, 2)
        self.assertEqual(len(rows), 2)
        self.assertEqual(len(C.KITTY_DIACRITICS), 297)
        for row in rows:
            self.assertEqual(C.vis_len(row), 3)
            self.assertIn("\x1b[38;2;10;11;12m", row)
        plain0 = C.strip_ansi(rows[0])
        plain1 = C.strip_ansi(rows[1])
        self.assertEqual(plain0[0:3], C.KITTY_PLACEHOLDER + C.KITTY_DIACRITICS[0] + C.KITTY_DIACRITICS[0])
        self.assertEqual(plain0[3:6], C.KITTY_PLACEHOLDER + C.KITTY_DIACRITICS[0] + C.KITTY_DIACRITICS[1])
        self.assertEqual(plain1[0:3], C.KITTY_PLACEHOLDER + C.KITTY_DIACRITICS[1] + C.KITTY_DIACRITICS[0])
        self.assertEqual(C.kitty_placeholder_rows(1, 0, 2), [])
        self.assertEqual(C.kitty_placeholder_rows(1, 400, 2), [])

    def test_transmit_escape_single(self):
        png = b"\x89PNG\r\n\x1a\nsmall"
        esc = C.kitty_transmit_escape(7, png, 5, 3)
        m = re.fullmatch(r"\x1b_G([^;]*);([^\x1b]*)\x1b\\", esc, re.S)
        self.assertIsNotNone(m, esc)
        keys, payload = m.groups()
        self.assertIn("a=T", keys)
        self.assertIn("f=100", keys)
        self.assertIn("U=1", keys)
        self.assertIn("i=7", keys)
        self.assertIn("c=5", keys)
        self.assertIn("r=3", keys)
        self.assertIn("q=2", keys)
        self.assertIn("m=0", keys)
        import base64
        self.assertEqual(base64.b64decode(payload), png)

    def test_transmit_escape_chunked(self):
        png = b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 60
        esc = C.kitty_transmit_escape(0x010203, png, 20, 10)
        seqs = re.findall(r"\x1b_G([^;]*);([^\x1b]*)\x1b\\", esc)
        self.assertGreater(len(seqs), 1)
        payloads = [p for _k, p in seqs]
        import base64
        self.assertEqual(base64.b64decode("".join(payloads)), png)
        for _keys, chunk in seqs:
            self.assertLessEqual(len(chunk), 4096)
            self.assertEqual(len(chunk) % 4, 0)
        self.assertIn("a=T", seqs[0][0])
        self.assertIn("i=66051", seqs[0][0])
        self.assertTrue(seqs[0][0].endswith("m=1"))
        for keys, _chunk in seqs[1:-1]:
            self.assertEqual(keys, "m=1")
        self.assertEqual(seqs[-1][0], "m=0")

    def test_delete_escape_dedupes(self):
        esc = C.kitty_delete_escape({3, 1, 3})
        self.assertEqual(esc.count("a=d,d=I"), 2)
        self.assertIn("i=1", esc)
        self.assertIn("i=3", esc)

    def test_graphics_detection_and_override(self):
        with mock.patch.dict(os.environ, {"TERM": "xterm-kitty"}, clear=True):
            self.assertTrue(C.kitty_graphics_enabled())
        with mock.patch.dict(os.environ, {"KITTY_WINDOW_ID": "1"}, clear=True):
            self.assertTrue(C.kitty_graphics_enabled())
        with mock.patch.dict(os.environ, {"TERM": "xterm-256color"}, clear=True):
            self.assertFalse(C.kitty_graphics_enabled())
        with mock.patch.dict(os.environ, {"KITTY_WINDOW_ID": "1", "RYU_GRAPHICS": "off"}, clear=True):
            self.assertFalse(C.kitty_graphics_enabled())
        with mock.patch.dict(os.environ, {"TERM": "dumb", "RYU_GRAPHICS": "kitty"}, clear=True):
            self.assertTrue(C.kitty_graphics_enabled())


class DrawArtTileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.src = Path(self.tmp.name) / "cover.png"
        self.src.write_bytes(b"fake image")

    def tearDown(self):
        self.tmp.cleanup()

    def test_kitty_path_emits_prelude_once_and_placeholders(self):
        pal = test_palette()
        cache: dict = {}
        with mock.patch.dict(os.environ, {"RYU_GRAPHICS": "kitty"}), \
                mock.patch.object(C, "kitty_image_entry", return_value=(0x010203, "<TRANSMIT>")):
            f = C.Frame(12, 4, bg=pal["bg"])
            C.draw_art_tile(f, pal, 2, 2, 4, 2, self.src, cache)
            self.assertEqual(cache.get("kitty"), (0x010203, "<TRANSMIT>"))
            self.assertIsNone(cache.get("lines"))
            composed = f.compose()
            self.assertEqual([C.vis_len(r) for r in composed], [12, 12, 12, 12])
            self.assertIn(C.KITTY_PLACEHOLDER, "".join(composed))
            term = FakeTerm()
            f.flush(term)
            self.assertEqual(term.out.count("<TRANSMIT>"), 1)
            self.assertIn(C.KITTY_PLACEHOLDER, term.out)
            self.assertEqual(term.sent_images, {0x010203})

            # same image on the same terminal: no second upload, placeholders remain
            f2 = C.Frame(12, 4, bg=pal["bg"])
            C.draw_art_tile(f2, pal, 2, 2, 4, 2, self.src, cache)
            term.out = ""
            f2.flush(term)
            self.assertNotIn("<TRANSMIT>", term.out)
            self.assertIn(C.KITTY_PLACEHOLDER, term.out)

    def test_fallback_uses_half_block_lines(self):
        pal = test_palette()
        with mock.patch.dict(os.environ, {"RYU_GRAPHICS": "off"}), \
                mock.patch.object(C, "render_image_ansi", return_value=["XXXX", "YYYY"]):
            f = C.Frame(8, 4)
            C.draw_art_tile(f, pal, 1, 1, 4, 2, self.src, {})
            plain = C.strip_ansi("\n".join(f.compose()))
            self.assertIn("XXXX", plain)
            self.assertIn("YYYY", plain)
            self.assertNotIn(C.KITTY_PLACEHOLDER, plain)
            self.assertEqual(f.images, [])

    def test_falls_back_when_kitty_entry_fails(self):
        pal = test_palette()
        with mock.patch.dict(os.environ, {"RYU_GRAPHICS": "kitty"}), \
                mock.patch.object(C, "kitty_image_entry", return_value=None), \
                mock.patch.object(C, "render_image_ansi", return_value=["AAAA", "BBBB"]):
            f = C.Frame(8, 4)
            C.draw_art_tile(f, pal, 1, 1, 4, 2, self.src, {})
            plain = C.strip_ansi("\n".join(f.compose()))
            self.assertIn("AAAA", plain)
            self.assertIn("BBBB", plain)
            self.assertNotIn(C.KITTY_PLACEHOLDER, plain)


if __name__ == "__main__":
    unittest.main()
