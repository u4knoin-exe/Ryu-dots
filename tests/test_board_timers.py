#!/usr/bin/env python3
"""Unit tests for ryu-board timers, focus stats, Pomodoro settings and weather parsing."""
import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if "board" not in sys.modules:
    _TMP_HOME = tempfile.mkdtemp(prefix="ryu-board-test-")
    os.environ["HOME"] = _TMP_HOME
    os.environ.pop("XDG_CONFIG_HOME", None)
    os.environ.pop("XDG_DATA_HOME", None)
    sys.path.insert(0, str(ROOT / "config" / "ryu-tui"))
import board as B  # noqa: E402


class PomodoroTests(unittest.TestCase):
    def setUp(self):
        self.t = B.default_timers()
        self.t["pomodoro"]["day"] = B.today_str()
        self.stats = B.default_stats()

    def test_work_completes_to_short_break_and_records_stats(self):
        pom = self.t["pomodoro"]
        pom["running"] = True
        pom["deadline"] = 1000.0
        done = B.tick_timers(self.t, 1000.0, self.stats)
        self.assertEqual(pom["phase"], "break")
        self.assertFalse(pom["running"])
        self.assertEqual(pom["sessions"], 1)
        self.assertEqual(pom["focus_secs"], 25 * 60)
        self.assertEqual(pom["cycle"], 1)
        self.assertIn("break time", done[0])
        entry = self.stats["days"][pom["day"]]
        self.assertEqual(entry["sessions"], 1)
        self.assertEqual(entry["focus_secs"], 25 * 60)

    def test_fourth_work_session_starts_long_break_and_resets_after(self):
        pom = self.t["pomodoro"]
        pom["cycle"] = 3
        pom["running"] = True
        pom["deadline"] = 100.0
        done = B.tick_timers(self.t, 100.0, self.stats)
        self.assertEqual(pom["phase"], "long")
        self.assertEqual(pom["cycle"], 4)
        self.assertTrue(any("long break" in d for d in done))
        pom["running"] = True
        pom["deadline"] = 200.0
        B.tick_timers(self.t, 200.0, self.stats)
        self.assertEqual(pom["phase"], "work")
        self.assertEqual(pom["cycle"], 0)
        self.assertEqual(pom["sessions"], 1)

    def test_auto_start_keeps_next_phase_running(self):
        pom = self.t["pomodoro"]
        pom["auto"] = True
        pom["running"] = True
        pom["deadline"] = 50.0
        B.tick_timers(self.t, 50.0, self.stats)
        self.assertEqual(pom["phase"], "break")
        self.assertTrue(pom["running"])
        self.assertEqual(pom["deadline"], 50.0 + 300.0)

    def test_toggle_pause_reset_skip_and_adjust(self):
        pom = self.t["pomodoro"]
        B.toggle_timer(self.t, 500.0)
        self.assertTrue(pom["running"])
        self.assertEqual(pom["deadline"], 500.0 + 1500.0)
        B.toggle_timer(self.t, 560.0)
        self.assertFalse(pom["running"])
        self.assertAlmostEqual(pom["remaining"], 1440.0, places=3)
        B.adjust_timer(self.t, 60.0, 600.0)
        self.assertEqual(pom["durations"]["work"], 26 * 60)
        B.adjust_timer(self.t, -60.0, 600.0)
        self.assertEqual(pom["durations"]["work"], 25 * 60)
        B.skip_pomodoro(self.t, 600.0)
        self.assertEqual(pom["phase"], "break")
        self.assertEqual(pom["remaining"], 300.0)
        B.reset_timer(self.t)
        self.assertEqual(pom["remaining"], 300.0)
        self.assertFalse(pom["running"])

    def test_countdown_and_stopwatch(self):
        self.t["mode"] = "countdown"
        cd = self.t["countdown"]
        cd["running"] = True
        cd["deadline"] = 12.0
        done = B.tick_timers(self.t, 12.0, self.stats)
        self.assertIn("countdown finished", done)
        self.assertFalse(cd["running"])
        self.t["mode"] = "stopwatch"
        B.toggle_timer(self.t, 100.0)
        self.assertTrue(self.t["stopwatch"]["running"])
        self.assertAlmostEqual(B.timer_remaining(self.t, "stopwatch", 110.0), 10.0, places=3)
        B.toggle_timer(self.t, 110.0)
        self.assertAlmostEqual(self.t["stopwatch"]["elapsed"], 10.0, places=3)

    def test_focus_settings_adjust_lengths_and_auto(self):
        pom = self.t["pomodoro"]
        B.adjust_setting(self.t, "work", 5, 0.0)
        self.assertEqual(pom["durations"]["work"], 30 * 60)
        self.assertEqual(pom["remaining"], 30 * 60.0)
        B.adjust_setting(self.t, "work", -100, 0.0)
        self.assertEqual(pom["durations"]["work"], 60)
        B.adjust_setting(self.t, "long_every", 2, 0.0)
        self.assertEqual(pom["long_every"], 6)
        B.adjust_setting(self.t, "auto", 1, 0.0)
        self.assertTrue(pom["auto"])
        self.assertEqual(B.setting_value_text(self.t, "auto"), "on")
        self.assertEqual(B.setting_value_text(self.t, "work"), "1 min")
        self.assertEqual(B.setting_value_text(self.t, "long_every"), "6 sessions")

    def test_settings_preserve_elapsed_when_phase_active(self):
        pom = self.t["pomodoro"]
        pom["remaining"] = 600.0
        B.pomodoro_set_minutes(self.t, "work", 30, 0.0)
        self.assertEqual(pom["durations"]["work"], 1800)
        self.assertEqual(pom["remaining"], 900.0)
        B.pomodoro_set_minutes(self.t, "break", 10, 0.0)
        self.assertEqual(pom["durations"]["break"], 600)
        self.assertEqual(pom["remaining"], 900.0)  # not the active phase


