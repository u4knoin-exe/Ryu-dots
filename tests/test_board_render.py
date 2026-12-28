#!/usr/bin/env python3
"""Render-width tests for ryu-board: every page/theme/size composes exactly to the terminal."""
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


def make_ui(page="dashboard", theme="glass"):
    timers = B.default_timers()
    return {
        "page": page,
        "theme": theme,
        "notes": ["quick item", "- [ ] open task", "- [x] done task", "search me here"],
        "note_slot": 0,
        "cur_row": 1,
        "cur_col": 3,
        "top_line": 0,
        "dirty": False,
        "saved_at": time.time(),
        "find_active": False,
        "find_query": "",
        "find_idx": 0,
        "find_total": 0,
        "meta": None,
        "meta_at": time.monotonic(),
        "art_cache": {},
        "timers": timers,
        "stats": {"days": {B.today_str(): {"sessions": 2, "focus_secs": 3000}}},
        "keys_scroll": 0,
        "keys_back": "dashboard",
        "keys_page_rows": 20,
        "keys_end": 0,
        "keys_next": 0,
        "keys_query": "",
        "keys_search": False,
        "zen": False,
        "settings_open": False,
        "settings_idx": 0,
        "city_prompt": False,
        "city_value": "",
    }


def rendered_rows(out):
    """Extract each row written by Frame.flush (move(row,1) + content + SYNC_OFF)."""
    body = out.replace(C.SYNC_ON, "").replace(C.SYNC_OFF, "")
    parts = re.split(r"(?:\x1b\[\d+;1H)+", body)
    return [p for p in parts if p]


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.pal = C.load_palette()

    def assert_render_ok(self, ui, w, h):
        ui = dict(ui)
        ui["timers"] = ui["timers"] if isinstance(ui.get("timers"), dict) else make_ui()["timers"]
        term = FakeTerm(w, h)
        B.render(term, self.pal, ui)
        rows = rendered_rows(term.out)
        self.assertEqual(len(rows), h, f"page={ui['page']} theme={ui['theme']} {w}x{h}: {len(rows)} rows")
        for i, row in enumerate(rows):
            self.assertEqual(C.vis_len(row), w,
                             f"page={ui['page']} theme={ui['theme']} {w}x{h} row {i + 1}: width {C.vis_len(row)}")
        return C.strip_ansi(term.out)

    def test_all_pages_and_themes_at_common_sizes(self):
        sizes = [(148, 40), (110, 32), (76, 24), (40, 12)]
        for page in B.PAGES:
            for theme in ("glass", "brutal"):
                for w, h in sizes:
                    with self.subTest(page=page, theme=theme, size=(w, h)):
                        self.assert_render_ok(make_ui(page, theme), w, h)

    def test_overlays_render(self):
        for theme in ("glass", "brutal"):
            for w, h in ((148, 40), (76, 24), (40, 12)):
                with self.subTest(theme=theme, size=(w, h)):
                    ui = make_ui("focus", theme)
                    ui["settings_open"] = True
                    out = self.assert_render_ok(ui, w, h)
                    self.assertIn("focus settings", out.lower())
            with self.subTest(overlay="zen", theme=theme):
                ui = make_ui("focus", theme)
                ui["zen"] = True
                ui["timers"]["mode"] = "pomodoro"
                ui["timers"]["pomodoro"]["running"] = True
                ui["timers"]["pomodoro"]["deadline"] = time.time() + 600
                for w, h in ((148, 40), (76, 24), (40, 12)):
                    out = self.assert_render_ok(ui, w, h)
                    self.assertIn("focus session", out.lower())
            with self.subTest(overlay="city", theme=theme):
                ui = make_ui("dashboard", theme)
                ui["city_prompt"] = True
                ui["city_value"] = "Vienna"
                out = self.assert_render_ok(ui, 76, 24)
                self.assertIn("weather city", out.lower())
            with self.subTest(overlay="keys-search", theme=theme):
                ui = make_ui("keys", theme)
                ui["keys_search"] = True
                ui["keys_query"] = "zen"
                out = self.assert_render_ok(ui, 148, 40)
                self.assertIn("find", out.lower())
                ui["keys_search"] = False
                ui["keys_query"] = "zzzz-nothing"
                out = self.assert_render_ok(ui, 76, 24)
                self.assertIn("no keybinds match", out.lower())
            with self.subTest(overlay="notes-find", theme=theme):
                ui = make_ui("notes", theme)
                ui["find_active"] = True
                ui["find_query"] = "task"
                out = self.assert_render_ok(ui, 76, 24)
                self.assertIn("find", out.lower())

    def test_focus_settings_values_reflected(self):
        ui = make_ui("focus")
        ui["timers"]["pomodoro"]["durations"]["work"] = 50 * 60
        ui["timers"]["pomodoro"]["long_every"] = 6
        ui["settings_open"] = True
        ui["settings_idx"] = 1
        ui["timers"]["pomodoro"]["auto"] = True
        out = self.assert_render_ok(ui, 148, 40).lower()
        self.assertIn("50 min", out)
        self.assertIn("6 sessions", out)
        self.assertIn("on", out)

    def test_backdrop_glow_only_in_glass(self):
        rows = B.backdrop_rows(self.pal, "glass", 40)
        self.assertIsNotNone(rows)
        assert rows is not None
        self.assertEqual(len(rows), 40)
        self.assertNotEqual(rows[0], self.pal["bg"])
        self.assertEqual(rows[-1], self.pal["bg"])
        self.assertIsNone(B.backdrop_rows(self.pal, "brutal", 40))
        # Frame row background is painted across the full row
        f = C.Frame(20, 3, bg=self.pal["bg"], row_bg=rows[:3])
        f.put_plain(1, 1, "hello", self.pal["fg"])
        lines = f.compose()
        self.assertEqual(len(lines), 3)
        self.assertIn(C.bg(rows[0]), lines[0])
        self.assertNotIn(C.bg(rows[2]), lines[0])
        self.assertEqual(C.vis_len(lines[0]), 20)

    def test_notes_checklist_and_hits_render(self):
        ui = make_ui("notes")
        ui["find_active"] = True
        ui["find_query"] = "task"
        out = self.assert_render_ok(ui, 100, 28)
        self.assertIn("find", out.lower())
        # the dashboard notes preview renders checklist markers as checkboxes
        dash = make_ui("dashboard")
        dash["notes"] = ["- [ ] open task", "- [x] done task"]
        out = self.assert_render_ok(dash, 148, 40)
        self.assertIn("☐", out)
        self.assertIn("☑", out)

    def test_draw_weather_forecast_line(self):
        old = dict(B.WEATHER)
        pal = self.pal
        try:
            B.WEATHER.update({
                "data": B.parse_weather({
                    "current_condition": [{"temp_C": "8", "FeelsLikeC": "6", "humidity": "70",
                                           "windspeedKmph": "9", "weatherDesc": [{"value": "Clear"}]}],
                    "nearest_area": [{"areaName": [{"value": "Graz"}], "country": [{"value": "Austria"}]}],
                    "weather": [
                        {"date": "2026-12-28", "maxtempC": "9", "mintempC": "1",
                         "hourly": [{"weatherDesc": [{"value": "Sunny"}]}]},
                        {"date": "2026-12-29", "maxtempC": "5", "mintempC": "-2",
                         "hourly": [{"weatherDesc": [{"value": "Snow"}]}]},
                    ],
                }, ""),
                "error": None, "fetching": False, "at": time.time(), "attempt": 0.0,
            })
            f = C.Frame(60, 8, bg=pal["bg"])
            B.draw_weather_body(f, pal, 1, 1, 56, 6)
            lines = C.strip_ansi("\n".join(f.compose()))
            self.assertIn("Graz, Austria", lines)
            self.assertIn("Mon", lines)
            self.assertIn("Tue", lines)
            self.assertIn("c set city", lines)
        finally:
            B.WEATHER.clear()
            B.WEATHER.update(old)


if __name__ == "__main__":
    unittest.main()
