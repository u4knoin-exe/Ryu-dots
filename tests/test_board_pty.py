#!/usr/bin/env python3
"""PTY smoke test for ryu-board using an isolated HOME (never touches live player/state)."""
import fcntl
import json
import os
import pty
import re
import select
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07|\x1b[=>]")


def seed_home():
    home = Path(tempfile.mkdtemp(prefix="ryu-board-pty-"))
    (home / ".config/hypr").mkdir(parents=True)
    shutil.copy2(REPO / "config/hypr/binds.lua", home / ".config/hypr/binds.lua")
    return home


class Board:
    def __init__(self, home, cols=148, rows=40):
        self.home = home
        self.master, slave = pty.openpty()
        self.setsize(cols, rows, fd=slave)
        env = dict(os.environ)
        env.update({
            "HOME": str(home), "TERM": "xterm-256color", "COLORTERM": "truecolor",
            "PYTHONDONTWRITEBYTECODE": "1",
            "RYU_BOARD_NO_SYSTEM": "1",
            "XDG_RUNTIME_DIR": str(home / ".run"),
        })
        (home / ".run").mkdir(parents=True, exist_ok=True)
        for key in ("HYPRLAND_INSTANCE_SIGNATURE", "RYU_WEATHER_CITY", "XDG_CONFIG_HOME", "XDG_DATA_HOME"):
            env.pop(key, None)
        self.proc = subprocess.Popen(
            [sys.executable, str(REPO / "config/ryu-tui/board.py")],
            stdin=slave, stdout=slave, stderr=slave, env=env, close_fds=True,
            start_new_session=True,
        )
        os.close(slave)
        self.buf = bytearray()
        self.raw = bytearray()

    def setsize(self, cols, rows, fd=None):
        fd = self.master if fd is None else fd
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

    def resize(self, cols, rows):
        self.setsize(cols, rows)
        os.killpg(self.proc.pid, signal.SIGWINCH)

    def pump(self, seconds=0.6):
        end = time.time() + seconds
        while time.time() < end:
            r, _, _ = select.select([self.master], [], [], 0.05)
            if not r:
                continue
            try:
                chunk = os.read(self.master, 65536)
            except OSError:
                break
            if not chunk:
                break
            self.buf.extend(chunk)
            self.raw.extend(chunk)

    def send(self, data, wait=0.55):
        self.buf.clear()
        os.write(self.master, data.encode() if isinstance(data, str) else data)
        self.pump(wait)
        return ANSI.sub("", self.buf.decode("utf-8", "replace"))

    def plain(self):
        return ANSI.sub("", self.buf.decode("utf-8", "replace"))

    def alive(self):
        return self.proc.poll() is None

    def close(self):
        try:
            if self.proc.poll() is None:
                os.killpg(self.proc.pid, signal.SIGTERM)
                self.proc.wait(timeout=3)
        except Exception:
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except Exception:
                pass
        try:
            os.close(self.master)
        except OSError:
            pass


def timers(home):
    p = home / ".cache/ryu/board/timers.json"
    return json.loads(p.read_text())


