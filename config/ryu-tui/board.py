#!/usr/bin/env python3
"""ryu-board: keyboard-first dashboard overlay.

Pages (Tab / Shift+Tab):
  dashboard  clock + month calendar, weather, now playing, CPU/GPU/temp, memory, battery
  focus      pomodoro, stopwatch and countdown shown with block digits
  notes      a quick persistent notepad

Keys: t toggles the glass / brutal card theme (saved), w refreshes weather,
space controls playback on the dashboard and the active timer on focus.
"""
from __future__ import annotations

import calendar
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime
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
ART_CACHE = STATE_DIR / "art"

for _d in (CONFIG_DIR, STATE_DIR, ART_CACHE, NOTES_FILE.parent):
    _d.mkdir(parents=True, exist_ok=True)

DEFAULT_NOTES = ""
MODES = ("pomodoro", "stopwatch", "countdown")
MODE_LABELS = {"pomodoro": "POMODORO", "stopwatch": "STOPWATCH", "countdown": "COUNTDOWN"}
PAGES = ("dashboard", "focus", "notes")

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


def load_notes() -> list[str]:
    raw = read_text(NOTES_FILE, DEFAULT_NOTES)
    lines = raw.split("\n")
    if lines and lines[-1] == "" and len(lines) > 1:
        lines.pop()
    return lines or [""]


def save_notes(lines: list[str]) -> bool:
    try:
        NOTES_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = NOTES_FILE.with_suffix(".tmp")
        tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        tmp.replace(NOTES_FILE)
        return True
    except OSError:
        return False


def default_timers() -> dict:
    return {
        "mode": "pomodoro",
        "pomodoro": {"phase": "work", "remaining": 25 * 60.0, "running": False, "deadline": None,
                     "durations": {"work": 25 * 60, "break": 5 * 60}},
        "stopwatch": {"elapsed": 0.0, "running": False, "since": None},
        "countdown": {"remaining": 10 * 60.0, "running": False, "deadline": None, "duration": 10 * 60},
    }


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
                if src.get("phase") in ("work", "break"):
                    dst["phase"] = src["phase"]
                durs = src.get("durations")
                if isinstance(durs, dict):
                    for p in ("work", "break"):
                        try:
                            dst["durations"][p] = max(60, int(durs.get(p, dst["durations"][p])))
                        except (TypeError, ValueError):
                            pass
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


def tick_timers(t: dict, now: float) -> list[str]:
    done: list[str] = []
    pom = t["pomodoro"]
    if pom.get("running") and pom.get("deadline") and now >= float(pom["deadline"]):
        old_phase = pom.get("phase", "work")
        pom["phase"] = "break" if old_phase == "work" else "work"
        pom["remaining"] = float(pom["durations"][pom["phase"]])
        pom["running"] = False
        pom["deadline"] = None
        done.append(f"pomodoro: {'break time' if pom['phase'] == 'break' else 'back to work'}")
    cd = t["countdown"]
    if cd.get("running") and cd.get("deadline") and now >= float(cd["deadline"]):
        cd["remaining"] = 0.0
        cd["running"] = False
        cd["deadline"] = None
        done.append("countdown finished")
    return done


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


def adjust_timer(t: dict, delta: float, now: float) -> None:
    key = t["mode"]
    if key == "stopwatch":
        return
    st = t[key]
    rem = timer_remaining(t, key, now)
    rem = max(60.0 if key == "pomodoro" else 0.0, min(23 * 3600.0 + 59 * 60.0, rem + delta))
    st["remaining"] = rem
    if key == "countdown":
        st["duration"] = int(max(60, rem))
    if st.get("running"):
        st["deadline"] = now + rem
    else:
        st["deadline"] = None


# --------------------------------------------------------------------------- weather

