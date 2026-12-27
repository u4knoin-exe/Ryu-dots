#!/usr/bin/env python3
"""ryu-saver: idle screensaver scenes for Ryu-dots.

Scenes: clock · album · cava · matrix · countdown · palette-show · auto.
Runs full screen in a kitty window; any key or mouse input dismisses it.
Started by hypridle and `ryu-saver`, so the lock listener still fires as usual.
"""
from __future__ import annotations

import math
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

CACHE = Path.home() / ".cache" / "ryu" / "saver"
ART_CACHE = CACHE / "art"
CONFIG_DIR = Path.home() / ".config" / "ryu"
COUNTDOWN_FILE = CONFIG_DIR / "saver.countdown"
for _d in (CACHE, ART_CACHE, CONFIG_DIR):
    _d.mkdir(parents=True, exist_ok=True)

SCENES = ("clock", "album", "cava", "matrix", "countdown", "palette-show")
AUTO_ORDER = ("clock", "album", "palette-show", "matrix", "cava", "countdown")
ROTATE_SECS = max(5, int(os.environ.get("RYU_SAVER_ROTATE", "45") or 45))

STATE = {"stop": False}
LOCK = threading.Lock()
ART: dict = {"key": "", "path": None, "fetching": ""}
META: dict = {"data": None, "at": time.monotonic(), "next_poll": 0.0}
CAVA: CavaProcess | None = None
CAVA_LOCK = threading.Lock()


# --------------------------------------------------------------------------- helpers

def big_text_xy(text: str, sx: int, sy: int, gap: int = 1) -> list[str]:
    """C.big_text() stretched vertically: each dot becomes sx wide and sy rows tall."""
    rows = C.big_text(text, scale=sx, gap=gap)
    out: list[str] = []
    for row in rows:
        out.extend([row] * sy)
    return out


def service_running() -> bool:
    """True while a lockscreen is up, so the saver can step aside behind it."""
    if not shutil.which("pgrep"):
        return False
    for args in (["pgrep", "-x", "hyprlock"], ["pgrep", "-f", "lock_shell\\.qml"]):
        res = C.run_bg(args, timeout=0.5)
        if res is not None and res.returncode == 0:
            return True
    return False


# --------------------------------------------------------------------------- metadata / art

def poll_metadata(force: bool = True) -> None:
    now = time.monotonic()
    if not force and now < META["next_poll"]:
        return
    META["next_poll"] = now + 1.0
    new_meta = C.player_metadata()
    old = META["data"]
    if new_meta:
        META["data"] = new_meta
        META["at"] = time.monotonic()
        key = "|".join(new_meta.get(k, "") for k in ("player", "title", "artist", "album", "trackid"))
        with LOCK:
            if ART.get("key") != key:
                ART["key"] = key
                ART["path"] = None
                ART["fetching"] = key
                C.spawn_bg(fetch_art_bg, key, new_meta.get("art_url", ""))
    else:
        if old is not None:
            META["data"] = None
        with LOCK:
            if ART.get("key") != "":
                ART["key"] = ""
                ART["path"] = None
                ART["fetching"] = ""


def fetch_art_bg(key: str, url: str) -> None:
    path = C.resolve_art(url, ART_CACHE) if url else None
    if path is None:
        path = C.current_wallpaper()
    with LOCK:
        if ART.get("fetching") == key:
            ART["path"] = path
            ART["fetching"] = ""


def art_source() -> Path | None:
    with LOCK:
        return ART.get("path")


# --------------------------------------------------------------------------- cava lifecycle

def ensure_cava(on: bool) -> None:
    global CAVA
    with CAVA_LOCK:
        if on:
            if CAVA is None:
                CAVA = C.CavaProcess(bars=96, framerate=30)
                CAVA.start()
        elif CAVA is not None:
            CAVA.stop()
            CAVA = None


def cava_values() -> list[float]:
    with CAVA_LOCK:
        proc = CAVA
    return proc.get() if proc else [0.0]


# --------------------------------------------------------------------------- clock

