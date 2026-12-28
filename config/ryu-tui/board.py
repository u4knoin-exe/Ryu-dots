#!/usr/bin/env python3
"""ryu-board: keyboard-first dashboard overlay.

Pages (Tab / Shift+Tab):
  dashboard  clock + month calendar, weather, now playing, CPU/GPU/temp, memory, battery
  focus      pomodoro (cycles, long breaks, auto-start, skip), stopwatch and countdown
  notes      a quick persistent notepad
  keys       full keybind sheet: board, Hyprland (parsed from binds.lua), overlays

Keys: ? opens the keybind sheet (Ctrl+K in notes, / searches it), Ctrl+T toggles
the glass / brutal card theme (t on dashboard & keys), : opens the command
palette (math, timers, ryu actions), w refreshes weather, c sets the weather
city on the dashboard or opens focus settings on the focus page, f toggles zen
mode, space controls playback on the dashboard and the active timer on focus
(s skips a pomodoro phase, t cycles the active note task, d/n/v toggle DND,
night light and mute, a toggles auto-start, +/- adjusts the phase length by
one minute). Notes support multiple slots (Ctrl+N, Ctrl+O/P), checklists
(Ctrl+L), Markdown preview (Ctrl+G), rename/delete/export (Ctrl+R/X/E) and
live search (Ctrl+F).
"""
from __future__ import annotations

import ast
import calendar
import json
import math
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

CONFIG_DIR = Path.home() / ".config" / "ryu"
STATE_DIR = Path.home() / ".cache" / "ryu" / "board"
NOTES_FILE = Path.home() / ".local" / "share" / "ryu" / "board-notes.txt"
THEME_FILE = CONFIG_DIR / "board.theme"
CITY_FILE = CONFIG_DIR / "weather.city"
WEATHER_CACHE = STATE_DIR / "weather.json"
TIMER_FILE = STATE_DIR / "timers.json"
STATS_FILE = NOTES_FILE.parent / "board-stats.json"
NOTES_TAB = CONFIG_DIR / "notes.tab"
NOTES_NAMES = CONFIG_DIR / "notes.names.json"
NOTES_EXPORT = NOTES_FILE.parent / "board-notes-export.md"
DND_STATE = CONFIG_DIR / "dnd.state"
PALETTE_HISTORY = NOTES_FILE.parent / "board-palette-history.txt"
BIN_DIR = Path(__file__).resolve().parents[2] / "bin"
ART_CACHE = STATE_DIR / "art"

for _d in (CONFIG_DIR, STATE_DIR, ART_CACHE, NOTES_FILE.parent):
    _d.mkdir(parents=True, exist_ok=True)

DEFAULT_NOTES = ""
MODES = ("pomodoro", "stopwatch", "countdown")
MODE_LABELS = {"pomodoro": "POMODORO", "stopwatch": "STOPWATCH", "countdown": "COUNTDOWN"}
PAGES = ("dashboard", "focus", "notes", "keys")

LOCK = threading.RLock()
STOP = threading.Event()

WEATHER: dict = {"data": None, "error": None, "fetching": False, "at": 0.0, "attempt": 0.0}
STATS: dict = {
    "cpu": None, "mem": None, "swap": None, "temp": None, "temp_label": "",
    "gpu": None, "gpu_temp": None, "battery": None, "bat_status": "",
    "uptime": 0.0, "load": (0.0, 0.0, 0.0), "cores": os.cpu_count() or 1,
}
ART: dict = {"key": "", "path": None, "fetching": ""}
ART_LOCK = threading.Lock()


# --------------------------------------------------------------------------- persistence

def read_text(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return default


def load_theme() -> str:
    t = read_text(THEME_FILE).strip()
    return t if t in ("glass", "brutal") else "glass"


def save_theme(theme: str) -> None:
    try:
        THEME_FILE.write_text(theme + "\n", encoding="utf-8")
    except OSError:
        pass


def notes_path(slot: int = 0) -> Path:
    if slot <= 0:
        return NOTES_FILE
    return NOTES_FILE.with_name(f"board-notes-{slot + 1}.txt")


def note_slots() -> list[int]:
    """All existing note slots: 0 is the original board-notes.txt, then board-notes-2.txt..."""
    slots = {0}
    try:
        for p in NOTES_FILE.parent.glob("board-notes-*.txt"):
            m = re.match(r"^board-notes-(\d+)\.txt$", p.name)
            if m and int(m.group(1)) >= 2:
                slots.add(int(m.group(1)) - 1)
    except OSError:
        pass
    return sorted(slots)


def load_note_tab() -> int:
    try:
        return max(0, int(read_text(NOTES_TAB, "0").strip() or "0"))
    except ValueError:
        return 0


def save_note_tab(slot: int) -> None:
    try:
        NOTES_TAB.write_text(f"{max(0, int(slot))}\n", encoding="utf-8")
    except OSError:
        pass


def load_notes(slot: int = 0) -> list[str]:
    raw = read_text(notes_path(slot), DEFAULT_NOTES)
    lines = raw.split("\n")
    if lines and lines[-1] == "" and len(lines) > 1:
        lines.pop()
    return lines or [""]


def save_notes(lines: list[str], slot: int = 0) -> bool:
    try:
        NOTES_FILE.parent.mkdir(parents=True, exist_ok=True)
        target = notes_path(slot)
        tmp = target.with_name(target.name + ".tmp")
        tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        tmp.replace(target)
        return True
    except OSError:
        return False


def load_note_names() -> dict[int, str]:
    try:
        raw = json.loads(read_text(NOTES_NAMES, "{}"))
    except ValueError:
        return {}
    names: dict[int, str] = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            try:
                slot = int(k)
            except (TypeError, ValueError):
                continue
            name = str(v).strip()
            if slot >= 0 and name:
                names[slot] = name[:32]
    return names


def save_note_names(names: dict[int, str]) -> None:
    try:
        NOTES_NAMES.parent.mkdir(parents=True, exist_ok=True)
        clean = {str(k): str(v).strip()[:32] for k, v in sorted(names.items()) if str(v).strip()}
        tmp = NOTES_NAMES.with_name(NOTES_NAMES.name + ".tmp")
        tmp.write_text(json.dumps(clean), encoding="utf-8")
        tmp.replace(NOTES_NAMES)
    except OSError:
        pass


def note_name(slot: int) -> str:
    return load_note_names().get(int(slot), "")


def set_note_name(slot: int, name: str) -> None:
    names = load_note_names()
    slot = int(slot)
    clean = " ".join(str(name).split())[:32]
    if clean:
        names[slot] = clean
    else:
        names.pop(slot, None)
    save_note_names(names)


def delete_note_slot(slot: int) -> tuple[list[int], int]:
    """Delete a note slot, shift later slots down to keep numbering compact; returns (slots, next_slot)."""
    slot = max(0, int(slot))
    slots = note_slots()
    if slot not in slots:
        return slots, min(slot, max(slots))
    max_slot = max(slots)
    if slot == 0 and max_slot == 0:
        save_notes([""], 0)
    else:
        for t in range(slot + 1, max_slot + 1):
            src = notes_path(t)
            dest = notes_path(t - 1)
            try:
                if src.exists():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    src.replace(dest)
            except OSError:
                pass
        if slot == max_slot:
            try:
                notes_path(slot).unlink()
            except OSError:
                pass
    names = load_note_names()
    shifted: dict[int, str] = {}
    for old_slot, name in names.items():
        if old_slot < slot:
            shifted[old_slot] = name
        elif old_slot > slot:
            shifted[old_slot - 1] = name
    save_note_names(shifted)
    new_slots = note_slots()
    target = min(slot, max(new_slots))
    if target not in new_slots:
        target = max(new_slots)
    return new_slots, target


def export_notes() -> Path | None:
    """Write every note slot as one Markdown file (renamed slots included)."""
    names = load_note_names()
    chunks = ["# Ryu notes export", "", f"_exported {datetime.now().strftime('%Y-%m-%d %H:%M')}_", ""]
    for slot in note_slots():
        lines = load_notes(slot)
        label = names.get(slot) or f"Note {slot + 1}"
        chunks.append(f"## {label}")
        chunks.append("")
        content = list(lines)
        while content and content[-1] == "":
            content.pop()
        chunks.extend(content or [""])
        chunks.append("")
    try:
        NOTES_EXPORT.parent.mkdir(parents=True, exist_ok=True)
        tmp = NOTES_EXPORT.with_name(NOTES_EXPORT.name + ".tmp")
        tmp.write_text("\n".join(chunks).rstrip() + "\n", encoding="utf-8")
        tmp.replace(NOTES_EXPORT)
        return NOTES_EXPORT
    except OSError:
        return None


def load_tasks() -> list[str]:
    """Open checklist items from every note slot, in note order."""
    out: list[str] = []
    seen: set[str] = set()
    for slot in note_slots():
        for line in load_notes(slot):
            if checklist_state(line) != "open":
                continue
            task = line[len(CHECK_PREFIX):].strip()
            if task and task not in seen:
                seen.add(task)
                out.append(task)
    return out


def ensure_task(timers: dict, tasks: list[str] | None = None) -> str:
    tasks = load_tasks() if tasks is None else list(tasks)
    pom = timers["pomodoro"]
    cur = str(pom.get("task", "") or "")
    if cur and cur not in tasks:
        pom["task"] = ""
        cur = ""
    return cur


def cycle_task(timers: dict, step: int = 1, tasks: list[str] | None = None) -> str:
    tasks = load_tasks() if tasks is None else list(tasks)
    pom = timers["pomodoro"]
    if not tasks:
        pom["task"] = ""
        return ""
    cur = str(pom.get("task", "") or "")
    if cur in tasks:
        idx = (tasks.index(cur) + (1 if step >= 0 else -1)) % len(tasks)
    else:
        idx = 0 if step >= 0 else len(tasks) - 1
    pom["task"] = tasks[idx]
    return tasks[idx]


# --------------------------------------------------------------------------- notes helpers

CHECK_PREFIX = "- [ ]"
CHECK_DONE = "- [x]"


def checklist_state(line: str) -> str | None:
    low = line.lower()
    if low.startswith(CHECK_DONE):
        return "done"
    if low.startswith(CHECK_PREFIX):
        return "open"
    return None


def toggle_checklist_line(line: str) -> str:
    low = line.lower()
    if low.startswith(CHECK_DONE):
        return CHECK_PREFIX + line[len(CHECK_DONE):]
    if low.startswith(CHECK_PREFIX):
        return CHECK_DONE + line[len(CHECK_PREFIX):]
    return "- [ ] " + line


def note_find_matches(lines: list[str], query: str) -> list[tuple[int, int]]:
    if not query:
        return []
    q = query.lower()
    out: list[tuple[int, int]] = []
    for row, line in enumerate(lines):
        low = line.lower()
        pos = 0
        while True:
            idx = low.find(q, pos)
            if idx < 0:
                break
            out.append((row, idx))
            pos = idx + max(1, len(q))
    return out


def jump_to_match(ui: dict) -> bool:
    matches = note_find_matches(ui["notes"], ui.get("find_query", ""))
    if not matches:
        ui["find_idx"] = 0
        ui["find_total"] = 0
        return False
    idx = int(ui.get("find_idx", 0)) % len(matches)
    ui["find_idx"] = idx
    ui["find_total"] = len(matches)
    row, col = matches[idx]
    ui["cur_row"] = max(0, min(row, len(ui["notes"]) - 1))
    ui["cur_col"] = col
    return True


# --------------------------------------------------------------------------- focus history

def default_stats() -> dict:
    return {"days": {}}


def load_stats() -> dict:
    stats = default_stats()
    try:
        data = json.loads(read_text(STATS_FILE, "{}"))
    except ValueError:
        return stats
    if not isinstance(data, dict) or not isinstance(data.get("days"), dict):
        return stats
    for day, entry in data["days"].items():
        if not isinstance(day, str) or not re.match(r"^\d{4}-\d{2}-\d{2}$", day):
            continue
        if not isinstance(entry, dict):
            continue
        try:
            sessions = max(0, int(entry.get("sessions", 0)))
            focus_secs = max(0, int(entry.get("focus_secs", 0)))
        except (TypeError, ValueError):
            continue
        if sessions or focus_secs:
            stats["days"][day] = {"sessions": sessions, "focus_secs": focus_secs}
    raw_tasks = data.get("tasks")
    tasks: dict[str, dict] = {}
    if isinstance(raw_tasks, dict):
        for task, entry in raw_tasks.items():
            if not isinstance(task, str) or not task.strip() or not isinstance(entry, dict):
                continue
            try:
                sessions = max(0, int(entry.get("sessions", 0)))
                focus_secs = max(0, int(entry.get("focus_secs", 0)))
            except (TypeError, ValueError):
                continue
            if not sessions and not focus_secs:
                continue
            last = str(entry.get("last", "") or "")
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", last):
                last = ""
            tasks[task[:120]] = {"sessions": sessions, "focus_secs": focus_secs, "last": last}
    if tasks:
        stats["tasks"] = tasks
    return stats


def save_stats(stats: dict) -> None:
    try:
        STATS_FILE.parent.mkdir(parents=True, exist_ok=True)
        days = sorted(stats.get("days", {}).items())[-400:]
        tasks: dict[str, dict] = {}
        for task, entry in (stats.get("tasks") or {}).items():
            if not isinstance(entry, dict):
                continue
            tasks[str(task)[:120]] = {
                "sessions": int(entry.get("sessions", 0)),
                "focus_secs": int(entry.get("focus_secs", 0)),
                "last": str(entry.get("last", "") or ""),
            }
        tmp = STATS_FILE.with_name(STATS_FILE.name + ".tmp")
        tmp.write_text(json.dumps({"days": dict(days), "tasks": tasks}), encoding="utf-8")
        tmp.replace(STATS_FILE)
    except OSError:
        pass


def stats_record_session(stats: dict, day: str, focus_secs: int, task: str = "") -> None:
    days = stats.setdefault("days", {})
    entry = days.setdefault(day, {"sessions": 0, "focus_secs": 0})
    entry["sessions"] = int(entry.get("sessions", 0)) + 1
    entry["focus_secs"] = int(entry.get("focus_secs", 0)) + max(0, int(focus_secs))
    task = str(task or "").strip()[:120]
    if task:
        tasks = stats.setdefault("tasks", {})
        tentry = tasks.setdefault(task, {"sessions": 0, "focus_secs": 0, "last": ""})
        tentry["sessions"] = int(tentry.get("sessions", 0)) + 1
        tentry["focus_secs"] = int(tentry.get("focus_secs", 0)) + max(0, int(focus_secs))
        tentry["last"] = day


def sync_stats_from_timers(stats: dict, timers: dict) -> bool:
    """Merge today's counters from an older timers file into the stats history."""
    pom = timers.get("pomodoro", {})
    day = str(pom.get("day") or today_str())
    sessions = int(pom.get("sessions", 0))
    focus_secs = int(pom.get("focus_secs", 0))
    if sessions <= 0 and focus_secs <= 0:
        return False
    entry = stats.setdefault("days", {}).setdefault(day, {"sessions": 0, "focus_secs": 0})
    changed = False
    if entry["sessions"] < sessions:
        entry["sessions"] = sessions
        changed = True
    if entry["focus_secs"] < focus_secs:
        entry["focus_secs"] = focus_secs
        changed = True
    return changed


def stats_last_days(stats: dict, today: date | None = None, n: int = 7) -> list[tuple[str, str, int, int]]:
    today = today or datetime.now().date()
    days = stats.get("days", {})
    out: list[tuple[str, str, int, int]] = []
    for back in range(n - 1, -1, -1):
        d = today - timedelta(days=back)
        key = d.isoformat()
        entry = days.get(key) or {}
        out.append((d.strftime("%a")[0], key, int(entry.get("sessions", 0)), int(entry.get("focus_secs", 0))))
    return out


def stats_streak(stats: dict, today: date | None = None) -> int:
    """Consecutive days with at least one finished focus session (today or yesterday may anchor it)."""
    today = today or datetime.now().date()
    days = stats.get("days", {})

    def active(d: date) -> bool:
        return int((days.get(d.isoformat()) or {}).get("sessions", 0)) > 0

    cur = today if active(today) else today - timedelta(days=1)
    streak = 0
    while active(cur):
        streak += 1
        cur -= timedelta(days=1)
    return streak


def history_sparkline(stats: dict, pal: dict, tone: str, today: date | None = None) -> tuple[str, str]:
    """Return (bars, weekday initials) ANSI strings for the last seven days."""
    days = stats_last_days(stats, today, 7)
    peak = max((s for _, _, s, _ in days), default=0)
    levels = "▁▂▃▄▅▆▇█"
    bars: list[str] = []
    labels: list[str] = []
    last = len(days) - 1
    for i, (wd, _, sessions, _) in enumerate(days):
        if sessions <= 0:
            ch, col = "·", pal["accent_dim"]
        else:
            lvl = 7 if peak <= 1 else int(round((sessions / peak) * 7))
            ch = levels[max(0, min(7, lvl))]
            col = pal["accent2"] if i == last else tone
        bars.append(C.paint(ch, col, bold=sessions > 0))
        labels.append(C.paint(wd, pal["accent"] if i == last else pal["accent_dim"],
                              bold=i == last))
    return " ".join(bars), " ".join(labels)


def top_task_stats(stats: dict | None, limit: int = 2) -> list[tuple[str, int, int]]:
    """Top tasks by focus time: [(task, sessions, focus_secs), ...]."""
    if not isinstance(stats, dict) or limit <= 0:
        return []
    raw = stats.get("tasks")
    if not isinstance(raw, dict):
        return []
    rows: list[tuple[str, int, int]] = []
    for name, entry in raw.items():
        if not isinstance(name, str) or not name.strip() or not isinstance(entry, dict):
            continue
        try:
            sessions = max(0, int(entry.get("sessions", 0) or 0))
            focus = max(0, int(entry.get("focus_secs", 0) or 0))
        except (TypeError, ValueError):
            continue
        if sessions <= 0 and focus <= 0:
            continue
        rows.append((name.strip(), sessions, focus))
    rows.sort(key=lambda r: (-r[2], -r[1], r[0].lower()))
    return rows[:limit]


POMODORO_MIN = 60.0
POMODORO_MAX = 180 * 60.0


def today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def default_timers() -> dict:
    return {
        "mode": "pomodoro",
        "pomodoro": {
            "phase": "work", "remaining": 25 * 60.0, "running": False, "deadline": None,
            "durations": {"work": 25 * 60, "break": 5 * 60, "long": 15 * 60},
            "cycle": 0, "long_every": 4, "auto": False,
            "sessions": 0, "focus_secs": 0, "day": today_str(),
            "task": "", "dnd_auto": False, "dnd_prev": False,
        },
        "stopwatch": {"elapsed": 0.0, "running": False, "since": None},
        "countdown": {"remaining": 10 * 60.0, "running": False, "deadline": None, "duration": 10 * 60},
    }


def pomodoro_roll_day(pom: dict) -> None:
    today = today_str()
    if pom.get("day") != today:
        pom["day"] = today
        pom["sessions"] = 0
        pom["focus_secs"] = 0


def load_timers() -> dict:
    t = default_timers()
    try:
        data = json.loads(read_text(TIMER_FILE, "{}"))
        if not isinstance(data, dict):
            return t
        if data.get("mode") in MODES:
            t["mode"] = data["mode"]
        now = time.time()
        for key in ("pomodoro", "countdown"):
            src = data.get(key)
            if not isinstance(src, dict):
                continue
            dst = t[key]
            if key == "pomodoro":
                if src.get("phase") in ("work", "break", "long"):
                    dst["phase"] = src["phase"]
                durs = src.get("durations")
                if isinstance(durs, dict):
                    for p in ("work", "break", "long"):
                        try:
                            dst["durations"][p] = int(max(POMODORO_MIN, min(POMODORO_MAX, int(durs.get(p, dst["durations"][p])))))
                        except (TypeError, ValueError):
                            pass
                try:
                    dst["long_every"] = max(2, min(12, int(src.get("long_every", dst["long_every"]))))
                except (TypeError, ValueError):
                    pass
                try:
                    dst["cycle"] = max(0, min(dst["long_every"], int(src.get("cycle", 0))))
                except (TypeError, ValueError):
                    pass
                dst["auto"] = bool(src.get("auto", False))
                dst["task"] = str(src.get("task", "") or "")[:120]
                dst["dnd_auto"] = bool(src.get("dnd_auto", False))
                dst["dnd_prev"] = bool(src.get("dnd_prev", False))
                try:
                    dst["sessions"] = max(0, int(src.get("sessions", 0)))
                    dst["focus_secs"] = max(0, int(src.get("focus_secs", 0)))
                except (TypeError, ValueError):
                    pass
                dst["day"] = str(src.get("day", "") or "")
            try:
                if src.get("running") and src.get("deadline") is not None:
                    dst["remaining"] = max(0.0, float(src["deadline"]) - now)
                    dst["running"] = True
                    dst["deadline"] = float(src["deadline"])
                else:
                    dst["remaining"] = max(0.0, float(src.get("remaining", dst["remaining"])))
            except (TypeError, ValueError):
                pass
            if key == "countdown":
                try:
                    dst["duration"] = max(60, int(src.get("duration", dst["duration"])))
                except (TypeError, ValueError):
                    pass
        sw = data.get("stopwatch")
        if isinstance(sw, dict):
            try:
                dst = t["stopwatch"]
                dst["elapsed"] = max(0.0, float(sw.get("elapsed", 0.0)))
                if sw.get("running") and sw.get("since") is not None:
                    dst["elapsed"] += max(0.0, now - float(sw["since"]))
                    dst["since"] = now
                    dst["running"] = True
            except (TypeError, ValueError):
                pass
    except (ValueError, OSError):
        pass
    pomodoro_roll_day(t["pomodoro"])
    return t


def save_timers(t: dict) -> None:
    try:
        tmp = TIMER_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(t), encoding="utf-8")
        tmp.replace(TIMER_FILE)
    except OSError:
        pass


# --------------------------------------------------------------------------- timers

def timer_remaining(t: dict, key: str, now: float) -> float:
    st = t[key]
    if key == "stopwatch":
        val = float(st.get("elapsed", 0.0))
        if st.get("running") and st.get("since"):
            val += max(0.0, now - float(st["since"]))
        return val
    if st.get("running") and st.get("deadline"):
        return max(0.0, float(st["deadline"]) - now)
    return max(0.0, float(st.get("remaining", 0.0)))


def tick_timers(t: dict, now: float, stats: dict | None = None) -> list[str]:
    done: list[str] = []
    pom = t["pomodoro"]
    pomodoro_roll_day(pom)
    if pom.get("running") and pom.get("deadline") and now >= float(pom["deadline"]):
        old_phase = pom.get("phase", "work")
        long_every = max(2, int(pom.get("long_every", 4)))
        if old_phase == "work":
            focus_secs = int(pom["durations"]["work"])
            pom["sessions"] = int(pom.get("sessions", 0)) + 1
            pom["focus_secs"] = int(pom.get("focus_secs", 0)) + focus_secs
            pom["cycle"] = min(long_every, int(pom.get("cycle", 0)) + 1)
            if stats is not None:
                stats_record_session(stats, str(pom.get("day") or today_str()), focus_secs,
                                     str(pom.get("task", "") or ""))
            next_phase = "long" if pom["cycle"] >= long_every else "break"
        elif old_phase == "long":
            pom["cycle"] = 0
            next_phase = "work"
        else:
            next_phase = "work"
        pom["phase"] = next_phase
        pom["remaining"] = float(pom["durations"][next_phase])
        if pom.get("auto"):
            pom["running"] = True
            pom["deadline"] = now + float(pom["remaining"])
        else:
            pom["running"] = False
            pom["deadline"] = None
        task_suffix = ""
        if old_phase == "work":
            task_txt = str(pom.get("task", "") or "").strip()
            if task_txt:
                task_suffix = f" · {task_txt}"
        if next_phase == "break":
            done.append(f"pomodoro: break time · {int(pom['durations']['break'] // 60)} min{task_suffix}")
        elif next_phase == "long":
            done.append(f"pomodoro: long break · {int(pom['durations']['long'] // 60)} min{task_suffix}")
        else:
            done.append("pomodoro: back to work")
    cd = t["countdown"]
    if cd.get("running") and cd.get("deadline") and now >= float(cd["deadline"]):
        cd["remaining"] = 0.0
        cd["running"] = False
        cd["deadline"] = None
        done.append("countdown finished")
    return done