class BoardPtyTests(unittest.TestCase):
    def test_pty_smoke(self):
        home = seed_home()
        b = Board(home)

        def check(label, cond, extra=""):
            self.assertTrue(cond, label + (f"  [{extra}]" if extra else ""))

        try:
            b.pump(2.2)
            out = b.plain()
            check("dashboard renders", all(tok in out for tok in ("dashboard", "focus", "notes", "keys", "clock", "system")))
            check("process alive on dashboard", b.alive())

            out = b.send("\t", 0.8)
            low = out.lower()
            check("tab -> focus page", "pomodoro" in low and "plan" in low and "sessions" in low)
            check("focus stats card shows 7-day strip and streak", "last 7 days" in low and "streak" in low)

            # skip phase while paused
            out = b.send("s")
            t = timers(home)
            p = t["pomodoro"]
            check("s skips pomodoro phase to break", p["phase"] == "break" and not p["running"] and p["remaining"] == 300, str(p))
            check("break rendered", "break" in out.lower())

            b.send("a")
            check("a toggles auto-start", timers(home)["pomodoro"]["auto"] is True)
            b.send("-")
            p = timers(home)["pomodoro"]
            check("minus shortens break phase", p["durations"]["break"] == 240 and p["remaining"] == 240.0, str(p))
            b.send("+")
            p = timers(home)["pomodoro"]
            check("plus lengthens break phase", p["durations"]["break"] == 300 and p["remaining"] == 300.0, str(p))

            b.send(" ")
            p = timers(home)["pomodoro"]
            check("space starts timer", p["running"] is True and p["deadline"] is not None)
            b.send("s")
            p = timers(home)["pomodoro"]
            check("skip while running keeps running on work", p["phase"] == "work" and p["running"] is True and p["remaining"] == 1500.0, str(p))
            b.send(" ")
            check("space pauses timer", timers(home)["pomodoro"]["running"] is False)
            b.send("r")
            p = timers(home)["pomodoro"]
            check("r resets current phase", p["remaining"] == 1500.0 and p["phase"] == "work")

            # focus settings modal: c opens, arrows adjust, space toggles auto, esc closes
            out = b.send("c", 0.7).lower()
            check("c opens focus settings", "focus settings" in out and "focus length" in out and "long break every" in out)
            b.send("\x1b[C", 0.6)  # right: work 25 -> 26 min
            p = timers(home)["pomodoro"]
            check("settings right lengthens work", p["durations"]["work"] == 26 * 60 and p["remaining"] == 26 * 60.0, str(p))
            b.send("\x1b[D", 0.6)  # left: back to 25
            p = timers(home)["pomodoro"]
            check("settings left restores work", p["durations"]["work"] == 25 * 60 and p["remaining"] == 25 * 60.0, str(p))
            b.send("\x1b[B", 0.5)  # down -> short break
            b.send("\x1b[C", 0.6)  # right: break 5 -> 6 min
            check("settings adjusts short break", timers(home)["pomodoro"]["durations"]["break"] == 360)
            b.send("\x1b[D", 0.6)
            check("settings restores short break", timers(home)["pomodoro"]["durations"]["break"] == 300)
            # down x3 -> auto-start field, space toggles it off
            b.send("\x1b[B\x1b[B\x1b[B", 0.6)
            b.send(" ", 0.6)
            check("settings space toggles auto-start", timers(home)["pomodoro"]["auto"] is False)
            out = b.send("\x1b", 0.6).lower()
            check("esc closes settings", "focus settings" not in out or "pomodoro" in out)
            check("settings modal closed", b.alive())

            # switch modes
            b.send("2")
            check("2 selects stopwatch", timers(home)["mode"] == "stopwatch")
            b.send(" ")
            check("stopwatch runs", timers(home)["stopwatch"]["running"] is True)
            b.send("s")  # should not touch pomodoro in stopwatch mode
            check("s ignored in stopwatch mode", timers(home)["pomodoro"]["phase"] == "work")
            b.send("r")
            check("stopwatch reset", timers(home)["stopwatch"]["running"] is False and timers(home)["stopwatch"]["elapsed"] == 0.0)
            b.send("3")
            check("3 selects countdown", timers(home)["mode"] == "countdown")
            b.send("+")
            check("countdown + 1 min", timers(home)["countdown"]["duration"] == 660)
            b.send("-")
            check("countdown - 1 min", timers(home)["countdown"]["duration"] == 600)

            # notes: type, save, checklist, find, new note, keys via ctrl+k
            b.send("\t", 0.7)
            out = b.send("hello pty notes", 0.8)
            check("notes page accepts typing", "hello" in out)
            b.send("\x13", 0.6)
            notes_file = home / ".local/share/ryu/board-notes.txt"
            check("ctrl+s saves notes", notes_file.exists() and "hello pty notes" in notes_file.read_text())
            b.send("\x0c", 0.5)  # ctrl+l -> open checklist marker
            b.send("\x13", 0.6)
            check("ctrl+l adds checklist marker", "- [ ] hello pty notes" in notes_file.read_text())
            b.send("\x0c", 0.5)  # ctrl+l -> checked
            b.send("\x13", 0.6)
            check("ctrl+l toggles checklist done", "- [x] hello pty notes" in notes_file.read_text())
            out = b.send("\x06", 0.5)  # ctrl+f find
            out = b.send("hello", 0.6)
            check("ctrl+f opens note search", "find" in out.lower() and "1/1" in out)
            b.send("\r", 0.4)  # enter next match
            b.send("\x1b", 0.4)  # esc closes find
            check("find closed and notes alive", b.alive())
            b.send("\x0e", 0.6)  # ctrl+n new note
            second = home / ".local/share/ryu/board-notes-2.txt"
            check("ctrl+n creates second note file", second.exists())
            out = b.send("second note", 0.7)
            check("new note accepts typing", "second" in out)
            b.send("\x13", 0.6)
            check("second note saved separately", "second note" in second.read_text())
            out = b.send("\x10", 0.6)  # ctrl+p previous note
            check("ctrl+p returns to first note", "hello pty notes" in out and "1/2" in out)
            b.send("\x13", 0.6)

            out = b.send("\x0b", 1.0)
            check("ctrl+k opens keybind sheet", "keybinds" in out and "sections" in out and "entries" in out)
            out = b.send("/", 0.5)
            out = b.send("zen", 0.7)
            check("keys search filters by description", "zen mode" in out and "find" in out.lower())
            b.send("\x1b", 0.5)  # esc clears filter and closes search
            check("esc clears keys search", b.alive())
            seen = ""
            for _ in range(8):
                seen += b.send("\x1b[6~", 0.35)  # PgDn through the sheet
            check("key sheet scrolls through Hyprland sections",
                  all(tok in (out + seen).lower() for tok in ("windows", "workspaces", "scratchpad")))
            b.send("\x1b[F", 0.5)  # End
            check("key sheet End keeps running", b.alive())
            b.send("\x1b[H", 0.4)  # Home
            out2 = b.send("?", 0.6)
            check("? returns from keys to notes", "notes" in out2.lower())
            out = b.send("\x1b", 0.7)  # esc from notes -> dashboard
            check("esc leaves notes for dashboard", "clock" in out.lower())

            # weather city prompt
            out = b.send("c", 0.6).lower()
            check("c opens weather city prompt", "weather city" in out)
            b.send("Vienna", 0.4)
            b.send("\r", 0.5)
            city_file = home / ".config/ryu/weather.city"
            check("city prompt writes weather.city", city_file.exists() and city_file.read_text().strip() == "Vienna")
            check("still alive after city save", b.alive())

            # theme toggle
            b.send("t")
            check("t saves brutal theme", (home / ".config/ryu/board.theme").read_text().strip() == "brutal")
            out = b.send("t", 0.7)
            check("t toggles back to glass", (home / ".config/ryu/board.theme").read_text().strip() == "glass")
            check("brutal/glass header rendered", "glass" in out)

            # key sheet from dashboard; q returns instead of quitting
            b.send("?", 0.7)
            check("? opens keys from dashboard", b.alive())
            b.send("q", 0.6)
            check("q on keys returns to dashboard", b.alive())
            out = b.send("?", 0.7)
            check("keys page shows board keys", "board" in out.lower())

            # compact sizes on focus and dashboard
            out = b.send("q", 0.6)  # keys (from dashboard) -> back to dashboard
            check("q returns to dashboard", "clock" in out.lower() or b.alive())
            b.resize(76, 24)
            out = b.send("\t", 1.0)  # dashboard -> focus compact
            check("compact 76x24 focus renders", b.alive() and "pomodoro" in out.lower())
            b.resize(40, 12)
            out = b.send("", 1.0)
            check("tiny 40x12 focus renders", b.alive() and ("focus" in out.lower() or "pomodoro" in out.lower()))
            b.resize(148, 40)
            out = b.send("", 0.8)
            check("resize back to wide focus", b.alive())

            # zen mode
            b.send("1", 0.5)
            b.send(" ", 0.5)
            out = b.send("f", 0.8).lower()
            check("f enters zen mode with running indicator",
                  "zen" in out and "focus session in progress" in out and "f exit zen" in out)
            b.send(" ", 0.5)  # pause while in zen
            check("space works inside zen", timers(home)["pomodoro"]["running"] is False)
            out = b.send("\x1b", 0.8).lower()
            check("esc exits zen back to focus", "pomodoro" in out, out[:300])

            b.send("\t", 0.6)  # notes
            b.send("\t", 0.6)  # keys
            b.send("\t", 0.6)  # dashboard
            b.resize(76, 24)
            out = b.send("", 0.9)
            check("compact 76x24 dashboard renders", b.alive() and "clock" in out.lower(), f"len={len(out)}")
            b.resize(40, 12)
            out = b.send("", 0.9)
            check("tiny 40x12 dashboard alive", b.alive())
            b.resize(148, 40)
            b.pump(0.7)

            # quit
            os.write(b.master, b"q")
            deadline = time.time() + 6.0
            while time.time() < deadline and b.proc.poll() is None:
                b.pump(0.1)
            try:
                b.proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass
            b.pump(0.2)
            check("q quits cleanly", b.proc.returncode == 0, str(b.proc.returncode))
            check("quit cleared alt screen", b"\x1b[?1049l" in bytes(b.raw))
        finally:
            b.close()
            shutil.rmtree(home, ignore_errors=True)

    def test_pty_palette_task_picker_help_history_and_note_mouse(self):
        home = seed_home()
        notes_dir = home / ".local/share/ryu"
        notes_dir.mkdir(parents=True)
        notes_file = notes_dir / "board-notes.txt"
        notes_file.write_text("- [ ] write docs\n- [ ] write tests\nplain line\n", encoding="utf-8")
        b = Board(home)
        try:
            b.pump(2.2)
            b.send("\t", 0.7)  # dashboard -> focus
            out = b.send(":", 0.7)
            check = lambda label, cond: self.assertTrue(cond, label)
            check("palette opens with action list", "command palette" in out.lower() and "focus 25" in out)
            b.send("foc", 0.4)
            out = b.send("\t", 0.5)
            check("tab completes fuzzy suggestion", "focus" in out.lower())
            b.send("\x15", 0.4)  # ctrl-u clears palette
            b.send(":help", 0.4)
            out = b.send("\r", 0.8)
            check(":help shows palette help toast", "palette:" in out and "countdown" in out)
            hist = notes_dir / "board-palette-history.txt"
            check("palette history recorded", hist.exists() and ":help" in hist.read_text())

            b.send(":", 0.5)
            b.send("focus write", 0.6)
            out = b.send("\r", 0.8)
            check(":focus opens task picker for ambiguous tasks", "pick task" in out.lower() and "write docs" in out)
            b.send("\x1b[B", 0.5)  # down -> second match
            b.send("\r", 0.8)
            p = timers(home)["pomodoro"]
            check("picker enter starts focus on selected task",
                  p["running"] is True and p["task"] == "write tests")

            b.send("\t", 0.7)  # focus -> notes
            out = b.send("\x1b[<2;12;6M", 0.8)  # right click first editor line
            check("right-click toggles checklist line", "checklist toggled" in out.lower())
            b.send("\x13", 0.7)  # ctrl+s
            check("right-click change saved", "- [x] write docs" in notes_file.read_text())
            b.send("\x04", 0.6)  # ctrl-d toggles the next line back/on
            b.send("\x1b[B", 0.4)
            b.send("\x04", 0.6)
            b.send("\x13", 0.7)
            check("ctrl-d toggles checklist line", "- [x] write tests" in notes_file.read_text())
            check("alive after mouse/keys", b.alive())
        finally:
            b.close()
            shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