def city_setting() -> str:
    env = os.environ.get("RYU_WEATHER_CITY", "").strip()
    if env:
        return env
    return read_text(CITY_FILE).strip()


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
            cur = (raw.get("current_condition") or [{}])[0]
            area = (raw.get("nearest_area") or [{}])[0]

            def first_name(obj: object) -> str:
                if isinstance(obj, list) and obj and isinstance(obj[0], dict):
                    return str(obj[0].get("value", "")).strip()
                return ""

            def desc(obj: object) -> str:
                if isinstance(obj, list) and obj and isinstance(obj[0], dict):
                    return str(obj[0].get("value", "")).strip()
                return ""

            data = {
                "city": first_name(area.get("areaName")) or city or "local",
                "country": first_name(area.get("country")),
                "temp": str(cur.get("temp_C", "?")),
                "feels": str(cur.get("FeelsLikeC", "?")),
                "desc": desc(cur.get("weatherDesc")) or "—",
                "humidity": str(cur.get("humidity", "?")),
                "wind": str(cur.get("windspeedKmph", "?")),
            }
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
            "border": pal["fg"] if active else pal["muted"],
            "title_fg": pal["bg"],
            "title_bg": pal["accent"] if active else pal["accent2"],
            "side": pal["fg"],
            "rule": pal["fg"],
            "label": pal["yellow"],
        }
    return {
        "border": pal["accent"] if active else pal["overlay"],
        "title_fg": pal["accent"] if not active else pal["accent2"],
        "title_bg": None,
        "side": pal["overlay"] if not active else pal["accent_dim"],
        "rule": pal["overlay"],
        "label": pal["muted"],
    }


def card(f: C.Frame, pal: dict, theme: str, row: int, col: int, w: int, h: int,
         title: str, active: bool = False) -> tuple[int, int, int, int] | None:
    if w < 4 or h < 3 or row < 1 or row + h - 1 > f.h or col < 1 or col + w - 1 > f.w:
        return None
    uc = ui_colors(pal, theme, active)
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

def draw_header(f: C.Frame, pal: dict, theme: str, page: str, now_dt: datetime) -> None:
    w = f.w
    brand = C.paint("◆ RYU BOARD", pal["accent"], None, bold=True) if theme != "brutal" else C.paint("█ RYU BOARD", pal["fg"], None, bold=True)
    f.put(1, 2, brand)
    x = 14
    for p in PAGES:
        label = f" {p.upper() if theme == 'brutal' else p} "
        if p == page:
            f.put(1, x, C.paint(label, pal["bg"], pal["accent"], bold=True))
        else:
            f.put(1, x, C.paint(label, pal["muted"]))
        x += C.vis_len(label) + 1
    theme_label = theme.upper() if theme == "brutal" else "glass"
    clock_text = now_dt.strftime("%H:%M:%S")
    right = C.paint(theme_label, pal["accent_dim"]) + "  " + C.paint(clock_text, pal["accent2"], None, bold=True)
    rx = w - 2 - C.vis_len(right) + 1
    if rx > x + 1:
        f.put(1, rx, right)


def draw_footer(f: C.Frame, pal: dict, hints: str) -> None:
    f.put_plain(f.h, 2, C.clip_plain(hints, max(1, f.w - 3)), pal["muted"], max(1, f.w - 3))