def start_break(timers: dict, now: float | None = None) -> bool:
    """Start the pending break phase (used by the pomodoro finish notification action)."""
    now = time.time() if now is None else now
    pom = timers["pomodoro"]
    if pom.get("phase") not in ("break", "long"):
        return False
    if pom.get("running"):
        return True
    dur = float(pom["durations"].get(pom.get("phase"), 0.0))
    rem = float(pom.get("remaining", 0.0) or 0.0)
    if rem <= 0 or rem > dur:
        rem = dur
    pom["remaining"] = rem
    pom["deadline"] = now + rem
    pom["running"] = True
    timers["mode"] = "pomodoro"
    sync_focus_dnd(timers)
    return True


def toggle_timer(t: dict, now: float) -> None:
    key = t["mode"]
    st = t[key]
    if key == "stopwatch":
        if st.get("running"):
            st["elapsed"] = timer_remaining(t, key, now)
            st["running"] = False
            st["since"] = None
        else:
            st["running"] = True
            st["since"] = now
        return
    if st.get("running"):
        st["remaining"] = timer_remaining(t, key, now)
        st["running"] = False
        st["deadline"] = None
    else:
        if st["remaining"] <= 0:
            st["remaining"] = float(st["durations"][st["phase"]]) if key == "pomodoro" else float(st["duration"])
        st["running"] = True
        st["deadline"] = now + float(st["remaining"])


def reset_timer(t: dict) -> None:
    key = t["mode"]
    st = t[key]
    if key == "stopwatch":
        st["elapsed"] = 0.0
        st["running"] = False
        st["since"] = None
    elif key == "pomodoro":
        st["remaining"] = float(st["durations"][st["phase"]])
        st["running"] = False
        st["deadline"] = None
    else:
        st["remaining"] = float(st["duration"])
        st["running"] = False
        st["deadline"] = None


def skip_pomodoro(t: dict, now: float) -> None:
    pom = t["pomodoro"]
    phase = pom.get("phase", "work")
    long_every = max(2, int(pom.get("long_every", 4)))
    if phase == "work":
        nxt = "long" if int(pom.get("cycle", 0)) >= long_every else "break"
    else:
        if phase == "long":
            pom["cycle"] = 0
        nxt = "work"
    pom["phase"] = nxt
    pom["remaining"] = float(pom["durations"][nxt])
    if pom.get("running"):
        pom["deadline"] = now + float(pom["remaining"])
    else:
        pom["deadline"] = None


def adjust_timer(t: dict, delta: float, now: float) -> None:
    key = t["mode"]
    if key == "stopwatch":
        return
    st = t[key]
    rem = timer_remaining(t, key, now)
    if key == "pomodoro":
        phase = st.get("phase", "work")
        cur_dur = float(st["durations"].get(phase, rem))
        new_dur = max(POMODORO_MIN, min(POMODORO_MAX, cur_dur + delta))
        new_rem = max(POMODORO_MIN, min(new_dur, rem + delta))
        st["durations"][phase] = int(new_dur)
        rem = new_rem
    else:
        rem = max(60.0, min(23 * 3600.0 + 59 * 60.0, rem + delta))
        st["duration"] = int(max(60, rem))
    st["remaining"] = rem
    if st.get("running"):
        st["deadline"] = now + rem
    else:
        st["deadline"] = None


SETTINGS_FIELDS: tuple[tuple[str, str], ...] = (
    ("work", "focus length"),
    ("break", "short break"),
    ("long", "long break"),
    ("long_every", "long break every"),
    ("auto", "auto-start next"),
)


def pomodoro_set_minutes(t: dict, phase: str, minutes: int, now: float) -> None:
    """Change one pomodoro phase length (minutes, clamped 1..180), preserving elapsed time."""
    if phase not in ("work", "break", "long"):
        return
    new_dur = int(max(1, min(180, int(minutes)))) * 60
    pom = t["pomodoro"]
    old_dur = int(pom["durations"].get(phase, new_dur))
    if new_dur == old_dur:
        return
    pom["durations"][phase] = new_dur
    if pom.get("phase", "work") == phase:
        rem = timer_remaining(t, "pomodoro", now)
        rem2 = max(0.0, min(float(new_dur), rem + (new_dur - old_dur)))
        pom["remaining"] = rem2
        if pom.get("running"):
            pom["deadline"] = now + rem2
        else:
            pom["deadline"] = None


def pomodoro_set_long_every(t: dict, value: int) -> None:
    pom = t["pomodoro"]
    pom["long_every"] = max(2, min(12, int(value)))
    pom["cycle"] = min(int(pom.get("cycle", 0)), pom["long_every"])


def adjust_setting(t: dict, field: str, delta: int, now: float) -> None:
    pom = t["pomodoro"]
    if field in ("work", "break", "long"):
        cur = int(round(float(pom["durations"].get(field, 0)) / 60.0))
        pomodoro_set_minutes(t, field, cur + delta, now)
    elif field == "long_every":
        pomodoro_set_long_every(t, int(pom.get("long_every", 4)) + delta)
    elif field == "auto":
        pom["auto"] = not bool(pom.get("auto"))


def setting_value_text(timers: dict, field: str) -> str:
    pom = timers["pomodoro"]
    if field in ("work", "break", "long"):
        return f"{int(round(float(pom['durations'].get(field, 0)) / 60.0))} min"
    if field == "long_every":
        return f"{int(pom.get('long_every', 4))} sessions"
    return "on" if pom.get("auto") else "off"


# --------------------------------------------------------------------------- weather

def city_setting() -> str:
    env = os.environ.get("RYU_WEATHER_CITY", "").strip()
    if env:
        return env
    return read_text(CITY_FILE).strip()


def save_city(city: str) -> None:
    try:
        CITY_FILE.parent.mkdir(parents=True, exist_ok=True)
        CITY_FILE.write_text(city.strip() + "\n", encoding="utf-8")
    except OSError:
        pass


# --------------------------------------------------------------------------- focus desk controls

def _system_enabled() -> bool:
    """Tests set RYU_BOARD_NO_SYSTEM=1 so desk toggles never touch the live session."""
    return os.environ.get("RYU_BOARD_NO_SYSTEM", "").strip().lower() not in ("1", "true", "yes", "on")