class StatsTests(unittest.TestCase):
    def test_last_days_streak_and_sync(self):
        today = date(2026, 12, 28)
        d = lambda n: (today - timedelta(days=n)).isoformat()  # noqa: E731
        stats = {"days": {
            d(0): {"sessions": 2, "focus_secs": 3000},
            d(1): {"sessions": 1, "focus_secs": 1500},
            d(2): {"sessions": 3, "focus_secs": 4500},
            d(4): {"sessions": 1, "focus_secs": 1500},
        }}
        self.assertEqual(B.stats_streak(stats, today), 3)
        # no session today yet: yesterday anchors the active streak
        stats2 = {"days": {d(1): {"sessions": 1, "focus_secs": 1500},
                            d(2): {"sessions": 1, "focus_secs": 1500}}}
        self.assertEqual(B.stats_streak(stats2, today), 2)
        self.assertEqual(B.stats_streak({"days": {}}, today), 0)
        last7 = B.stats_last_days(stats, today, 7)
        self.assertEqual(len(last7), 7)
        self.assertEqual(last7[-1][1], d(0))
        self.assertEqual(sum(x[2] for x in last7), 7)

        timers = {"pomodoro": {"day": d(5), "sessions": 2, "focus_secs": 3000}}
        merged = {"days": {}}
        self.assertTrue(B.sync_stats_from_timers(merged, timers))
        self.assertEqual(merged["days"][d(5)]["sessions"], 2)
        # higher existing stats are never lowered
        same = {"days": {d(5): {"sessions": 5, "focus_secs": 9000}}}
        self.assertFalse(B.sync_stats_from_timers(same, timers))
        self.assertEqual(same["days"][d(5)]["sessions"], 5)

    def test_stats_file_roundtrip(self):
        old = B.STATS_FILE
        try:
            B.STATS_FILE = Path(os.environ["HOME"]) / "stats-test.json"
            stats = B.default_stats()
            B.stats_record_session(stats, "2026-12-28", 1500)
            B.save_stats(stats)
            self.assertEqual(B.load_stats()["days"]["2026-12-28"]["sessions"], 1)
            B.STATS_FILE.write_text("not json", encoding="utf-8")
            self.assertEqual(B.load_stats(), {"days": {}})
        finally:
            B.STATS_FILE = old

    def test_sparkline_shape(self):
        pal = {k: "888888" for k in ("accent", "accent2", "accent_dim", "muted", "fg", "bg", "green", "yellow", "overlay")}
        bars, labels = B.history_sparkline({"days": {B.today_str(): {"sessions": 2, "focus_secs": 3000}}}, pal, pal["accent"])
        self.assertEqual(len(B.C.strip_ansi(bars)), 13)  # 7 glyphs + 6 spaces
        self.assertEqual(len(B.C.strip_ansi(labels)), 13)


class WeatherTests(unittest.TestCase):
    RAW = {
        "current_condition": [{
            "temp_C": "12", "FeelsLikeC": "10", "humidity": "77",
            "windspeedKmph": "14", "weatherDesc": [{"value": "Partly cloudy"}],
        }],
        "nearest_area": [{"areaName": [{"value": "Vienna"}], "country": [{"value": "Austria"}]}],
        "weather": [
            {"date": "2026-12-28", "maxtempC": "13", "mintempC": "4",
             "hourly": [{"weatherDesc": [{"value": "Cloudy"}]}]},
            {"date": "2026-12-29", "maxtempC": "9", "mintempC": "2",
             "hourly": [{"weatherDesc": [{"value": "Light rain"}]}]},
            {"date": "2026-12-30", "maxtempC": "7", "mintempC": "1",
             "hourly": [{"weatherDesc": [{"value": "Sunny"}]}]},
        ],
    }

    def test_parse_weather_forecast(self):
        data = B.parse_weather(self.RAW, "")
        self.assertEqual(data["city"], "Vienna")
        self.assertEqual(data["country"], "Austria")
        self.assertEqual(data["temp"], "12")
        self.assertEqual(data["desc"], "Partly cloudy")
        self.assertEqual(len(data["forecast"]), 3)
        self.assertEqual(data["forecast"][0]["wd"], "Mon")
        self.assertEqual(data["forecast"][1]["max"], "9")
        self.assertEqual(data["forecast"][2]["desc"], "Sunny")
        pal = {k: "888888" for k in ("accent", "accent2", "accent_dim", "muted", "fg", "bg", "green", "yellow", "overlay")}
        line = B.weather_forecast_line(data, pal, 80)
        plain = B.C.strip_ansi(line)
        self.assertIn("Mon", plain)
        self.assertIn("13°/4°", plain)
        self.assertIn("Wed", plain)
        self.assertEqual(B.weather_forecast_line(data, pal, 10), "")

    def test_weather_status(self):
        old = dict(B.WEATHER)
        try:
            B.WEATHER.update({"at": 0.0})
            text, col = B.weather_status_text(False, "offline")
            self.assertEqual(text, "offline · press w")
            self.assertEqual(col, "yellow")
            B.WEATHER["at"] = 123.0
            text, _ = B.weather_status_text(True, None)
            self.assertEqual(text, "refreshing…")
        finally:
            B.WEATHER.clear()
            B.WEATHER.update(old)


if __name__ == "__main__":
    unittest.main()