def draw_calendar_body(f: C.Frame, pal: dict, y: int, x: int, w: int, h: int, now_dt: datetime) -> None:
    if h < 1:
        return
    time_txt = now_dt.strftime("%H:%M")
    secs = now_dt.strftime(":%S")
    date_txt = now_dt.strftime("%a %d %b")
    left = C.paint(time_txt, pal["accent2"], None, bold=True) + C.paint(secs, pal["muted"])
    f.put(y, x, left)
    if w > C.vis_len(left) + C.vis_len(date_txt) + 2:
        f.put_plain(y, x + w - C.vis_len(date_txt), date_txt, pal["fg"])
    if h < 3:
        return
    month_title = now_dt.strftime("%B %Y")
    f.put(y + 1, x + max(0, (w - C.vis_len(month_title)) // 2), C.paint(month_title, pal["accent"], None, bold=True), min(w, C.vis_len(month_title)))
    if h < 4:
        return
    days = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
    start = x + max(0, (w - 20) // 2)
    hdr = " ".join(C.paint(d, pal["muted"]) for d in days)
    f.put(y + 2, start, hdr, min(w, 27))
    weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(now_dt.year, now_dt.month)
    today = now_dt.day
    for wi, week in enumerate(weeks[: max(0, h - 3)]):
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
        f.put(y + 3 + wi, start, " ".join(row_parts), min(w, 27))
    if h >= 10:
        day_of_year = now_dt.timetuple().tm_yday
        days_in_year = 366 if calendar.isleap(now_dt.year) else 365
        note = f"week {now_dt.isocalendar().week:02d}  ·  day {day_of_year}/{days_in_year}"
        f.put_plain(y + 9, x, C.clip_plain(note, w), pal["muted"], w)


def draw_system_body(f: C.Frame, pal: dict, y: int, x: int, w: int, h: int) -> None:
    if h < 1:
        return
    with LOCK:
        st = dict(STATS)
    lines: list[str] = []
    bar_w = max(6, w - 30)
    cpu = st.get("cpu")
    cpu_txt = "—" if cpu is None else f"{cpu:4.0f}%"
    lines.append(
        C.paint("CPU ", pal["muted"]) + (bar((cpu or 0) / 100.0, bar_w, pal) if cpu is not None else C.paint("░" * bar_w, pal["overlay"]))
        + " " + C.paint(cpu_txt, pal["fg"], None, bold=True)
    )
    gpu = st.get("gpu")
    if gpu is None:
        gpu_txt = C.paint("GPU ", pal["muted"]) + C.paint("no utilisation sensor", pal["accent_dim"])
    else:
        gtxt = f"GPU  util {gpu:3.0f}%"
        if st.get("gpu_temp") is not None:
            gtxt += f"  temp {st['gpu_temp']:.0f}°C"
        gpu_txt = C.paint("GPU ", pal["muted"]) + C.paint(gtxt[4:].strip(), pal["fg"], None, bold=True)
    lines.append(gpu_txt)
    temp = st.get("temp")
    if temp is None:
        lines.append(C.paint("TEMP ", pal["muted"]) + C.paint("no sensor", pal["accent_dim"]))
    else:
        label = st.get("temp_label") or "sensor"
        lines.append(C.paint("TEMP ", pal["muted"]) + C.paint(f"{temp:.0f}°C", pal["fg"], None, bold=True)
                     + C.paint(f"  {label}", pal["muted"]))
    mem = st.get("mem")
    if mem:
        used, total, frac = mem
        lines.append(C.paint("MEM  ", pal["muted"]) + bar(frac, bar_w, pal)
                     + " " + C.paint(f"{used:.1f}/{total:.1f}G", pal["fg"]))
    else:
        lines.append(C.paint("MEM  ", pal["muted"]) + C.paint("—", pal["accent_dim"]))
    bat = st.get("battery")
    if bat is not None:
        bs = st.get("bat_status") or ""
        btxt = f"{bat:.0f}% {bs}".strip()
        lines.append(C.paint("BAT  ", pal["muted"]) + C.paint(btxt, pal["accent2"] if bat < 20 else pal["fg"]))
    load = st.get("load") or (0.0, 0.0, 0.0)
    up = st.get("uptime") or 0.0
    up_h = int(up // 3600)
    up_m = int((up % 3600) // 60)
    lines.append(C.paint("LOAD ", pal["muted"]) + C.paint(f"{load[0]:.2f} {load[1]:.2f} {load[2]:.2f}", pal["fg"])
                 + C.paint(f"  ·  up {up_h}h{up_m:02d}m  ·  {st.get('cores', '?')} cores", pal["muted"]))
    swap = st.get("swap")
    if swap and swap[0] > 0.001:
        used, total, frac = swap
        lines.append(C.paint("SWAP ", pal["muted"]) + bar(frac, bar_w, pal)
                     + " " + C.paint(f"{used:.1f}/{total:.1f}G", pal["fg"]))
    for i, line in enumerate(lines[: max(0, h)]):
        f.put(y + i, x, clip_ansi_pad(line, w), w)


def draw_weather_body(f: C.Frame, pal: dict, y: int, x: int, w: int, h: int) -> None:
    if h < 1:
        return
    with LOCK:
        data = dict(WEATHER["data"]) if WEATHER["data"] else None
        fetching = bool(WEATHER["fetching"])
        error = WEATHER["error"]
    if not data:
        msg = "fetching weather…" if fetching else "weather unavailable"
        f.put_plain(y, x, msg, pal["fg"], w)
        if error and not fetching and h >= 2:
            f.put_plain(y + 1, x, "press w to retry · offline?", pal["muted"], w)
        dir_hint = "press w to refresh"
        if h >= 2:
            f.put_plain(y + 1 if not (error and not fetching and h >= 2) else y + 2, x, dir_hint, pal["accent_dim"], w)
        return
    temp = f"{data.get('temp', '?')}°C"
    desc = data.get("desc", "—")
    line1 = C.paint(temp, pal["accent2"], None, bold=True)
    if w > C.vis_len(temp) + 2:
        line1 += "  " + C.paint(C.clip_plain(desc, w - C.vis_len(temp) - 2), pal["fg"])
    f.put(y, x, clip_ansi_pad(line1, w), w)
    if h < 2:
        return
    loc = data.get("city", "")
    if data.get("country"):
        loc = f"{loc}, {data['country']}" if loc else data["country"]
    f.put_plain(y + 1, x, C.clip_plain(loc, w), pal["muted"], w)
    if h < 3:
        return
    detail = f"feels {data.get('feels', '?')}°  ·  humidity {data.get('humidity', '?')}%  ·  wind {data.get('wind', '?')} km/h"
    f.put_plain(y + 2, x, C.clip_plain(detail, w), pal["muted"], w)
    if h >= 4:
        if fetching:
            note = "refreshing…"
            color = pal["accent_dim"]
        elif error:
            note = f"cached · {error}" if WEATHER["at"] else "offline · press w"
            color = pal["yellow"]
        else:
            age = max(0, int(time.time() - WEATHER["at"]))
            note = f"updated {age // 60}m ago" if age >= 60 else "updated just now"
            color = pal["muted"]
        f.put_plain(y + 3, x, C.clip_plain(note, w), color, w)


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
        f.put_plain(y, x, "Nothing playing", pal["fg"], w, bold=True)
        if h >= 2:
            f.put_plain(y + 1, x, "Start a track in your player and it appears here.", pal["muted"], w)
        if h >= 3:
            f.put_plain(y + 2, x, "space play/pause · n/p track · ←/→ seek", pal["accent_dim"], w)
        return
    playing = meta.get("status") == "Playing"
    icon = "▶" if playing else "⏸"
    status = "PLAYING" if playing else "PAUSED"
    player = meta.get("player", "")
    line = C.paint(f"{icon} {status}", pal["accent"] if playing else pal["muted"], None, bold=True)
    if player and w > C.vis_len(f"{icon} {status}") + 6:
        line += C.paint("  ·  " + C.clip_plain(player, max(4, w - C.vis_len(f"{icon} {status}") - 5)), pal["muted"])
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
    show_art = w >= 54 and body_h >= 8
    art_w = 0
    if show_art:
        art_w = min(26, max(16, w // 4))
        art_h = min(body_h - 2, max(6, art_w // 2))
        art_w = min(art_w, art_h * 2)
        with ART_LOCK:
            src = ART.get("path")
        draw_art_tile(f, pal, body_y, x, art_w, art_h, src, art_cache)
        text_x = x + art_w + 2
        text_w = w - art_w - 2
    else:
        text_x = x
        text_w = w

    ty = body_y
    title = meta.get("title") or "Unknown track"
    for ln in wrap_text(title, text_w, 2):
        if ty >= body_y + max(1, body_h - 4):
            break
        f.put_plain(ty, text_x, ln, pal["fg"], text_w, bold=True)
        ty += 1
    artist = meta.get("artist") or ""
    album = meta.get("album") or ""
    if artist and ty < body_y + body_h:
        f.put_plain(ty, text_x, C.clip_plain(artist, text_w), pal["accent2"] if playing else pal["muted"], text_w)
        ty += 1
    if album and ty < body_y + body_h - 2:
        f.put_plain(ty, text_x, C.clip_plain(album, text_w), pal["muted"], text_w)
        ty += 1
    if show_art and body_h >= 12:
        hint = "full overlay: Super + Alt + M"
        if ty < body_y + body_h - 2:
            f.put_plain(ty + 1, text_x, C.clip_plain(hint, text_w), pal["accent_dim"], text_w)

    # progress + times at the bottom of the card body
    py = body_y + body_h - 2
    if py < body_y:
        return
    bar_w = max(4, w)
    if length > 0:
        f.put(py, x, C.progress_bar(position / length, bar_w, pal["accent"], pal["accent_dim"], "█", "░"), bar_w)
        f.put_plain(py + 1, x, C.fmt_time(position), pal["fg"])
        tot = C.fmt_time(length)
        if w > C.vis_len(tot) * 2 + 4:
            mid = "⟡ playing" if playing else "❚❚ paused"
            mid_col = x + max(0, (w - C.vis_len(mid)) // 2)
            f.put_plain(py + 1, mid_col, mid, pal["muted"])
        f.put_plain(py + 1, x + max(0, w - C.vis_len(tot)), tot, pal["muted"])
    else:
        f.put_plain(py, x, "live stream", pal["muted"], w)


def draw_notes_preview(f: C.Frame, pal: dict, y: int, x: int, w: int, h: int, lines: list[str]) -> None:
    if h < 1:
        return
    content = [ln for ln in lines]
    while content and not content[-1].strip():
        content.pop()
    if not content or all(not ln.strip() for ln in content):
        f.put_plain(y, x, "No notes yet — Tab to write.", pal["accent_dim"], w)
        return
    tail = content[-h:]
    for i, ln in enumerate(tail):
        f.put_plain(y + i, x, C.clip_plain(ln, w), pal["muted"] if i < len(tail) - 1 else pal["fg"], w)


def render_dashboard(f: C.Frame, pal: dict, theme: str, now_dt: datetime, meta: dict | None,
                     meta_at: float, mono_now: float, notes: list[str], art_cache: dict) -> None:
    top = 2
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
        w_h = 6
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
        w_h = 6 if remaining >= 14 else min(remaining, 5)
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


def timer_text(t: dict, key: str, now: float) -> tuple[str, str, float | None]:
    val = timer_remaining(t, key, now)
    if key == "pomodoro":
        phase = t["pomodoro"].get("phase", "work")
        dur = float(t["pomodoro"]["durations"][phase])
        label = f"{'work' if phase == 'work' else 'break'} · {int(dur // 60)} min"
        return C.fmt_time(val), label, (val / dur) if dur > 0 else None
    if key == "countdown":
        dur = max(1.0, float(t["countdown"].get("duration", 600)))
        return C.fmt_time(val), f"target {int(dur // 60)} min", (val / dur) if dur > 0 else 0.0
    return C.fmt_time(val, hours=val >= 3600, tenths=val < 3600), "elapsed", (val % 60) / 60.0


def render_focus(f: C.Frame, pal: dict, theme: str, timers: dict, now: float) -> None:
    top = 2
    bottom = f.h - 1
    left = 2
    avail = f.w - 3
    content_h = bottom - top + 1
    if content_h < 6 or avail < 24:
        f.put_plain(top, left, "terminal too small", pal["muted"])
        return
    mode = timers["mode"]
    chip_h = 5
    chip_gap = 2
    if avail >= 66 and content_h >= 16:
        chip_w = (avail - 2 * chip_gap) // 3
        for i, key in enumerate(MODES):
            x = left + i * (chip_w + chip_gap)
            active = key == mode
            box = card(f, pal, theme, top, x, chip_w, chip_h, f"{i + 1} · {key}", active=active)
            if box:
                by, bx, bw, bh = box
                txt, label, _ = timer_text(timers, key, now)
                running = bool(timers[key].get("running"))
                f.put_plain(by, bx, f"{txt}", pal["accent2"] if active else pal["fg"], bw, bold=active)
                if bh >= 2:
                    state = "● running" if running else "○ paused"
                    f.put_plain(by + 1, bx, C.clip_plain(f"{state} · {label}", bw), pal["accent"] if running else pal["muted"], bw)
        main_y = top + chip_h + 1
    else:
        # compact chip line
        chips = []
        for i, key in enumerate(MODES):
            txt, _, _ = timer_text(timers, key, now)
            label = f"{i + 1} {key} {txt}"
            chips.append(C.paint(label, pal["bg"], pal["accent"], bold=True) if key == mode else C.paint(label, pal["muted"]))
        f.put(top, left, C.clip_ansi("  ".join(chips), avail), avail)
        main_y = top + 2
    main_h = bottom - main_y + 1
    if main_h < 4:
        return
    box = card(f, pal, theme, main_y, left, avail, main_h, f"focus · {mode}", active=True)
    if not box:
        return
    by, bx, bw, bh = box
    txt, label, frac = timer_text(timers, mode, now)
    running = bool(timers[mode].get("running"))
    status = "● RUNNING" if running else ("■ FINISHED" if mode != "stopwatch" and timer_remaining(timers, mode, now) <= 0.05 else "○ PAUSED")
    status_color = pal["accent"] if running else pal["muted"]

    # choose a block-digit scale that fits the inner card
    n = len(txt)
    per = max(1, 6 * n - 1)
    scale = min(6, max(0, (bw - 2) // per), max(0, (bh - 7) // 7))
    big_rows = C.big_text(txt, scale=scale, gap=1) if scale >= 1 else []
    if scale < 1:
        scale = 0
        plain = C.paint("  " + txt, pal["accent2"], None, bold=True)
        big_rows = [""] * 0 + [plain]
        row_h = 1
    else:
        row_h = 7
    footer_lines = 4 if bh >= row_h + 4 else 2
    inner_top = by + max(0, (bh - row_h - footer_lines) // 2)
    if scale >= 1:
        for i, row in enumerate(big_rows):
            color = pal["accent2"] if i < 2 else (pal["accent"] if i < 5 else pal["accent_dim"])
            if theme == "brutal":
                color = pal["fg"] if i % 2 == 0 else pal["accent2"]
            text = C.paint(row, color, None, bold=True)
            col = bx + max(0, (bw - C.vis_len(row)) // 2)
            f.put(inner_top + i, col, text, min(bw, C.vis_len(row)))
        cursor_row = inner_top + row_h + 1
    else:
        col = bx + max(0, (bw - C.vis_len("  " + txt)) // 2)
        f.put(inner_top, col, big_rows[0], min(bw, C.vis_len("  " + txt)))
        cursor_row = inner_top + 2
    if cursor_row <= by + bh - 1:
        mid = f"{status}  ·  {label}"
        f.put_plain(cursor_row, bx, mid, status_color, width=bw, bold=running)
    if frac is not None and cursor_row + 1 <= by + bh - 1 and bh >= row_h + 3:
        pbw = max(10, min(bw - 4, int(bw * 0.66)))
        px = bx + max(0, (bw - pbw) // 2)
        f.put(cursor_row + 1, px, bar(frac if mode != "countdown" else frac, pbw, pal), pbw)
    if cursor_row + 2 <= by + bh - 1:
        hint = "space start/pause   ·   r reset   ·   +/- adjust 1 min   ·   1/2/3 pick timer"
        f.put_plain(cursor_row + 2, bx, C.clip_plain(hint, bw), pal["muted"], bw)


def render_notes(f: C.Frame, pal: dict, theme: str, notes: list[str], cur_row: int, cur_col: int,
                 top_line: int, dirty: bool, saved_at: float) -> tuple[int, tuple[int, int]]:
    top = 2
    bottom = f.h - 1
    left = 2
    avail = f.w - 3
    content_h = bottom - top + 1
    if content_h < 5 or avail < 20:
        f.put_plain(top, left, "terminal too small", pal["muted"])
        return top_line, (cur_row, cur_col)
    box = card(f, pal, theme, top, left, avail, content_h, "quick notes", active=True)
    if not box:
        return top_line, (cur_row, cur_col)
    by, bx, bw, bh = box
    if bh < 3:
        return top_line, (cur_row, cur_col)
    state = "unsaved changes" if dirty else (f"saved {time.strftime('%H:%M', time.localtime(saved_at))}" if saved_at else "saved")
    info = C.paint("Ctrl+S save · Tab pages · Esc dashboard · Ctrl+Q quit", pal["muted"])
    right = C.paint(state, pal["yellow"] if dirty else pal["accent_dim"])
    f.put(by, bx, C.clip_ansi(info, max(0, bw - C.vis_len(state) - 2)), max(0, bw - C.vis_len(state) - 2))
    if bw > C.vis_len(state) + 4:
        f.put(by, bx + bw - C.vis_len(state), right, C.vis_len(state))
    editor_y = by + 1
    editor_h = bh - 1
    if editor_h < 1:
        return top_line, (cur_row, cur_col)
    gutter = 4 if bw >= 30 else 0
    text_w = max(4, bw - gutter - (2 if gutter else 0))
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
        visible = line[start_idx:]
        prefix = ""
        if gutter:
            prefix = C.paint(f"{idx + 1:>{gutter}} ", pal["accent_dim"] if idx != cur_row else pal["muted"])
            f.put(editor_y + i, bx, prefix, gutter + 1)
        tx = bx + (gutter + 1 if gutter else 0)
        if idx == cur_row and start_idx <= cur_col:
            local_col = max(0, cur_col - start_idx)
            before = visible[:local_col]
            at = visible[local_col:local_col + 1]
            after = visible[local_col + 1:]
            if C.vis_len(before) <= text_w:
                cur_cell = at if at else " "
                cur_width = C.char_width(cur_cell) or 1
                if C.vis_len(before) + cur_width <= text_w:
                    styled_before = C.paint(C.clip_plain(before, text_w), pal["fg"]) if before else ""
                    styled_cursor = C.paint(cur_cell, pal["bg"], pal["accent"], bold=True)
                    f.put(editor_y + i, tx, styled_before + styled_cursor, min(bw, C.vis_len(before) + cur_width))
                    rest_w = text_w - C.vis_len(before) - cur_width
                    if after and rest_w > 0:
                        f.put(editor_y + i, tx + C.vis_len(before) + cur_width, C.paint(C.clip_plain(after, rest_w), pal["muted"]), rest_w)
                else:
                    f.put(editor_y + i, tx, C.paint(C.clip_plain(visible, text_w), pal["muted"]), text_w)
            else:
                f.put(editor_y + i, tx, C.paint(C.clip_plain(visible, text_w), pal["muted"]), text_w)
        else:
            f.put(editor_y + i, tx, C.paint(C.clip_plain(visible, text_w), pal["fg"] if notes else pal["accent_dim"]), text_w)
    if not notes or ((len(notes) == 1 and notes[0] == "") and not dirty):
        hint = "Type here. Notes are saved to ~/.local/share/ryu/board-notes.txt"
        hint_col = bx + (gutter + 1 if gutter else 0) + 2
        f.put_plain(editor_y, hint_col, C.clip_plain(hint, max(1, text_w - 2)), pal["accent_dim"], max(1, text_w - 2))
    return top_line, (cur_row, cur_col)


def render(term: C.RawTerminal, pal: dict, ui: dict) -> None:
    w, h = term.size()
    f = C.Frame(w, h)
    now_dt = datetime.now()
    mono_now = time.monotonic()
    draw_header(f, pal, ui["theme"], ui["page"], now_dt)
    if ui["page"] == "dashboard":
        render_dashboard(f, pal, ui["theme"], now_dt, ui["meta"], ui["meta_at"], mono_now,
                         ui["notes"], ui["art_cache"])
        draw_footer(f, pal, "tab pages · t theme · w weather · space play/pause · n/p track · ←/→ seek 5s · q quit")
    elif ui["page"] == "focus":
        render_focus(f, pal, ui["theme"], ui["timers"], time.time())
        draw_footer(f, pal, "1 pomodoro · 2 stopwatch · 3 countdown · space start/pause · r reset · +/- 1m · tab pages · t theme · q quit")
    else:
        top_line, cur = render_notes(f, pal, ui["theme"], ui["notes"], ui["cur_row"], ui["cur_col"],
                                     ui["top_line"], ui["dirty"], ui["saved_at"])
        ui["top_line"] = top_line
        ui["cur_row"], ui["cur_col"] = cur
        draw_footer(f, pal, "Ctrl+S save · Tab next page · Esc dashboard · Ctrl+Q quit")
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
    elif key == "pageup":
        ui["cur_row"] = max(0, row - 10)
        ui["cur_col"] = min(col, len(lines[ui["cur_row"]]))
    elif key == "pagedown":
        ui["cur_row"] = min(len(lines) - 1, row + 10)
        ui["cur_col"] = min(col, len(lines[ui["cur_row"]]))
    elif len(key) == 1 and ord(key) >= 32:
        note_insert(ui, key)
    return None


def notify(title: str, body: str) -> None:
    if shutil.which("notify-send"):
        try:
            subprocess.Popen(["notify-send", title, body], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass


def save_notes_if_dirty(ui: dict) -> None:
    if ui["dirty"]:
        if save_notes(ui["notes"]):
            ui["dirty"] = False
            ui["saved_at"] = time.time()


# --------------------------------------------------------------------------- main

def main() -> int:
    pal = C.load_palette()
    load_weather_cache()
    refresh_weather(False)
    threading.Thread(target=stats_worker, daemon=True).start()
    timers = load_timers()

    ui = {
        "page": "dashboard",
        "theme": load_theme(),
        "notes": load_notes(),
        "cur_row": 0,
        "cur_col": 0,
        "top_line": 0,
        "dirty": False,
        "saved_at": time.time(),
        "meta": None,
        "meta_at": time.monotonic(),
        "art_cache": {},
        "timers": timers,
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
        with C.RawTerminal() as term:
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
                    if ui["page"] == "notes":
                        action = note_handle_key(ui, key)
                        if action == "save":
                            save_notes_if_dirty(ui)
                            ui["saved_at"] = time.time()
                        elif action == "dashboard":
                            save_notes_if_dirty(ui)
                            ui["page"] = "dashboard"
                        elif action in ("next-page", "prev-page"):
                            save_notes_if_dirty(ui)
                            idx = PAGES.index(ui["page"])
                            ui["page"] = PAGES[(idx + (1 if action == "next-page" else -1)) % len(PAGES)]
                        elif action == "toggle-theme":
                            ui["theme"] = "brutal" if ui["theme"] == "glass" else "glass"
                            save_theme(ui["theme"])
                        elif action == "quit":
                            save_notes_if_dirty(ui)
                            stop["flag"] = True
                            break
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
                        ui["page"] = PAGES[(idx + (1 if key == "tab" else -1)) % len(PAGES)]
                        continue
                    if key == "t":
                        ui["theme"] = "brutal" if ui["theme"] == "glass" else "glass"
                        save_theme(ui["theme"])
                        continue
                    if ui["page"] == "dashboard":
                        if key == "space":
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
                    elif ui["page"] == "focus":
                        if key in ("1", "2", "3"):
                            timers["mode"] = MODES[int(key) - 1]
                            save_timers(timers)
                        elif key == "space":
                            toggle_timer(timers, now_wall)
                            save_timers(timers)
                        elif key == "r":
                            reset_timer(timers)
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

                completed = tick_timers(timers, now_wall)
                if completed:
                    for msg in completed:
                        notify("ryu-board", msg)
                    sys.stdout.write("\a")
                    save_timers(timers)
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
                    term.write(C.CLEAR)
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
        save_timers(timers)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