def _run_quiet(argv: list[str], timeout: float = 2.0, data: str | None = None) -> subprocess.CompletedProcess | None:
    if not _system_enabled() or not argv:
        return None
    if not shutil.which(argv[0]):
        return None
    try:
        return subprocess.run(argv, input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None


def nightlight_path() -> Path:
    return Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / "nightlight-on"


def nightlight_state() -> bool:
    return nightlight_path().exists()


def dnd_on() -> bool:
    if _system_enabled():
        r = _run_quiet(["dunstctl", "is-paused"])
        if r is not None and r.stdout.strip() in ("true", "false"):
            return r.stdout.strip() == "true"
    return read_text(DND_STATE).strip() == "on"


def set_dnd(on: bool) -> bool:
    if _system_enabled():
        _run_quiet(["dunstctl", "set-paused", "true" if on else "false"])
    try:
        DND_STATE.parent.mkdir(parents=True, exist_ok=True)
        DND_STATE.write_text("on\n" if on else "off\n", encoding="utf-8")
    except OSError:
        pass
    DESK["dnd"] = bool(on)
    return bool(on)


def toggle_dnd() -> bool:
    return set_dnd(not dnd_on())


def toggle_nightlight() -> bool:
    path = nightlight_path()
    if not _system_enabled():
        try:
            if path.exists():
                path.unlink()
                return False
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
            return True
        except OSError:
            return False
    script = BIN_DIR / "nightlight"
    if script.exists() and os.access(script, os.X_OK):
        _run_quiet([str(script)])
        return nightlight_state()
    on = not path.exists()
    try:
        if on:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
            _run_quiet(["hyprctl", "hyprsunset", "temperature", "3500"])
        else:
            path.unlink()
            _run_quiet(["hyprctl", "hyprsunset", "identity"])
    except OSError:
        pass
    return on


def audio_muted() -> bool:
    r = _run_quiet(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
    if r is not None:
        return "MUTED" in r.stdout
    return read_text(CONFIG_DIR / "mute.state").strip() == "muted"


def toggle_audio_mute() -> bool:
    r = _run_quiet(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"])
    if r is None:
        muted = not audio_muted()
        try:
            (CONFIG_DIR / "mute.state").write_text("muted\n" if muted else "off\n", encoding="utf-8")
        except OSError:
            pass
        DESK["muted"] = muted
        return muted
    muted = audio_muted()
    DESK["muted"] = muted
    return muted


DESK: dict = {"dnd": False, "night": False, "muted": False, "at": 0.0}


def refresh_desk(force: bool = False) -> None:
    now = time.monotonic()
    if not force and now - float(DESK.get("at", 0.0)) < 2.0:
        return
    DESK["dnd"] = dnd_on()
    DESK["night"] = nightlight_state()
    DESK["muted"] = audio_muted()
    DESK["at"] = now


def desk_summary() -> str:
    return (f"dnd {'on' if DESK.get('dnd') else 'off'} · "
            f"night {'on' if DESK.get('night') else 'off'} · "
            f"{'muted' if DESK.get('muted') else 'sound on'}")


def focus_should_dnd(timers: dict) -> bool:
    pom = timers["pomodoro"]
    return (timers.get("mode") == "pomodoro" and pom.get("phase") == "work"
            and bool(pom.get("running")))


def sync_focus_dnd(timers: dict) -> None:
    """Turn DND on while a pomodoro work phase runs; restore the previous state afterwards."""
    pom = timers["pomodoro"]
    if focus_should_dnd(timers):
        if not pom.get("dnd_auto"):
            pom["dnd_prev"] = dnd_on()
            set_dnd(True)
            pom["dnd_auto"] = True
    elif pom.get("dnd_auto"):
        set_dnd(bool(pom.get("dnd_prev", False)))
        pom["dnd_auto"] = False


# --------------------------------------------------------------------------- command palette helpers

PALETTE_ACTIONS: list[tuple[str, str]] = [
    ("focus 25", "start a 25 minute focus session"),
    ("focus ", "pick an open note task to focus on"),
    ("break 5", "start a short break"),
    ("countdown 10m", "start a countdown timer"),
    ("stopwatch", "start the stopwatch"),
    ("pause", "pause the active timer"),
    ("resume", "resume the active timer"),
    ("skip", "skip the pomodoro phase"),
    ("theme mono", "switch palette (mono, ocean, sakura, …)"),
    ("bar pulse", "switch waybar style"),
    ("shader off", "toggle screen shader"),
    ("snapshot", "snapshot current theme"),
    ("profile work", "apply a profile (work, focus, night, …)"),
    ("dnd", "toggle do not disturb"),
    ("night", "toggle night light"),
    ("mute", "toggle audio mute"),
    ("export", "export notes to Markdown"),
    ("help", "show palette commands"),
]

PALETTE_HELP = (
    "palette: math · focus [min|task] · break [min] · countdown 10m · stopwatch · "
    "pause/resume/reset/skip · theme/bar/shader/snapshot/profile · dnd/night/mute · "
    "export · ryu-* · :help"
)


def fuzzy_score(query: str, text: str) -> int | None:
    """Subsequence match score (higher is better); None when query does not match."""
    q = query.strip().lower()
    t = text.lower()
    if not q:
        return 0
    pos = 0
    score = 0
    last = -2
    for ch in q:
        idx = t.find(ch, pos)
        if idx < 0:
            return None
        score += 2 if idx == last + 1 else 0
        if idx == 0 or t[idx - 1] in " -_/":
            score += 3
        if idx == pos:
            score += 1
        last = idx
        pos = idx + 1
    score -= max(0, len(t) - len(q)) // 8
    return score


def palette_suggestions(value: str) -> list[tuple[str, str]]:
    """Fuzzy-ranked palette actions for the current input."""
    q = value.strip()
    if q.startswith(":"):
        q = q[1:].strip()
    if not q:
        return list(PALETTE_ACTIONS)
    scored: list[tuple[int, int, str, str]] = []
    for i, (cmd, desc) in enumerate(PALETTE_ACTIONS):
        sc = fuzzy_score(q, cmd + " " + desc)
        if sc is None:
            continue
        if cmd.lower().startswith(q.lower()):
            sc += 20
        scored.append((-sc, i, cmd, desc))
    scored.sort()
    return [(cmd, desc) for _, _, cmd, desc in scored]


def load_palette_history() -> list[str]:
    try:
        raw = read_text(PALETTE_HISTORY)
    except OSError:
        return []
    items = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    return items[-50:]


def record_palette_history(line: str) -> list[str]:
    """Append a palette command to the persistent history (newest last, deduped)."""
    text_line = line.strip()
    if not text_line:
        return load_palette_history()
    items = [x for x in load_palette_history() if x != text_line]
    items.append(text_line)
    items = items[-50:]
    try:
        PALETTE_HISTORY.parent.mkdir(parents=True, exist_ok=True)
        tmp = PALETTE_HISTORY.with_name(PALETTE_HISTORY.name + ".tmp")
        tmp.write_text("\n".join(items) + "\n", encoding="utf-8")
        tmp.replace(PALETTE_HISTORY)
    except OSError:
        pass
    return items


def palette_focus_matches(tasks: list[str], query: str) -> list[str]:
    scored: list[tuple[int, int, str]] = []
    q = query.strip()
    for i, task in enumerate(tasks):
        sc = fuzzy_score(q, task)
        if sc is None:
            continue
        if q and task.lower().startswith(q.lower()):
            sc += 20
        scored.append((-sc, i, task))
    scored.sort()
    return [task for _, _, task in scored]


def start_focus(timers: dict, now: float, minutes: int | None = None,
                task: str | None = None) -> str:
    """Start a pomodoro work phase, optionally setting its length and task."""
    pom = timers["pomodoro"]
    if minutes is not None:
        pom["durations"]["work"] = max(1, min(180, int(minutes))) * 60
    timers["mode"] = "pomodoro"
    pom["phase"] = "work"
    pom["remaining"] = float(pom["durations"]["work"])
    pom["running"] = True
    pom["deadline"] = now + pom["remaining"]
    if task:
        pom["task"] = task
    else:
        cur = ensure_task(timers)
        if not cur:
            cur = cycle_task(timers, 1)
        task = cur
    sync_focus_dnd(timers)
    msg = f"focus {int(pom['durations']['work'] // 60)} min started"
    if task:
        msg += f" · {task}"
    return msg


def eval_math(expr: str) -> str | None:
    """Safely evaluate a small arithmetic expression; returns formatted text or None."""
    expr = expr.strip()
    if not expr or len(expr) > 120:
        return None
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError:
        return None
    funcs = {
        "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
        "abs": abs, "round": round, "min": min, "max": max,
        "floor": math.floor, "ceil": math.ceil, "log": math.log, "log10": math.log10,
        "exp": math.exp, "pow": pow,
    }
    names = {"pi": math.pi, "e": math.e, "tau": math.tau}

    def ev(node: ast.AST) -> float | int:
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.Name):
            if node.id in names:
                return names[node.id]
            raise ValueError("unknown name")
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            val = ev(node.operand)
            return val if isinstance(node.op, ast.UAdd) else -val
        if isinstance(node, ast.BinOp):
            a, b = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Add):
                val = a + b
            elif isinstance(node.op, ast.Sub):
                val = a - b
            elif isinstance(node.op, ast.Mult):
                val = a * b
            elif isinstance(node.op, ast.Div):
                val = a / b
            elif isinstance(node.op, ast.FloorDiv):
                val = a // b
            elif isinstance(node.op, ast.Mod):
                val = a % b
            elif isinstance(node.op, ast.Pow):
                if abs(b) > 1000:
                    raise ValueError("exponent too large")
                val = a ** b
            else:
                raise ValueError("operator")
            if isinstance(val, complex) or abs(val) > 1e18:
                raise ValueError("range")
            return val
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in funcs:
            if node.keywords:
                raise ValueError("kwargs")
            args = [ev(a) for a in node.args]
            if len(args) > 2:
                raise ValueError("args")
            return funcs[node.func.id](*args)
        raise ValueError("node")

    try:
        val = ev(tree)
    except (ValueError, TypeError, ZeroDivisionError, OverflowError, ArithmeticError):
        return None
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return None
    if isinstance(val, float):
        if not math.isfinite(val):
            return None
        if val.is_integer() and abs(val) < 1e15:
            return str(int(val))
        return f"{val:.6f}".rstrip("0").rstrip(".")
    return str(val)


def parse_duration(text: str) -> int | None:
    text = (text or "").strip().lower().replace(" ", "")
    if not text:
        return None
    if text.isdigit():
        return int(text) * 60
    unit = {"s": 1, "m": 60, "h": 3600}
    total = 0
    pos = 0
    for m in re.finditer(r"(\d+)([smh])", text):
        if m.start() != pos:
            return None
        total += int(m.group(1)) * unit[m.group(2)]
        pos = m.end()
    if pos != len(text) or total <= 0:
        return None
    return total


def copy_to_clipboard(text: str) -> bool:
    r = _run_quiet(["wl-copy"], data=text)
    return r is not None and r.returncode == 0


def palette_run_bin(argv: list[str]) -> tuple[bool, str]:
    """Launch one of Ryu's own bin/ scripts from the palette (never a shell)."""
    if not argv:
        return False, "empty command"
    script = BIN_DIR / argv[0]
    if not script.exists():
        return False, f"unknown command: {argv[0]}"
    if not _system_enabled():
        return True, f"would run {argv[0]} {' '.join(argv[1:])}".strip()
    try:
        subprocess.Popen([str(script), *argv[1:]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return False, f"could not run {argv[0]}"
    return True, f"ran {argv[0]}" + (f" {' '.join(argv[1:])}" if len(argv) > 1 else "")


def _palette_execute(text: str, timers: dict, ui: dict, now: float) -> tuple[str, bool]:
    line = text.strip()
    if line.startswith(":"):
        line = line[1:].strip()
    if not line:
        return "", False
    if line.startswith("="):
        res = eval_math(line[1:])
        if res is None:
            return "math: invalid expression", False
        copied = copy_to_clipboard(res)
        return f"= {res}" + (" · copied" if copied else ""), False
    try:
        parts = shlex.split(line)
    except ValueError as exc:
        return f"parse error: {exc}", False
    if not parts:
        return "", False
    cmd = parts[0].lower()
    args = parts[1:]
    if cmd in ("help", "?"):
        return PALETTE_HELP, False
    pom = timers["pomodoro"]
    if cmd in ("pomo", "focus"):
        if args:
            raw = args[0].lower().rstrip("m")
            try:
                mins = max(1, min(180, int(float(raw))))
            except ValueError:
                query = " ".join(args)
                matches = palette_focus_matches(load_tasks(), query)
                if not matches:
                    return f"no open task matches: {query}", False
                if len(matches) > 1:
                    ui["task_picker"] = {"query": query, "matches": matches[:8], "idx": 0}
                    return f"pick task · {len(matches)} matches", False
                return start_focus(timers, now, task=matches[0]), True
            return start_focus(timers, now, minutes=mins), True
        return start_focus(timers, now), True
    if cmd == "break":
        if args:
            raw = args[0].lower().rstrip("m")
            try:
                mins = max(1, min(180, int(float(raw))))
            except ValueError:
                return "usage: break [minutes]", False
            pom["durations"]["break"] = mins * 60
        timers["mode"] = "pomodoro"
        pom["phase"] = "break"
        pom["remaining"] = float(pom["durations"]["break"])
        pom["running"] = True
        pom["deadline"] = now + pom["remaining"]
        sync_focus_dnd(timers)
        return f"break {int(pom['durations']['break'] // 60)} min started", True
    if cmd == "stopwatch":
        timers["mode"] = "stopwatch"
        sw = timers["stopwatch"]
        if not sw.get("running"):
            sw["running"] = True
            sw["since"] = now
        return "stopwatch started", True
    if cmd == "countdown":
        secs = parse_duration(" ".join(args)) if args else None
        if secs is None:
            return "usage: countdown 10m", False
        secs = max(60, min(23 * 3600 + 59 * 60, secs))
        timers["mode"] = "countdown"
        cd = timers["countdown"]
        cd["duration"] = secs
        cd["remaining"] = float(secs)
        cd["running"] = True
        cd["deadline"] = now + float(secs)
        return f"countdown {C.fmt_time(secs)} started", True
    if cmd in ("pause", "resume", "start", "reset", "skip"):
        key = timers["mode"]
        st = timers[key]
        if cmd == "pause":
            if not st.get("running"):
                return "already paused", False
            if key == "stopwatch":
                st["elapsed"] = timer_remaining(timers, key, now)
                st["since"] = None
                st["running"] = False
            else:
                st["remaining"] = timer_remaining(timers, key, now)
                st["running"] = False
                st["deadline"] = None
            sync_focus_dnd(timers)
            return f"{key} paused", True
        if cmd in ("resume", "start"):
            if st.get("running"):
                return f"{key} already running", False
            if key == "stopwatch":
                st["running"] = True
                st["since"] = now
            else:
                if st["remaining"] <= 0:
                    st["remaining"] = float(st["durations"][st["phase"]]) if key == "pomodoro" else float(st["duration"])
                st["running"] = True
                st["deadline"] = now + float(st["remaining"])
            sync_focus_dnd(timers)
            return f"{key} started", True
        if cmd == "reset":
            reset_timer(timers)
            sync_focus_dnd(timers)
            return f"{key} reset", True
        if timers["mode"] == "pomodoro":
            skip_pomodoro(timers, now)
            sync_focus_dnd(timers)
            return f"phase: {pom.get('phase')}", True
        return "skip only applies to pomodoro", False
    if cmd == "theme":
        ok, msg = palette_run_bin(["ryu-theme", *args])
        return msg, False
    if cmd == "bar":
        ok, msg = palette_run_bin(["ryu-bar", "style", *(args or ["toggle"])])
        return msg, False
    if cmd == "shader":
        ok, msg = palette_run_bin(["ryu-shader", *(args or ["next"])])
        return msg, False
    if cmd == "snapshot":
        ok, msg = palette_run_bin(["ryu-snapshot", "create", *(args or ["palette"])])
        return msg, False
    if cmd == "profile":
        if not args:
            return "usage: profile <name>", False
        base = ["ryu-profile"] + (args if args[0] in ("apply", "list", "save", "delete") else ["apply", *args])
        ok, msg = palette_run_bin(base)
        return msg, False
    if cmd in ("export", "notes-export"):
        path = export_notes()
        return (f"exported {path}" if path else "export failed"), False
    if cmd in ("dnd", "night", "mute"):
        refresh_desk(True)
        if cmd == "dnd":
            on = toggle_dnd()
            return f"do not disturb {'on' if on else 'off'}", False
        if cmd == "night":
            on = toggle_nightlight()
            return f"night light {'on' if on else 'off'}", False
        muted = toggle_audio_mute()
        return f"audio {'muted' if muted else 'unmuted'}", False
    if cmd.startswith("ryu-") and len(parts) >= 1 and "/" not in cmd:
        ok, msg = palette_run_bin([cmd, *args])
        return msg, False
    res = eval_math(line)
    if res is not None:
        copied = copy_to_clipboard(res)
        return f"= {res}" + (" · copied" if copied else ""), False
    return f"unknown command: {parts[0]}", False


def palette_execute(text: str, timers: dict, ui: dict, now: float) -> tuple[str, bool]:
    """Run a palette entry. Returns (message, timers_changed). Mutates timers/ui in place."""
    msg, changed = _palette_execute(text, timers, ui, now)
    raw = text.strip()
    if raw and not msg.startswith(("unknown command", "parse error", "math: invalid", "no open task")):
        ui["palette_history"] = record_palette_history(raw)
    return msg, changed


def _wttr_text(obj: object) -> str:
    if isinstance(obj, list) and obj and isinstance(obj[0], dict):
        return str(obj[0].get("value", "")).strip()
    return ""


def parse_weather(raw: dict, city: str = "") -> dict:
    """Turn a wttr.in ?format=j1 document into the small dict the dashboard renders."""
    cur = (raw.get("current_condition") or [{}])[0]
    area = (raw.get("nearest_area") or [{}])[0]
    data = {
        "city": _wttr_text(area.get("areaName")) or city or "local",
        "country": _wttr_text(area.get("country")),
        "temp": str(cur.get("temp_C", "?")),
        "feels": str(cur.get("FeelsLikeC", "?")),
        "desc": _wttr_text(cur.get("weatherDesc")) or "—",
        "humidity": str(cur.get("humidity", "?")),
        "wind": str(cur.get("windspeedKmph", "?")),
        "lat": _wttr_text(area.get("latitude")),
        "lon": _wttr_text(area.get("longitude")),
        "forecast": [],
    }
    forecast: list[dict] = []
    for day in (raw.get("weather") or [])[:3]:
        if not isinstance(day, dict):
            continue
        date_str = str(day.get("date", ""))
        try:
            wd = datetime.strptime(date_str, "%Y-%m-%d").strftime("%a")[:3]
        except ValueError:
            wd = date_str[5:10] if len(date_str) >= 10 else "—"
        hourly = day.get("hourly") or []
        pick: dict = {}
        if len(hourly) > 4 and isinstance(hourly[4], dict):
            pick = hourly[4]
        elif hourly and isinstance(hourly[0], dict):
            pick = hourly[0]
        forecast.append({
            "date": date_str,
            "wd": wd,
            "max": str(day.get("maxtempC", "?")),
            "min": str(day.get("mintempC", "?")),
            "desc": _wttr_text(pick.get("weatherDesc")) or "—",
        })
    data["forecast"] = forecast
    return data


def load_weather_cache() -> None:
    try:
        data = json.loads(read_text(WEATHER_CACHE, "{}"))
        if isinstance(data, dict) and data.get("data"):
            with LOCK:
                WEATHER["data"] = data["data"]
                WEATHER["at"] = float(data.get("at", 0.0))
    except ValueError:
        pass


def refresh_weather(force: bool = False) -> None:
    now = time.time()
    with LOCK:
        if WEATHER["fetching"]:
            return
        fresh = WEATHER["data"] is not None and now - WEATHER["at"] < 900
        recently_tried = now - float(WEATHER["attempt"]) < 45
        if not force and (fresh or recently_tried):
            return
        WEATHER["fetching"] = True
        WEATHER["attempt"] = now
    city = city_setting()

    def worker() -> None:
        data = None
        err = None
        try:
            if not shutil.which("curl"):
                raise RuntimeError("curl missing")
            url = "https://wttr.in/" + quote(city) + "?format=j1" if city else "https://wttr.in/?format=j1"
            res = subprocess.run(
                ["curl", "-fsSL", "--max-time", "7", "-A", "ryu-dots/1.0", url],
                capture_output=True, text=True, timeout=9,
            )
            if res.returncode != 0 or not res.stdout.strip():
                raise RuntimeError("no response")
            raw = json.loads(res.stdout)
            data = parse_weather(raw, city)
            dest = WEATHER_CACHE
            dest.write_text(json.dumps({"at": time.time(), "data": data}), encoding="utf-8")
        except Exception as exc:  # noqa: BLE001 - weather is optional
            err = str(exc) or "offline"
        with LOCK:
            WEATHER["fetching"] = False
            if data is not None:
                WEATHER["data"] = data
                WEATHER["at"] = time.time()
                WEATHER["error"] = None
            else:
                WEATHER["error"] = err or "offline"

    threading.Thread(target=worker, daemon=True).start()


# --------------------------------------------------------------------------- system probes

def read_cpu_sample() -> tuple[int, int]:
    try:
        with open("/proc/stat", encoding="utf-8") as fh:
            parts = fh.readline().split()
        nums = [int(x) for x in parts[1:]]
        idle = nums[3] + (nums[4] if len(nums) > 4 else 0)
        total = sum(nums)
        return idle, total
    except (OSError, ValueError, IndexError):
        return 0, 0


def read_mem() -> tuple[tuple[float, float, float] | None, tuple[float, float, float] | None]:
    vals: dict[str, int] = {}
    try:
        with open("/proc/meminfo", encoding="utf-8") as fh:
            for line in fh:
                if ":" not in line:
                    continue
                k, v = line.split(":", 1)
                try:
                    vals[k] = int(v.strip().split()[0])
                except (ValueError, IndexError):
                    pass
    except OSError:
        return None, None
    total = vals.get("MemTotal", 0)
    avail = vals.get("MemAvailable", vals.get("MemFree", 0))
    mem = None
    if total > 0:
        used = max(0, total - avail)
        mem = (used / 1048576.0, total / 1048576.0, used / total)
    st_total = vals.get("SwapTotal", 0)
    st_free = vals.get("SwapFree", 0)
    swap = None
    if st_total > 0:
        used = st_total - st_free
        swap = (used / 1048576.0, st_total / 1048576.0, used / st_total)
    return mem, swap


def read_temp() -> tuple[float | None, str]:
    best: tuple[float, str] | None = None
    names: dict[str, str] = {}
    for hw in sorted(Path("/sys/class/hwmon").glob("hwmon*")):
        try:
            names[hw.name] = (hw / "name").read_text(encoding="utf-8").strip()
        except OSError:
            names[hw.name] = ""
        for inp in sorted(hw.glob("temp*_input")):
            try:
                val = int(inp.read_text(encoding="utf-8").strip()) / 1000.0
            except (OSError, ValueError):
                continue
            if 1.0 < val < 125.0 and (best is None or val > best[0]):
                label = names.get(hw.name, "")
                label = label.replace("_", " ")
                if label in ("k10temp", "coretemp", "zenpower"):
                    label = "cpu"
                best = (val, label)
    for tz in sorted(Path("/sys/class/thermal").glob("thermal_zone*")):
        try:
            val = int((tz / "temp").read_text(encoding="utf-8").strip()) / 1000.0
            label = (tz / "type").read_text(encoding="utf-8").strip() or "thermal"
        except (OSError, ValueError):
            continue
        if 1.0 < val < 125.0 and (best is None or val > best[0]):
            best = (val, label)
    if best is None:
        return None, ""
    return best[0], best[1]


def read_gpu() -> tuple[float | None, float | None]:
    if shutil.which("nvidia-smi"):
        try:
            res = subprocess.run(
                ["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=0.9,
            )
            if res.returncode == 0 and res.stdout.strip():
                first = res.stdout.strip().splitlines()[0]
                parts = [p.strip() for p in first.split(",")]
                util = float(parts[0]) if len(parts) > 0 and parts[0] not in ("", "[N/A]") else None
                temp = float(parts[1]) if len(parts) > 1 and parts[1] not in ("", "[N/A]") else None
                if util is not None:
                    return util, temp
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
    for path in sorted(Path("/sys/class/drm").glob("card*/device/gpu_busy_percent")):
        try:
            util = float(path.read_text(encoding="utf-8").strip())
            temp = None
            for t in path.parent.glob("hwmon/hwmon*/temp1_input"):
                try:
                    temp = int(t.read_text(encoding="utf-8").strip()) / 1000.0
                    break
                except (OSError, ValueError):
                    pass
            return util, temp
        except (OSError, ValueError):
            continue
    return None, None


def read_battery() -> tuple[float | None, str]:
    for bat in sorted(Path("/sys/class/power_supply").glob("BAT*")):
        try:
            cap = float((bat / "capacity").read_text(encoding="utf-8").strip())
            status = (bat / "status").read_text(encoding="utf-8").strip().lower()
            return cap, status
        except (OSError, ValueError):
            continue
    return None, ""


def stats_worker() -> None:
    prev_idle, prev_total = read_cpu_sample()
    first = True
    while not STOP.is_set():
        idle, total = read_cpu_sample()
        if not first and total > prev_total:
            d_total = total - prev_total
            d_idle = idle - prev_idle
            cpu = max(0.0, min(100.0, 100.0 * (d_total - d_idle) / d_total))
        elif first:
            cpu = None
        else:
            cpu = 0.0
        prev_idle, prev_total = idle, total
        first = False
        mem, swap = read_mem()
        temp, temp_label = read_temp()
        gpu, gpu_temp = read_gpu()
        batt, bat_status = read_battery()
        try:
            uptime = float(Path("/proc/uptime").read_text(encoding="utf-8").split()[0])
        except (OSError, ValueError, IndexError):
            uptime = 0.0
        try:
            load = os.getloadavg()
        except OSError:
            load = (0.0, 0.0, 0.0)
        with LOCK:
            STATS.update({
                "cpu": cpu, "mem": mem, "swap": swap, "temp": temp, "temp_label": temp_label,
                "gpu": gpu, "gpu_temp": gpu_temp, "battery": batt, "bat_status": bat_status,
                "uptime": uptime, "load": load,
            })
        STOP.wait(1.2)


# --------------------------------------------------------------------------- album art

def fetch_art_bg(key: str, url: str) -> None:
    path = C.resolve_art(url, ART_CACHE) if url else None
    if path is None:
        path = C.current_wallpaper()
    with ART_LOCK:
        if ART.get("fetching") == key:
            ART["path"] = path
            ART["fetching"] = ""


def note_track(meta: dict | None) -> None:
    key = "|".join((meta or {}).get(k, "") for k in ("player", "title", "artist", "album", "trackid")) if meta else ""
    with ART_LOCK:
        if ART.get("key") == key:
            return
        ART["key"] = key
        ART["path"] = None
        ART["fetching"] = key if meta else ""
    if meta and key:
        threading.Thread(target=fetch_art_bg, args=(key, meta.get("art_url", "")), daemon=True).start()


# --------------------------------------------------------------------------- drawing primitives

def ui_colors(pal: dict, theme: str, active: bool = False) -> dict:
    if theme == "brutal":
        return {
            "border": pal["fg"] if active else pal["accent_dim"],
            "title_fg": pal["bg"],
            "title_bg": pal["accent"] if active else pal["accent2"],
            "side": pal["fg"],
            "rule": pal["fg"],
            "label": pal["yellow"],
            "fill": pal["surface"] if active else pal["bg"],
        }
    return {
        "border": pal["accent"] if active else C.mix_hex(pal["surface"], pal["overlay"], 0.55),
        "title_fg": pal["accent2"] if active else pal["accent"],
        "title_bg": None,
        "side": C.mix_hex(pal["surface"], pal["overlay"], 0.85),
        "rule": C.mix_hex(pal["surface"], pal["overlay"], 0.7),
        "label": pal["muted"],
        "fill": C.mix_hex(pal["surface"], pal["overlay"], 0.42) if active else pal["surface"],
    }


def card(f: C.Frame, pal: dict, theme: str, row: int, col: int, w: int, h: int,
         title: str, active: bool = False) -> tuple[int, int, int, int] | None:
    if w < 4 or h < 3 or row < 1 or row + h - 1 > f.h or col < 1 or col + w - 1 > f.w:
        return None
    uc = ui_colors(pal, theme, active)
    f.fill_rect(row, col, w, h, uc["fill"])
    if theme == "brutal":
        label = f" {title.upper()} "
        inner = max(0, w - 3 - C.vis_len(label))
        top = (C.paint("┏━", uc["border"], bold=True)
               + C.paint(label, uc["title_fg"], uc["title_bg"], bold=True)
               + C.paint("━" * inner + "┓", uc["border"], bold=True))
        bottom = C.paint("┗" + "━" * max(0, w - 2) + "┛", uc["border"], bold=True)
        side = C.paint("┃", uc["side"], bold=True)
    else:
        label = f" {title} "
        inner = max(0, w - 3 - C.vis_len(label))
        top = (C.paint("╭─", uc["border"])
               + C.paint(label, uc["title_fg"], None, bold=True)
               + C.paint("─" * inner + "╮", uc["border"]))
        bottom = C.paint("╰" + "─" * max(0, w - 2) + "╯", uc["border"])
        side = C.paint("│", uc["side"])
    f.put(row, col, top, w)
    f.put(row + h - 1, col, bottom, w)
    for r in range(row + 1, row + h - 1):
        f.put(r, col, side)
        f.put(r, col + w - 1, side)
    return row + 1, col + 2, w - 4, h - 2


def bar(frac: float, width: int, pal: dict, color: str | None = None) -> str:
    frac = max(0.0, min(1.0, frac))
    width = max(1, width)
    n = int(round(frac * width))
    fgcol = color or pal["accent"]
    out = ""
    if n:
        out += C.paint("█" * n, fgcol)
    if n < width:
        out += C.paint("░" * (width - n), pal["overlay"])
    return out


def clip_ansi_pad(text: str, width: int) -> str:
    return C.pad_ansi(text, max(0, width)) if width > 0 else ""


# --------------------------------------------------------------------------- pages

def keycap(pal: dict, theme: str, key: str) -> str:
    if theme == "brutal":
        return C.paint(f" {key.upper()} ", pal["bg"], pal["accent"], bold=True)
    return C.paint(f" {key} ", pal["accent2"], pal["overlay"], bold=True)


def draw_header(f: C.Frame, pal: dict, theme: str, page: str, now_dt: datetime) -> None:
    w = f.w
    if theme == "brutal":
        brand_full = C.paint("█ RYU", pal["fg"], None, bold=True) + C.paint(" / BOARD", pal["muted"])
        brand_short = C.paint("█ RYU", pal["fg"], None, bold=True)
    else:
        brand_full = C.paint("◆ ryu", pal["accent2"], None, bold=True) + C.paint(" / board", pal["muted"])
        brand_short = C.paint("◆ ryu", pal["accent2"], None, bold=True)

    def pill(p: str) -> tuple[str, int]:
        label = f" {p.upper() if theme == 'brutal' else p} "
        if p == page:
            return C.paint(label, pal["bg"], pal["accent"], bold=True), len(label)
        return C.paint(label, pal["muted"]), len(label)

    theme_label = theme if theme == "glass" else "BRUTAL"
    chip = C.paint(f" {theme_label} ", pal["muted"], pal["surface"])
    clock = C.paint(now_dt.strftime("%H:%M:%S"), pal["accent2"], None, bold=True)
    right_full = chip + "  " + clock

    full_pills = [pill(p) for p in PAGES]
    x = 2 + C.vis_len(brand_full) + 3
    for _, lw in full_pills:
        x += lw + 1
    full_layout = w - 2 - C.vis_len(right_full) + 1 > x + 1
    if full_layout:
        brand, pills, right = brand_full, full_pills, right_full
    else:
        # compact header: short brand, active page only, clock (chip if it fits)
        brand, pills = brand_short, [pill(page)]
        used = 2 + C.vis_len(brand) + 2 + sum(lw + 1 for _, lw in pills)
        right = right_full if w - 2 - C.vis_len(right_full) + 1 > used else clock
        if w - 2 - C.vis_len(right) + 1 <= used:
            right = ""
    f.put(1, 2, brand)
    x = 2 + C.vis_len(brand) + (3 if full_layout else 2)
    for txt, lw in pills:
        f.put(1, x, txt)
        x += lw + 1
    if right:
        f.put(1, w - 2 - C.vis_len(right) + 1, right)
    rule_col = C.mix_hex(pal["bg"], pal["overlay"], 0.7)
    if w >= 6:
        f.put(2, 2, C.paint("─" * (w - 4), rule_col), w - 4)


def draw_footer(f: C.Frame, pal: dict, theme: str, hints: list[tuple[str, str]]) -> None:
    x = 2
    limit = f.w - 1
    for key, label in hints:
        cap = keycap(pal, theme, key)
        need = C.vis_len(cap) + 1 + C.vis_len(label)
        if x + need > limit:
            break
        f.put(f.h, x, cap)
        x += C.vis_len(cap) + 1
        f.put_plain(f.h, x, label, pal["muted"])
        x += C.vis_len(label) + 2


def draw_calendar_body(f: C.Frame, pal: dict, y: int, x: int, w: int, h: int, now_dt: datetime) -> None:
    if h < 1:
        return
    time_txt = now_dt.strftime("%H:%M")
    secs = now_dt.strftime(":%S")
    date_txt = now_dt.strftime("%a %d %b")
    left = C.paint(time_txt, pal["accent2"], None, bold=True) + C.paint(secs, pal["muted"])
    f.put(y, x, left)
    if w > C.vis_len(left) + C.vis_len(date_txt) + 2:
        f.put_plain(y, x + w - C.vis_len(date_txt), date_txt, pal["muted"])
    if h < 3:
        return
    month_title = now_dt.strftime("%B %Y")
    mt_w = C.vis_len(month_title)
    side_w = max(2, (w - mt_w - 6) // 2)
    line = (C.paint("─" * side_w, pal["accent_dim"]) + "  "
            + C.paint(month_title, pal["accent"], None, bold=True) + "  "
            + C.paint("─" * side_w, pal["accent_dim"]))
    line_w = min(w, C.vis_len(line))
    f.put(y + 1, x + max(0, (w - line_w) // 2), C.clip_ansi(line, line_w), line_w)
    if h < 4:
        return
    days = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
    start = x + max(0, (w - 20) // 2)
    hdr_parts = [C.paint(d, pal["accent_dim"] if i >= 5 else pal["muted"]) for i, d in enumerate(days)]
    f.put(y + 2, start, " ".join(hdr_parts), min(w, 20))
    weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(now_dt.year, now_dt.month)
    today = now_dt.day
    max_weeks = max(0, h - 3 - (1 if h >= 10 else 0))
    for wi, week in enumerate(weeks[:max_weeks]):
        row_parts: list[str] = []
        for di, day in enumerate(week):
            if day == 0:
                row_parts.append("  ")
                continue
            cell = f"{day:2d}"
            if day == today:
                row_parts.append(C.paint(cell, pal["bg"], pal["accent"], bold=True))
            elif di >= 5:
                row_parts.append(C.paint(cell, pal["accent_dim"]))
            else:
                row_parts.append(C.paint(cell, pal["fg"]))
        f.put(y + 3 + wi, start, " ".join(row_parts), min(w, 20))
    if h >= 10:
        day_of_year = now_dt.timetuple().tm_yday
        days_in_year = 366 if calendar.isleap(now_dt.year) else 365
        f.put_plain(y + 9, x, f"week {now_dt.isocalendar().week:02d}", pal["accent_dim"])
        right = f"day {day_of_year}/{days_in_year}"
        if w >= 14 + C.vis_len(right) + 2:
            f.put_plain(y + 9, x + w - C.vis_len(right), right, pal["accent_dim"])


def draw_system_body(f: C.Frame, pal: dict, y: int, x: int, w: int, h: int) -> None:
    if h < 1:
        return
    with LOCK:
        st = dict(STATS)
    lines: list[str] = []
    label_w = 4
    val_w = 10
    bar_w = max(8, w - label_w - 2 - val_w - 1)

    def lbl(name: str) -> str:
        return C.paint(f"{name:<{label_w}}", pal["muted"])

    def gauge(name: str, frac: float, value: str, color: str | None = None) -> str:
        return (lbl(name) + " " + bar(max(0.0, min(1.0, frac)), bar_w, pal, color) + " "
                + C.paint(f"{value:>{val_w}}", pal["fg"], None, bold=True))

    cpu = st.get("cpu")
    lines.append(gauge("CPU", 0.0 if cpu is None else cpu / 100.0, "—" if cpu is None else f"{cpu:3.0f}%"))
    gpu = st.get("gpu")
    if gpu is None:
        lines.append(lbl("GPU") + " " + C.paint("no utilisation sensor", pal["accent_dim"]))
    else:
        gtxt = f"{gpu:3.0f}%"
        if st.get("gpu_temp") is not None:
            gtxt += f" {st['gpu_temp']:2.0f}°C"
        lines.append(gauge("GPU", gpu / 100.0, gtxt))
    mem = st.get("mem")
    if mem:
        used, total, frac = mem
        lines.append(gauge("MEM", frac, f"{used:.1f}/{total:.1f}G"))
    else:
        lines.append(lbl("MEM") + " " + C.paint("—", pal["accent_dim"]))
    swap = st.get("swap")
    if swap and swap[0] > 0.001:
        used, total, frac = swap
        lines.append(gauge("SWAP", frac, f"{used:.1f}/{total:.1f}G"))
    temp = st.get("temp")
    if temp is None:
        lines.append(lbl("TEMP") + " " + C.paint("no sensor", pal["accent_dim"]))
    else:
        tlabel = st.get("temp_label") or "sensor"
        ttxt = f"{temp:.0f}°C"
        gap = max(1, w - label_w - 1 - C.vis_len(ttxt) - C.vis_len(tlabel))
        lines.append(lbl("TEMP") + " " + C.paint(ttxt, pal["fg"], None, bold=True)
                     + " " * gap + C.paint(tlabel, pal["accent_dim"]))
    bat = st.get("battery")
    if bat is not None:
        bs = st.get("bat_status") or ""
        btxt = f"{bat:3.0f}%"
        extra = f" {bs}" if bs else ""
        bw = max(6, w - label_w - 2 - C.vis_len(btxt) - C.vis_len(extra))
        line = (lbl("BAT") + " " + bar(max(0.0, min(1.0, bat / 100.0)), bw, pal,
                                        pal["yellow"] if bat < 20 else None)
                + " " + C.paint(btxt, pal["fg"], None, bold=True))
        if extra and bw >= 6:
            line += C.paint(extra, pal["muted"])
        lines.append(line)
    load = st.get("load") or (0.0, 0.0, 0.0)
    up = st.get("uptime") or 0.0
    up_h = int(up // 3600)
    up_m = int((up % 3600) // 60)
    load_txt = f"{load[0]:.2f} {load[1]:.2f} {load[2]:.2f}"
    extra = f"{st.get('cores', '?')} cores  ·  up {up_h}h{up_m:02d}m"
    if w >= label_w + 1 + C.vis_len(load_txt) + C.vis_len(extra) + 2:
        gap = w - label_w - 1 - C.vis_len(load_txt) - C.vis_len(extra)
        lines.append(lbl("LOAD") + " " + C.paint(load_txt, pal["fg"]) + " " * gap + C.paint(extra, pal["accent_dim"]))
    else:
        lines.append(lbl("LOAD") + " " + C.paint(load_txt, pal["fg"]))
    for i, line in enumerate(lines[: max(0, h)]):
        f.put(y + i, x, clip_ansi_pad(line, w), w)


def weather_glyph(desc: str) -> str:
    d = (desc or "").lower()
    for keys, glyph in (
        (("thunder", "storm", "lightning"), "ϟ"),
        (("snow", "sleet", "blizzard", "ice"), "❄"),
        (("rain", "drizzle", "shower"), "☂"),
        (("fog", "mist", "haze", "smoke", "dust"), "≋"),
        (("cloud", "overcast"), "☁"),
        (("sun", "clear", "fair", "sunny"), "☀"),
    ):
        if any(k in d for k in keys):
            return glyph
    return "◌"


def weather_forecast_line(data: dict, pal: dict, w: int) -> str:
    """Compact 3-day strip: 'Mon ☀ 21°/12°  Tue ☂ 18°/11°'. Empty when no forecast is cached."""
    if w <= 0:
        return ""
    parts: list[str] = []
    used = 0
    for day in (data.get("forecast") or [])[:3]:
        if not isinstance(day, dict):
            continue
        wd = str(day.get("wd", ""))[:3]
        glyph = weather_glyph(str(day.get("desc", "")))
        hi = str(day.get("max", "?"))
        lo = str(day.get("min", "?"))
        plain_len = len(wd) + 1 + C.vis_len(glyph) + 1 + len(hi) + 2 + len(lo) + 1
        need = plain_len + (2 if parts else 0)
        if used + need > w:
            if not parts and plain_len > w:
                break
            if not parts:
                break
            continue
        seg = (C.paint(wd, pal["muted"]) + " " + C.paint(glyph, pal["accent"]) + " "
               + C.paint(f"{hi}°/{lo}°", pal["fg"]))
        parts.append(seg)
        used += need
    return "  ".join(parts)


def weather_status_text(fetching: bool, error: str | None) -> tuple[str, str]:
    """Return (text, palette-key) for the weather footer line."""
    if fetching:
        return "refreshing…", "accent_dim"
    if error:
        return ("cached · " + error) if WEATHER["at"] else "offline · press w", "yellow"
    age = max(0, int(time.time() - WEATHER["at"]))
    return ("updated " + (f"{age // 60}m ago" if age >= 60 else "just now")), "accent_dim"


def draw_weather_body(f: C.Frame, pal: dict, y: int, x: int, w: int, h: int) -> None:
    if h < 1:
        return
    with LOCK:
        data = dict(WEATHER["data"]) if WEATHER["data"] else None
        fetching = bool(WEATHER["fetching"])
        error = WEATHER["error"]
    if not data:
        msg = "fetching weather…" if fetching else "weather unavailable"
        line = C.paint("◌  ", pal["accent_dim"]) + C.paint(msg, pal["fg"])
        f.put(y, x, clip_ansi_pad(line, w), w)
        hint_row = y + 1
        if error and not fetching and h >= 2:
            f.put_plain(hint_row, x, "press w to retry · c set city", pal["muted"], w)
            hint_row = y + 2
        if hint_row <= y + h - 1:
            f.put_plain(hint_row, x, "press w to refresh", pal["accent_dim"], w)
        return
    temp = f"{data.get('temp', '?')}°C"
    desc = data.get("desc", "—") or "—"
    icon = weather_glyph(desc)
    line1 = C.paint(icon, pal["accent"]) + "  " + C.paint(temp, pal["accent2"], None, bold=True)
    if w > C.vis_len(icon) + 2 + C.vis_len(temp) + 2:
        line1 += "  " + C.paint(C.clip_plain(desc, w - C.vis_len(icon) - 2 - C.vis_len(temp) - 2), pal["fg"])
    f.put(y, x, clip_ansi_pad(line1, w), w)
    if h < 2:
        return
    loc = data.get("city", "")
    if data.get("country"):
        loc = f"{loc}, {data['country']}" if loc else data["country"]
    f.put(y + 1, x, clip_ansi_pad(C.paint("◦ ", pal["accent_dim"]) + C.paint(C.clip_plain(loc, max(1, w - 2)), pal["muted"]), w), w)
    if h < 3:
        return
    detail = (f"feels {data.get('feels', '?')}°  ·  humidity {data.get('humidity', '?')}%"
              f"  ·  wind {data.get('wind', '?')} km/h")
    f.put_plain(y + 2, x, C.clip_plain(detail, w), pal["muted"], w)
    if h < 4:
        return
    forecast = weather_forecast_line(data, pal, w)
    status_row = y + 3
    if forecast:
        f.put(y + 3, x, clip_ansi_pad(forecast, w), w)
        status_row = y + 4
    if status_row <= y + h - 1:
        note, color_key = weather_status_text(fetching, error)
        note = f"{note} · c set city"
        f.put(status_row, x, clip_ansi_pad(C.paint("· ", pal["accent_dim"])
                                          + C.paint(C.clip_plain(note, max(1, w - 2)), pal[color_key]), w), w)


def draw_art_tile(f: C.Frame, pal: dict, row: int, col: int, art_w: int, art_h: int, src: Path | None,
                  cache: dict) -> None:
    lines = None
    if src and src.is_file():
        try:
            key = (str(src), art_w, art_h, src.stat().st_mtime)
        except OSError:
            key = None
        if key:
            if cache.get("key") == key:
                lines = cache.get("lines")
            else:
                lines = C.render_image_ansi(src, art_w, art_h)
                cache["key"] = key
                cache["lines"] = lines
    if lines:
        for i, line in enumerate(lines[:art_h]):
            f.put(row + i, col, line, art_w)
        return
    note_row = row + art_h // 2
    for i in range(art_h):
        color = C.mix_hex(pal["surface"], pal["overlay"], i / max(1, art_h - 1))
        if row + i == note_row:
            left = max(0, (art_w - 2) // 2)
            right = max(0, art_w - left - 2)
            txt = (" " * left + "♪" + " " * right)[:art_w]
            f.put(row + i, col, C.paint(txt, pal["accent"], color, bold=True), art_w)
        else:
            f.put(row + i, col, C.paint(" " * art_w, None, color), art_w)


def wrap_text(text: str, width: int, max_lines: int) -> list[str]:
    text = re.sub(r"\s+", " ", text or "").strip()
    if not text or width <= 0:
        return []
    out: list[str] = []
    cur = ""
    for word in text.split(" "):
        while C.vis_len(word) > width:
            if cur:
                out.append(cur)
                cur = ""
            if len(out) >= max_lines:
                return out
            out.append(C.clip_plain(word, width))
            word = word[C.vis_len(C.clip_plain(word, width)):]
        cand = word if not cur else cur + " " + word
        if C.vis_len(cand) <= width:
            cur = cand
        else:
            out.append(cur)
            if len(out) >= max_lines:
                return out
            cur = word
    if cur and len(out) < max_lines:
        out.append(cur)
    return out


def draw_now_body(f: C.Frame, pal: dict, y: int, x: int, w: int, h: int, meta: dict | None,
                  meta_at: float, art_cache: dict, mono_now: float) -> None:
    if h < 1:
        return
    if not meta:
        rows: list[tuple[str, str, bool]] = [("♪", pal["accent_dim"], True)]
        if h >= 2:
            rows.append(("nothing playing", pal["fg"], True))
        if h >= 3:
            rows.append(("start a track in your player — it appears here", pal["accent_dim"], False))
        if h >= 5:
            rows.append(("space play/pause · n/p track · ←/→ seek", pal["muted"], False))
        top = y + max(0, (h - len(rows)) // 2)
        for i, (txt, color, bold) in enumerate(rows):
            txt = C.clip_plain(txt, w)
            f.put_plain(top + i, x + max(0, (w - C.vis_len(txt)) // 2), txt, color, max(1, C.vis_len(txt)), bold=bold)
        return
    playing = meta.get("status") == "Playing"
    icon = "▶" if playing else "⏸"
    status = "playing" if playing else "paused"
    player = meta.get("player", "")
    chip_txt = f" {icon} {status} "
    line = C.paint(chip_txt, pal["bg"], pal["accent"] if playing else pal["accent_dim"], bold=True)
    if player and w > C.vis_len(chip_txt) + 6:
        line += "  " + C.paint(C.clip_plain(player, max(4, w - C.vis_len(chip_txt) - 4)), pal["muted"])
    f.put(y, x, clip_ansi_pad(line, w), w)
    if h < 2:
        return

    position = float(meta.get("position", 0.0))
    if playing:
        position += mono_now - meta_at
    length = max(0.0, float(meta.get("length", 0.0)))
    position = max(0.0, min(position, length) if length > 0 else position)

    body_y = y + 1
    body_h = h - 1
    if body_h < 4:
        if body_h >= 1:
            line2 = C.paint(meta.get("title") or "Unknown track", pal["fg"], None, bold=True)
            artist = meta.get("artist") or ""
            if artist:
                line2 += C.paint("  ·  " + artist, pal["muted"])
            f.put(body_y, x, clip_ansi_pad(line2, w), w)
        return
    avail_h = max(1, body_h - 2)
    show_art = w >= 54 and body_h >= 8
    art_w = 0
    if show_art:
        art_w = min(26, max(16, w // 4))
        art_h = min(avail_h, max(6, art_w // 2))
        art_w = min(art_w, art_h * 2)
        art_y = body_y + max(0, (avail_h - art_h) // 2)
        with ART_LOCK:
            src = ART.get("path")
        draw_art_tile(f, pal, art_y, x, art_w, art_h, src, art_cache)
        text_x = x + art_w + 2
        text_w = w - art_w - 2
    else:
        text_x = x
        text_w = w

    title = meta.get("title") or "Unknown track"
    artist = meta.get("artist") or ""
    album = meta.get("album") or ""
    block: list[tuple[str, str, bool]] = [(ln, pal["fg"], True) for ln in wrap_text(title, text_w, 2)]
    if artist:
        block.append((C.clip_plain(artist, text_w), pal["accent2"] if playing else pal["muted"], False))
    if album and len(block) + 1 < avail_h:
        block.append((C.clip_plain(album, text_w), pal["muted"], False))
    ty = body_y + max(0, (avail_h - len(block)) // 2)
    for btxt, color, bold in block[:avail_h]:
        if ty > body_y + avail_h - 1:
            break
        f.put_plain(ty, text_x, btxt, color, text_w, bold=bold)
        ty += 1

    # progress + times at the bottom of the card body
    py = body_y + body_h - 2
    if py < body_y:
        return
    bar_w = max(4, w)
    if length > 0:
        f.put(py, x, C.progress_bar(position / length, bar_w, pal["accent"], pal["overlay"], "━", "─"), bar_w)
        f.put_plain(py + 1, x, C.fmt_time(position), pal["fg"], bold=True)
        tot = C.fmt_time(length)
        f.put_plain(py + 1, x + max(0, w - C.vis_len(tot)), tot, pal["muted"])
        hint = "full overlay · Super + Alt + M"
        if w >= C.vis_len(tot) + C.vis_len(hint) + 12:
            hx = x + max(C.vis_len(C.fmt_time(position)) + 4, (w - C.vis_len(hint)) // 2)
            if hx + C.vis_len(hint) <= x + w - C.vis_len(tot) - 2:
                f.put_plain(py + 1, hx, hint, pal["accent_dim"])
    else:
        f.put_plain(py, x, "live stream", pal["muted"], w)


def draw_notes_preview(f: C.Frame, pal: dict, y: int, x: int, w: int, h: int, lines: list[str]) -> None:
    if h < 1:
        return
    content = [ln for ln in lines]
    while content and not content[-1].strip():
        content.pop()
    if not content or all(not ln.strip() for ln in content):
        msg = "✎  no notes yet — Tab to write"
        if C.vis_len(msg) <= w:
            f.put_plain(y + max(0, (h - 1) // 2), x + (w - C.vis_len(msg)) // 2, msg, pal["accent_dim"])
        else:
            f.put_plain(y + max(0, (h - 1) // 2), x, C.clip_plain(msg, w), pal["accent_dim"], w)
        return
    tail = content[-h:]
    for i, ln in enumerate(tail):
        last = i == len(tail) - 1
        state = checklist_state(ln)
        if state and w >= 6:
            glyph = "☑" if state == "done" else "☐"
            gcol = pal["green"] if state == "done" else pal["accent"]
            body = ln[5:].lstrip()
            f.put_plain(y + i, x, glyph + " ", gcol, bold=True)
            col = pal["muted"] if state == "done" else (pal["fg"] if last else pal["fg"])
            f.put_plain(y + i, x + 2, C.clip_plain(body, max(1, w - 2)), col, max(1, w - 2))
        else:
            f.put_plain(y + i, x, "· ", pal["accent_dim"])
            f.put_plain(y + i, x + 2, C.clip_plain(ln, max(1, w - 2)), pal["fg"] if last else pal["muted"], max(1, w - 2))


def render_dashboard(f: C.Frame, pal: dict, theme: str, now_dt: datetime, meta: dict | None,
                     meta_at: float, mono_now: float, notes: list[str], art_cache: dict) -> None:
    top = 3
    bottom = f.h - 1
    left = 2
    avail = f.w - 3
    content_h = bottom - top + 1
    if content_h < 5 or avail < 20:
        f.put_plain(top, left, "terminal too small", pal["muted"])
        return

    if avail >= 98 and content_h >= 22:
        gap = 2
        left_w = max(38, min(56, int(avail * 0.42)))
        right_x = left + left_w + gap
        right_w = avail - left_w - gap
        # left: calendar, system, optional notes preview
        cal_h = 12
        sys_h = 10
        if content_h >= 34:
            notes_h = content_h - cal_h - sys_h - 2
        else:
            notes_h = 0
            sys_h = max(7, content_h - cal_h - 1)
        used = 0
        box = card(f, pal, theme, top, left, left_w, cal_h, "clock · calendar")
        if box:
            draw_calendar_body(f, pal, *box, now_dt)
        used += cal_h + 1
        if used + 5 <= content_h:
            h_sys = min(sys_h, content_h - used)
            box = card(f, pal, theme, top + used, left, left_w, h_sys, "system")
            if box:
                draw_system_body(f, pal, *box)
            used += h_sys + 1
        if notes_h >= 6 and used + 6 <= content_h:
            h_notes = content_h - used
            box = card(f, pal, theme, top + used, left, left_w, h_notes, "notes preview")
            if box:
                draw_notes_preview(f, pal, *box, notes)
        # right: weather + now playing
        w_h = 7
        box = card(f, pal, theme, top, right_x, right_w, w_h, "weather")
        if box:
            draw_weather_body(f, pal, *box)
        now_y = top + w_h + 1
        now_h = content_h - w_h - 1
        if now_h >= 5:
            box = card(f, pal, theme, now_y, right_x, right_w, now_h, "now playing", active=bool(meta and meta.get("status") == "Playing"))
            if box:
                draw_now_body(f, pal, *box, meta, meta_at, art_cache, mono_now)
        return

    # narrow / short: stack cards in a single column
    remaining = content_h
    y = top
    if content_h >= 16:
        cal_h = min(12, max(8, content_h // 3 + 3))
        box = card(f, pal, theme, y, left, avail, cal_h, "clock · calendar")
        if box:
            draw_calendar_body(f, pal, *box, now_dt)
        remaining -= cal_h + 1
        y += cal_h + 1
    else:
        draw_calendar_body(f, pal, y, left, avail, min(remaining, 6), now_dt)
        used = min(remaining, 6)
        remaining -= used
        y += used
    if remaining >= 5:
        w_h = 7 if remaining >= 15 else min(remaining, 5)
        box = card(f, pal, theme, y, left, avail, w_h, "weather")
        if box:
            draw_weather_body(f, pal, *box)
        y += w_h
        remaining -= w_h
        if remaining >= 2:
            y += 1
            remaining -= 1
    if remaining >= 5:
        if remaining >= 15:
            sys_h = 8
        else:
            sys_h = 0
        now_h = remaining - (sys_h + 1 if sys_h else 0)
        if now_h >= 5:
            box = card(f, pal, theme, y, left, avail, now_h, "now playing")
            if box:
                draw_now_body(f, pal, *box, meta, meta_at, art_cache, mono_now)
            y += now_h
            remaining -= now_h
            if remaining >= 2:
                y += 1
                remaining -= 1
        if sys_h and remaining >= 5:
            box = card(f, pal, theme, y, left, avail, min(sys_h, remaining), "system")
            if box:
                draw_system_body(f, pal, *box)
    elif meta and remaining >= 2:
        # extremely compact: just a hint line or two
        draw_now_body(f, pal, y, left, avail, min(remaining, 3), meta, meta_at, art_cache, mono_now)


PHASE_BADGES = {"work": "FOCUS", "break": "SHORT BREAK", "long": "LONG BREAK"}
PHASE_NAMES = {"work": "focus", "break": "short break", "long": "long break"}


def timer_text(t: dict, key: str, now: float) -> tuple[str, str, float | None]:
    val = timer_remaining(t, key, now)
    if key == "pomodoro":
        pom = t["pomodoro"]
        phase = pom.get("phase", "work")
        dur = float(pom["durations"][phase])
        label = f"{PHASE_NAMES.get(phase, 'focus')} · {int(round(dur / 60))} min"
        return C.fmt_time(val), label, (val / dur) if dur > 0 else None
    if key == "countdown":
        dur = max(1.0, float(t["countdown"].get("duration", 600)))
        return C.fmt_time(val), f"target {int(round(dur / 60))} min", (val / dur) if dur > 0 else 0.0
    return C.fmt_time(val, hours=val >= 3600, tenths=val < 3600), "elapsed", (val % 60) / 60.0


def focus_tone(pal: dict, mode: str, timers: dict) -> str:
    if mode == "pomodoro" and timers["pomodoro"].get("phase", "work") in ("break", "long"):
        return pal["green"]
    return pal["accent"]


def pomodoro_next_phase(timers: dict) -> str:
    pom = timers["pomodoro"]
    phase = pom.get("phase", "work")
    if phase == "work":
        long_every = max(2, int(pom.get("long_every", 4)))
        return "long" if int(pom.get("cycle", 0)) + 1 >= long_every else "break"
    return "work"


def cycle_dots(timers: dict, pal: dict) -> str:
    pom = timers["pomodoro"]
    long_every = max(2, int(pom.get("long_every", 4)))
    done = max(0, min(long_every, int(pom.get("cycle", 0))))
    return " ".join(C.paint("●" if i < done else "○", pal["accent"] if i < done else pal["accent_dim"])
                    for i in range(long_every))


def center_ansi(f: C.Frame, row: int, x: int, w: int, text: str) -> None:
    tw = C.vis_len(text)
    if tw > w:
        text = C.clip_ansi(text, w)
        tw = C.vis_len(text)
    f.put(row, x + max(0, (w - tw) // 2), text, tw)


def big_timer_layout(txt: str, bw: int, avail_h: int) -> tuple[int, int, list[str]]:
    """Pick a block-digit size that fills the card while keeping proportions calm."""
    dots_w = max(1, 6 * len(txt) - 1)
    base_aspect = dots_w / 7.0
    best: tuple[float, int, int] | None = None
    for ys in (1, 2, 3):
        rows_h = 7 * ys
        if rows_h > avail_h:
            continue
        max_w = max(0, (bw - 2) // dots_w)
        for sx in range(1, min(5, max_w, 2 * ys + 1) + 1):
            width = dots_w * sx
            aspect = width / (2.0 * rows_h)
            penalty = 1.0 / (1.0 + abs(aspect / base_aspect - 1.0))
            score = width * rows_h * penalty
            if best is None or score > best[0]:
                best = (score, sx, ys)
    if not best:
        return 0, 0, []
    _, sx, ys = best
    return sx, ys, C.big_text(txt, scale=sx, gap=1, yscale=ys)


def render_focus(f: C.Frame, pal: dict, theme: str, timers: dict, now: float,
                 stats: dict | None = None, settings_idx: int | None = None) -> None:
    top = 3
    bottom = f.h - 1
    left = 2
    avail = f.w - 3
    content_h = bottom - top + 1
    if content_h < 5 or avail < 24:
        f.put_plain(top, left, "terminal too small", pal["muted"])
        return
    mode = timers["mode"]
    tone = focus_tone(pal, mode, timers)

    strip_h = 4 if (avail >= 66 and content_h >= 18) else 0
    if strip_h:
        gap = 2
        chip_w = (avail - 2 * gap) // 3
        for i, key in enumerate(MODES):
            x = left + i * (chip_w + gap)
            active = key == mode
            box = card(f, pal, theme, top, x, chip_w, strip_h, f"{i + 1} · {key}", active=active)
            if not box:
                continue
            by, bx, bw, bh = box
            txt, label, _ = timer_text(timers, key, now)
            running = bool(timers[key].get("running"))
            finished = key != "stopwatch" and timer_remaining(timers, key, now) <= 0.05
            state_txt = "● running" if running else ("■ done" if finished else "○ paused")
            ktone = focus_tone(pal, key, timers)
            state_col = ktone if running else (pal["yellow"] if finished else pal["muted"])
            f.put_plain(by, bx, txt, pal["accent2"] if active else pal["fg"], bold=True)
            if bw > C.vis_len(txt) + C.vis_len(state_txt) + 2:
                f.put(by, bx + bw - C.vis_len(state_txt), C.paint(state_txt, state_col), C.vis_len(state_txt))
            if bh >= 2:
                dots = cycle_dots(timers, pal) if key == "pomodoro" and bw >= 30 else ""
                dw = C.vis_len(dots)
                f.put_plain(by + 1, bx, C.clip_plain(label, max(1, bw - (dw + 2 if dw else 0))),
                            pal["accent"] if active else pal["muted"])
                if dw:
                    f.put(by + 1, bx + bw - dw, dots, dw)
        main_y = top + strip_h + 1
    else:
        chips = []
        for i, key in enumerate(MODES):
            txt, _, _ = timer_text(timers, key, now)
            label = f"{i + 1} {key} {txt}"
            chips.append(C.paint(label, pal["bg"], pal["accent"], bold=True) if key == mode else C.paint(label, pal["muted"]))
        f.put(top, left, C.clip_ansi("  ".join(chips), avail), avail)
        main_y = top + 2
    main_h = bottom - main_y + 1
    if main_h < 3:
        return

    wide = mode == "pomodoro" and avail >= 104 and content_h >= 26 and main_h >= 20
    if wide:
        side_w = max(34, min(42, int(avail * 0.27)))
        main_w = avail - side_w - 2
        side_x = left + main_w + 2
    else:
        side_w = 0
        main_w = avail
        side_x = 0
    box = card(f, pal, theme, main_y, left, main_w, main_h, f"focus · {mode}", active=True)
    if not box:
        return
    by, bx, bw, bh = box
    txt, label, frac = timer_text(timers, mode, now)
    running = bool(timers[mode].get("running"))
    finished = mode != "stopwatch" and timer_remaining(timers, mode, now) <= 0.05
    phase = timers["pomodoro"].get("phase", "work") if mode == "pomodoro" else ""
    status_txt = "running" if running else ("finished" if finished else "paused")
    if theme == "brutal":
        status_txt = status_txt.upper()
    status_dot = "●" if running else ("■" if finished else "○")
    status_color = tone if running else (pal["yellow"] if finished else pal["muted"])

    if bh < 10:
        # tiny card: plain timer + status (+ bar when it fits)
        plain = "  " + txt + "  "
        col = bx + max(0, (bw - C.vis_len(plain)) // 2)
        f.put(by, col, C.paint(plain, pal["accent2"], None, bold=True))
        if bh >= 2:
            center_ansi(f, by + 1, bx, bw,
                        C.paint(f"{status_dot} {status_txt}", status_color, bold=running)
                        + C.paint("  ·  " + label, pal["muted"]))
        if bh >= 4 and mode != "stopwatch":
            prog = 1.0 - (frac or 0.0)
            pbw = max(6, min(bw - 4, int(bw * 0.6)))
            f.put(by + 3, bx + max(0, (bw - pbw) // 2),
                  C.progress_bar(prog, pbw, tone, pal["overlay"], "━", "─"), pbw)
        return

    want_extra = mode == "pomodoro" and not wide
    header_h = 1 if bh >= 12 else 0
    extra_h = 1 if want_extra and bh >= 14 else 0
    cluster_total = 3 + extra_h
    region_h = max(1, bh - header_h - cluster_total)
    pick_h = region_h - 1 if region_h >= 9 else region_h
    scale, ys, big_rows = big_timer_layout(txt, bw, pick_h)
    region_top = by + header_h
    if header_h:
        badge = PHASE_BADGES.get(phase, "FOCUS") if mode == "pomodoro" else mode.upper()
        pill = C.paint(f" {status_dot} {badge} ", pal["bg"], tone if running or finished else pal["accent_dim"], bold=True)
        f.put(by, bx, pill, C.vis_len(C.strip_ansi(pill)))
        bits: list[str] = []
        if mode == "pomodoro":
            task_txt = str(timers["pomodoro"].get("task", "") or "").strip()
            if task_txt:
                bits.append("▸ " + task_txt)
            if running and not finished:
                rem = timer_remaining(timers, mode, now)
                bits.append(f"ends {time.strftime('%H:%M', time.localtime(now + rem))}")
            bits.append("auto on" if timers["pomodoro"].get("auto") else "auto off")
        elif mode == "countdown":
            if running and not finished:
                rem = timer_remaining(timers, mode, now)
                bits.append(f"ends {time.strftime('%H:%M', time.localtime(now + rem))}")
            else:
                bits.append("done" if finished else "paused")
        else:
            bits.append("counting" if running else "paused")
        right_txt = "  ·  ".join(bits)
        right_avail = bw - C.vis_len(C.strip_ansi(pill)) - 2
        if right_avail >= 6:
            right_txt = C.clip_plain(right_txt, right_avail)
            f.put(by, bx + bw - C.vis_len(right_txt),
                  C.paint(right_txt, pal["accent_dim"] if not running else pal["muted"]),
                  C.vis_len(right_txt))

    if scale >= 1:
        rows_h = len(big_rows)
        digits_y = region_top + max(0, (region_h - rows_h) // 2)
        for i, row in enumerate(big_rows):
            if theme == "brutal":
                color = pal["fg"] if (i // max(1, ys)) % 2 == 0 else pal["accent2"]
            else:
                t = i / max(1, rows_h - 1)
                if t < 0.55:
                    color = C.mix_hex(pal["accent2"], pal["accent"], t / 0.55)
                else:
                    color = C.mix_hex(pal["accent"], pal["accent_dim"], (t - 0.55) / 0.45)
            col = bx + max(0, (bw - C.vis_len(row)) // 2)
            f.put(digits_y + i, col, C.paint(row, color, None, bold=True), min(bw, C.vis_len(row)))
    else:
        plain = "  " + txt + "  "
        digits_y = region_top + max(0, (region_h - 1) // 2)
        col = bx + max(0, (bw - C.vis_len(plain)) // 2)
        f.put(digits_y, col, C.paint(plain, pal["accent2"], None, bold=True))

    cy = by + bh - cluster_total
    center_ansi(f, cy, bx, bw,
                C.paint(f"{status_dot} {status_txt}", status_color, bold=running)
                + C.paint("   ·   " + label, pal["muted"]))
    if mode == "stopwatch":
        prog = frac if frac is not None else 0.0
    else:
        prog = 1.0 - (frac if frac is not None else 0.0)
    if finished:
        prog = 1.0
    prog = max(0.0, min(1.0, prog))
    pbw = max(8, min(bw - 6, int(bw * 0.72)))
    px = bx + max(0, (bw - pbw) // 2)
    full_ch, rest_ch = ("█", "░") if theme == "brutal" else ("━", "─")
    empty_col = pal["accent_dim"] if theme == "brutal" else pal["overlay"]
    f.put(cy + 1, px, C.progress_bar(prog, pbw, tone, empty_col, full_ch, rest_ch), pbw)
    if mode in ("pomodoro", "countdown"):
        if mode == "pomodoro":
            dur = float(timers["pomodoro"]["durations"].get(phase, 0.0))
        else:
            dur = float(timers["countdown"].get("duration", 0.0))
        rem = timer_remaining(timers, mode, now)
        elapsed = dur if finished else max(0.0, dur - rem)
        left_txt = C.fmt_time(elapsed)
        right_txt = "of " + C.fmt_time(dur)
        f.put_plain(cy + 2, bx, left_txt, pal["fg"])
        f.put_plain(cy + 2, bx + max(0, bw - C.vis_len(right_txt)), right_txt, pal["muted"])
    elif mode == "stopwatch":
        f.put_plain(cy + 2, bx, "elapsed", pal["accent_dim"])
        right_txt = "stopwatch"
        f.put_plain(cy + 2, bx + max(0, bw - C.vis_len(right_txt)), right_txt, pal["accent_dim"])

    if extra_h and cy + 3 <= by + bh - 1:
        pom = timers["pomodoro"]
        long_every = max(2, int(pom.get("long_every", 4)))
        cyc = max(0, min(long_every, int(pom.get("cycle", 0))))
        nxt = PHASE_NAMES[pomodoro_next_phase(timers)]
        task_txt = str(pom.get("task", "") or "").strip()
        if task_txt and bw >= 34:
            task_bit = C.paint("▸ " + C.clip_plain(task_txt, max(8, bw // 3)), pal["accent2"], None, bold=True)
            line = (task_bit + C.paint("   ·   ", pal["accent_dim"])
                    + C.paint(f"next {nxt}", pal["accent"])
                    + C.paint("   ·   ", pal["accent_dim"])
                    + C.paint(f"{cyc}/{long_every} sessions", pal["muted"]))
            center_ansi(f, cy + 3, bx, bw, C.clip_ansi(line, bw))
        else:
            line = (cycle_dots(timers, pal) + C.paint(f"   {cyc} of {long_every} sessions", pal["muted"])
                    + C.paint("   ·   ", pal["accent_dim"]) + C.paint(f"next {nxt}", pal["accent"]))
            center_ansi(f, cy + 3, bx, bw, line)

    if not wide:
        if settings_idx is not None:
            draw_settings_popover(f, pal, theme, timers, settings_idx, top, bottom, left, avail)
        return
    # side column: cycle plan, today's log, quick controls
    pom = timers["pomodoro"]
    long_every = max(2, int(pom.get("long_every", 4)))
    cyc = max(0, min(long_every, int(pom.get("cycle", 0))))
    right_h = main_h
    task_rows = top_task_stats(stats, 2)
    today_h = 12 if (right_h >= 30 and task_rows) else 10
    if right_h < 30:
        plan_h = 11
    else:
        plan_h = max(11, min(15, right_h - today_h - 2 - 6))
    controls_h = right_h - plan_h - today_h - 2
    if controls_h < 6:
        controls_h = 0
        plan_h = max(9, right_h - today_h - 1)
    y = main_y
    box = card(f, pal, theme, y, side_x, side_w, plan_h, "pomodoro plan")
    if box:
        py_, px_, pw_, ph_ = box
        dots_line = "  ".join(C.paint("●" if i < cyc else "○", tone if i < cyc else pal["accent_dim"]) for i in range(long_every))
        center_ansi(f, py_, px_, pw_, dots_line)
        if ph_ >= 2:
            center_ansi(f, py_ + 1, px_, pw_, C.paint(f"{cyc} of {long_every} sessions", pal["muted"]))
        row = py_ + 3
        if row <= py_ + ph_ - 1:
            rule_col = pal["fg"] if theme == "brutal" else pal["overlay"]
            f.put(row, px_, C.paint(("━" if theme == "brutal" else "─") * pw_, rule_col), pw_)
            row += 1

        def kv(r: int, k: str, v: str, vcol: str) -> None:
            if r > py_ + ph_ - 1:
                return
            f.put_plain(r, px_, k, pal["muted"])
            vmax = max(1, pw_ - C.vis_len(k) - 2)
            vt = C.clip_plain(v, vmax)
            f.put_plain(r, px_ + max(0, pw_ - C.vis_len(vt)), vt, vcol, C.vis_len(vt), bold=True)

        durs = pom["durations"]
        task_txt = str(pom.get("task", "") or "").strip()
        if task_txt:
            kv(row, "task", task_txt, pal["fg"])
            row += 1
        kv(row, "next", PHASE_NAMES[pomodoro_next_phase(timers)], tone)
        kv(row + 1, "lengths", f"{int(round(durs['work'] / 60))} / {int(round(durs['break'] / 60))} / {int(round(durs['long'] / 60))} min",
           pal["fg"])
        auto_on = bool(pom.get("auto"))
        kv(row + 2, "auto-start", "on" if auto_on else "off", tone if auto_on else pal["muted"])
    y += plan_h + 1
    box = card(f, pal, theme, y, side_x, side_w, today_h, "today")
    if box:
        py_, px_, pw_, ph_ = box
        sessions = int(pom.get("sessions", 0))
        focus_min = int(pom.get("focus_secs", 0)) // 60
        history = stats if isinstance(stats, dict) else default_stats()
        today = today_str()
        entry = (history.get("days") or {}).get(today) or {}
        view_stats = history
        if int(entry.get("sessions", 0)) < sessions or int(entry.get("focus_secs", 0)) < int(pom.get("focus_secs", 0)):
            view_stats = {"days": dict(history.get("days") or {})}
            view_stats["days"][today] = {
                "sessions": max(sessions, int(entry.get("sessions", 0))),
                "focus_secs": max(int(pom.get("focus_secs", 0)), int(entry.get("focus_secs", 0))),
            }
        rule_col = pal["fg"] if theme == "brutal" else pal["overlay"]
        f.put_plain(py_, px_, "sessions", pal["muted"])
        stxt = str(sessions)
        f.put_plain(py_, px_ + max(0, pw_ - C.vis_len(stxt)), stxt, pal["accent2"], bold=True)
        if ph_ >= 2:
            f.put_plain(py_ + 1, px_, "focus time", pal["muted"])
            mtxt = f"{focus_min} min"
            f.put_plain(py_ + 1, px_ + max(0, pw_ - C.vis_len(mtxt)), mtxt, pal["fg"], bold=True)
        if ph_ >= 3:
            f.put(py_ + 2, px_, C.paint(("━" if theme == "brutal" else "─") * pw_, rule_col), pw_)
        streak = stats_streak(view_stats)
        if ph_ >= 4:
            f.put_plain(py_ + 3, px_, "last 7 days", pal["muted"])
            streak_txt = f"◆ {streak}-day streak" if streak > 0 else "no streak yet"
            if pw_ >= C.vis_len("last 7 days") + C.vis_len(streak_txt) + 2:
                f.put_plain(py_ + 3, px_ + pw_ - C.vis_len(streak_txt), streak_txt,
                            tone if streak > 0 else pal["accent_dim"], bold=streak > 0)
        if ph_ >= 6:
            bars, labels = history_sparkline(view_stats, pal, tone)
            center_ansi(f, py_ + 4, px_, pw_, bars)
            center_ansi(f, py_ + 5, px_, pw_, labels)
        if ph_ >= 8:
            f.put(py_ + 6, px_, C.paint(("━" if theme == "brutal" else "─") * pw_, rule_col), pw_)
            if task_rows and ph_ >= 10:
                for i, (tname, tsess, tfocus) in enumerate(task_rows[:2]):
                    r = py_ + 7 + i
                    if r > py_ + ph_ - 1:
                        break
                    mins = tfocus // 60
                    meta = f"{mins}m" if mins > 0 else f"{tsess}×"
                    label = C.clip_plain("▸ " + tname, max(1, pw_ - C.vis_len(meta) - 2))
                    f.put_plain(r, px_, label, pal["accent"] if i == 0 else pal["fg"],
                                C.vis_len(label), bold=i == 0)
                    f.put_plain(r, px_ + max(0, pw_ - C.vis_len(meta)), meta, pal["muted"], C.vis_len(meta))
                r = py_ + 9
                if r <= py_ + ph_ - 1:
                    f.put_plain(r, px_, "long break every", pal["muted"])
                    etxt = f"{long_every} sessions"
                    f.put_plain(r, px_ + max(0, pw_ - C.vis_len(etxt)), etxt, pal["muted"])
            else:
                f.put_plain(py_ + 7, px_, "long break every", pal["muted"])
                etxt = f"{long_every} sessions"
                f.put_plain(py_ + 7, px_ + max(0, pw_ - C.vis_len(etxt)), etxt, pal["muted"])
    if controls_h >= 6:
        y += today_h + 1
        box = card(f, pal, theme, y, side_x, side_w, controls_h, "keys")
        if box:
            cy_, cx_, cw_, ch_ = box
            controls = [
                ("space", "start / pause"), ("s", "skip phase"), ("a", "auto-start"),
                ("t", "cycle note task"), ("d/n/v", "dnd · night · mute"),
                ("+/-", "adjust 1 min"), ("c", "settings"), ("f", "zen mode"),
                ("r", "reset"), (":", "command palette"), ("?", "all keybinds"),
            ]
            key_w = 5
            for i, (k, d) in enumerate(controls[:ch_]):
                kt = C.paint(f"{k:<{key_w}}", pal["accent2"], None, True)
                dt = C.clip_plain(d, max(1, cw_ - key_w - 1))
                f.put(cy_ + i, cx_, kt + " " + C.paint(dt, pal["muted"]), cw_)
    if settings_idx is not None:
        draw_settings_popover(f, pal, theme, timers, settings_idx, top, bottom, left, avail)


def draw_settings_popover(f: C.Frame, pal: dict, theme: str, timers: dict, idx: int,
                          top: int, bottom: int, left: int, avail: int) -> None:
    content_h = bottom - top + 1
    fields = len(SETTINGS_FIELDS)
    panel_w = min(max(28, avail - 2), 54)
    if avail < 28:
        panel_w = max(10, avail)
    panel_h = fields + 4
    if content_h < panel_h:
        panel_h = max(3, content_h)
    py = top + max(0, (content_h - panel_h) // 2)
    px = left + max(0, (avail - panel_w) // 2)
    f.erase_rect(py, px, panel_w, panel_h)
    box = card(f, pal, theme, py, px, panel_w, panel_h, "focus settings", active=True)
    if not box:
        return
    by, bx, bw, bh = box
    if bh < 1:
        return
    idx = max(0, min(fields - 1, int(idx)))
    rule_col = pal["fg"] if theme == "brutal" else pal["overlay"]
    for i, (field, label) in enumerate(SETTINGS_FIELDS):
        if i + 2 > bh:
            break
        selected = i == idx
        row = by + i
        marker = "▸ " if selected and theme != "brutal" else ("█ " if selected else "  ")
        f.put_plain(row, bx, marker, pal["accent"] if selected else pal["accent_dim"], bold=selected)
        lab = C.clip_plain(label, max(1, bw - 4 - 18))
        f.put_plain(row, bx + 2, lab, pal["fg"] if selected else pal["muted"], bold=selected)
        val = setting_value_text(timers, field)
        vtxt = f"‹ {val} ›" if selected else val
        vmax = max(4, bw - 2 - C.vis_len(lab) - 2)
        vtxt = C.clip_plain(vtxt, vmax)
        f.put_plain(row, bx + bw - C.vis_len(vtxt), vtxt,
                    pal["accent2"] if selected else pal["accent_dim"], bold=selected)
    rule_row = by + fields
    if rule_row <= by + bh - 1:
        f.put(rule_row, bx, C.paint(("━" if theme == "brutal" else "─") * bw, rule_col), bw)
    hint_row = by + fields + 1
    if hint_row <= by + bh - 1:
        hint = "↑↓ field · ←→ adjust · space toggle · esc close"
        f.put_plain(hint_row, bx, C.clip_plain(hint, bw), pal["muted"], bw)


def render_zen(f: C.Frame, pal: dict, theme: str, timers: dict, now: float) -> None:
    """Distraction-free focus view: tall digits, progress and one status line."""
    w, h = f.w, f.h
    mode = timers["mode"]
    tone = focus_tone(pal, mode, timers)
    txt, label, frac = timer_text(timers, mode, now)
    running = bool(timers[mode].get("running"))
    finished = mode != "stopwatch" and timer_remaining(timers, mode, now) <= 0.05
    phase = timers["pomodoro"].get("phase", "work") if mode == "pomodoro" else ""
    dot = "●" if running else ("■" if finished else "○")
    if mode == "pomodoro":
        if phase == "work":
            state = "focus session in progress" if running else ("focus session finished" if finished else "focus session paused")
        else:
            state = "short break" if phase == "break" else "long break"
            state += " · running" if running else (" · finished" if finished else " · paused")
    elif mode == "stopwatch":
        state = "stopwatch · running" if running else "stopwatch · paused"
    else:
        state = "countdown · running" if running else ("countdown · finished" if finished else "countdown · paused")
    if theme == "brutal":
        state = state.upper()
    status_color = tone if running else (pal["yellow"] if finished else pal["muted"])
    top_line = (C.paint("◆ zen", pal["accent"], None, bold=True) + C.paint("  ·  ", pal["accent_dim"])
                + C.paint(f"{dot} {state}", status_color, bold=running))
    task_txt = str(timers["pomodoro"].get("task", "") or "").strip() if mode == "pomodoro" else ""
    if task_txt:
        top_line += C.paint("  ·  ▸ " + C.clip_plain(task_txt, max(8, w // 3)), pal["accent2"], None, bold=True)
    desk_bits: list[str] = []
    if DESK.get("dnd"):
        desk_bits.append("dnd")
    if DESK.get("night"):
        desk_bits.append("night")
    if DESK.get("muted"):
        desk_bits.append("muted")
    if desk_bits:
        top_line += C.paint("  ·  " + " ".join(desk_bits), pal["yellow"])
    if h >= 1:
        center_ansi(f, 1, 2, max(1, w - 3), C.clip_ansi(top_line, max(1, w - 3)))

    hint = "space start/pause · s skip · a auto · t task · d dnd · n night · v mute · f exit zen"
    show_hint = h >= 9 and w >= 44
    show_prog = h >= 7 and mode != "stopwatch"
    bottom_reserved = 1 + (1 if show_prog else 0) + (1 if show_hint else 0)
    region_top = 2
    region_bottom = max(region_top, h - bottom_reserved)
    region_h = region_bottom - region_top + 1
    scale, ys, big_rows = big_timer_layout(txt, max(8, w - 4), region_h)
    if scale >= 1 and big_rows:
        rows_h = len(big_rows)
        digits_y = region_top + max(0, (region_h - rows_h) // 2)
        for i, row in enumerate(big_rows):
            if theme == "brutal":
                color = pal["fg"] if (i // max(1, ys)) % 2 == 0 else pal["accent2"]
            else:
                t = i / max(1, rows_h - 1)
                if t < 0.55:
                    color = C.mix_hex(pal["accent2"], pal["accent"], t / 0.55)
                else:
                    color = C.mix_hex(pal["accent"], pal["accent_dim"], (t - 0.55) / 0.45)
            col = 2 + max(0, (w - 2 - C.vis_len(row)) // 2)
            f.put(digits_y + i, col, C.paint(row, color, None, bold=True), min(w - 2, C.vis_len(row)))
    else:
        digits_y = region_top + max(0, (region_h - 1) // 2)
        center_ansi(f, digits_y, 2, max(1, w - 3), C.paint("  " + txt + "  ", pal["accent2"], None, bold=True))

    row = region_bottom + 1
    if show_prog:
        if mode == "stopwatch":
            prog = frac if frac is not None else 0.0
        else:
            prog = 1.0 - (frac if frac is not None else 0.0)
        if finished:
            prog = 1.0
        prog = max(0.0, min(1.0, prog))
        pbw = max(10, min(w - 8, int(w * 0.56)))
        full_ch, rest_ch = ("█", "░") if theme == "brutal" else ("━", "─")
        empty_col = pal["accent_dim"] if theme == "brutal" else pal["overlay"]
        f.put(row, 2 + max(0, (w - 2 - pbw) // 2),
              C.progress_bar(prog, pbw, tone, empty_col, full_ch, rest_ch), pbw)
        row += 1
    if mode in ("pomodoro", "countdown"):
        dur = float(timers["pomodoro"]["durations"].get(phase, 0.0)) if mode == "pomodoro" else float(timers["countdown"].get("duration", 0.0))
        rem = timer_remaining(timers, mode, now)
        elapsed = dur if finished else max(0.0, dur - rem)
        line = (C.paint(C.fmt_time(elapsed), pal["fg"], None, bold=True)
                + C.paint(" / " + C.fmt_time(dur), pal["muted"])
                + (C.paint("   ·   " + label, pal["accent_dim"]) if w >= 70 else ""))
        if row <= h:
            center_ansi(f, row, 2, max(1, w - 3), line)
            row += 1
    elif row <= h:
        center_ansi(f, row, 2, max(1, w - 3),
                    C.paint(C.fmt_time(timer_remaining(timers, "stopwatch", now), hours=True, tenths=False),
                            pal["fg"], None, bold=True) + C.paint("   ·   " + label, pal["accent_dim"]))
        row += 1
    if show_hint and row <= h:
        center_ansi(f, row, 2, max(1, w - 3), C.clip_ansi(C.paint(hint, pal["muted"]), max(1, w - 3)))


def _note_query_ranges(low: str, query: str) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    if not query:
        return ranges
    q = query.lower()
    ql = len(q)
    pos = low.find(q)
    while pos >= 0:
        ranges.append((pos, pos + ql))
        pos = low.find(q, pos + max(1, ql))
    return ranges


def style_note_slice(line: str, start: int, end: int, pal: dict, query: str = "",
                     base_color: str | None = None) -> str:
    """Style a raw slice of a note line: checklist markers, done lines and search hits."""
    start = max(0, min(len(line), start))
    end = max(start, min(len(line), end))
    if end <= start:
        return ""
    low = line.lower()
    check = checklist_state(line)
    hit = _note_query_ranges(low, query)
    base = base_color or pal["fg"]

    def style_at(idx: int) -> tuple[str, str | None, bool]:
        if check and idx < 5:
            return (pal["green"] if check == "done" else pal["accent"], None, True)
        for a, b in hit:
            if a <= idx < b:
                return (pal["bg"], pal["yellow"], True)
        if check == "done":
            return (pal["muted"], None, False)
        return (base, None, False)

    out: list[str] = []
    i = start
    while i < end:
        fg, bg, bold = style_at(i)
        j = i + 1
        while j < end and style_at(j) == (fg, bg, bold):
            j += 1
        out.append(C.paint(line[i:j], fg, bg, bold))
        i = j
    return "".join(out)


def style_markdown_inline(text: str, pal: dict) -> str:
    if not text:
        return ""
    pat = re.compile(r"(\*\*[^*]+\*\*|__[^_]+__|`[^`]+`|\*[^*\s][^*]*\*|_[^_\s][^_]*_|\[[^\]]+\]\([^)]+\))")
    out: list[str] = []
    for part in pat.split(text):
        if not part:
            continue
        if (len(part) > 4 and ((part.startswith("**") and part.endswith("**")) or
                               (part.startswith("__") and part.endswith("__")))):
            out.append(C.paint(part[2:-2], pal["accent2"], None, True))
        elif len(part) > 2 and part.startswith("`") and part.endswith("`"):
            out.append(C.paint(part[1:-1], pal["cyan"]))
        elif len(part) > 2 and part[0] in "*_" and part[-1] == part[0]:
            out.append(C.paint(part[1:-1], pal["fg"]))
        elif part.startswith("[") and "](" in part and part.endswith(")"):
            label, _, url = part[1:-1].partition("](")
            out.append(C.paint(label, pal["blue"], None, True) + C.paint(f" ({url})", pal["accent_dim"]))
        else:
            out.append(C.paint(part, pal["fg"]))
    return "".join(out)


def style_markdown_line(line: str, pal: dict, in_code: bool = False) -> str:
    """Style one line for the plain Markdown preview (headings, lists, checks, code, inline marks)."""
    stripped = line.strip()
    if stripped.startswith("```"):
        return C.paint(line, pal["accent_dim"])
    if in_code:
        return C.paint(line, pal["cyan"])
    m = re.match(r"^(#{1,6})\s+(.*)$", line)
    if m:
        return C.paint("▸ ", pal["accent"]) + C.paint(m.group(2), pal["accent2"], None, True)
    check = checklist_state(line)
    if check:
        done = check == "done"
        box = "☑" if done else "☐"
        rest = line[len(CHECK_PREFIX):]
        styled = style_markdown_inline(rest.lstrip(), pal) if rest.strip() else ""
        if done:
            styled = C.strip_ansi(styled) if styled else ""
            styled = C.paint(styled, pal["muted"])
        return C.paint(box + " ", pal["green"] if done else pal["accent"], None, True) + styled
    m = re.match(r"^(\s*)[-*+]\s+(.*)$", line)
    if m:
        return C.paint(m.group(1) + "• ", pal["accent"]) + style_markdown_inline(m.group(2), pal)
    m = re.match(r"^(\s*)(\d+[.)])\s+(.*)$", line)
    if m:
        return C.paint(m.group(1) + m.group(2) + " ", pal["accent"], None, True) + style_markdown_inline(m.group(3), pal)
    m = re.match(r"^\s*>\s?(.*)$", line)
    if m:
        return C.paint("▌ ", pal["accent_dim"]) + C.paint(m.group(1), pal["muted"])
    if re.match(r"^\s*([-*_])\1{2,}\s*$", line):
        return C.paint("─" * 12, pal["overlay"])
    return style_markdown_inline(line, pal)


def render_notes(f: C.Frame, pal: dict, theme: str, notes: list[str], cur_row: int, cur_col: int,
                 top_line: int, dirty: bool, saved_at: float, slot: int = 0, slot_count: int = 1,
                 find_query: str = "", find_active: bool = False,
                 find_idx: int = 0, slot_name: str = "",
                 preview: bool = False) -> tuple[int, tuple[int, int]]:
    top = 3
    bottom = f.h - 1
    left = 2
    avail = f.w - 3
    content_h = bottom - top + 1
    if content_h < 5 or avail < 20:
        f.put_plain(top, left, "terminal too small", pal["muted"])
        return top_line, (cur_row, cur_col)
    label = slot_name or f"note {slot + 1}"
    if preview:
        title = f"markdown preview · {label} · {slot + 1}/{max(1, slot_count)}"
    else:
        title = f"quick notes · {label} · {slot + 1}/{max(1, slot_count)}"
    box = card(f, pal, theme, top, left, avail, content_h, title, active=True)
    if not box:
        return top_line, (cur_row, cur_col)
    by, bx, bw, bh = box
    if bh < 3:
        return top_line, (cur_row, cur_col)
    state = "unsaved changes" if dirty else (f"saved {time.strftime('%H:%M', time.localtime(saved_at))}" if saved_at else "saved")
    right = C.paint(state, pal["yellow"] if dirty else pal["accent_dim"])
    if find_active:
        matches = note_find_matches(notes, find_query)
        total = len(matches)
        qtxt = find_query if find_query else ""
        pos = f"{min(find_idx + 1, total)}/{total}" if total else "0/0"
        info = (C.paint("find › ", pal["accent"], bold=True)
                + C.paint(qtxt, pal["fg"], bold=True)
                + C.paint("█", pal["accent2"])
                + C.paint(f"   {pos} matches   enter next · esc close", pal["muted"]))
    elif preview:
        info = (C.paint("Markdown preview", pal["accent"], bold=True)
                + C.paint(" · Ctrl+G edit · Ctrl+E export · ↑↓ scroll · Ctrl+R rename", pal["muted"]))
    else:
        info = C.paint("Ctrl+S save · Ctrl+F find · Ctrl+L check · Ctrl+G preview · Ctrl+R rename · Ctrl+X delete", pal["muted"])
    info_w = max(0, bw - C.vis_len(state) - 2)
    f.put(by, bx, C.clip_ansi(info, info_w), info_w)
    if bw > C.vis_len(state) + 4:
        f.put(by, bx + bw - C.vis_len(state), right, C.vis_len(state))
    editor_y = by + 1
    editor_h = bh - 1
    if editor_h < 1:
        return top_line, (cur_row, cur_col)
    gutter = 4 if bw >= 30 else 0
    text_w = max(4, bw - gutter - (2 if gutter else 0))
    if preview:
        top_line = max(0, min(top_line, max(0, len(notes) - editor_h)))
        in_code = sum(1 for ln in notes[:top_line] if ln.strip().startswith("```")) % 2 == 1
        for i in range(editor_h):
            idx = top_line + i
            if idx >= len(notes):
                break
            line = notes[idx]
            styled = style_markdown_line(line, pal, in_code)
            if line.strip().startswith("```"):
                in_code = not in_code
            tx = bx
            if gutter:
                f.put(editor_y + i, bx, C.paint(f"{idx + 1:>{gutter}} ", pal["accent_dim"]), gutter + 1)
                tx = bx + gutter + 1
            f.put(editor_y + i, tx, C.clip_ansi(styled if styled else " ", text_w), text_w)
        if not notes or (len(notes) == 1 and notes[0] == ""):
            hint = "Nothing to preview yet · Ctrl+G to go back and write"
            f.put_plain(editor_y, bx + 2, C.clip_plain(hint, max(1, bw - 4)), pal["accent_dim"], max(1, bw - 4))
        return top_line, (cur_row, cur_col)
    query = find_query if find_active else ""
    # keep cursor visible vertically
    top_line = max(0, min(top_line, max(0, len(notes) - editor_h)))
    if cur_row < top_line:
        top_line = cur_row
    elif cur_row >= top_line + editor_h:
        top_line = cur_row - editor_h + 1
    top_line = max(0, min(top_line, max(0, len(notes) - editor_h)))
    for i in range(editor_h):
        idx = top_line + i
        if idx >= len(notes):
            break
        line = notes[idx]
        display_w = C.vis_len(line[:cur_col]) if idx == cur_row else 0
        start_idx = 0
        if idx == cur_row and display_w >= text_w:
            start_idx = max(0, cur_col - text_w + 2)
        prefix = ""
        if gutter:
            prefix = C.paint(f"{idx + 1:>{gutter}} ", pal["accent_dim"] if idx != cur_row else pal["muted"])
            f.put(editor_y + i, bx, prefix, gutter + 1)
        tx = bx + (gutter + 1 if gutter else 0)
        if idx == cur_row and start_idx <= cur_col:
            before = line[start_idx:cur_col]
            at = line[cur_col:cur_col + 1]
            after = line[cur_col + 1:]
            before_w = C.vis_len(before)
            if before_w <= text_w:
                cur_cell = at if at else " "
                cur_width = C.char_width(cur_cell) or 1
                if before_w + cur_width <= text_w:
                    styled_before = style_note_slice(line, start_idx, cur_col, pal, query)
                    styled_cursor = C.paint(cur_cell, pal["bg"], pal["accent"], bold=True)
                    f.put(editor_y + i, tx, styled_before + styled_cursor, min(bw, before_w + cur_width))
                    rest_w = text_w - before_w - cur_width
                    if after and rest_w > 0:
                        styled_after = C.clip_ansi(style_note_slice(line, cur_col + 1, len(line), pal, query), rest_w)
                        f.put(editor_y + i, tx + before_w + cur_width, styled_after, rest_w)
                else:
                    f.put(editor_y + i, tx, C.clip_ansi(style_note_slice(line, start_idx, len(line), pal, query), text_w), text_w)
            else:
                f.put(editor_y + i, tx, C.clip_ansi(style_note_slice(line, start_idx, len(line), pal, query), text_w), text_w)
        else:
            styled = style_note_slice(line, start_idx, len(line), pal, query,
                                      base_color=pal["fg"] if notes else pal["accent_dim"])
            f.put(editor_y + i, tx, C.clip_ansi(styled, text_w), text_w)
    if not notes or ((len(notes) == 1 and notes[0] == "") and not dirty):
        hint = "Type here · notes save automatically in ~/.local/share/ryu/"
        hint_col = bx + (gutter + 1 if gutter else 0) + 2
        f.put_plain(editor_y, hint_col, C.clip_plain(hint, max(1, text_w - 2)), pal["accent_dim"], max(1, text_w - 2))
    return top_line, (cur_row, cur_col)


# --------------------------------------------------------------------------- keybind sheet

BINDS_FILE = Path.home() / ".config" / "hypr" / "binds.lua"

KEY_TOKEN_NAMES = {
    "SUPER": "Super", "CTRL": "Ctrl", "SHIFT": "Shift", "ALT": "Alt",
    "Return": "Enter",
    "bracketright": "]", "bracketleft": "[", "slash": "/", "period": ".", "comma": ",",
    "equal": "=", "minus": "-",
    "mouse_down": "Scroll Down", "mouse_up": "Scroll Up",
    "mouse:272": "Drag", "mouse:273": "Resize",
}

HW_KEY_NAMES = {
    "XF86AudioRaiseVolume": "Vol +", "XF86AudioLowerVolume": "Vol −", "XF86AudioMute": "Mute",
    "XF86AudioMicMute": "Mic Mute", "XF86MonBrightnessUp": "Bright +",
    "XF86MonBrightnessDown": "Bright −", "XF86AudioNext": "Next Track",
    "XF86AudioPlay": "Play/Pause", "XF86AudioPrev": "Prev Track",
}

SECTION_TITLES = {
    "apps": "apps & launchers",
    "windows": "windows",
    "tab groups": "tab groups",
    "focus": "focus",
    "scrolling layout": "scrolling layout",
    "workspaces 1-9": "workspaces",
    "scratchpad": "scratchpad",
    "mouse": "mouse",
    "capture": "capture",
    "media / brightness": "media & brightness",
}

BOARD_KEY_SECTIONS: list[tuple[str, list[tuple[str, str]]]] = [
    ("board", [
        ("Tab / Shift+Tab", "cycle pages · dashboard / focus / notes / keys"),
        ("?", "open this keybind sheet (dashboard & focus)"),
        ("Ctrl+K", "open this keybind sheet (notes)"),
        (":", "command palette · math, timers, ryu actions"),
        ("Ctrl+T", "toggle glass / brutal card theme"),
        ("t", "glass / brutal theme (focus page: cycle task)"),
        ("f", "zen mode on the focus page (f / Esc exits)"),
        ("Esc", "close · zen/keys/notes: back one step"),
        ("q / Ctrl+Q", "close ryu-board"),
    ]),
    ("dashboard", [
        ("Space", "play / pause"),
        ("n / p", "next / previous track"),
        ("← / →", "seek −5s / +5s"),
        ("w", "refresh weather"),
        ("c", "set weather city (saved to weather.city)"),
    ]),
    ("focus timers", [
        ("1 / 2 / 3", "pomodoro / stopwatch / countdown"),
        ("Space", "start / pause active timer (auto-DND on work run)"),
        ("s", "skip to next phase (pomodoro)"),
        ("a", "auto-start next phase (pomodoro)"),
        ("t", "cycle active task from open note checklists"),
        ("d / n / v", "do not disturb · night light · mute audio"),
        ("r", "reset active timer"),
        ("+ / -", "adjust phase length by 1 minute"),
        ("c", "focus settings · lengths, long break, auto-start"),
        ("f", "zen mode · digits only, Esc exits"),
        (":", "command palette · focus 25, break 5, pause"),
    ]),
    ("focus settings", [
        ("↑/↓ or j/k", "choose setting"),
        ("←/→ or -/+", "adjust · toggle auto-start"),
        ("Space", "toggle auto-start"),
        ("Esc / Enter / c", "close settings"),
    ]),
    ("quick notes", [
        ("type", "write notes (auto-saves after 2s)"),
        ("Enter", "new line"),
        ("←↑↓→ · Home / End", "move cursor"),
        ("PgUp / PgDn", "jump 10 lines"),
        ("Backspace / Delete", "delete character"),
        ("Ctrl+S", "save now"),
        ("Ctrl+N", "new note"),
        ("Ctrl+O / Ctrl+P", "next / previous note"),
        ("Ctrl+L", "toggle checklist (- [ ] / - [x])"),
        ("Ctrl+G", "toggle Markdown preview"),
        ("Ctrl+F", "find in note · enter next · esc close"),
        ("Ctrl+R", "rename current note"),
        ("Ctrl+X", "delete current note (confirm)"),
        ("Ctrl+E", "export all notes to board-notes-export.md"),
        ("Ctrl+K", "open keybind sheet"),
    ]),
    ("keys sheet", [
        ("/", "search keybinds (fuzzy, keys + descriptions)"),
        ("↑/↓ or j/k", "scroll one line"),
        ("PgUp / PgDn", "scroll one page"),
        ("Home / End", "jump to top / bottom"),
        ("Esc", "clear filter, then back to previous page"),
        ("q / ?", "back to previous page"),
    ]),
    ("ryu-now overlay", [
        ("Space", "play / pause"),
        ("n / p", "next / previous track"),
        ("← / →", "seek −5s / +5s"),
        ("c", "toggle cava spectrum"),
        ("q / Esc", "close overlay"),
    ]),
    ("ryu-saver", [
        ("any key / click", "dismiss the idle scene"),
    ]),
]

_KEYS_CACHE: dict = {"sig": None, "sections": [], "conflicts": {}}
MOD_TOKENS = {"SUPER", "CTRL", "SHIFT", "ALT"}


def pretty_binding_key(raw: str) -> str:
    raw = raw.strip()
    if raw in HW_KEY_NAMES:
        return HW_KEY_NAMES[raw]
    parts = [p.strip() for p in raw.split(" + ")]
    return " + ".join(KEY_TOKEN_NAMES.get(p, p) for p in parts)


def binding_chord(expr: str) -> str:
    quoted = re.findall(r'"([^"]*)"', expr)
    if not quoted:
        return ""
    raw = ("SUPER" + "".join(quoted)) if expr.strip().startswith("mod") else "".join(quoted)
    return raw.strip()


def canonical_chord(raw: str) -> str:
    """Modifier order does not matter: 'CTRL + SUPER + W' == 'SUPER + CTRL + W'."""
    parts = [p.strip() for p in raw.split(" + ") if p.strip()]
    if not parts:
        return ""
    mods = sorted({p.upper() for p in parts if p.upper() in MOD_TOKENS})
    keys = [p for p in parts if p.upper() not in MOD_TOKENS]
    return " + ".join(mods + keys)


def parse_hypr_bind_conflicts(src: str) -> dict[str, list[str]]:
    """Static chords bound more than once -> {pretty chord: [descriptions]}."""
    seen: dict[str, list[str]] = {}
    pretty: dict[str, str] = {}
    loop = 0
    for line in src.splitlines():
        st = line.strip()
        if st.startswith("for ") and st.endswith("do"):
            loop += 1
            continue
        if loop:
            if st == "end" and not line.startswith(" "):
                loop -= 1
            continue
        m = re.search(r"^\s*hl\.bind\((.+?),.*?(?:-- @ (.+))?$", line)
        if not m:
            continue
        raw = binding_chord(m.group(1))
        if not raw:
            continue
        canon = canonical_chord(raw)
        seen.setdefault(canon, []).append((m.group(2) or "").strip())
        pretty.setdefault(canon, pretty_binding_key(raw))
    return {pretty[k]: v for k, v in seen.items() if len(v) > 1}


def parse_hypr_binds() -> list[tuple[str, list[tuple[str, str]]]]:
    """Parse every described bind from ~/.config/hypr/binds.lua, grouped by section."""
    try:
        sig = BINDS_FILE.stat().st_mtime_ns
    except OSError:
        sig = None
    if sig is not None and _KEYS_CACHE["sig"] == sig and _KEYS_CACHE["sections"]:
        return _KEYS_CACHE["sections"]
    try:
        src = read_text(BINDS_FILE)
    except OSError:
        src = ""
    sections: list[tuple[str, list[tuple[str, str]]]] = []
    cur: list[tuple[str, str]] | None = None
    loop = 0
    for line in src.splitlines():
        st = line.strip()
        if st.startswith("for ") and st.endswith("do"):
            loop += 1
            continue
        if loop:
            if st == "end" and not line.startswith(" "):
                loop -= 1
            continue
        if line.startswith("-- "):
            m = re.match(r"^-- ([a-z][a-z0-9 /-]*?)(?: \(.*\))?$", line)
            if m:
                raw_title = m.group(1).strip()
                cur = []
                sections.append((SECTION_TITLES.get(raw_title, raw_title), cur))
                continue
            m = re.match(r"^-- keys: (.+?) \| (.+)$", line)
            if m and cur is not None:
                cur.append((pretty_binding_key(m.group(1)), m.group(2).strip()))
            continue
        m = re.search(r"^\s*hl\.bind\((.+?),.*?-- @ (.+)$", line)
        if m and cur is not None:
            raw = binding_chord(m.group(1))
            if raw:
                cur.append((pretty_binding_key(raw), m.group(2).strip()))
    sections = [(title, items) for title, items in sections if items]
    _KEYS_CACHE["sig"] = sig
    _KEYS_CACHE["sections"] = sections
    _KEYS_CACHE["conflicts"] = parse_hypr_bind_conflicts(src)
    return sections


def hypr_bind_conflicts() -> dict[str, list[str]]:
    parse_hypr_binds()
    return dict(_KEYS_CACHE.get("conflicts") or {})


def load_key_sheet() -> list[tuple[str, list[tuple[str, str]]]]:
    data: list[tuple[str, list[tuple[str, str]]]] = list(BOARD_KEY_SECTIONS)
    data.extend(parse_hypr_binds())
    return data


def fuzzy_score(query: str, text: str) -> int | None:
    """All whitespace-separated tokens must match (substring preferred, subsequence allowed)."""
    q = query.strip().lower()
    if not q:
        return 0
    low = text.lower()
    score = 0
    for tok in q.split():
        idx = low.find(tok)
        if idx >= 0:
            score += 100 - min(60, idx)
            continue
        pos = 0
        first = -1
        for ch in tok:
            p = low.find(ch, pos)
            if p < 0:
                return None
            if first < 0:
                first = p
            pos = p + 1
        score += 25 - min(20, first)
    return score


def filter_key_sheet(sheet: list[tuple[str, list[tuple[str, str]]]],
                     query: str) -> tuple[list[tuple[str, list[tuple[str, str]]]], int, int]:
    """Filter and rank key sheet entries; returns (sections, entries, sections count)."""
    q = query.strip()
    out: list[tuple[str, list[tuple[str, str]]]] = []
    entries = 0
    for title, items in sheet:
        if not items:
            continue
        if not q:
            hits = list(items)
        else:
            scored: list[tuple[float, int, tuple[str, str]]] = []
            for i, (key, desc) in enumerate(items):
                sc = fuzzy_score(q, key + " " + desc)
                if sc is not None:
                    scored.append((-sc, i, (key, desc)))
            scored.sort()
            hits = [item for _, _, item in scored]
        if hits:
            out.append((title, hits))
            entries += len(hits)
    return out, entries, len(out)


def build_key_rows(sheet: list[tuple[str, list[tuple[str, str]]]], query: str = "",
                   conflicts: dict[str, list[str]] | None = None) -> tuple[list[tuple[str, str, str]], int, int, int]:
    """Flatten the (optionally filtered) key sheet into flow rows; mark duplicate chords."""
    filtered, entries, section_count = filter_key_sheet(sheet, query)
    total_entries = sum(len(items) for _, items in sheet if items)
    conflict_set = set((conflicts or {}).keys())
    rows: list[tuple[str, str, str]] = []
    q = query.strip()
    for title, items in filtered:
        sec_label = f"{title} · {len(items)}" if q else title
        rows.append(("sec", sec_label, ""))
        for key, desc in items:
            if key in conflict_set:
                rows.append(("key", key, "⚠ conflict · " + desc))
            else:
                rows.append(("key", key, desc))
    return rows, entries, section_count, total_entries


def flow_keys(rows: list[tuple[str, str, str]], start: int, cols: int,
              area_h: int) -> tuple[list[list[tuple[str, str, str]]], int]:
    """Flow rows into columns; never strand a section header at the bottom of one."""
    columns: list[list[tuple[str, str, str]]] = []
    pos = start
    total = len(rows)
    for _ in range(cols):
        col: list[tuple[str, str, str]] = []
        while pos < total and len(col) < area_h:
            row = rows[pos]
            if row[0] == "sec" and len(col) == area_h - 1 and pos + 1 < total:
                break
            col.append(row)
            pos += 1
        columns.append(col)
    return columns, pos


def render_keys(f: C.Frame, pal: dict, theme: str, ui: dict) -> None:
    top = 3
    bottom = f.h - 1
    left = 2
    avail = f.w - 3
    content_h = bottom - top + 1
    if content_h < 5 or avail < 20:
        f.put_plain(top, left, "terminal too small", pal["muted"])
        return
    query = str(ui.get("keys_query", "") or "")
    searching = bool(ui.get("keys_search"))
    card_title = "keybinds · search" if (query or searching) else "keybinds · all"
    box = card(f, pal, theme, top, left, avail, content_h, card_title, active=True)
    if not box:
        return
    by, bx, bw, bh = box
    if bh < 2:
        return
    conflicts = hypr_bind_conflicts()
    sheet = load_key_sheet()
    rows, entries, section_count, total_entries = build_key_rows(sheet, query, conflicts)
    total_sections = sum(1 for _, items in sheet if items)
    total = len(rows)
    area_y = by + 1
    area_h = bh - 1
    cols = 2 if bw >= 96 else 1
    gap = 3 if cols == 2 else 0
    col_w = max(10, (bw - gap * (cols - 1)) // cols)
    rows_per_page = max(1, cols * area_h)
    max_scroll = max(0, total - 1)
    if total:
        for s in range(max(0, total - rows_per_page), total):
            _, nxt = flow_keys(rows, s, cols, area_h)
            if nxt >= total:
                max_scroll = s
                break
        else:
            max_scroll = 0
    else:
        max_scroll = 0
    try:
        scroll = int(ui.get("keys_scroll", 0))
    except (TypeError, ValueError):
        scroll = 0
    scroll = max(0, min(scroll, max_scroll))
    columns, shown_end = flow_keys(rows, scroll, cols, area_h) if total else ([], 0)
    ui["keys_scroll"] = scroll
    ui["keys_page_rows"] = rows_per_page
    ui["keys_end"] = max_scroll
    ui["keys_next"] = shown_end

    # header line: search prompt, active filter, or the all-keybinds summary
    if searching:
        qtxt = C.clip_plain(query, max(1, bw - 28))
        left_ansi = (C.paint("find › ", pal["accent"], bold=True) + C.paint(qtxt, pal["fg"], bold=True)
                     + C.paint("█", pal["accent2"]))
        right = f"{entries} match" + ("" if entries == 1 else "es")
        right_col = pal["muted"] if entries else pal["yellow"]
        f.put(by, bx, C.clip_ansi(left_ansi, max(1, bw - C.vis_len(right) - 2)), max(1, bw - C.vis_len(right) - 2))
        if bw >= C.vis_len(right) + 8:
            f.put_plain(by, bx + bw - C.vis_len(right), right, right_col)
    else:
        if query:
            info = (f"filter › {query} · {entries} of {total_entries} entries"
                    f" · {section_count}/{total_sections} sections · esc clear")
            right = "all fit" if max_scroll == 0 else f"{scroll + 1:>3}–{shown_end:<3} / {total}"
            info_col = pal["muted"]
        else:
            info = f"all keybinds · {total_entries} entries · {total_sections} sections"
            if conflicts:
                info += f" · ⚠ {len(conflicts)} conflict" + ("" if len(conflicts) == 1 else "s")
            right = "all fit" if max_scroll == 0 else f"{scroll + 1:>3}–{shown_end:<3} / {total}"
            info_col = pal["yellow"] if conflicts else pal["muted"]
        info_w = max(0, bw - C.vis_len(right) - 2)
        info_txt = C.clip_plain(info, info_w)
        f.put_plain(by, bx, info_txt, info_col, max(1, C.vis_len(info_txt)))
        if bw >= C.vis_len(info_txt) + C.vis_len(right) + 2:
            f.put_plain(by, bx + bw - C.vis_len(right), right, pal["accent_dim"])

    if not total:
        msg = f"no keybinds match “{C.clip_plain(query, max(8, bw - 12))}”"
        center_ansi(f, by + max(1, area_h // 2), bx, bw, C.paint(msg, pal["fg"], None, bold=True))
        hint = "backspace to edit · esc clears the filter" if searching or query else ""
        if hint and area_h >= 3:
            center_ansi(f, by + max(2, area_h // 2 + 1), bx, bw, C.paint(hint, pal["accent_dim"]))
        return

    key_rows = [r[1] for col in columns for r in col if r[0] == "key"]
    kmax = max((C.vis_len(k) for k in key_rows), default=16)
    key_w = max(10, min(kmax, 24, max(10, int(col_w * 0.48))))

    for ci in range(cols):
        cx = bx + ci * (col_w + gap)
        chunk = columns[ci] if ci < len(columns) else []
        for ri, (kind, text, desc) in enumerate(chunk):
            ry = area_y + ri
            if kind == "sec":
                if theme == "brutal":
                    label = f" {text.upper()} "
                    line = C.paint(label, pal["bg"], pal["accent"], bold=True)
                    rest = col_w - C.vis_len(label)
                    if rest > 0:
                        line += C.paint("━" * rest, pal["fg"], bold=True)
                else:
                    label = f"▸ {text}"
                    line = C.paint(label, pal["accent"], None, bold=True)
                    rest = col_w - C.vis_len(label) - 1
                    if rest > 0:
                        line += C.paint(" " + "─" * rest, pal["overlay"])
                f.put(ry, cx, C.clip_ansi(line, col_w), col_w)
            else:
                kt = C.clip_plain(text, key_w)
                pad = max(1, key_w - C.vis_len(kt) + 1)
                dtw = max(0, col_w - C.vis_len(kt) - pad)
                dt = C.clip_plain(desc, dtw)
                if text in conflicts:
                    kcol = pal["yellow"]
                else:
                    kcol = pal["fg"] if theme == "brutal" else pal["accent2"]
                dcol = pal["yellow"] if desc.startswith("⚠") else pal["fg"]
                line = (C.paint(kt, kcol, None, bold=True) + " " * pad
                        + C.paint(dt, dcol))
                f.put(ry, cx, C.clip_ansi(line, col_w), col_w)


def backdrop_rows(pal: dict, theme: str, h: int) -> list[str] | None:
    """Subtle palette-tinted glow at the top of the opaque backdrop (glass only)."""
    if theme == "brutal":
        return None
    rows = [pal["bg"]] * h
    band = min(7, max(2, h // 5))
    for i in range(band):
        t = 1.0 - i / band
        rows[i] = C.mix_hex(pal["bg"], pal["accent"], 0.10 * (t ** 1.6))
    return rows


def draw_city_prompt(f: C.Frame, pal: dict, theme: str, value: str,
                     top: int, bottom: int, left: int, avail: int) -> None:
    content_h = bottom - top + 1
    panel_w = min(max(28, avail - 2), 52)
    if avail < 28:
        panel_w = max(10, avail)
    panel_h = 5
    if content_h < panel_h:
        panel_h = max(3, content_h)
    py = top + max(0, (content_h - panel_h) // 2)
    px = left + max(0, (avail - panel_w) // 2)
    f.erase_rect(py, px, panel_w, panel_h)
    box = card(f, pal, theme, py, px, panel_w, panel_h, "weather city", active=True)
    if not box:
        return
    by, bx, bw, bh = box
    if bh < 1:
        return
    shown = value[-max(1, bw - 4):] if len(value) > bw - 4 else value
    line = (C.paint("› ", pal["accent"], bold=True) + C.paint(shown, pal["fg"], bold=True)
            + C.paint("█", pal["accent2"]))
    f.put(by, bx, C.clip_ansi(line, bw), bw)
    if bh >= 2:
        hint = "enter save & refresh · esc cancel · empty = auto-detect"
        f.put_plain(by + 1, bx, C.clip_plain(hint, bw), pal["muted"], bw)
    if bh >= 3:
        if os.environ.get("RYU_WEATHER_CITY", "").strip():
            note = "env RYU_WEATHER_CITY overrides this file"
        else:
            note = "saved to ~/.config/ryu/weather.city"
        f.put_plain(by + 2, bx, C.clip_plain(note, bw), pal["accent_dim"], bw)


def draw_note_prompt(f: C.Frame, pal: dict, theme: str, mode: str, value: str, label: str,
                     top: int, bottom: int, left: int, avail: int) -> None:
    content_h = bottom - top + 1
    panel_w = min(max(30, avail - 2), 58)
    if avail < 30:
        panel_w = max(10, avail)
    panel_h = 5 if content_h >= 5 else max(3, content_h)
    py = top + max(0, (content_h - panel_h) // 2)
    px = left + max(0, (avail - panel_w) // 2)
    title = "rename note" if mode == "rename" else "delete note"
    f.erase_rect(py, px, panel_w, panel_h)
    box = card(f, pal, theme, py, px, panel_w, panel_h, title, active=True)
    if not box:
        return
    by, bx, bw, bh = box
    if bh < 1:
        return
    if mode == "rename":
        shown = value[-max(1, bw - 4):] if len(value) > bw - 4 else value
        line = (C.paint("› ", pal["accent"], bold=True) + C.paint(shown, pal["fg"], bold=True)
                + C.paint("█", pal["accent2"]))
        f.put(by, bx, C.clip_ansi(line, bw), bw)
        if bh >= 2:
            f.put_plain(by + 1, bx, C.clip_plain("enter save · esc cancel · empty resets name", bw), pal["muted"], bw)
    else:
        line = C.paint("Delete ", pal["muted"]) + C.paint(label, pal["accent2"], None, bold=True) + C.paint("?", pal["muted"])
        f.put(by, bx, C.clip_ansi(line, bw), bw)
        if bh >= 2:
            f.put_plain(by + 1, bx, C.clip_plain("enter / y confirm · esc cancel · cannot be undone", bw),
                        pal["yellow"], bw)
    if bh >= 3:
        slot_txt = "this note will be removed and later slots shift up" if mode == "delete" else "shown in the card title and export"
        f.put_plain(by + 2, bx, C.clip_plain(slot_txt, bw), pal["accent_dim"], bw)


def draw_palette(f: C.Frame, pal: dict, theme: str, value: str,
                 top: int, bottom: int, left: int, avail: int,
                 sel: int = 0, history: list[str] | None = None) -> None:
    content_h = bottom - top + 1
    panel_w = min(max(32, avail - 2), 68)
    if avail < 32:
        panel_w = max(10, avail)
    sugs = palette_suggestions(value)
    want = (5 + min(7, len(sugs))) if sugs else 6
    panel_h = max(3, min(12, content_h, want))
    py = top + max(0, (content_h - panel_h) // 2)
    px = left + max(0, (avail - panel_w) // 2)
    f.erase_rect(py, px, panel_w, panel_h)
    box = card(f, pal, theme, py, px, panel_w, panel_h, "command palette", active=True)
    if not box:
        return
    by, bx, bw, bh = box
    if bh < 1:
        return
    shown = value[-max(1, bw - 5):] if len(value) > bw - 5 else value
    line = (C.paint("› ", pal["accent"], bold=True) + C.paint(shown, pal["fg"], bold=True)
            + C.paint("█", pal["accent2"]))
    f.put(by, bx, C.clip_ansi(line, bw), bw)
    if bh >= 2:
        preview = ""
        val = value.strip()
        cmdline = val[1:].strip() if val.startswith(":") else val
        if cmdline:
            res = eval_math(cmdline.lstrip("=")) if (cmdline.startswith("=") or cmdline[0].isdigit()) else None
            if res is not None:
                preview = f"= {res}"
            else:
                try:
                    parts = shlex.split(cmdline)
                except ValueError:
                    parts = []
                first = parts[0].lower() if parts else ""
                if first in ("help", "?"):
                    preview = "show palette help"
                elif first in ("pomo", "focus", "break", "stopwatch", "countdown",
                               "pause", "resume", "start", "reset", "skip", "theme", "bar",
                               "shader", "snapshot", "profile", "export", "dnd", "night", "mute"):
                    preview = "command · enter to run"
                elif first.startswith("ryu-"):
                    preview = "ryu action · enter to run"
        else:
            preview = "actions · type to filter · :help lists commands"
        if preview:
            f.put_plain(by + 1, bx, C.clip_plain(preview, bw), pal["accent2"], bw, bold=bool(cmdline))
    if bh >= 3:
        max_rows = (bh - 3) if bh >= 4 else (bh - 2)
        if max_rows > 0:
            if sugs:
                total = len(sugs)
                sel = max(0, min(sel, total - 1))
                start = max(0, min(sel - max_rows // 2, total - max_rows))
                for i in range(min(max_rows, total)):
                    idx = start + i
                    cmd, desc = sugs[idx]
                    is_sel = idx == sel
                    prefix = "› " if is_sel else "  "
                    room = bw - C.vis_len(prefix) - C.vis_len(cmd) - 2
                    tail = ("  " + C.clip_plain(desc, max(0, room))) if room >= 6 else ""
                    txt = (C.paint(prefix + cmd, pal["accent2"] if is_sel else pal["fg"], None, is_sel)
                           + (C.paint(tail, pal["accent_dim"] if is_sel else pal["muted"])))
                    f.put(by + 2 + i, bx, C.clip_ansi(txt, bw), bw)
            else:
                f.put_plain(by + 2, bx, C.clip_plain("no matching action · enter runs as typed", bw),
                            pal["muted"], bw)
    if bh >= 4:
        if value.strip() and history:
            hints = "↑/↓ history · tab complete · enter run · backspace delete · esc close"
        else:
            hints = "↑/↓ actions · tab complete · enter run · backspace delete · esc close"
        f.put_plain(by + bh - 1, bx, C.clip_plain(hints, bw), pal["accent_dim"], bw)


def draw_task_picker(f: C.Frame, pal: dict, theme: str, picker: dict,
                     top: int, bottom: int, left: int, avail: int) -> None:
    content_h = bottom - top + 1
    matches = [str(m) for m in (picker.get("matches") or [])]
    panel_w = min(max(32, avail - 2), 68)
    if avail < 32:
        panel_w = max(10, avail)
    want = 5 + min(6, len(matches))
    panel_h = max(3, min(12, content_h, want))
    py = top + max(0, (content_h - panel_h) // 2)
    px = left + max(0, (avail - panel_w) // 2)
    f.erase_rect(py, px, panel_w, panel_h)
    box = card(f, pal, theme, py, px, panel_w, panel_h, "pick task", active=True)
    if not box:
        return
    by, bx, bw, bh = box
    if bh < 1:
        return
    query = str(picker.get("query", ""))
    line = C.paint("focus › ", pal["accent"], bold=True) + C.paint(C.clip_plain(query, max(1, bw - 12)),
                                                                 pal["fg"], bold=True)
    f.put(by, bx, C.clip_ansi(line, bw), bw)
    if bh >= 2:
        f.put_plain(by + 1, bx, C.clip_plain(f"{len(matches)} matching open tasks", bw),
                    pal["muted"], bw)
    sel = max(0, min(int(picker.get("idx", 0)), max(0, len(matches) - 1)))
    max_rows = max(0, bh - 3) if bh >= 4 else max(0, bh - 2)
    if matches and max_rows > 0:
        start = max(0, min(sel - max_rows // 2, len(matches) - max_rows))
        for i in range(min(max_rows, len(matches))):
            idx = start + i
            is_sel = idx == sel
            prefix = "› " if is_sel else "  "
            txt = C.paint(prefix + C.clip_plain(matches[idx], max(1, bw - 2)),
                          pal["accent2"] if is_sel else pal["fg"], None, is_sel)
            f.put(by + 2 + i, bx, C.clip_ansi(txt, bw), bw)
    if bh >= 4:
        f.put_plain(by + bh - 1, bx, C.clip_plain("↑/↓ select · enter start focus · esc cancel", bw),
                    pal["accent_dim"], bw)


def draw_toast(f: C.Frame, pal: dict, theme: str, text: str) -> None:
    if not text:
        return
    avail = max(4, f.w - 4)
    txt = C.clip_plain(text, avail - 4)
    tw = C.vis_len(txt)
    x = 2 + max(0, (avail - tw - 2) // 2)
    f.erase_rect(f.h, x - 1, tw + 4, 1)
    f.fill_rect(f.h, x - 1, tw + 4, 1, pal["surface"])
    f.put(f.h, x - 1, C.paint(" " + txt + " ", pal["accent2"], pal["surface"], bold=True), tw + 4)


def render(term: C.RawTerminal, pal: dict, ui: dict) -> None:
    w, h = term.size()
    theme = ui["theme"]
    page = ui["page"]
    rows_bg = backdrop_rows(pal, theme, h)
    f = C.Frame(w, h, bg=pal["bg"], row_bg=rows_bg)
    now_dt = datetime.now()
    mono_now = time.monotonic()
    if page == "focus" and ui.get("zen"):
        render_zen(f, pal, theme, ui["timers"], time.time())
        if ui.get("toast") and time.time() < float(ui.get("toast_until", 0.0)):
            draw_toast(f, pal, theme, str(ui.get("toast", "")))
        f.flush(term)
        return
    draw_header(f, pal, theme, page, now_dt)
    if page == "dashboard":
        if ui.get("city_prompt"):
            draw_city_prompt(f, pal, theme, str(ui.get("city_value", "")), 3, f.h - 1, 2, f.w - 3)
            draw_footer(f, pal, theme, [
                ("type", "city"), ("enter", "save & refresh"), ("esc", "cancel"), ("ctrl+q", "quit"),
            ])
        else:
            render_dashboard(f, pal, theme, now_dt, ui["meta"], ui["meta_at"], mono_now,
                             ui["notes"], ui["art_cache"])
            draw_footer(f, pal, theme, [
                ("tab", "pages"), (":", "palette"), ("?", "keys"), ("space", "play/pause"), ("n/p", "track"),
                ("←/→", "seek 5s"), ("w", "weather"), ("c", "city"), ("t", "theme"), ("q", "quit"),
            ])
    elif page == "focus":
        if ui.get("settings_open"):
            draw_settings_popover(f, pal, theme, ui["timers"], int(ui.get("settings_idx", 0)),
                                  3, f.h - 1, 2, f.w - 3)
            draw_footer(f, pal, theme, [
                ("↑/↓", "field"), ("←/→", "adjust"), ("space", "toggle"), ("esc/enter", "close"),
            ])
        else:
            render_focus(f, pal, theme, ui["timers"], time.time(), ui.get("stats"), None)
            draw_footer(f, pal, theme, [
                ("space", "start/pause"), ("s", "skip"), ("t", "task"), ("d/n/v", "desk"),
                ("c", "settings"), ("f", "zen"), ("1/2/3", "timer"), (":", "palette"),
                ("?", "keys"), ("tab", "pages"), ("q", "quit"),
            ])
    elif page == "notes":
        slot = int(ui.get("note_slot", 0))
        slot_count = len(set(note_slots()) | {slot})
        top_line, cur = render_notes(f, pal, theme, ui["notes"], ui["cur_row"], ui["cur_col"],
                                     ui["top_line"], ui["dirty"], ui["saved_at"],
                                     slot=slot, slot_count=slot_count,
                                     find_query=str(ui.get("find_query", "")),
                                     find_active=bool(ui.get("find_active")),
                                     find_idx=int(ui.get("find_idx", 0)),
                                     slot_name=note_name(slot),
                                     preview=bool(ui.get("note_preview")))
        ui["top_line"] = top_line
        ui["cur_row"], ui["cur_col"] = cur
        if ui.get("note_prompt_mode"):
            mode = str(ui.get("note_prompt_mode"))
            label = note_name(slot) or f"note {slot + 1}"
            draw_note_prompt(f, pal, theme, mode, str(ui.get("note_prompt_value", "")), label,
                             3, f.h - 1, 2, f.w - 3)
            if mode == "rename":
                draw_footer(f, pal, theme, [("type", "name"), ("enter", "save"), ("esc", "cancel")])
            else:
                draw_footer(f, pal, theme, [("enter/y", "delete"), ("esc", "cancel")])
        elif ui.get("find_active"):
            draw_footer(f, pal, theme, [
                ("type", "search"), ("enter", "next match"), ("esc", "close find"), ("ctrl+s", "save"),
            ])
        elif ui.get("note_preview"):
            draw_footer(f, pal, theme, [
                ("ctrl+g", "edit"), ("↑/↓", "scroll"), ("ctrl+e", "export"), ("ctrl+r", "rename"),
                ("ctrl+o/p", "notes"), ("esc", "dashboard"), ("tab", "pages"),
            ])
        else:
            draw_footer(f, pal, theme, [
                ("ctrl+s", "save"), ("ctrl+f", "find"), ("ctrl+l", "check"), ("ctrl+g", "preview"),
                ("ctrl+r", "rename"), ("ctrl+x", "delete"), ("ctrl+n", "new"), ("ctrl+o/p", "notes"),
                ("tab", "pages"),
            ])
    else:
        render_keys(f, pal, theme, ui)
        if ui.get("keys_search"):
            draw_footer(f, pal, theme, [
                ("type", "search"), ("enter", "apply"), ("esc", "clear & close"), ("backspace", "delete"),
            ])
        elif ui.get("keys_query"):
            draw_footer(f, pal, theme, [
                ("/", "search"), ("↑/↓", "scroll"), ("pgup/pgdn", "page"),
                ("esc", "clear"), ("tab", "pages"), ("q", "back"), ("ctrl+q", "quit"),
            ])
        else:
            draw_footer(f, pal, theme, [
                ("/", "search"), ("↑/↓", "scroll"), ("pgup/pgdn", "page"), ("home/end", "top/bottom"),
                ("tab", "pages"), ("?/esc/q", "back"), ("ctrl+q", "quit"),
            ])
    if ui.get("palette_active") and page != "notes":
        draw_palette(f, pal, theme, str(ui.get("palette_value", "")), 3, f.h - 1, 2, f.w - 3,
                     int(ui.get("palette_idx", 0)), list(ui.get("palette_history") or []))
    if ui.get("task_picker") and page != "notes":
        draw_task_picker(f, pal, theme, ui["task_picker"], 3, f.h - 1, 2, f.w - 3)
    if ui.get("toast") and time.time() < float(ui.get("toast_until", 0.0)):
        draw_toast(f, pal, theme, str(ui.get("toast", "")))
    f.flush(term)


# --------------------------------------------------------------------------- input handling

def note_insert(ui: dict, text: str) -> None:
    line = ui["notes"][ui["cur_row"]]
    c = ui["cur_col"]
    ui["notes"][ui["cur_row"]] = line[:c] + text + line[c:]
    ui["cur_col"] = c + len(text)
    ui["dirty"] = True
    ui["saved_at"] = 0.0


def note_handle_key(ui: dict, key: str) -> str | None:
    """Returns an action string for page-level commands, or None if consumed."""
    row, col = ui["cur_row"], ui["cur_col"]
    lines = ui["notes"]
    if ui.get("find_active"):
        if key == "esc":
            ui["find_active"] = False
            ui["find_query"] = ""
            ui["find_idx"] = 0
        elif key in ("ctrl-q", "ctrl-c"):
            ui["find_active"] = False
            return "quit"
        elif key == "ctrl-s":
            return "save"
        elif key == "tab":
            ui["find_active"] = False
            return "next-page"
        elif key == "shift-tab":
            ui["find_active"] = False
            return "prev-page"
        elif key == "ctrl-k":
            ui["find_active"] = False
            return "keys"
        elif key == "enter":
            matches = note_find_matches(lines, str(ui.get("find_query", "")))
            if matches:
                ui["find_idx"] = (int(ui.get("find_idx", 0)) + 1) % len(matches)
                jump_to_match(ui)
        elif key == "backspace":
            ui["find_query"] = str(ui.get("find_query", ""))[:-1]
            ui["find_idx"] = 0
            jump_to_match(ui)
        elif key == "ctrl-u":
            ui["find_query"] = ""
            ui["find_idx"] = 0
            ui["find_total"] = 0
        elif key == "space":
            ui["find_query"] = str(ui.get("find_query", "")) + " "
            ui["find_idx"] = 0
            jump_to_match(ui)
        elif len(key) == 1 and ord(key) >= 32:
            ui["find_query"] = str(ui.get("find_query", "")) + key
            ui["find_idx"] = 0
            jump_to_match(ui)
        return None
    if ui.get("note_preview"):
        if key == "esc":
            ui["note_preview"] = False
        elif key in ("ctrl-q", "ctrl-c"):
            return "quit"
        elif key == "tab":
            return "next-page"
        elif key == "shift-tab":
            return "prev-page"
        elif key == "ctrl-t":
            return "toggle-theme"
        elif key == "ctrl-k":
            return "keys"
        elif key == "ctrl-g":
            return "toggle-preview"
        elif key == "ctrl-e":
            return "export-notes"
        elif key == "ctrl-r":
            return "rename-note"
        elif key == "ctrl-x":
            return "delete-note"
        elif key == "ctrl-s":
            return "save"
        elif key == "ctrl-n":
            return "new-note"
        elif key == "ctrl-o":
            return "next-note"
        elif key == "ctrl-p":
            return "prev-note"
        elif key in ("up", "k"):
            ui["top_line"] = max(0, int(ui.get("top_line", 0)) - 1)
        elif key in ("down", "j"):
            ui["top_line"] = int(ui.get("top_line", 0)) + 1
        elif key == "pageup":
            ui["top_line"] = max(0, int(ui.get("top_line", 0)) - 10)
        elif key == "pagedown":
            ui["top_line"] = int(ui.get("top_line", 0)) + 10
        elif key == "home":
            ui["top_line"] = 0
        elif key == "end":
            ui["top_line"] = 10 ** 9
        return None
    if key == "space":
        note_insert(ui, " ")
    elif key == "enter":
        line = lines[row]
        lines[row] = line[:col]
        lines.insert(row + 1, line[col:])
        ui["cur_row"], ui["cur_col"] = row + 1, 0
        ui["dirty"] = True
    elif key == "backspace":
        if col > 0:
            line = lines[row]
            lines[row] = line[: col - 1] + line[col:]
            ui["cur_col"] = col - 1
            ui["dirty"] = True
        elif row > 0:
            prev = lines[row - 1]
            lines[row - 1] = prev + lines[row]
            del lines[row]
            ui["cur_row"], ui["cur_col"] = row - 1, len(prev)
            ui["dirty"] = True
    elif key == "delete":
        line = lines[row]
        if col < len(line):
            lines[row] = line[:col] + line[col + 1:]
            ui["dirty"] = True
        elif row + 1 < len(lines):
            lines[row] = line + lines[row + 1]
            del lines[row + 1]
            ui["dirty"] = True
    elif key == "left":
        if col > 0:
            ui["cur_col"] = col - 1
        elif row > 0:
            ui["cur_row"] = row - 1
            ui["cur_col"] = len(lines[row - 1])
    elif key == "right":
        if col < len(lines[row]):
            ui["cur_col"] = col + 1
        elif row + 1 < len(lines):
            ui["cur_row"] = row + 1
            ui["cur_col"] = 0
    elif key == "up":
        if row > 0:
            ui["cur_row"] = row - 1
            ui["cur_col"] = min(col, len(lines[row - 1]))
    elif key == "down":
        if row + 1 < len(lines):
            ui["cur_row"] = row + 1
            ui["cur_col"] = min(col, len(lines[row + 1]))
    elif key == "home":
        ui["cur_col"] = 0
    elif key == "end":
        ui["cur_col"] = len(lines[row])
    elif key == "ctrl-s":
        return "save"
    elif key == "esc":
        return "dashboard"
    elif key in ("ctrl-q", "ctrl-c"):
        return "quit"
    elif key == "tab":
        return "next-page"
    elif key == "shift-tab":
        return "prev-page"
    elif key == "ctrl-t":
        return "toggle-theme"
    elif key == "ctrl-k":
        return "keys"
    elif key in ("ctrl-l", "ctrl-d"):
        lines[row] = toggle_checklist_line(lines[row])
        ui["cur_col"] = min(ui["cur_col"], len(lines[row]))
        ui["dirty"] = True
        ui["saved_at"] = 0.0
    elif key == "ctrl-f":
        ui["find_active"] = True
        ui["find_query"] = ""
        ui["find_idx"] = 0
        ui["find_total"] = 0
    elif key == "ctrl-n":
        return "new-note"
    elif key == "ctrl-o":
        return "next-note"
    elif key == "ctrl-p":
        return "prev-note"
    elif key == "ctrl-g":
        return "toggle-preview"
    elif key == "ctrl-r":
        return "rename-note"
    elif key == "ctrl-x":
        return "delete-note"
    elif key == "ctrl-e":
        return "export-notes"
    elif key == "pageup":
        ui["cur_row"] = max(0, row - 10)
        ui["cur_col"] = min(col, len(lines[ui["cur_row"]]))
    elif key == "pagedown":
        ui["cur_row"] = min(len(lines) - 1, row + 10)
        ui["cur_col"] = min(col, len(lines[ui["cur_row"]]))
    elif len(key) == 1 and ord(key) >= 32:
        note_insert(ui, key)
    return None


def note_right_click(ui: dict, key: str, term_h: int) -> bool:
    """Toggle the checklist line under a right-click in the note editor."""
    if not key.startswith("mouse:right:"):
        return False
    if ui.get("note_preview") or ui.get("find_active") or ui.get("note_prompt_mode"):
        return False
    try:
        my = int(key.split(":")[3])
    except (IndexError, ValueError):
        return False
    row0 = my - 1
    editor_top = 5
    editor_h = max(0, int(term_h) - 6)
    if row0 < editor_top or row0 >= editor_top + editor_h:
        return False
    lines = ui["notes"]
    idx = int(ui.get("top_line", 0)) + (row0 - editor_top)
    if idx < 0 or idx >= len(lines):
        return False
    lines[idx] = toggle_checklist_line(lines[idx])
    ui["cur_row"] = idx
    ui["cur_col"] = min(int(ui.get("cur_col", 0)), len(lines[idx]))
    ui["dirty"] = True
    ui["saved_at"] = 0.0
    return True


def notify(title: str, body: str, action: str | None = None,
           action_cmd: list[str] | None = None) -> None:
    if not _system_enabled() or not shutil.which("notify-send"):
        return
    if action and action_cmd:
        def worker() -> None:
            try:
                res = subprocess.run(
                    ["notify-send", "-a", "ryu-board", "-A", f"start-break={action}", title, body],
                    capture_output=True, text=True, timeout=3600,
                )
                if res.returncode == 0 and "start-break" in (res.stdout or ""):
                    subprocess.Popen(action_cmd, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                     start_new_session=True)
                elif res.returncode != 0:
                    subprocess.Popen(["notify-send", title, body], stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
            except (OSError, subprocess.SubprocessError):
                try:
                    subprocess.Popen(["notify-send", title, body], stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
                except OSError:
                    pass
        threading.Thread(target=worker, daemon=True).start()
        return
    try:
        subprocess.Popen(["notify-send", title, body], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def set_toast(ui: dict, msg: str, secs: float = 3.5) -> None:
    if msg:
        ui["toast"] = msg
        ui["toast_until"] = time.time() + secs


def save_notes_if_dirty(ui: dict) -> None:
    if ui["dirty"]:
        if save_notes(ui["notes"], int(ui.get("note_slot", 0))):
            ui["dirty"] = False
            ui["saved_at"] = time.time()


def open_note_slot(ui: dict, target: int) -> None:
    save_notes_if_dirty(ui)
    target = max(0, int(target))
    ui["note_slot"] = target
    ui["notes"] = load_notes(target)
    ui["cur_row"] = 0
    ui["cur_col"] = 0
    ui["top_line"] = 0
    ui["dirty"] = False
    ui["saved_at"] = time.time()
    ui["find_active"] = False
    ui["find_query"] = ""
    ui["find_idx"] = 0
    ui["find_total"] = 0
    ui["note_preview"] = False
    ui["note_prompt_mode"] = None
    ui["note_prompt_value"] = ""
    save_note_tab(target)


# --------------------------------------------------------------------------- main

def switch_page(ui: dict, page: str) -> None:
    if page not in PAGES:
        return
    if page == "keys" and ui["page"] != "keys":
        ui["keys_back"] = ui["page"]
        ui["keys_scroll"] = 0
        ui["keys_search"] = False
        ui["keys_query"] = ""
    if page != "notes":
        ui["find_active"] = False
        ui["note_prompt_mode"] = None
        ui["note_prompt_value"] = ""
    if page != "dashboard":
        ui["city_prompt"] = False
    if page != "focus":
        ui["settings_open"] = False
        ui["zen"] = False
    ui["page"] = page


def main() -> int:
    if "--start-break" in sys.argv[1:]:
        timers = load_timers()
        ok = start_break(timers)
        if ok:
            save_timers(timers)
        return 0 if ok else 1
    pal = C.load_palette()
    load_weather_cache()
    refresh_weather(False)
    threading.Thread(target=stats_worker, daemon=True).start()
    timers = load_timers()
    dnd_before = bool(timers["pomodoro"].get("dnd_auto"))
    sync_focus_dnd(timers)
    if bool(timers["pomodoro"].get("dnd_auto")) != dnd_before:
        save_timers(timers)
    refresh_desk(True)
    stats = load_stats()
    if sync_stats_from_timers(stats, timers):
        save_stats(stats)
    note_slot = load_note_tab()
    if note_slot not in note_slots():
        note_slot = 0

    ui = {
        "page": "dashboard",
        "theme": load_theme(),
        "notes": load_notes(note_slot),
        "note_slot": note_slot,
        "cur_row": 0,
        "cur_col": 0,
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
        "stats": stats,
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
        "palette_active": False,
        "palette_value": "",
        "palette_idx": 0,
        "palette_hist_idx": None,
        "palette_history": load_palette_history(),
        "task_picker": None,
        "toast": "",
        "toast_until": 0.0,
        "note_preview": False,
        "note_prompt_mode": None,
        "note_prompt_value": "",
    }
    stop = {"flag": False}

    def on_signal(*_args):
        stop["flag"] = True

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    last_poll = 0.0
    last_weather = 0.0
    last_render = 0.0
    last_size = None
    last_timer_save = 0.0
    dirty = True
    first = True

    try:
        with C.RawTerminal(mouse=True) as term:
            term.write(C.bg(pal["bg"]) + C.CLEAR)
            while not stop["flag"]:
                keys: list[str] = []
                wait = 0.0 if (dirty or first) else 0.02
                k = term.read_key(wait)
                if k is not None:
                    keys.append(k)
                    while True:
                        more = term.read_key(0.0)
                        if more is None:
                            break
                        keys.append(more)
                if stop["flag"]:
                    break
                now_wall = time.time()
                mono = time.monotonic()

                # input
                for key in keys:
                    dirty = True
                    if ui.get("palette_active"):
                        val = str(ui.get("palette_value", ""))
                        sugs = palette_suggestions(val)
                        idx = int(ui.get("palette_idx", 0))
                        if key in ("esc", "ctrl-c", "ctrl-q"):
                            ui["palette_active"] = False
                            ui["palette_value"] = ""
                        elif key == "enter":
                            choose = val
                            if not val.strip() and sugs:
                                choose = sugs[max(0, min(idx, len(sugs) - 1))][0]
                            msg, tchanged = palette_execute(choose, timers, ui, now_wall)
                            ui["palette_active"] = False
                            ui["palette_value"] = ""
                            ui["palette_hist_idx"] = None
                            if ui.get("task_picker"):
                                set_toast(ui, msg, 3.0)
                            elif tchanged:
                                save_timers(timers)
                                save_stats(stats)
                                set_toast(ui, msg, 4.5)
                            else:
                                set_toast(ui, msg, 4.5)
                        elif key == "backspace":
                            ui["palette_value"] = val[:-1]
                            ui["palette_idx"] = 0
                            ui["palette_hist_idx"] = None
                        elif key == "ctrl-u":
                            ui["palette_value"] = ""
                            ui["palette_idx"] = 0
                            ui["palette_hist_idx"] = None
                        elif key == "tab":
                            if sugs:
                                ui["palette_value"] = sugs[max(0, min(idx, len(sugs) - 1))][0]
                                ui["palette_idx"] = 0
                                ui["palette_hist_idx"] = None
                        elif key in ("up", "ctrl-p"):
                            hist = list(ui.get("palette_history") or [])
                            if val.strip() and hist:
                                hi = ui.get("palette_hist_idx")
                                ni = len(hist) - 1 if hi is None else max(0, int(hi) - 1)
                                ui["palette_hist_idx"] = ni
                                ui["palette_value"] = hist[ni]
                            elif not val.strip() and sugs:
                                ui["palette_idx"] = (idx - 1) % len(sugs)
                        elif key in ("down", "ctrl-n"):
                            hi = ui.get("palette_hist_idx")
                            hist = list(ui.get("palette_history") or [])
                            if val.strip() and hist and hi is not None:
                                hi = int(hi)
                                if hi + 1 < len(hist):
                                    ui["palette_hist_idx"] = hi + 1
                                    ui["palette_value"] = hist[hi + 1]
                                else:
                                    ui["palette_hist_idx"] = None
                                    ui["palette_value"] = ""
                            elif not val.strip() and sugs:
                                ui["palette_idx"] = (idx + 1) % len(sugs)
                        elif key == "space":
                            next_val = val + " "
                            if len(next_val) < 140:
                                ui["palette_value"] = next_val
                                ui["palette_idx"] = 0
                                ui["palette_hist_idx"] = None
                        elif len(key) == 1 and ord(key) >= 32:
                            next_val = val + key
                            if len(next_val) < 140:
                                ui["palette_value"] = next_val
                                ui["palette_idx"] = 0
                                ui["palette_hist_idx"] = None
                        continue
                    if ui.get("task_picker"):
                        picker = ui["task_picker"]
                        matches = [str(m) for m in (picker.get("matches") or [])]
                        idx = max(0, min(int(picker.get("idx", 0)), max(0, len(matches) - 1)))
                        if key in ("esc", "ctrl-c", "ctrl-q"):
                            ui["task_picker"] = None
                        elif key in ("up", "k") and matches:
                            picker["idx"] = (idx - 1) % len(matches)
                        elif key in ("down", "j") and matches:
                            picker["idx"] = (idx + 1) % len(matches)
                        elif key == "enter" and matches:
                            ui["task_picker"] = None
                            msg = start_focus(timers, now_wall, task=matches[idx])
                            save_timers(timers)
                            sync_focus_dnd(timers)
                            set_toast(ui, msg, 4.5)
                        continue
                    if key == ":" and ui["page"] != "notes" and not ui.get("zen") \
                            and not ui.get("city_prompt") and not ui.get("settings_open") \
                            and not (ui["page"] == "keys" and ui.get("keys_search")):
                        ui["palette_active"] = True
                        ui["palette_value"] = ""
                        ui["palette_idx"] = 0
                        ui["palette_hist_idx"] = None
                        ui["palette_history"] = load_palette_history()
                        ui["task_picker"] = None
                        continue
                    if ui["page"] == "notes" and ui.get("note_prompt_mode"):
                        mode = ui.get("note_prompt_mode")
                        if key in ("ctrl-c", "ctrl-q"):
                            stop["flag"] = True
                            save_notes_if_dirty(ui)
                            break
                        if key == "esc":
                            ui["note_prompt_mode"] = None
                            ui["note_prompt_value"] = ""
                        elif mode == "delete":
                            if key in ("enter", "y", "Y"):
                                slot = int(ui.get("note_slot", 0))
                                ui["dirty"] = False
                                ui["find_active"] = False
                                _slots, target = delete_note_slot(slot)
                                open_note_slot(ui, target)
                                set_toast(ui, f"deleted note {slot + 1}")
                        elif mode == "rename":
                            if key == "enter":
                                slot = int(ui.get("note_slot", 0))
                                set_note_name(slot, str(ui.get("note_prompt_value", "")))
                                ui["note_prompt_mode"] = None
                                ui["note_prompt_value"] = ""
                                set_toast(ui, "note renamed")
                            elif key == "backspace":
                                ui["note_prompt_value"] = str(ui.get("note_prompt_value", ""))[:-1]
                            elif key == "ctrl-u":
                                ui["note_prompt_value"] = ""
                            elif key == "space":
                                val = str(ui.get("note_prompt_value", "")) + " "
                                if len(val) <= 32:
                                    ui["note_prompt_value"] = val
                            elif len(key) == 1 and ord(key) >= 32:
                                val = str(ui.get("note_prompt_value", "")) + key
                                if len(val) <= 32:
                                    ui["note_prompt_value"] = val
                        continue
                    if ui["page"] == "notes":
                        if key.startswith("mouse:"):
                            if note_right_click(ui, key, term.size()[1]):
                                set_toast(ui, "checklist toggled")
                            continue
                        action = note_handle_key(ui, key)
                        if action == "save":
                            save_notes_if_dirty(ui)
                            ui["saved_at"] = time.time()
                        elif action == "dashboard":
                            save_notes_if_dirty(ui)
                            switch_page(ui, "dashboard")
                        elif action == "keys":
                            save_notes_if_dirty(ui)
                            switch_page(ui, "keys")
                        elif action in ("next-page", "prev-page"):
                            save_notes_if_dirty(ui)
                            idx = PAGES.index(ui["page"])
                            switch_page(ui, PAGES[(idx + (1 if action == "next-page" else -1)) % len(PAGES)])
                        elif action == "toggle-theme":
                            ui["theme"] = "brutal" if ui["theme"] == "glass" else "glass"
                            save_theme(ui["theme"])
                        elif action == "new-note":
                            save_notes_if_dirty(ui)
                            new_slot = max(note_slots()) + 1
                            save_notes([""], new_slot)
                            open_note_slot(ui, new_slot)
                        elif action in ("next-note", "prev-note"):
                            slots = note_slots()
                            cur_slot = int(ui.get("note_slot", 0))
                            pos = slots.index(cur_slot) if cur_slot in slots else 0
                            step = 1 if action == "next-note" else -1
                            open_note_slot(ui, slots[(pos + step) % len(slots)])
                        elif action == "toggle-preview":
                            save_notes_if_dirty(ui)
                            ui["note_preview"] = not bool(ui.get("note_preview"))
                            ui["top_line"] = 0
                        elif action == "rename-note":
                            slot = int(ui.get("note_slot", 0))
                            ui["note_prompt_mode"] = "rename"
                            ui["note_prompt_value"] = note_name(slot)
                        elif action == "delete-note":
                            ui["note_prompt_mode"] = "delete"
                            ui["note_prompt_value"] = ""
                        elif action == "export-notes":
                            save_notes_if_dirty(ui)
                            path = export_notes()
                            if path:
                                set_toast(ui, f"exported notes → {path}", 5.0)
                                notify("ryu-board", f"notes exported to {path}")
                            else:
                                set_toast(ui, "export failed")
                        elif action == "quit":
                            save_notes_if_dirty(ui)
                            stop["flag"] = True
                            break
                        continue
                    if ui["page"] == "keys":
                        if key in ("ctrl-c", "ctrl-q"):
                            stop["flag"] = True
                            save_notes_if_dirty(ui)
                            break
                        if ui.get("keys_search"):
                            if key == "enter":
                                ui["keys_search"] = False
                            elif key == "esc":
                                ui["keys_search"] = False
                                ui["keys_query"] = ""
                                ui["keys_scroll"] = 0
                            elif key == "backspace":
                                ui["keys_query"] = str(ui.get("keys_query", ""))[:-1]
                                ui["keys_scroll"] = 0
                            elif key == "ctrl-u":
                                ui["keys_query"] = ""
                                ui["keys_scroll"] = 0
                            elif key == "space":
                                ui["keys_query"] = str(ui.get("keys_query", "")) + " "
                                ui["keys_scroll"] = 0
                            elif len(key) == 1 and ord(key) >= 32:
                                ui["keys_query"] = str(ui.get("keys_query", "")) + key
                                ui["keys_scroll"] = 0
                            continue
                        if key == "/":
                            ui["keys_search"] = True
                            ui["keys_query"] = ""
                            ui["keys_scroll"] = 0
                            continue
                        if key == "esc" and ui.get("keys_query"):
                            ui["keys_query"] = ""
                            ui["keys_scroll"] = 0
                            continue
                        if key in ("esc", "q", "?"):
                            switch_page(ui, ui.get("keys_back", "dashboard"))
                            continue
                        if key in ("tab", "shift-tab"):
                            idx = PAGES.index(ui["page"])
                            switch_page(ui, PAGES[(idx + (1 if key == "tab" else -1)) % len(PAGES)])
                            continue
                        if key in ("t", "ctrl-t"):
                            ui["theme"] = "brutal" if ui["theme"] == "glass" else "glass"
                            save_theme(ui["theme"])
                            continue
                        page_rows = max(1, int(ui.get("keys_page_rows", 20)))
                        scroll = int(ui.get("keys_scroll", 0))
                        if key in ("up", "k"):
                            ui["keys_scroll"] = max(0, scroll - 1)
                        elif key in ("down", "j"):
                            ui["keys_scroll"] = scroll + 1
                        elif key == "pageup":
                            ui["keys_scroll"] = max(0, scroll - page_rows)
                        elif key == "pagedown":
                            nxt = int(ui.get("keys_next", scroll))
                            if nxt <= scroll:
                                nxt = scroll + 1
                            ui["keys_scroll"] = min(nxt, int(ui.get("keys_end", 10 ** 9)))
                        elif key == "home":
                            ui["keys_scroll"] = 0
                        elif key == "end":
                            ui["keys_scroll"] = int(ui.get("keys_end", 10 ** 9))
                        continue
                    if ui["page"] == "focus" and ui.get("settings_open"):
                        fields = len(SETTINGS_FIELDS)
                        idx = max(0, min(fields - 1, int(ui.get("settings_idx", 0))))
                        field = SETTINGS_FIELDS[idx][0]
                        if key in ("esc", "enter", "c"):
                            ui["settings_open"] = False
                        elif key in ("up", "k"):
                            ui["settings_idx"] = (idx - 1) % fields
                        elif key in ("down", "j"):
                            ui["settings_idx"] = (idx + 1) % fields
                        elif key in ("left", "-", "_"):
                            adjust_setting(timers, field, -1, now_wall)
                            save_timers(timers)
                        elif key in ("right", "+", "="):
                            adjust_setting(timers, field, 1, now_wall)
                            save_timers(timers)
                        elif key == "space":
                            if field == "auto":
                                adjust_setting(timers, field, 1, now_wall)
                                save_timers(timers)
                        elif key in ("ctrl-c", "ctrl-q"):
                            stop["flag"] = True
                            save_notes_if_dirty(ui)
                            break
                        continue
                    if ui["page"] == "dashboard" and ui.get("city_prompt"):
                        if key == "enter":
                            save_city(str(ui.get("city_value", "")))
                            ui["city_prompt"] = False
                            with LOCK:
                                WEATHER["at"] = 0.0
                                WEATHER["attempt"] = 0.0
                            refresh_weather(True)
                        elif key == "esc":
                            ui["city_prompt"] = False
                        elif key == "backspace":
                            ui["city_value"] = str(ui.get("city_value", ""))[:-1]
                        elif key == "ctrl-u":
                            ui["city_value"] = ""
                        elif key == "space":
                            ui["city_value"] = str(ui.get("city_value", "")) + " "
                        elif len(key) == 1 and ord(key) >= 32:
                            if len(str(ui.get("city_value", ""))) < 80:
                                ui["city_value"] = str(ui.get("city_value", "")) + key
                        elif key in ("ctrl-c", "ctrl-q"):
                            stop["flag"] = True
                            save_notes_if_dirty(ui)
                            break
                        continue
                    if ui["page"] == "focus" and key == "f":
                        ui["zen"] = not bool(ui.get("zen"))
                        continue
                    if ui.get("zen"):
                        if key == "esc":
                            ui["zen"] = False
                            continue
                        if key in ("tab", "shift-tab"):
                            ui["zen"] = False
                            idx = PAGES.index(ui["page"])
                            switch_page(ui, PAGES[(idx + (1 if key == "tab" else -1)) % len(PAGES)])
                            continue
                        if key == "?":
                            ui["zen"] = False
                            switch_page(ui, "keys")
                            continue
                    if key == "q":
                        stop["flag"] = True
                        save_notes_if_dirty(ui)
                        break
                    if key in ("ctrl-c", "ctrl-q", "esc"):
                        stop["flag"] = True
                        save_notes_if_dirty(ui)
                        break
                    if key in ("tab", "shift-tab"):
                        idx = PAGES.index(ui["page"])
                        switch_page(ui, PAGES[(idx + (1 if key == "tab" else -1)) % len(PAGES)])
                        continue
                    if key == "ctrl-t":
                        ui["theme"] = "brutal" if ui["theme"] == "glass" else "glass"
                        save_theme(ui["theme"])
                        continue
                    if ui["page"] == "dashboard":
                        if key == "?":
                            switch_page(ui, "keys")
                        elif key == "space":
                            C.player_action("play-pause")
                            last_poll = 0.0
                        elif key == "n":
                            C.player_action("next")
                            last_poll = 0.0
                        elif key == "p":
                            C.player_action("previous")
                            last_poll = 0.0
                        elif key == "left":
                            C.player_action("position", "5-")
                            last_poll = 0.0
                        elif key == "right":
                            C.player_action("position", "5+")
                            last_poll = 0.0
                        elif key == "w":
                            refresh_weather(True)
                        elif key == "c":
                            ui["city_prompt"] = True
                            ui["city_value"] = city_setting()
                        elif key == "t":
                            ui["theme"] = "brutal" if ui["theme"] == "glass" else "glass"
                            save_theme(ui["theme"])
                    elif ui["page"] == "focus":
                        if key == "?":
                            switch_page(ui, "keys")
                        elif key == "c":
                            ui["settings_open"] = True
                            ui["settings_idx"] = 0
                        elif key == "t":
                            tasks = load_tasks()
                            if not tasks:
                                set_toast(ui, "no open checklist tasks in notes")
                            else:
                                ensure_task(timers, tasks)
                                task = cycle_task(timers, 1, tasks)
                                save_timers(timers)
                                set_toast(ui, f"task · {task}")
                        elif key in ("d", "n", "v"):
                            refresh_desk(True)
                            if key == "d":
                                on = toggle_dnd()
                                msg = f"do not disturb {'on' if on else 'off'}"
                            elif key == "n":
                                on = toggle_nightlight()
                                msg = f"night light {'on' if on else 'off'}"
                            else:
                                muted = toggle_audio_mute()
                                msg = f"audio {'muted' if muted else 'unmuted'}"
                            refresh_desk(True)
                            set_toast(ui, msg)
                        elif key in ("1", "2", "3"):
                            timers["mode"] = MODES[int(key) - 1]
                            sync_focus_dnd(timers)
                            save_timers(timers)
                        elif key == "space":
                            toggle_timer(timers, now_wall)
                            sync_focus_dnd(timers)
                            save_timers(timers)
                        elif key == "s" and timers["mode"] == "pomodoro":
                            skip_pomodoro(timers, now_wall)
                            sync_focus_dnd(timers)
                            save_timers(timers)
                        elif key == "a" and timers["mode"] == "pomodoro":
                            timers["pomodoro"]["auto"] = not bool(timers["pomodoro"].get("auto"))
                            save_timers(timers)
                        elif key == "r":
                            reset_timer(timers)
                            sync_focus_dnd(timers)
                            save_timers(timers)
                        elif key in ("+", "="):
                            adjust_timer(timers, 60.0, now_wall)
                            save_timers(timers)
                        elif key in ("-", "_"):
                            adjust_timer(timers, -60.0, now_wall)
                            save_timers(timers)
                if stop["flag"]:
                    break

                # polling
                if now_wall - last_poll >= 1.0:
                    last_poll = now_wall
                    new_meta = C.player_metadata()
                    note_track(new_meta)
                    if new_meta:
                        old = ui["meta"]
                        changed = old is None or any(
                            old.get(k) != new_meta.get(k) for k in ("player", "title", "artist", "album", "trackid", "status")
                        )
                        ui["meta"] = new_meta
                        ui["meta_at"] = mono
                        if changed:
                            dirty = True
                    elif ui["meta"] is not None:
                        ui["meta"] = None
                        dirty = True
                    if ui["meta"] is not None:
                        dirty = True
                if now_wall - last_weather >= 60.0:
                    last_weather = now_wall
                    refresh_weather(False)
                    with LOCK:
                        if WEATHER["fetching"] or WEATHER["data"] is not None:
                            dirty = True

                desk_before = (DESK.get("dnd"), DESK.get("night"), DESK.get("muted"))
                refresh_desk(False)
                if desk_before != (DESK.get("dnd"), DESK.get("night"), DESK.get("muted")):
                    dirty = True

                completed = tick_timers(timers, now_wall, stats)
                if completed:
                    sync_focus_dnd(timers)
                    pom_now = timers["pomodoro"]
                    for msg in completed:
                        action = None
                        action_cmd = None
                        if (msg.startswith("pomodoro:") and "break" in msg
                                and not pom_now.get("running")
                                and pom_now.get("phase") in ("break", "long")):
                            action = "Start break"
                            action_cmd = [sys.executable, str(Path(__file__).resolve()), "--start-break"]
                        notify("ryu-board", msg, action, action_cmd)
                    sys.stdout.write("\a")
                    save_timers(timers)
                    save_stats(stats)
                    dirty = True
                if any(timers[k].get("running") for k in ("pomodoro", "stopwatch", "countdown")):
                    if now_wall - last_timer_save >= 2.0:
                        last_timer_save = now_wall
                        save_timers(timers)
                if ui["dirty"] and now_wall - ui["saved_at"] >= 2.0:
                    save_notes_if_dirty(ui)

                # render at ~10 fps, or immediately after input/resize
                size = term.size()
                if size != last_size:
                    last_size = size
                    term.write(C.bg(pal["bg"]) + C.CLEAR)
                    ui["art_cache"].clear()
                    dirty = True
                if dirty or mono - last_render >= 0.1:
                    render(term, pal, ui)
                    last_render = mono
                    dirty = False
                    first = False
    finally:
        STOP.set()
        save_notes_if_dirty(ui)
        sync_focus_dnd(timers)
        save_timers(timers)
        save_stats(stats)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
