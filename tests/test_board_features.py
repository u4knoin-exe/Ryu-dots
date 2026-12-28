#!/usr/bin/env python3
"""Unit + render tests for ryu-board v24: tasks, focus desk controls, palette, notes maintenance."""
import os
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if "board" not in sys.modules:
    _TMP_HOME = tempfile.mkdtemp(prefix="ryu-board-test-")
    os.environ["HOME"] = _TMP_HOME
    os.environ.pop("XDG_CONFIG_HOME", None)
    os.environ.pop("XDG_DATA_HOME", None)
    sys.path.insert(0, str(ROOT / "config" / "ryu-tui"))
import common as C  # noqa: E402
import board as B  # noqa: E402


class FakeTerm:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.out = ""

    def size(self):
        return self.w, self.h

    def write(self, data, flush=True):
        self.out += data


def rendered_rows(out):
    body = out.replace(C.SYNC_ON, "").replace(C.SYNC_OFF, "")
    parts = re.split(r"(?:\x1b\[\d+;1H)+", body)
    return [p for p in parts if p]


def make_ui(page="dashboard", theme="glass"):
    return {
        "page": page, "theme": theme,
        "notes": ["quick item", "- [ ] open task", "- [x] done task", "search me here"],
        "note_slot": 0, "cur_row": 1, "cur_col": 3, "top_line": 0,
        "dirty": False, "saved_at": time.time(),
        "find_active": False, "find_query": "", "find_idx": 0, "find_total": 0,
        "meta": None, "meta_at": time.monotonic(), "art_cache": {},
        "timers": B.default_timers(),
        "stats": {"days": {B.today_str(): {"sessions": 2, "focus_secs": 3000}}},
        "keys_scroll": 0, "keys_back": "dashboard", "keys_page_rows": 20,
        "keys_end": 0, "keys_next": 0, "keys_query": "", "keys_search": False,
        "zen": False, "settings_open": False, "settings_idx": 0,
        "city_prompt": False, "city_value": "",
        "palette_active": False, "palette_value": "", "toast": "", "toast_until": 0.0,
        "note_preview": False, "note_prompt_mode": None, "note_prompt_value": "",
    }


