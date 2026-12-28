#!/usr/bin/env python3
"""Unit tests for ryu-board key sheet parsing/search, notes helpers and checklists."""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if "board" not in sys.modules:
    _TMP_HOME = tempfile.mkdtemp(prefix="ryu-board-test-")
    os.environ["HOME"] = _TMP_HOME
    os.environ.pop("XDG_CONFIG_HOME", None)
    os.environ.pop("XDG_DATA_HOME", None)
    sys.path.insert(0, str(ROOT / "config" / "ryu-tui"))
import board as B  # noqa: E402


class KeySheetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        home_binds = Path(os.environ["HOME"]) / ".config" / "hypr" / "binds.lua"
        home_binds.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / "config" / "hypr" / "binds.lua", home_binds)
        B.BINDS_FILE = home_binds
        B._KEYS_CACHE.update({"sig": None, "sections": [], "conflicts": {}})

    def test_parse_hypr_binds_sections_and_entries(self):
        sections = B.parse_hypr_binds()
        titles = [t for t, _ in sections]
        self.assertGreaterEqual(len(sections), 10)
        for expected in ("apps & launchers", "windows", "focus", "workspaces", "media & brightness"):
            self.assertIn(expected, titles)
        flat = {k: d for _, items in sections for k, d in items}
        self.assertEqual(flat.get("Super + /"), "this cheat sheet")
        self.assertEqual(flat.get("Super + arrows"), "move focus")
        self.assertEqual(flat.get("Super + 1..9"), "go to workspace")
        self.assertIn("Super + Shift + 1..9", flat)
        self.assertEqual(flat.get("Super + Tab"), "dashboard (clock, weather, timers, notes)")

    def test_real_binds_have_no_conflicts(self):
        self.assertEqual(B.parse_hypr_bind_conflicts((ROOT / "config" / "hypr" / "binds.lua").read_text()), {})

    def test_conflict_detection_ignores_modifier_order(self):
        src = '\n'.join([
            'hl.bind(mod .. " + CTRL + W", hl.dsp.exec_cmd("a")) -- @ one',
            'hl.bind(mod .. " + W", hl.dsp.exec_cmd("b")) -- @ two',
            'hl.bind("SUPER + CTRL + W", hl.dsp.exec_cmd("c")) -- @ three',
        ])
        conflicts = B.parse_hypr_bind_conflicts(src)
        self.assertIn("Super + Ctrl + W", conflicts)
        self.assertEqual(len(conflicts["Super + Ctrl + W"]), 2)
        self.assertEqual(B.canonical_chord("CTRL + SUPER + W"), "CTRL + SUPER + W")
        self.assertNotIn("Super + W", conflicts)

    def test_filter_and_build_rows(self):
        sheet = B.load_key_sheet()
        self.assertEqual(sheet[0][0], "board")
        rows, entries, secs, total = B.build_key_rows(sheet, "")
        self.assertGreater(total, 50)
        self.assertEqual(entries, total)
        self.assertEqual(rows[0][0], "sec")
        # description search
        rows, entries, secs, _ = B.build_key_rows(sheet, "zen mode")
        keys = [r[1] for r in rows if r[0] == "key"]
        self.assertIn("f", keys)
        # chord search
        rows, entries, _, _ = B.build_key_rows(sheet, "super + /")
        keys = [r[1] for r in rows if r[0] == "key"]
        self.assertIn("Super + /", keys)
        # fuzzy subsequence match ("scrpad" -> "scratchpad")
        filtered, n, _ = B.filter_key_sheet(sheet, "scrpad")
        self.assertGreater(n, 0)
        # no match
        rows, entries, secs, _ = B.build_key_rows(sheet, "zzzz-nothing-matches")
        self.assertEqual(rows, [])
        self.assertEqual(entries, 0)
        self.assertEqual(secs, 0)

    def test_conflict_marked_in_rows(self):
        sheet = [("test", [("Super + W", "wallpaper"), ("Super + W", "close")])]
        rows, _, _, _ = B.build_key_rows(sheet, "", {"Super + W": ["wallpaper", "close"]})
        descs = [r[2] for r in rows if r[0] == "key"]
        self.assertTrue(all(d.startswith("⚠ conflict · ") for d in descs))

    def test_pretty_binding_key(self):
        self.assertEqual(B.pretty_binding_key("SUPER + slash"), "Super + /")
        self.assertEqual(B.pretty_binding_key("SUPER + Return"), "Super + Enter")
        self.assertEqual(B.pretty_binding_key("XF86AudioPlay"), "Play/Pause")
        self.assertEqual(B.pretty_binding_key("SUPER + 1"), "Super + 1")


class NotesTests(unittest.TestCase):
    def test_checklist_helpers(self):
        self.assertIsNone(B.checklist_state("plain"))
        self.assertEqual(B.checklist_state("- [ ] task"), "open")
        self.assertEqual(B.checklist_state("- [x] done"), "done")
        self.assertEqual(B.toggle_checklist_line("task"), "- [ ] task")
        self.assertEqual(B.toggle_checklist_line("- [ ] task"), "- [x] task")
        self.assertEqual(B.toggle_checklist_line("- [x] task"), "- [ ] task")
        self.assertEqual(B.toggle_checklist_line("- [X] done"), "- [ ] done")

    def test_find_matches_and_jump(self):
        lines = ["alpha beta", "Beta gamma beta", "nothing"]
        matches = B.note_find_matches(lines, "beta")
        self.assertEqual(matches, [(0, 6), (1, 0), (1, 11)])
        self.assertEqual(B.note_find_matches(lines, ""), [])
        ui = {"notes": lines, "find_query": "beta", "find_idx": 0}
        self.assertTrue(B.jump_to_match(ui))
        self.assertEqual((ui["cur_row"], ui["cur_col"]), (0, 6))
        ui["find_idx"] = 1
        B.jump_to_match(ui)
        self.assertEqual((ui["cur_row"], ui["cur_col"]), (1, 0))
        ui["find_query"] = "missing"
        self.assertFalse(B.jump_to_match(ui))

    def test_multiple_note_slots_roundtrip(self):
        d = Path(os.environ["HOME"]) / ".local/share/ryu"
        files = sorted(d.glob("board-notes-*.txt")) + [d / "board-notes.txt"]
        for f in files:
            try:
                f.unlink()
            except OSError:
                pass
        self.assertEqual(B.note_slots(), [0])
        self.assertTrue(B.save_notes(["- [ ] one"], 0))
        self.assertTrue(B.save_notes(["second"], 1))
        self.assertEqual(B.notes_path(0), B.NOTES_FILE)
        self.assertEqual(B.notes_path(1).name, "board-notes-2.txt")
        self.assertEqual(B.note_slots(), [0, 1])
        self.assertEqual(B.load_notes(0), ["- [ ] one"])
        self.assertEqual(B.load_notes(1), ["second"])
        B.save_note_tab(1)
        self.assertEqual(B.load_note_tab(), 1)
        B.save_note_tab(0)

    def test_style_note_slice_contains_search_highlight(self):
        pal = {k: "888888" for k in ("accent", "accent2", "accent_dim", "muted", "fg", "bg", "green", "yellow", "overlay")}
        styled = B.style_note_slice("- [x] buy milk", 0, 14, pal, query="milk")
        self.assertIn("buy", B.C.strip_ansi(styled))
        self.assertIn("milk", B.C.strip_ansi(styled))
        self.assertIn("\x1b[", styled)


if __name__ == "__main__":
    unittest.main()
