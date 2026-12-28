#!/usr/bin/env python3
"""ryu-board: keyboard-first dashboard overlay.

Pages (Tab / Shift+Tab):
  dashboard  clock + month calendar, weather, now playing, CPU/GPU/temp, memory, battery
  focus      pomodoro (cycles, long breaks, auto-start, skip), stopwatch and countdown
  notes      a quick persistent notepad
  keys       full keybind sheet: board, Hyprland (parsed from binds.lua), overlays

Keys: ? opens the keybind sheet (Ctrl+K in notes), t toggles the glass / brutal
card theme (saved), w refreshes weather, space controls playback on the
dashboard and the active timer on focus (s skips a pomodoro phase, a toggles
auto-start, +/- adjusts the phase length by one minute).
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


def tick_timers(t: dict, now: float) -> list[str]:
    done: list[str] = []
    pom = t["pomodoro"]
    pomodoro_roll_day(pom)
    if pom.get("running") and pom.get("deadline") and now >= float(pom["deadline"]):
        old_phase = pom.get("phase", "work")
        long_every = max(2, int(pom.get("long_every", 4)))
        if old_phase == "work":
            pom["sessions"] = int(pom.get("sessions", 0)) + 1
            pom["focus_secs"] = int(pom.get("focus_secs", 0)) + int(pom["durations"]["work"])
            pom["cycle"] = min(long_every, int(pom.get("cycle", 0)) + 1)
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
        if next_phase == "break":
            done.append(f"pomodoro: break time · {int(pom['durations']['break'] // 60)} min")
        elif next_phase == "long":
            done.append(f"pomodoro: long break · {int(pom['durations']['long'] // 60)} min")
        else:
            done.append("pomodoro: back to work")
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
            f.put_plain(hint_row, x, "press w to retry · offline?", pal["muted"], w)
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
            color = pal["accent_dim"]
        f.put(y + 3, x, clip_ansi_pad(C.paint("· ", pal["accent_dim"]) + C.paint(C.clip_plain(note, max(1, w - 2)), color), w), w)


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


def render_focus(f: C.Frame, pal: dict, theme: str, timers: dict, now: float) -> None:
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
        if C.vis_len(C.strip_ansi(pill)) + 2 + C.vis_len(right_txt) <= bw:
            f.put(by, bx + bw - C.vis_len(right_txt), C.paint(right_txt, pal["accent_dim"] if not running else pal["muted"]),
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
        line = (cycle_dots(timers, pal) + C.paint(f"   {cyc} of {long_every} sessions", pal["muted"])
                + C.paint("   ·   ", pal["accent_dim"]) + C.paint(f"next {nxt}", pal["accent"]))
        center_ansi(f, cy + 3, bx, bw, line)

    if not wide:
        return
    # side column: cycle plan, today's log, quick controls
    pom = timers["pomodoro"]
    long_every = max(2, int(pom.get("long_every", 4)))
    cyc = max(0, min(long_every, int(pom.get("cycle", 0))))
    right_h = main_h
    plan_h = 11 if right_h < 28 else min(15, 11 + (right_h - 28) // 2)
    today_h = 7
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
        f.put_plain(py_, px_, "sessions", pal["muted"])
        stxt = str(sessions)
        f.put_plain(py_, px_ + max(0, pw_ - C.vis_len(stxt)), stxt, pal["accent2"], bold=True)
        if ph_ >= 2:
            f.put_plain(py_ + 1, px_, "focus time", pal["muted"])
            mtxt = f"{focus_min} min"
            f.put_plain(py_ + 1, px_ + max(0, pw_ - C.vis_len(mtxt)), mtxt, pal["fg"], bold=True)
        if ph_ >= 4:
            rule_col = pal["fg"] if theme == "brutal" else pal["overlay"]
            f.put(py_ + 2, px_, C.paint(("━" if theme == "brutal" else "─") * pw_, rule_col), pw_)
            f.put_plain(py_ + 3, px_, "long break every", pal["muted"])
            etxt = f"{long_every} sessions"
            f.put_plain(py_ + 3, px_ + max(0, pw_ - C.vis_len(etxt)), etxt, pal["muted"])
    if controls_h >= 6:
        y += today_h + 1
        box = card(f, pal, theme, y, side_x, side_w, controls_h, "keys")
        if box:
            cy_, cx_, cw_, ch_ = box
            controls = [
                ("space", "start / pause"), ("s", "skip phase"), ("a", "auto-start"),
                ("+/-", "adjust 1 min"), ("r", "reset"), ("?", "all keybinds"),
            ]
            key_w = 5
            for i, (k, d) in enumerate(controls[:ch_]):
                kt = C.paint(f"{k:<{key_w}}", pal["accent2"], None, True)
                dt = C.clip_plain(d, max(1, cw_ - key_w - 1))
                f.put(cy_ + i, cx_, kt + " " + C.paint(dt, pal["muted"]), cw_)


def render_notes(f: C.Frame, pal: dict, theme: str, notes: list[str], cur_row: int, cur_col: int,
                 top_line: int, dirty: bool, saved_at: float) -> tuple[int, tuple[int, int]]:
    top = 3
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
    info = C.paint("Ctrl+S save · Ctrl+K keys · Tab pages · Esc dashboard", pal["muted"])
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
        ("t / Ctrl+T", "toggle glass / brutal card theme"),
        ("Esc", "close · notes: back to dashboard · keys: back"),
        ("q / Ctrl+Q", "close ryu-board"),
    ]),
    ("dashboard", [
        ("Space", "play / pause"),
        ("n / p", "next / previous track"),
        ("← / →", "seek −5s / +5s"),
        ("w", "refresh weather"),
    ]),
    ("focus timers", [
        ("1 / 2 / 3", "pomodoro / stopwatch / countdown"),
        ("Space", "start / pause active timer"),
        ("s", "skip to next phase (pomodoro)"),
        ("a", "auto-start next phase (pomodoro)"),
        ("r", "reset active timer"),
        ("+ / -", "adjust phase length by 1 minute"),
    ]),
    ("quick notes", [
        ("type", "write notes (auto-saves after 2s)"),
        ("Enter", "new line"),
        ("←↑↓→ · Home / End", "move cursor"),
        ("PgUp / PgDn", "jump 10 lines"),
        ("Backspace / Delete", "delete character"),
        ("Ctrl+S", "save now"),
        ("Ctrl+K", "open keybind sheet"),
    ]),
    ("keys sheet", [
        ("↑/↓ or j/k", "scroll one line"),
        ("PgUp / PgDn", "scroll one page"),
        ("Home / End", "jump to top / bottom"),
        ("Esc / q / ?", "back to previous page"),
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

_KEYS_CACHE: dict = {"sig": None, "sections": []}


def pretty_binding_key(raw: str) -> str:
    raw = raw.strip()
    if raw in HW_KEY_NAMES:
        return HW_KEY_NAMES[raw]
    parts = [p.strip() for p in raw.split(" + ")]
    return " + ".join(KEY_TOKEN_NAMES.get(p, p) for p in parts)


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
            expr = m.group(1)
            quoted = re.findall(r'"([^"]*)"', expr)
            raw = ("SUPER" + "".join(quoted)) if expr.startswith("mod") else "".join(quoted)
            if raw:
                cur.append((pretty_binding_key(raw), m.group(2).strip()))
    sections = [(title, items) for title, items in sections if items]
    _KEYS_CACHE["sig"] = sig
    _KEYS_CACHE["sections"] = sections
    return sections


def load_key_sheet() -> list[tuple[str, list[tuple[str, str]]]]:
    data: list[tuple[str, list[tuple[str, str]]]] = list(BOARD_KEY_SECTIONS)
    data.extend(parse_hypr_binds())
    return data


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
    box = card(f, pal, theme, top, left, avail, content_h, "keybinds · all", active=True)
    if not box:
        return
    by, bx, bw, bh = box
    if bh < 2:
        return
    rows: list[tuple[str, str, str]] = []
    for title, items in load_key_sheet():
        if not items:
            continue
        rows.append(("sec", title, ""))
        for key, desc in items:
            rows.append(("key", key, desc))
    total = len(rows)
    entries = sum(1 for r in rows if r[0] == "key")
    sections = sum(1 for r in rows if r[0] == "sec")
    area_y = by + 1
    area_h = bh - 1
    cols = 2 if bw >= 96 else 1
    gap = 3 if cols == 2 else 0
    col_w = max(10, (bw - gap * (cols - 1)) // cols)
    rows_per_page = max(1, cols * area_h)
    max_scroll = max(0, total - 1)
    for s in range(max(0, total - rows_per_page), total):
        _, nxt = flow_keys(rows, s, cols, area_h)
        if nxt >= total:
            max_scroll = s
            break
    else:
        max_scroll = 0
    try:
        scroll = int(ui.get("keys_scroll", 0))
    except (TypeError, ValueError):
        scroll = 0
    scroll = max(0, min(scroll, max_scroll))
    columns, shown_end = flow_keys(rows, scroll, cols, area_h)
    ui["keys_scroll"] = scroll
    ui["keys_page_rows"] = rows_per_page
    ui["keys_end"] = max_scroll
    ui["keys_next"] = shown_end
    key_rows = [r[1] for col in columns for r in col if r[0] == "key"]
    kmax = max((C.vis_len(k) for k in key_rows), default=16)
    key_w = max(10, min(kmax, 24, max(10, int(col_w * 0.48))))

    info = f"all keybinds · {entries} entries · {sections} sections"
    right = "all fit" if max_scroll == 0 else f"{scroll + 1:>3}–{shown_end:<3} / {total}"
    info_w = max(0, bw - C.vis_len(right) - 2)
    info_txt = C.clip_plain(info, info_w)
    f.put_plain(by, bx, info_txt, pal["muted"], max(1, C.vis_len(info_txt)))
    if bw >= C.vis_len(info_txt) + C.vis_len(right) + 2:
        f.put_plain(by, bx + bw - C.vis_len(right), right, pal["accent_dim"])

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
                kcol = pal["fg"] if theme == "brutal" else pal["accent2"]
                line = (C.paint(kt, kcol, None, bold=True) + " " * pad
                        + C.paint(dt, pal["fg"]))
                f.put(ry, cx, C.clip_ansi(line, col_w), col_w)


def render(term: C.RawTerminal, pal: dict, ui: dict) -> None:
    w, h = term.size()
    f = C.Frame(w, h, bg=pal["bg"])
    now_dt = datetime.now()
    mono_now = time.monotonic()
    draw_header(f, pal, ui["theme"], ui["page"], now_dt)
    if ui["page"] == "dashboard":
        render_dashboard(f, pal, ui["theme"], now_dt, ui["meta"], ui["meta_at"], mono_now,
                         ui["notes"], ui["art_cache"])
        draw_footer(f, pal, ui["theme"], [
            ("tab", "pages"), ("?", "keys"), ("space", "play/pause"), ("n/p", "track"),
            ("←/→", "seek 5s"), ("w", "weather"), ("t", "theme"), ("q", "quit"),
        ])
    elif ui["page"] == "focus":
        render_focus(f, pal, ui["theme"], ui["timers"], time.time())
        draw_footer(f, pal, ui["theme"], [
            ("space", "start/pause"), ("r", "reset"), ("s", "skip"), ("a", "auto"),
            ("+/-", "1 min"), ("1/2/3", "timer"), ("?", "keys"), ("tab", "pages"),
            ("t", "theme"), ("q", "quit"),
        ])
    elif ui["page"] == "notes":
        top_line, cur = render_notes(f, pal, ui["theme"], ui["notes"], ui["cur_row"], ui["cur_col"],
                                     ui["top_line"], ui["dirty"], ui["saved_at"])
        ui["top_line"] = top_line
        ui["cur_row"], ui["cur_col"] = cur
        draw_footer(f, pal, ui["theme"], [
            ("ctrl+s", "save"), ("ctrl+k", "keys"), ("tab", "pages"), ("esc", "dashboard"), ("ctrl+q", "quit"),
        ])
    else:
        render_keys(f, pal, ui["theme"], ui)
        draw_footer(f, pal, ui["theme"], [
            ("↑/↓", "scroll"), ("pgup/pgdn", "page"), ("home/end", "top/bottom"),
            ("tab", "pages"), ("?/esc/q", "back"), ("ctrl+q", "quit"),
        ])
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
    elif key == "ctrl-k":
        return "keys"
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

def switch_page(ui: dict, page: str) -> None:
    if page not in PAGES:
        return
    if page == "keys" and ui["page"] != "keys":
        ui["keys_back"] = ui["page"]
        ui["keys_scroll"] = 0
    ui["page"] = page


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
        "keys_scroll": 0,
        "keys_back": "dashboard",
        "keys_page_rows": 20,
        "keys_end": 0,
        "keys_next": 0,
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
                    if ui["page"] == "notes":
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
                        if key in ("esc", "q", "?"):
                            switch_page(ui, ui.get("keys_back", "dashboard"))
                            continue
                        if key in ("tab", "shift-tab"):
                            idx = PAGES.index(ui["page"])
                            switch_page(ui, PAGES[(idx + (1 if key == "tab" else -1)) % len(PAGES)])
                            continue
                        if key == "t":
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
                    if key == "t":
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
                    elif ui["page"] == "focus":
                        if key == "?":
                            switch_page(ui, "keys")
                        elif key in ("1", "2", "3"):
                            timers["mode"] = MODES[int(key) - 1]
                            save_timers(timers)
                        elif key == "space":
                            toggle_timer(timers, now_wall)
                            save_timers(timers)
                        elif key == "s" and timers["mode"] == "pomodoro":
                            skip_pomodoro(timers, now_wall)
                            save_timers(timers)
                        elif key == "a" and timers["mode"] == "pomodoro":
                            timers["pomodoro"]["auto"] = not bool(timers["pomodoro"].get("auto"))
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
        save_timers(timers)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