def draw_clock(f: C.Frame, pal: dict, now_dt: datetime, subtitle: str = "") -> None:
    w, h = f.w, f.h
    # top label
    label = C.paint("◆  ryu", pal["accent"], None, bold=True) + C.paint("  ·  clock", pal["muted"])
    f.put(1, 3, label)
    right = C.paint(now_dt.strftime("%d %b %Y").upper(), pal["accent_dim"])
    f.put(1, max(3, w - 2 - C.vis_len(right)), right)

    big = now_dt.strftime("%H:%M")
    dots_w = 6 * len(big) - 1
    sy = max(1, min(5, max(1, (h - 16) // 9)))
    sx = max(1, min(8, (w - 10) // dots_w))
    # keep glyph proportions roughly square on a ~0.5 aspect terminal cell
    sx = max(1, min(sx, 2 * sy + 1))
    rows = big_text_xy(big, sx, sy)
    block_h = len(rows)
    block_w = C.vis_len(rows[0]) if rows else 0
    top = max(3, (h - block_h) // 2 - 1)
    x = max(1, (w - block_w) // 2 + 1)
    for i, row in enumerate(rows):
        t = i / max(1, block_h - 1)
        color = C.mix_hex(pal["accent2"], pal["accent"], min(1.0, t * 1.6)) if t < 0.62 else C.mix_hex(pal["accent"], pal["accent_dim"], (t - 0.62) / 0.38)
        f.put(top + i, x, C.paint(row, color, None, bold=True), block_w)

    y = top + block_h + 1
    date_txt = now_dt.strftime("%A, %d %B %Y")
    f.put_plain(y, max(1, (w - C.vis_len(date_txt)) // 2 + 1), date_txt, pal["fg"], bold=False)
    if subtitle:
        sub_row = y + 1
        if sub_row <= h - 2:
            f.put_plain(sub_row, max(1, (w - C.vis_len(subtitle)) // 2 + 1), subtitle, pal["accent_dim"])

    # minute + day progress lines
    py = min(h - 3, y + 3)
    if py > y and py >= 1:
        bar_w = max(20, min(w - 20, 64))
        bx = max(2, (w - bar_w) // 2)
        minute_frac = (now_dt.second + now_dt.microsecond / 1_000_000) / 60.0
        f.put(py, bx, C.progress_bar(minute_frac, bar_w, pal["accent"], pal["accent_dim"], "━", "─"), bar_w)
        day_frac = (now_dt.hour * 3600 + now_dt.minute * 60 + now_dt.second) / 86400.0
        day_txt = f"day {day_frac * 100:4.1f}%  ·  week {now_dt.isocalendar().week:02d}"
        f.put_plain(py + 1, max(2, (w - C.vis_len(day_txt)) // 2 + 1), day_txt, pal["muted"])

    hint = "press any key or click to wake"
    f.put_plain(h - 1, max(2, (w - C.vis_len(hint)) // 2 + 1), hint, pal["accent_dim"])


# --------------------------------------------------------------------------- album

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
            txt = (" " * left + "♪" + " " * art_w)[:art_w]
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
            clipped = C.clip_plain(word, width)
            out.append(clipped)
            word = word[C.vis_len(clipped):]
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


def draw_album(f: C.Frame, pal: dict, now_dt: datetime, art_cache: dict, mono_now: float) -> None:
    meta = META["data"]
    if not meta:
        draw_clock(f, pal, now_dt, "nothing playing")
        return
    w, h = f.w, f.h
    playing = meta.get("status") == "Playing"
    pos = float(meta.get("position", 0.0)) + ((mono_now - float(META["at"])) if playing else 0.0)
    length = max(0.0, float(meta.get("length", 0.0)))
    if length > 0:
        pos = max(0.0, min(pos, length))

    label = C.paint("◆  ryu", pal["accent"], None, bold=True) + C.paint("  ·  now playing", pal["muted"])
    f.put(1, 3, label)

    wide = w >= 96 and h >= 24
    if wide:
        avail_h = h - 12
        art_h = max(8, min(24, avail_h // 2 * 1))
        max_w = int(w * 0.44)
        art_h = min(art_h, max_w // 2)
        art_w = art_h * 2
        art_x = max(4, int(w * 0.10))
        art_y = max(3, (h - art_h) // 2 - 1)
        info_x = art_x + art_w + max(4, (w - art_x - art_w) // 8)
        info_w = max(20, w - info_x - 4)
        info_y = art_y + 1
    else:
        art_w = min(w - 8, 40)
        art_h = min(max(6, (h - 16) // 2), art_w // 2)
        art_w = min(art_w, art_h * 2)
        art_x = max(1, (w - art_w) // 2 + 1)
        art_y = max(3, (h - art_h - 8) // 2)
        info_x = max(3, (w - min(w - 6, 72)) // 2)
        info_w = min(w - 6, 72)
        info_y = art_y + art_h + 2

    draw_art_tile(f, pal, art_y, art_x, art_w, art_h, art_source(), art_cache)

    status_col = pal["accent"] if playing else pal["muted"]
    status = "▶ PLAYING" if playing else "⏸ PAUSED"
    f.put_plain(info_y, info_x, status, status_col, bold=True)
    player = meta.get("player", "")
    if player and info_w > 36:
        f.put_plain(info_y, info_x + C.vis_len(status) + 3, "· " + player, pal["muted"])

    y = info_y + 2
    title = meta.get("title") or "Unknown track"
    title_lines = wrap_text(title, info_w, 2) or ["Unknown track"]
    for line in title_lines:
        f.put_plain(y, info_x, line, pal["fg"], bold=True)
        y += 2 if wide else 1
    y += 1
    artist = meta.get("artist") or ""
    album = meta.get("album") or ""
    if artist:
        f.put_plain(y, info_x, C.clip_plain(artist, info_w), pal["accent2"] if playing else pal["muted"])
        y += 2
    if album and y < h - 6:
        f.put_plain(y, info_x, "〈 " + C.clip_plain(album, max(1, info_w - 2)) + " 〉", pal["muted"])
        y += 2

    # progress block under the info (or below art on narrow screens)
    bar_row = min(h - 5, max(y + 1, info_y + 7 if wide else info_y + 9))
    if bar_row < 2:
        bar_row = 2
    if length > 0:
        f.put(bar_row, info_x, C.progress_bar(pos / length, info_w, pal["accent"], pal["accent_dim"], "━", "─"), info_w)
        left = C.fmt_time(pos)
        right = C.fmt_time(length)
        f.put_plain(bar_row + 1, info_x, left, pal["fg"])
        f.put_plain(bar_row + 1, info_x + max(0, info_w - C.vis_len(right)), right, pal["muted"])
    else:
        f.put_plain(bar_row, info_x, "live stream", pal["muted"])

    hint = "press any key or click to wake"
    f.put_plain(h - 1, max(2, (w - C.vis_len(hint)) // 2 + 1), hint, pal["accent_dim"])


# --------------------------------------------------------------------------- cava

def draw_cava(f: C.Frame, pal: dict, now_dt: datetime) -> None:
    w, h = f.w, f.h
    label = C.paint("◆  ryu", pal["accent"], None, bold=True) + C.paint("  ·  cava", pal["muted"])
    f.put(1, 3, label)
    meta = META["data"]
    if meta and meta.get("title"):
        title = C.clip_plain(meta["title"], max(10, w - 30))
        artist = C.clip_plain(meta.get("artist") or "", max(10, w - 30))
        text = title + (C.paint("  ·  ", pal["accent_dim"]) + artist if artist else "")
        # overlay only when it fits without colliding with the label too much
        f.put_plain(2, max(3, (w - C.vis_len(title) - (3 + C.vis_len(artist) if artist else 0)) // 2 + 1),
                    text, pal["fg"])
        secs = now_dt.strftime("%H:%M")
        f.put_plain(1, max(3, w - 2 - C.vis_len(secs)), secs, pal["accent_dim"])

    top_band = 5
    bottom_band = 2
    band_top = top_band
    band_bottom = h - bottom_band
    band_h = band_bottom - band_top + 1
    if band_h < 4 or w < 20:
        return

    gap = 1
    bar_w = 2
    nbars = max(8, min(96, (w - 6 + gap) // (bar_w + gap)))
    total_w = nbars * bar_w + (nbars - 1) * gap
    x0 = max(1, (w - total_w) // 2 + 1)

    values = cava_values()
    if len(values) != nbars:
        # resample (cava runs with more internal bars than we draw on small screens)
        if not values:
            vals = [0.0] * nbars
        else:
            vals = []
            step = len(values) / nbars
            for i in range(nbars):
                a = int(i * step)
                b = max(a + 1, int((i + 1) * step))
                chunk = values[a:min(len(values), b)]
                vals.append(max(chunk) if chunk else 0.0)
    else:
        vals = values

    # floating bars with a soft reflection below the baseline
    baseline = band_bottom - max(1, band_h // 8)
    max_h = max(2, baseline - band_top + 1)
    ref_h = max(1, min(3, band_h // 8))
    for i, v in enumerate(vals):
        v = max(0.0, min(1.0, v))
        bh = int(round(v * max_h))
        if bh <= 0:
            continue
        bx = x0 + i * (bar_w + gap)
        for level in range(bh):
            ry = baseline - level
            t = level / max(1, max_h - 1)
            if t < 0.55:
                color = C.mix_hex(pal["accent_dim"], pal["accent"], t / 0.55)
            else:
                color = C.mix_hex(pal["accent"], pal["accent2"], (t - 0.55) / 0.45)
            f.put(ry, bx, C.paint("██", color))
        # cap
        if v > 0.72 and baseline - bh >= band_top:
            f.put(baseline - bh, bx, C.paint("██", pal["accent2"], bold=True))
        # reflection
        for level in range(1, min(ref_h, int(round(v * ref_h))) + 1):
            ry = baseline + level
            if ry > h - bottom_band:
                break
            color = C.mix_hex(pal["overlay"], pal["bg"], level / (ref_h + 1))
            f.put(ry, bx, C.paint("██", color))

    hint = "press any key or click to wake"
    f.put_plain(h - 1, max(2, (w - C.vis_len(hint)) // 2 + 1), hint, pal["accent_dim"])
    # small level ticker
    peak = max(vals) if vals else 0.0
    meter = C.progress_bar(peak, min(24, max(8, w - 24)), pal["accent"], pal["accent_dim"], "▮", "▯")
    f.put(h - 2, 3, meter + C.paint(f" {peak * 100:3.0f}%", pal["muted"]))


# --------------------------------------------------------------------------- matrix

GLYPHS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ$#@%&*+=-<>/\\|:;~^"


class MatrixState:
    def __init__(self) -> None:
        self.cols = 0
        self.rows = 0
        self.pos: list[float] = []
        self.speed: list[float] = []
        self.trail: list[int] = []
        self.glyphs: list[list[str]] = []
        self.last_glyph = 0.0

    def resize(self, cols: int, rows: int) -> None:
        if cols == self.cols and rows == self.rows and self.pos:
            return
        self.cols, self.rows = cols, rows
        rnd = random.Random(1337)
        old = self.pos
        self.pos = []
        self.speed = []
        self.trail = []
        for c in range(cols):
            start = old[c] if c < len(old) else rnd.uniform(-rows, rows * 1.2)
            self.pos.append(start)
            self.speed.append(rnd.uniform(6.0, 18.0))
            self.trail.append(rnd.randint(max(4, rows // 3), max(6, rows)))
        self.glyphs = self._new_glyphs()

    def _new_glyphs(self) -> list[list[str]]:
        rnd = random.Random()
        return [[rnd.choice(GLYPHS) for _ in range(self.cols)] for _ in range(self.rows)]

    def update(self, dt: float, mono: float) -> None:
        if not self.pos:
            return
        rows = self.rows
        span = rows + 8
        for c in range(self.cols):
            self.pos[c] += self.speed[c] * dt
            if self.pos[c] > span:
                self.pos[c] = -random.uniform(0, 8)
                self.speed[c] = random.uniform(6.0, 18.0)
                self.trail[c] = random.randint(max(4, rows // 3), max(6, rows))
        if mono - self.last_glyph >= 0.09:
            self.last_glyph = mono
            # refresh a random subset of cells so the rain shimmers
            for _ in range(max(4, (self.cols * self.rows) // 30)):
                r = random.randrange(self.rows)
                c = random.randrange(self.cols)
                self.glyphs[r][c] = random.choice(GLYPHS)


def draw_matrix(f: C.Frame, pal: dict, now_dt: datetime, mx: MatrixState, dt: float, mono: float) -> None:
    w, h = f.w, f.h
    mx.resize(w, h)
    mx.update(dt, mono)

    # clock box in the middle: skip matrix cells there, then draw the clock on a solid panel
    big = now_dt.strftime("%H:%M")
    dots_w = 6 * len(big) - 1
    sy = max(1, min(3, max(1, (h - 14) // 14)))
    sx = max(1, min(5, (min(w - 8, 92) - 6) // dots_w, 2 * sy + 1))
    rows = big_text_xy(big, sx, sy)
    bw = C.vis_len(rows[0]) if rows else 0
    bh = len(rows)
    box_w = bw + 8
    box_h = bh + 5
    box_x = max(1, (w - box_w) // 2 + 1)
    box_y = max(1, (h - box_h) // 2 + 1)

    # build the clock panel as a cell grid so text and frame sit on the panel background
    grid: list[list[list]] = [[[" ", None, False] for _ in range(box_w)] for _ in range(box_h)]
    for i in range(box_w):
        grid[0][i] = ["─", pal["accent_dim"], False]
        grid[box_h - 1][i] = ["─", pal["accent_dim"], False]
    grid[0][0] = ["┌", pal["accent_dim"], False]
    grid[0][box_w - 1] = ["┐", pal["accent_dim"], False]
    grid[box_h - 1][0] = ["└", pal["accent_dim"], False]
    grid[box_h - 1][box_w - 1] = ["┘", pal["accent_dim"], False]
    for r in range(1, box_h - 1):
        grid[r][0] = ["│", pal["accent_dim"], False]
        grid[r][box_w - 1] = ["│", pal["accent_dim"], False]
    for i, row in enumerate(rows):
        t = i / max(1, bh - 1)
        color = C.mix_hex(pal["accent2"], pal["accent"], t)
        for j, ch in enumerate(row):
            if 2 + i < box_h - 1 and 4 + j < box_w - 1:
                grid[2 + i][4 + j] = [ch, color, ch != " "]
    date_txt = now_dt.strftime("%A · %d %B %Y")
    date_txt = C.clip_plain(date_txt, box_w - 4)
    dx = max(1, (box_w - C.vis_len(date_txt)) // 2)
    for j, ch in enumerate(date_txt):
        if dx + j < box_w - 1 and box_h - 2 >= 1:
            grid[box_h - 2][dx + j] = [ch, pal["muted"], False]

    def panel_row(row_cells: list[list]) -> str:
        out, run_fg, run_bold, run = "", object(), None, ""
        for ch, fg_col, bold in row_cells:
            if fg_col == run_fg and bold == run_bold:
                run += ch
            else:
                if run:
                    out += C.paint(run, run_fg, pal["bg"], bold=bool(run_bold))
                run_fg, run_bold, run = fg_col, bold, ch
        if run:
            out += C.paint(run, run_fg, pal["bg"], bold=bool(run_bold))
        return out

    for r in range(h):
        row = r + 1
        row_chars: list[tuple[int, str, str, bool]] = []
        for c in range(w):
            col = c + 1
            if box_x <= col < box_x + box_w and box_y <= row < box_y + box_h:
                continue
            d = mx.pos[c] - r
            trail = mx.trail[c]
            if d < 0 or d > trail:
                continue
            ch = mx.glyphs[r][c]
            if d < 1.0:
                row_chars.append((col, ch, pal["accent2"], True))
            else:
                t = d / max(1, trail)
                color = C.mix_hex(pal["accent"], pal["surface"], min(1.0, t))
                if t > 0.8:
                    color = C.mix_hex(pal["accent_dim"], pal["bg"], (t - 0.8) / 0.2)
                row_chars.append((col, ch, color, False))
        for col, ch, color, bold in row_chars:
            f.put(row, col, C.paint(ch, color, None, bold=bold))

    # solid panel for the clock (single styled string per row: Frame does not overlay)
    for i in range(box_h):
        f.put(box_y + i, box_x, panel_row(grid[i]), box_w)

    hint = "press any key or click to wake"
    f.put_plain(h - 1, max(2, (w - C.vis_len(hint)) // 2 + 1), hint, pal["accent_dim"])


# --------------------------------------------------------------------------- countdown

CD_STATE = {"start": 0.0, "target": 0.0, "label": "", "notified": False}


def parse_countdown_setting() -> tuple[float, str]:
    """Target timestamp from RYU_SAVER_COUNTDOWN or ~/.config/ryu/saver.countdown."""
    raw = os.environ.get("RYU_SAVER_COUNTDOWN", "").strip()
    if not raw:
        try:
            raw = COUNTDOWN_FILE.read_text(encoding="utf-8").strip()
        except OSError:
            raw = ""
    now = time.time()
    if raw:
        if re.fullmatch(r"\d+", raw):
            return now + int(raw) * 60.0, f"in {int(raw)} min"
        if re.fullmatch(r"\d{1,2}:\d{2}", raw):
            hh, mm = (int(x) for x in raw.split(":"))
            if hh < 24 and mm < 60:
                dt = datetime.now().replace(hour=hh, minute=mm, second=0, microsecond=0)
                if dt.timestamp() <= now:
                    dt += timedelta(days=1)
                return dt.timestamp(), f"until {raw}"
        m = re.match(r"^(\d{2,4})-(\d{1,2})-(\d{1,2})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?$", raw)
        if m:
            try:
                y, mo, d, hh, mm, ss = m.groups()
                dt = datetime(int(y), int(mo), int(d), int(hh), int(mm), int(ss or 0))
                if dt.timestamp() <= now:
                    dt += timedelta(days=1)
                return dt.timestamp(), f"until {dt.strftime('%d %b %H:%M')}"
            except ValueError:
                pass
    # default: midnight tonight
    tomorrow = (datetime.now() + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return tomorrow.timestamp(), "until midnight"


def draw_countdown(f: C.Frame, pal: dict, now: float) -> None:
    if not CD_STATE["start"]:
        target, label = parse_countdown_setting()
        # never let a stale file target sit in the past for a whole day; roll to the next day once
        if target <= now:
            target += 86400.0
        CD_STATE.update({"start": now, "target": target, "label": label, "notified": False})
    remaining = max(0.0, float(CD_STATE["target"]) - now)
    total = max(1.0, float(CD_STATE["target"]) - float(CD_STATE["start"]))
    w, h = f.w, f.h
    label = C.paint("◆  ryu", pal["accent"], None, bold=True) + C.paint("  ·  countdown", pal["muted"])
    f.put(1, 3, label)

    # choose HH:MM:SS vs MM:SS (switch to days if far away)
    if remaining >= 86400:
        days = int(remaining // 86400)
        rem = remaining - days * 86400
        txt = f"{days}d " + C.fmt_time(rem, hours=True)
        # the block font lacks 'd'; render days as a caption above big time
        big = C.fmt_time(rem, hours=True)
        caption = f"{days} day{'s' if days != 1 else ''}"
    else:
        big = C.fmt_time(remaining, hours=remaining >= 3600 or (float(CD_STATE["target"]) - CD_STATE["start"]) >= 3600)
        caption = ""
    dots_w = 6 * len(big) - 1
    sy = max(1, min(5, max(1, (h - 16) // 9)))
    sx = max(1, min(8, (w - 10) // dots_w, 2 * sy + 1))
    rows = big_text_xy(big, sx, sy)
    block_h = len(rows)
    block_w = C.vis_len(rows[0]) if rows else 0
    top = max(3, (h - block_h) // 2 - 2)
    x = max(1, (w - block_w) // 2 + 1)
    for i, row in enumerate(rows):
        t = i / max(1, block_h - 1)
        color = C.mix_hex(pal["accent2"], pal["accent"], min(1.0, t * 1.5)) if t < 0.65 else C.mix_hex(pal["accent"], pal["accent_dim"], (t - 0.65) / 0.35)
        f.put(top + i, x, C.paint(row, color, None, bold=True), block_w)
    y = top + block_h + 1
    if caption:
        f.put_plain(y, max(1, (w - C.vis_len(caption)) // 2 + 1), caption, pal["accent2"])
        y += 1
    target_dt = datetime.fromtimestamp(CD_STATE["target"])
    target_txt = f"{CD_STATE['label']}  ·  {target_dt.strftime('%a %d %b %H:%M')}"
    f.put_plain(y, max(1, (w - C.vis_len(target_txt)) // 2 + 1), target_txt, pal["fg"])

    py = min(h - 3, y + 3)
    if py > y and py >= 1:
        bar_w = max(20, min(w - 20, 64))
        bx = max(2, (w - bar_w) // 2)
        elapsed_frac = max(0.0, min(1.0, 1.0 - remaining / total))
        f.put(py, bx, C.progress_bar(elapsed_frac, bar_w, pal["accent"], pal["accent_dim"], "━", "─"), bar_w)
        if remaining <= 0 and not CD_STATE["notified"]:
            CD_STATE["notified"] = True
            if shutil.which("notify-send"):
                C.spawn_bg(subprocess.run, ["notify-send", "ryu-saver", "countdown finished"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            sys.stdout.write("\a")
            sys.stdout.flush()

    hint = "press any key or click to wake"
    f.put_plain(h - 1, max(2, (w - C.vis_len(hint)) // 2 + 1), hint, pal["accent_dim"])


# --------------------------------------------------------------------------- palette-show

SWATCH_KEYS = [
    ("bg", "background"), ("surface", "surface"), ("overlay", "overlay"),
    ("fg", "foreground"), ("muted", "muted"), ("accent", "accent"),
    ("accent2", "accent 2"), ("accent_dim", "accent dim"),
    ("red", "red"), ("green", "green"), ("yellow", "yellow"),
    ("blue", "blue"), ("cyan", "cyan"),
]


def draw_palette_show(f: C.Frame, pal: dict, now_dt: datetime, art_cache: dict, phase: float) -> None:
    w, h = f.w, f.h
    theme = pal.get("theme", "custom")
    scheme = pal.get("scheme", "dark")
    title = C.paint("◆  ryu", pal["accent"], None, bold=True) + C.paint("  ·  palette show", pal["muted"])
    f.put(1, 3, title)
    right = C.paint(f"{theme} · {scheme}".upper(), pal["accent_dim"])
    f.put(1, max(3, w - 2 - C.vis_len(right)), right)

    wallpaper = C.current_wallpaper()
    wide = w >= 96 and h >= 26
    if wide:
        img_h = max(10, min(h - 10, 26))
        img_w = img_h * 2
        img_w = min(img_w, max(20, int(w * 0.42)))
        img_h = img_w // 2
        img_x = 4
        img_y = max(3, (h - img_h) // 2 - 1)
        side_x = img_x + img_w + 4
        side_w = w - side_x - 3
    else:
        img_w = min(w - 8, 48)
        img_h = min(max(6, (h - 20) // 2), img_w // 2)
        img_w = img_h * 2
        img_x = max(1, (w - img_w) // 2 + 1)
        img_y = 3
        side_x = 3
        side_w = w - 6

    if wallpaper and img_w >= 8 and img_h >= 4:
        draw_art_tile(f, pal, img_y, img_x, img_w, img_h, wallpaper, art_cache)
    else:
        note_row = img_y + img_h // 2
        for i in range(img_h):
            color = C.mix_hex(pal["surface"], pal["accent_dim"], i / max(1, img_h - 1))
            if img_y + i == note_row:
                txt = (" " * max(0, (img_w - 2) // 2) + "◆" + " " * img_w)[:img_w]
                f.put(img_y + i, img_x, C.paint(txt, pal["bg"], color, bold=True), img_w)
            else:
                f.put(img_y + i, img_x, C.paint(" " * img_w, None, color), img_w)

    desc = pal.get("desc", "current palette")
    sy = (img_y + img_h + 1) if wide else (img_y + img_h + 1)
    if wide:
        f.put_plain(sy, img_x, C.clip_plain(desc, img_w), pal["muted"], img_w)
        y0 = img_y
    else:
        f.put_plain(img_y + img_h + 1, 3, C.clip_plain(desc, w - 6), pal["muted"], w - 6)
        y0 = img_y + img_h + 3

    # swatch rows: colour chip + name + hex, with a slow moving highlight
    keys = SWATCH_KEYS
    rows_visible = max(1, (h - 3 - y0) // 2)
    if wide:
        chip_w = 10
        row_h = 2
        show = keys[: min(len(keys), rows_visible)]
        for i, (key, label) in enumerate(show):
            hexv = pal.get(key, "000000")
            ry = y0 + i * row_h
            if ry + 1 > h - 2:
                break
            pulse = 0.5 + 0.5 * math.sin(phase * 0.8 - i * 0.5)
            edge = C.mix_hex(pal["overlay"], pal["accent"], 0.35 + 0.65 * pulse)
            chip = C.paint(" " * chip_w, None, hexv)
            # thin accent tick at the left edge of the chip
            f.put(ry, side_x, C.paint("▌", edge) + chip, chip_w + 1)
            f.put_plain(ry, side_x + chip_w + 3, label, pal["fg"], bold=True)
            f.put_plain(ry, side_x + chip_w + 3 + 16, "#" + hexv.upper(), pal["muted"])
            # hex as a faint bar under the label
            sub_w = min(34, max(8, side_w - chip_w - 4))
            f.put(ry + 1, side_x + chip_w + 3, C.progress_bar(1.0, sub_w, hexv, pal["overlay"], "▔", " "), sub_w)
    else:
        show = keys[: max(1, min(len(keys), rows_visible))]
        for i, (key, label) in enumerate(show):
            hexv = pal.get(key, "000000")
            ry = y0 + i * 2
            if ry > h - 1:
                break
            f.put(ry, 3, C.paint("    ", None, hexv) + C.paint("  " + label, pal["fg"]))
            f.put_plain(ry, min(w - 10, 40), "#" + hexv.upper(), pal["muted"])

    # palette ribbon along the bottom above the hint: 13 equal colour blocks
    ribbon = [pal.get(k, "000000") for k, _ in SWATCH_KEYS]
    rib_w = max(8, w - 8)
    seg = max(1, rib_w // len(ribbon))
    for i, col in enumerate(ribbon):
        f.put(h - 2, 4 + i * seg, C.paint(" " * seg, None, col), seg)

    hint = "press any key or click to wake"
    f.put_plain(h - 1, max(2, (w - C.vis_len(hint)) // 2 + 1), hint, pal["accent_dim"])


# --------------------------------------------------------------------------- main loop

def render(term: C.RawTerminal, pal: dict, scene: str, now: float, mono: float, dt: float,
           art_cache: dict, matrix: MatrixState, phase: float) -> None:
    w, h = term.size()
    f = C.Frame(w, h)
    now_dt = datetime.fromtimestamp(now)
    if scene == "clock":
        draw_clock(f, pal, now_dt)
    elif scene == "album":
        draw_album(f, pal, now_dt, art_cache, mono)
    elif scene == "cava":
        draw_cava(f, pal, now_dt)
    elif scene == "matrix":
        draw_matrix(f, pal, now_dt, matrix, dt, mono)
    elif scene == "countdown":
        draw_countdown(f, pal, now)
    elif scene == "palette-show":
        draw_palette_show(f, pal, now_dt, art_cache, phase)
    else:
        draw_clock(f, pal, now_dt)
    f.flush(term)


def interval_for(scene: str) -> float:
    return {"clock": 0.2, "album": 0.1, "cava": 1 / 30, "matrix": 1 / 30, "countdown": 0.2, "palette-show": 1 / 12}.get(scene, 0.2)


def main(argv: list[str]) -> int:
    requested = argv[1] if len(argv) > 1 else "auto"
    if requested in ("-h", "--help", "help"):
        print("usage: saver.py [auto|clock|album|cava|matrix|countdown|palette-show]")
        return 0
    if requested not in SCENES and requested != "auto":
        print(f"ryu-saver: unknown scene '{requested}' (choose: auto, {', '.join(SCENES)})", file=sys.stderr)
        return 2

    pal = C.load_palette()

    poll_metadata(force=True)

    def on_signal(*_args):
        STATE["stop"] = True

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    art_cache: dict = {}
    matrix = MatrixState()
    scene = AUTO_ORDER[0] if requested == "auto" else requested
    last_switch = time.monotonic()
    last_render = 0.0
    last_poll = 0.0
    last_lock_check = 0.0
    last_size = None
    started = time.monotonic()
    dirty = True
    ensure_cava(scene == "cava")

    try:
        with C.RawTerminal(mouse=True) as term:
            # paint the whole terminal with the palette background so the terminal default
            # (which can be translucent) never shows through
            term.write(C.bg(pal.get("bg", "0a0a0a")) + C.CLEAR)
            while not STATE["stop"]:
                key = term.read_key(0.02)
                if key is not None:
                    break

                mono = time.monotonic()
                now = time.time()
                dt = max(0.0, min(0.25, mono - last_render if last_render else 0.0))
                if now - last_poll >= 1.0:
                    last_poll = now
                    poll_metadata(force=True)

                if requested == "auto" and mono - last_switch >= ROTATE_SECS:
                    idx = AUTO_ORDER.index(scene) if scene in AUTO_ORDER else 0
                    new_scene = AUTO_ORDER[(idx + 1) % len(AUTO_ORDER)]
                    scene = new_scene
                    last_switch = mono
                    ensure_cava(scene == "cava")
                    art_cache.clear()
                    dirty = True

                if mono - last_lock_check >= 2.0:
                    last_lock_check = mono
                    if service_running():
                        break

                size = term.size()
                if size != last_size:
                    last_size = size
                    art_cache.clear()
                    term.write(C.bg(pal.get("bg", "0a0a0a")) + C.CLEAR)
                    dirty = True

                if dirty or mono - last_render >= interval_for(scene):
                    phase = mono - started
                    render(term, pal, scene, now, mono, dt, art_cache, matrix, phase)
                    last_render = mono
                    dirty = False
    finally:
        ensure_cava(False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