class IsolatedBoardTest(unittest.TestCase):
    """Redirect every board state path into a fresh temp tree and disable live system calls."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ryu-board-feat-"))
        self._saved_attrs = {}
        self._saved_env = {k: os.environ.get(k) for k in ("RYU_BOARD_NO_SYSTEM", "XDG_RUNTIME_DIR")}
        os.environ["RYU_BOARD_NO_SYSTEM"] = "1"
        os.environ["XDG_RUNTIME_DIR"] = str(self.tmp / "run")
        (self.tmp / "run").mkdir(parents=True, exist_ok=True)
        config = self.tmp / "config"
        state = self.tmp / "cache"
        notes = self.tmp / "share"
        overrides = {
            "CONFIG_DIR": config,
            "STATE_DIR": state,
            "NOTES_FILE": notes / "board-notes.txt",
            "NOTES_TAB": config / "notes.tab",
            "NOTES_NAMES": config / "notes.names.json",
            "NOTES_EXPORT": notes / "board-notes-export.md",
            "DND_STATE": config / "dnd.state",
            "STATS_FILE": notes / "board-stats.json",
            "TIMER_FILE": state / "timers.json",
            "THEME_FILE": config / "board.theme",
        }
        for attr, val in overrides.items():
            self._saved_attrs[attr] = getattr(B, attr)
            setattr(B, attr, val)
        for d in (config, state, notes):
            d.mkdir(parents=True, exist_ok=True)
        B.DESK.update({"dnd": False, "night": False, "muted": False, "at": 0.0})

    def tearDown(self):
        for attr, val in self._saved_attrs.items():
            setattr(B, attr, val)
        for k, v in self._saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)


class MathAndDurationTests(unittest.TestCase):
    def test_eval_math(self):
        self.assertEqual(B.eval_math("2+2"), "4")
        self.assertEqual(B.eval_math("=1"), None)
        self.assertEqual(B.eval_math("sqrt(16)"), "4")
        self.assertEqual(B.eval_math("2*pi"), "6.283185")
        self.assertEqual(B.eval_math("10/4"), "2.5")
        self.assertEqual(B.eval_math("7//2"), "3")
        self.assertEqual(B.eval_math("2**10"), "1024")
        self.assertEqual(B.eval_math("abs(-3) + max(1, 5)"), "8")
        self.assertEqual(B.eval_math("round(2.6)"), "3")
        self.assertIsNone(B.eval_math("1/0"))
        self.assertIsNone(B.eval_math("__import__('os').system('true')"))
        self.assertIsNone(B.eval_math("open('x')"))
        self.assertIsNone(B.eval_math("2**5000"))
        self.assertIsNone(B.eval_math("x + 1"))
        self.assertIsNone(B.eval_math(""))
        self.assertIsNone(B.eval_math("1+" + "1+" * 80 + "1"))

    def test_parse_duration(self):
        self.assertEqual(B.parse_duration("10"), 600)
        self.assertEqual(B.parse_duration("10m"), 600)
        self.assertEqual(B.parse_duration("45s"), 45)
        self.assertEqual(B.parse_duration("1h30m"), 5400)
        self.assertEqual(B.parse_duration(" 2 m 5 s "), 125)
        self.assertIsNone(B.parse_duration(""))
        self.assertIsNone(B.parse_duration("abc"))
        self.assertIsNone(B.parse_duration("10x"))
        self.assertIsNone(B.parse_duration("1h junk"))
        self.assertIsNone(B.parse_duration("0m"))
        self.assertIsNone(B.parse_duration("10m10"))


class TaskAndStatsTests(IsolatedBoardTest):
    def test_load_tasks_and_cycle(self):
        B.save_notes(["- [ ] write docs", "- [x] done", "- [ ] fix bug", "- [ ] write docs"], 0)
        B.save_notes(["- [ ] second note task"], 1)
        self.assertEqual(B.load_tasks(), ["write docs", "fix bug", "second note task"])
        timers = B.default_timers()
        self.assertEqual(B.cycle_task(timers, 1), "write docs")
        self.assertEqual(B.cycle_task(timers, 1), "fix bug")
        self.assertEqual(B.cycle_task(timers, -1), "write docs")
        self.assertEqual(B.cycle_task(timers, -1), "second note task")
        self.assertEqual(B.cycle_task(timers, 1, []), "")
        self.assertEqual(timers["pomodoro"]["task"], "")

    def test_sync_task_drops_closed_task(self):
        B.save_notes(["- [ ] keep"], 0)
        timers = B.default_timers()
        timers["pomodoro"]["task"] = "closed item"
        self.assertEqual(B.ensure_task(timers), "")
        timers["pomodoro"]["task"] = "keep"
        self.assertEqual(B.ensure_task(timers), "keep")

    def test_per_task_stats_recorded_on_work_completion(self):
        stats = B.default_stats()
        timers = B.default_timers()
        pom = timers["pomodoro"]
        pom["day"] = B.today_str()
        pom["task"] = "write docs"
        pom["running"] = True
        pom["deadline"] = 1000.0
        B.tick_timers(timers, 1000.0, stats)
        day = stats["days"][pom["day"]]
        self.assertEqual(day["sessions"], 1)
        entry = stats["tasks"]["write docs"]
        self.assertEqual(entry["sessions"], 1)
        self.assertEqual(entry["focus_secs"], 1500)
        self.assertEqual(entry["last"], pom["day"])
        B.save_stats(stats)
        loaded = B.load_stats()
        self.assertEqual(loaded["tasks"]["write docs"]["sessions"], 1)

    def test_stats_roundtrip_without_tasks_and_robust_parse(self):
        B.STATS_FILE.write_text('{"days": {}, "tasks": {"bad": "x", "ok": {"sessions": 2, "focus_secs": 100, "last": "nope"}}}')
        loaded = B.load_stats()
        self.assertEqual(loaded["tasks"]["ok"], {"sessions": 2, "focus_secs": 100, "last": ""})
        self.assertNotIn("bad", loaded["tasks"])
        empty = B.default_stats()
        self.assertEqual(empty, {"days": {}})


class FocusDeskTests(IsolatedBoardTest):
    def test_auto_dnd_lifecycle(self):
        timers = B.default_timers()
        pom = timers["pomodoro"]
        self.assertFalse(B.dnd_on())
        pom["running"] = True
        B.sync_focus_dnd(timers)
        self.assertTrue(B.dnd_on())
        self.assertTrue(pom["dnd_auto"])
        self.assertFalse(pom["dnd_prev"])
        pom["running"] = False
        B.sync_focus_dnd(timers)
        self.assertFalse(B.dnd_on())
        self.assertFalse(pom["dnd_auto"])
        # existing DND stays on after focus ends
        B.set_dnd(True)
        pom["running"] = True
        B.sync_focus_dnd(timers)
        self.assertTrue(pom["dnd_prev"])
        B.set_dnd(False)  # user manually turns DND off during focus
        pom["running"] = False
        B.sync_focus_dnd(timers)
        self.assertTrue(B.dnd_on())
        self.assertFalse(pom["dnd_auto"])

    def test_break_and_other_modes_do_not_trigger_dnd(self):
        timers = B.default_timers()
        timers["pomodoro"]["phase"] = "break"
        timers["pomodoro"]["running"] = True
        self.assertFalse(B.focus_should_dnd(timers))
        timers["pomodoro"]["phase"] = "work"
        timers["mode"] = "stopwatch"
        self.assertFalse(B.focus_should_dnd(timers))

    def test_toggle_dnd_night_audio(self):
        self.assertTrue(B.toggle_dnd())
        self.assertTrue(B.dnd_on())
        self.assertFalse(B.toggle_dnd())
        self.assertTrue(B.toggle_nightlight())
        self.assertTrue(B.nightlight_state())
        self.assertFalse(B.toggle_nightlight())
        self.assertFalse(B.nightlight_state())
        self.assertTrue(B.toggle_nightlight())
        self.assertFalse(B.audio_muted())
        self.assertTrue(B.toggle_audio_mute())
        self.assertTrue(B.audio_muted())
        self.assertFalse(B.toggle_audio_mute())
        B.refresh_desk(True)
        self.assertIn("dnd", B.desk_summary())
        self.assertIn("sound on", B.desk_summary())


class PaletteTests(IsolatedBoardTest):
    def test_palette_math_and_commands(self):
        timers = B.default_timers()
        ui = make_ui()
        B.save_notes(["- [ ] write docs"], 0)
        now = 1000.0

        msg, changed = B.palette_execute("=2+2", timers, ui, now)
        self.assertIn("= 4", msg)
        self.assertFalse(changed)

        msg, changed = B.palette_execute("focus 30", timers, ui, now)
        self.assertTrue(changed)
        pom = timers["pomodoro"]
        self.assertEqual(timers["mode"], "pomodoro")
        self.assertEqual(pom["durations"]["work"], 1800)
        self.assertEqual(pom["remaining"], 1800.0)
        self.assertTrue(pom["running"])
        self.assertEqual(pom["deadline"], now + 1800.0)
        self.assertEqual(pom["task"], "write docs")
        self.assertIn("30 min", msg)
        self.assertIn("write docs", msg)
        self.assertTrue(pom["dnd_auto"])

        msg, changed = B.palette_execute("pause", timers, ui, now + 60)
        self.assertTrue(changed)
        self.assertFalse(pom["running"])
        self.assertAlmostEqual(pom["remaining"], 1740.0, places=2)
        self.assertFalse(pom["dnd_auto"])

        msg, changed = B.palette_execute("resume", timers, ui, now + 120)
        self.assertTrue(changed)
        self.assertTrue(pom["running"])
        self.assertEqual(pom["deadline"], now + 120 + 1740.0)

        msg, changed = B.palette_execute("skip", timers, ui, now + 120)
        self.assertTrue(changed)
        self.assertEqual(pom["phase"], "break")
        self.assertFalse(pom["dnd_auto"])

        msg, changed = B.palette_execute("break 10", timers, ui, now + 120)
        self.assertTrue(changed)
        self.assertEqual(pom["phase"], "break")
        self.assertEqual(pom["durations"]["break"], 600)
        self.assertTrue(pom["running"])

        msg, changed = B.palette_execute("countdown 1h30m", timers, ui, now)
        self.assertTrue(changed)
        cd = timers["countdown"]
        self.assertEqual(timers["mode"], "countdown")
        self.assertEqual(cd["duration"], 5400)
        self.assertEqual(cd["remaining"], 5400.0)
        self.assertTrue(cd["running"])
        msg, changed = B.palette_execute("pause", timers, ui, now + 30)
        self.assertTrue(changed)
        self.assertFalse(cd["running"])
        msg, changed = B.palette_execute("reset", timers, ui, now + 40)
        self.assertTrue(changed)
        self.assertEqual(cd["remaining"], 5400.0)

        msg, changed = B.palette_execute("stopwatch", timers, ui, now)
        self.assertTrue(changed)
        self.assertTrue(timers["stopwatch"]["running"])
        msg, changed = B.palette_execute("pause", timers, ui, now + 10)
        self.assertAlmostEqual(timers["stopwatch"]["elapsed"], 10.0, places=2)

        msg, changed = B.palette_execute("countdown", timers, ui, now)
        self.assertIn("usage", msg)
        self.assertFalse(changed)
        msg, changed = B.palette_execute("2**8", timers, ui, now)
        self.assertIn("= 256", msg)
        msg, changed = B.palette_execute("nope", timers, ui, now)
        self.assertIn("unknown command", msg)

    def test_palette_ryu_actions(self):
        timers = B.default_timers()
        ui = make_ui()
        msg, _ = B.palette_execute("theme mono", timers, ui, 0.0)
        self.assertIn("would run ryu-theme mono", msg)
        msg, _ = B.palette_execute("bar pulse", timers, ui, 0.0)
        self.assertIn("would run ryu-bar style pulse", msg)
        msg, _ = B.palette_execute("shader off", timers, ui, 0.0)
        self.assertIn("would run ryu-shader off", msg)
        msg, _ = B.palette_execute("snapshot test", timers, ui, 0.0)
        self.assertIn("would run ryu-snapshot create test", msg)
        msg, _ = B.palette_execute("profile work", timers, ui, 0.0)
        self.assertIn("would run ryu-profile apply work", msg)
        msg, _ = B.palette_execute("profile list", timers, ui, 0.0)
        self.assertIn("would run ryu-profile list", msg)
        msg, _ = B.palette_execute("profile", timers, ui, 0.0)
        self.assertIn("usage", msg)
        msg, _ = B.palette_execute("ryu-wall --auto", timers, ui, 0.0)
        self.assertIn("would run ryu-wall --auto", msg)
        msg, _ = B.palette_execute("ryu-does-not-exist", timers, ui, 0.0)
        self.assertIn("unknown command", msg)
        msg, _ = B.palette_execute("ryu-snapshot; rm -rf /", timers, ui, 0.0)
        self.assertTrue(msg.startswith("parse error") or "unknown" in msg)
        msg, _ = B.palette_execute("ryu-snapshot 'unterminated", timers, ui, 0.0)
        self.assertIn("parse error", msg)

    def test_palette_export_and_desk(self):
        B.save_notes(["hello"], 0)
        timers = B.default_timers()
        ui = make_ui()
        msg, _ = B.palette_execute("export", timers, ui, 0.0)
        self.assertIn("exported", msg)
        self.assertTrue(B.NOTES_EXPORT.exists())
        msg, _ = B.palette_execute("dnd", timers, ui, 0.0)
        self.assertIn("do not disturb on", msg)
        msg, _ = B.palette_execute("dnd", timers, ui, 0.0)
        self.assertIn("do not disturb off", msg)
        msg, _ = B.palette_execute("night", timers, ui, 0.0)
        self.assertIn("night light on", msg)
        msg, _ = B.palette_execute("mute", timers, ui, 0.0)
        self.assertIn("muted", msg)


class NotesMaintenanceTests(IsolatedBoardTest):
    def test_rename_export_and_delete_shift(self):
        B.save_notes(["first"], 0)
        B.save_notes(["second"], 1)
        B.save_notes(["third"], 2)
        B.set_note_name(0, "inbox")
        B.set_note_name(1, "ideas")
        B.set_note_name(2, "work log")
        self.assertEqual(B.note_name(1), "ideas")
        self.assertEqual(B.note_name(2), "work log")

        path = B.export_notes()
        self.assertEqual(path, B.NOTES_EXPORT)
        text = B.NOTES_EXPORT.read_text()
        self.assertIn("# Ryu notes export", text)
        self.assertIn("## inbox", text)
        self.assertIn("## ideas", text)
        self.assertIn("## work log", text)
        self.assertIn("second", text)

        slots, target = B.delete_note_slot(1)
        self.assertEqual(slots, [0, 1])
        self.assertEqual(target, 1)
        self.assertEqual(B.load_notes(0), ["first"])
        self.assertEqual(B.load_notes(1), ["third"])
        self.assertFalse((B.NOTES_FILE.parent / "board-notes-3.txt").exists())
        self.assertEqual(B.load_note_names(), {0: "inbox", 1: "work log"})

        # deleting the last slot unlinks its file and keeps the earlier note
        slots, target = B.delete_note_slot(1)
        self.assertEqual(slots, [0])
        self.assertEqual(B.load_notes(0), ["first"])
        self.assertEqual(target, 0)
        # deleting the only remaining slot clears its content
        slots, target = B.delete_note_slot(0)
        self.assertEqual(slots, [0])
        self.assertEqual(B.load_notes(0), [""])
        self.assertEqual(target, 0)

    def test_markdown_styling(self):
        pal = C.load_palette()
        h = B.style_markdown_line("# Heading", pal)
        self.assertIn("Heading", C.strip_ansi(h))
        self.assertIn("▸", C.strip_ansi(h))
        task = C.strip_ansi(B.style_markdown_line("- [ ] open **bold**", pal))
        self.assertIn("☐ open bold", task)
        done = C.strip_ansi(B.style_markdown_line("- [x] done item", pal))
        self.assertIn("☑ done item", done)
        bullet = C.strip_ansi(B.style_markdown_line("- item", pal))
        self.assertIn("• item", bullet)
        quote = C.strip_ansi(B.style_markdown_line("> quoted", pal))
        self.assertIn("▌ quoted", quote)
        rule = C.strip_ansi(B.style_markdown_line("---", pal))
        self.assertIn("─", rule)
        link = C.strip_ansi(B.style_markdown_line("see [docs](https://x)", pal))
        self.assertIn("docs (https://x)", link)
        self.assertIn("code", C.strip_ansi(B.style_markdown_line("`code`", pal)))
        self.assertTrue(B.style_markdown_inline("**x**", pal))


class NotesKeyTests(IsolatedBoardTest):
    def test_note_key_actions_and_preview(self):
        ui = make_ui("notes")
        self.assertEqual(B.note_handle_key(ui, "ctrl-g"), "toggle-preview")
        self.assertEqual(B.note_handle_key(ui, "ctrl-r"), "rename-note")
        self.assertEqual(B.note_handle_key(ui, "ctrl-x"), "delete-note")
        self.assertEqual(B.note_handle_key(ui, "ctrl-e"), "export-notes")
        ui["note_preview"] = True
        ui["top_line"] = 3
        self.assertIsNone(B.note_handle_key(ui, "up"))
        self.assertEqual(ui["top_line"], 2)
        self.assertEqual(B.note_handle_key(ui, "esc"), None)
        self.assertFalse(ui["note_preview"])
        ui["note_preview"] = True
        self.assertEqual(B.note_handle_key(ui, "ctrl-g"), "toggle-preview")
        self.assertIsNone(B.note_handle_key(ui, "enter"))
        self.assertTrue(ui["note_preview"])

    def test_open_note_slot_resets_preview_and_prompt(self):
        ui = make_ui("notes")
        ui["dirty"] = False
        ui["note_preview"] = True
        ui["note_prompt_mode"] = "rename"
        ui["note_prompt_value"] = "abc"
        B.open_note_slot(ui, 0)
        self.assertFalse(ui["note_preview"])
        self.assertIsNone(ui["note_prompt_mode"])
        self.assertEqual(ui["note_prompt_value"], "")


class RenderFeatureTests(IsolatedBoardTest):
    def setUp(self):
        super().setUp()
        self.pal = C.load_palette()

    def assert_render_ok(self, ui, w, h):
        term = FakeTerm(w, h)
        B.render(term, self.pal, ui)
        rows = rendered_rows(term.out)
        self.assertEqual(len(rows), h, f"page={ui['page']} {w}x{h}: {len(rows)} rows")
        for i, row in enumerate(rows):
            self.assertEqual(C.vis_len(row), w, f"page={ui['page']} {w}x{h} row {i + 1}: {C.vis_len(row)}")
        return C.strip_ansi(term.out)

    def test_palette_overlay_and_toast(self):
        for theme in ("glass", "brutal"):
            for w, h in ((148, 40), (76, 24), (40, 12)):
                with self.subTest(theme=theme, size=(w, h)):
                    ui = make_ui("focus", theme)
                    ui["palette_active"] = True
                    ui["palette_value"] = "focus 25"
                    out = self.assert_render_ok(ui, w, h)
                    if w >= 76:
                        self.assertIn("command palette", out.lower())
                    ui["palette_active"] = False
                    ui["toast"] = "task · write docs"
                    ui["toast_until"] = time.time() + 10
                    out = self.assert_render_ok(ui, w, h)
                    if w >= 60:
                        self.assertIn("task · write docs", out)

    def test_notes_preview_and_prompts(self):
        for theme in ("glass", "brutal"):
            for w, h in ((148, 40), (76, 24), (40, 12)):
                with self.subTest(theme=theme, size=(w, h)):
                    ui = make_ui("notes", theme)
                    ui["note_preview"] = True
                    ui["notes"] = ["# Title", "- [ ] task", "**bold** and *em*", "```", "code", "```"]
                    out = self.assert_render_ok(ui, w, h)
                    if w >= 76:
                        self.assertIn("markdown preview", out.lower())
                    ui["note_preview"] = False
                    ui["note_prompt_mode"] = "rename"
                    ui["note_prompt_value"] = "inbox"
                    out = self.assert_render_ok(ui, w, h)
                    if w >= 76:
                        self.assertIn("rename note", out.lower())
                    ui["note_prompt_mode"] = "delete"
                    out = self.assert_render_ok(ui, w, h)
                    if w >= 76:
                        self.assertIn("delete note", out.lower())

    def test_focus_and_zen_show_task_and_desk(self):
        ui = make_ui("focus")
        ui["timers"]["pomodoro"]["task"] = "write docs"
        ui["timers"]["pomodoro"]["running"] = True
        ui["timers"]["pomodoro"]["deadline"] = time.time() + 600
        B.DESK.update({"dnd": True, "night": True, "muted": True, "at": time.monotonic()})
        for w, h in ((148, 40), (110, 32), (76, 24)):
            out = self.assert_render_ok(ui, w, h)
            self.assertIn("write docs", out)
        ui["zen"] = True
        out = self.assert_render_ok(ui, 110, 32)
        self.assertIn("write docs", out)
        # notes page never shows the command palette overlay
        ui2 = make_ui("notes")
        ui2["palette_active"] = True
        ui2["palette_value"] = "2+2"
        out = self.assert_render_ok(ui2, 110, 32)
        self.assertNotIn("command palette", out.lower())


if __name__ == "__main__":
    unittest.main()
