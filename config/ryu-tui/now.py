#!/usr/bin/env python3
"""ryu-now: full-window glass now-playing overlay.

Album art (half-block truecolor), big progress, synced lyrics (LRCLIB, cached,
fetched in the background) and a live cava spectrum. Launch from ryu-now.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

CACHE = Path.home() / ".cache" / "ryu" / "now"
LYRICS_DIR = CACHE / "lyrics"
ART_CACHE = CACHE / "art"
for d in (CACHE, LYRICS_DIR, ART_CACHE):
    d.mkdir(parents=True, exist_ok=True)

LOCK = threading.Lock()
STATE: dict = {
    "art_src": None,
    "art_for": None,
    "art_fetching": None,
    "lyrics_for": None,
    "lyrics": None,
    "lyrics_attempted": set(),
}


def track_key(meta: dict | None) -> str:
    if not meta:
        return ""
    return "|".join(meta.get(k, "") for k in ("player", "title", "artist", "album", "trackid"))


def load_lyrics_cache(key: str) -> dict | None:
    dest = LYRICS_DIR / (hashlib.sha1(key.encode("utf-8", "ignore")).hexdigest()[:20] + ".json")
    try:
        data = json.loads(dest.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if data.get("missing"):
        if time.time() - float(data.get("ts", 0)) < 6 * 3600:
            return {"synced": "", "plain": ""}
        return None
    return data


def fetch_lyrics_bg(key: str, artist: str, title: str, album: str, length: float) -> None:
    dest = LYRICS_DIR / (hashlib.sha1(key.encode("utf-8", "ignore")).hexdigest()[:20] + ".json")
    url = "https://lrclib.net/api/get?" + urlencode({
        "artist_name": artist, "track_name": title, "album_name": album, "duration": str(int(length)),
    })
    out: dict = {"missing": True, "ts": time.time(), "synced": "", "plain": ""}
    try:
        if shutil.which("curl"):
            res = subprocess.run(["curl", "-fsSL", "--max-time", "4", "-A", "ryu-dots/1.0", url],
                                 capture_output=True, text=True, timeout=6)
            if res.returncode == 0 and res.stdout.strip():
                data = json.loads(res.stdout)
                synced = data.get("syncedLyrics") or ""
                plain = data.get("plainLyrics") or ""
                if synced or plain:
                    out = {"missing": False, "synced": synced, "plain": plain}
        dest.write_text(json.dumps(out), encoding="utf-8")
    except Exception:
        pass
    with LOCK:
        if STATE.get("lyrics_for") == key:
            STATE["lyrics"] = {"synced": out.get("synced", ""), "plain": out.get("plain", "")}


def fetch_art_bg(key: str, url: str) -> None:
    path = C.resolve_art(url, ART_CACHE) if url else None
    if path is None:
        path = C.current_wallpaper()
    with LOCK:
        if STATE.get("art_for") == key:
            STATE["art_src"] = path
            STATE["art_fetching"] = None


def parse_lrc(text: str) -> list[tuple[float, str]]:
    rows: list[tuple[float, str]] = []
    for raw in text.splitlines():
        stamps = re.findall(r"\[(\d+):(\d+(?:[.:]\d+)?)\]", raw)
        lyric = re.sub(r"\[[^\]]+\]", "", raw).strip()
        for mm, ss in stamps:
            sec = ss.replace(":", ".")
            try:
                t = int(mm) * 60 + float(sec)
            except ValueError:
                continue
            rows.append((t, lyric))
    rows.sort(key=lambda x: x[0])
    # keep instrumental gaps readable instead of blank lines
    compact: list[tuple[float, str]] = []
    for t, line in rows:
        if line:
            compact.append((t, line))
    return compact


def wrap_plain(text: str, width: int, max_lines: int = 2) -> list[str]:
    text = re.sub(r"\s+", " ", text or "").strip()
    if not text or width <= 0:
        return []
    lines: list[str] = []
    cur = ""
    for word in text.split(" "):
        while C.vis_len(word) > width:
            if cur:
                lines.append(cur)
                cur = ""
            if len(lines) >= max_lines:
                return lines
            lines.append(C.clip_plain(word, width))
            word = word[C.vis_len(C.clip_plain(word, width)):]
        cand = word if not cur else cur + " " + word
        if C.vis_len(cand) <= width:
            cur = cand
        else:
            lines.append(cur)
            if len(lines) >= max_lines:
                return lines
            cur = word
    if cur and len(lines) < max_lines:
        lines.append(cur)
    return lines


def draw_frame(f: C.Frame, pal: dict, w: int, h: int, title: str) -> None:
    edge, accent, muted, dim = pal["overlay"], pal["accent"], pal["muted"], pal["accent_dim"]
    inner = max(2, w - 2)
    label = f" {title} "
    dash = max(0, inner - C.vis_len(label) - 1)
    top = C.paint("╭─", dim) + C.paint(label, accent, bold=True) + C.paint("─" * dash + "╮", dim)
    f.put(1, 1, top, w)
    f.put(h, 1, C.paint("╰" + "─" * max(0, w - 2) + "╯", dim), w)
    for row in range(2, h):
        f.put(row, 1, C.paint("│", edge))
        f.put(row, w, C.paint("│", edge))


def draw_art(f: C.Frame, row: int, col: int, art_w: int, art_h: int, src: Path | None,
             cache: dict, pal: dict) -> None:
    lines = None
    if src and src.is_file():
        key = (str(src), art_w, art_h, src.stat().st_mtime)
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
    # placeholder gradient tile with a centred note
    note_row = row + art_h // 2
    for i in range(art_h):
        color = C.mix_hex(pal["surface"], pal["overlay"], i / max(1, art_h - 1))
        if row + i == note_row:
            left = (art_w - 2) // 2
            right = art_w - left - 2
            txt = " " * left + "♪" + " " * (max(0, right) + 2)
            f.put(row + i, col, C.paint(txt[:art_w], pal["accent"], color, bold=True), art_w)
        else:
            f.put(row + i, col, C.paint(" " * art_w, None, color), art_w)


def cava_bars(values: list[float], n: int) -> list[float]:
    if n <= 0 or not values:
        return [0.0] * max(0, n)
    if len(values) == n:
        return values
    out: list[float] = []
    step = len(values) / n
    for i in range(n):
        a = int(i * step)
        b = max(a + 1, int((i + 1) * step))
        chunk = values[a:min(len(values), b)]
        out.append(max(chunk) if chunk else 0.0)
    return out


def render(term: C.RawTerminal, pal: dict, meta: dict | None, meta_at: float, cava_vals: list[float],
           show_cava: bool, art_cache: dict, lyrics_cache: dict, now: float) -> None:
    w, h = term.size()
    f = C.Frame(w, h)
    draw_frame(f, pal, w, h, "ryu · now playing")
    if w < 30 or h < 12:
        lines = f.compose()
        term.write(C.SYNC_ON + "".join(C.move(i + 1, 1) + line for i, line in enumerate(lines)) + C.SYNC_OFF)
        return

    x0 = 3
    inner_w = w - 4
    footer_row = h - 1
    content_top = 3
    content_bottom = h - 2

    # live cava strip near the bottom
    bar_h = 0
    if show_cava and h >= 24 and inner_w >= 24:
        bar_h = 5
        bar_bottom = h - 3
        bar_top = bar_bottom - bar_h + 1
        label_row = bar_top - 1
        content_bottom = label_row - 1
        nbars = max(4, (inner_w + 1) // 3)
        vals = cava_bars(cava_vals, nbars)
        f.put_plain(label_row, x0, "spectrum", pal["muted"])
        if meta and meta.get("status") == "Playing":
            f.put_plain(label_row, x0 + 9, "● live", pal["accent"])
        else:
            f.put_plain(label_row, x0 + 9, "○ idle", pal["accent_dim"])
        for i, v in enumerate(vals):
            bx = x0 + i * 3
            if bx + 1 > x0 + inner_w - 1:
                break
            bh = int(round(max(0.0, min(1.0, v)) * bar_h))
            for level in range(bar_h):
                ry = bar_bottom - level
                if level < bh:
                    t = (level + 1) / bar_h
                    color = C.mix_hex(pal["accent_dim"], pal["accent"], t)
                    if level >= bar_h - 1:
                        color = pal["accent2"]
                    f.put(ry, bx, C.paint("██", color))
                else:
                    f.put(ry, bx, C.paint("  ", pal["accent_dim"]))

    footer = "space play/pause  ·  n/p track  ·  ←/→ seek 5s  ·  c spectrum  ·  q close"
    f.put_plain(footer_row, x0, C.clip_plain(footer, inner_w), pal["muted"], inner_w)

    if not meta:
        f.put_plain(content_top + 1, x0, "Nothing playing", pal["fg"], bold=True)
        f.put_plain(content_top + 3, x0, "Start a player (Spotify, YouTube Music, mpv, …) and this view wakes up.", pal["muted"])
        f.put_plain(content_top + 4, x0, "Album art, synced lyrics and the cava spectrum appear here.", pal["accent_dim"])
        lines = f.compose()
        term.write(C.SYNC_ON + "".join(C.move(i + 1, 1) + line for i, line in enumerate(lines)) + C.SYNC_OFF)
        return

    playing = meta.get("status") == "Playing"
    pos = meta.get("position", 0.0) + ((now - meta_at) if playing else 0.0)
    length = max(0.0, meta.get("length", 0.0))
    if length > 0:
        pos = min(pos, length)
    frac = (pos / length) if length > 0 else 0.0
    icon = "▶" if playing else "⏸"
    status = "PLAYING" if playing else "PAUSED"

    # layout: art on the left on wide terminals, stacked on narrow ones
    wide = w >= 92
    art_w = 0
    art_h = 0
    art_row = content_top
    art_col = x0
    info_x = x0
    info_w = inner_w
    info_top = content_top
    if wide:
        max_art_h = max(8, content_bottom - content_top - 4)
        art_w = min(40, max(24, inner_w // 3))
        art_h = art_w // 2
        if art_h > max_art_h:
            art_h = max_art_h
            art_w = min(art_w, art_h * 2)
        info_x = art_col + art_w + 3
        info_w = max(30, (w - 2) - info_x + 1)
    else:
        art_w = min(inner_w, 30)
        art_h = min(9, art_w // 3)
        art_row = content_top
        art_col = x0 + max(0, (inner_w - art_w) // 2)
        info_top = art_row + art_h + 1
    if art_w >= 8 and art_h >= 3 and art_row + art_h - 1 <= content_bottom:
        draw_art(f, art_row, art_col, art_w, art_h, STATE.get("art_src"), art_cache, pal)

    # status line
    f.put_plain(info_top, info_x, f"{icon} {status}", pal["accent"], bold=True)
    player = meta.get("player", "")
    if player and info_w > 24:
        f.put_plain(info_top, info_x + 2 + len(f"{icon} {status}") + 3, f"·  {player}", pal["muted"])

    ry = info_top + 1
    title = meta.get("title") or "Unknown track"
    for line in wrap_plain(title, info_w, 2):
        f.put_plain(ry, info_x, line, pal["fg"], bold=True)
        ry += 1
    artist = meta.get("artist") or ""
    album = meta.get("album") or ""
    if artist:
        f.put_plain(ry, info_x, C.clip_plain(artist, info_w), pal["accent2"] if playing else pal["muted"])
        ry += 1
    if album and ry <= content_bottom - 4:
        f.put_plain(ry, info_x, C.clip_plain(album, info_w), pal["muted"])
        ry += 1

    ry = max(ry + 1, info_top + 5)
    if ry > content_bottom - 2:
        # extremely short terminal: just show the bar if it fits
        lines = f.compose()
        term.write(C.SYNC_ON + "".join(C.move(i + 1, 1) + line for i, line in enumerate(lines)) + C.SYNC_OFF)
        return
    if length > 0:
        f.put(ry, info_x, C.progress_bar(frac, info_w, pal["accent"], pal["accent_dim"], "█", "░"), info_w)
        f.put_plain(ry + 1, info_x, C.fmt_time(pos), pal["fg"])
        total_txt = C.fmt_time(length)
        f.put_plain(ry + 1, info_x + max(0, info_w - C.vis_len(total_txt)), total_txt, pal["muted"])
        if info_w > 32:
            mid = "⟡ playing" if playing else "❚❚ paused"
            mid_col = info_x + max(10, (info_w - C.vis_len(mid)) // 2)
            f.put_plain(ry + 1, mid_col, mid, pal["muted"])
        ry += 2
    else:
        f.put_plain(ry, info_x, "live stream", pal["muted"])
        ry += 1

    # lyrics area
    lyr_top = ry + 1
    lyr_h = content_bottom - lyr_top + 1
    lyrics = STATE.get("lyrics") if STATE.get("lyrics_for") == track_key(meta) else None
    if lyr_h >= 2:
        f.put_plain(lyr_top, info_x, "LYRICS", pal["muted"])
        area_top = lyr_top + 1
        area_h = content_bottom - area_top + 1
        synced = parse_lrc((lyrics or {}).get("synced", "")) if lyrics else []
        plain = [ln.strip() for ln in ((lyrics or {}).get("plain") or "").splitlines() if ln.strip()]
        if synced and area_h >= 1:
            idx = -1
            for i, (t, _line) in enumerate(synced):
                if t <= pos + 0.35:
                    idx = i
                else:
                    break
            start = max(0, idx - 1)
            if idx < 0:
                start = 0
            max_lines = max(1, area_h)
            window = synced[start:start + max_lines]
            for i, (_t, line) in enumerate(window):
                absolute = start + i
                is_cur = absolute == idx
                prefix = "▸ " if is_cur else "  "
                style = C.paint(prefix + C.clip_plain(line, info_w - 2), pal["accent"], bold=is_cur) if is_cur else C.paint(prefix + C.clip_plain(line, info_w - 2), pal["muted"])
                f.put(area_top + i, info_x, style, info_w)
        elif plain and area_h >= 1:
            for i, line in enumerate(plain[:area_h]):
                f.put_plain(area_top + i, info_x, C.clip_plain(line, info_w), pal["muted"])
        else:
            attempted = track_key(meta) in STATE.get("lyrics_attempted", set())
            msg = "looking up lyrics…" if not attempted else "no lyrics found"
            f.put_plain(area_top, info_x, msg, pal["accent_dim"])

    lines = f.compose()
    term.write(C.SYNC_ON + "".join(C.move(i + 1, 1) + line for i, line in enumerate(lines)) + C.SYNC_OFF)


def main() -> int:
    pal = C.load_palette()
    cava = C.CavaProcess(bars=64, framerate=30)
    cava.start()
    running = True
    stop_requested = False

    def on_signal(*_args):
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    meta: dict | None = None
    meta_key = ""
    meta_at = time.monotonic()
    last_poll = 0.0
    last_render = 0.0
    art_cache: dict = {}
    lyrics_loaded_for = ""
    show_cava = True

    try:
        with C.RawTerminal() as term:
            while running and not stop_requested:
                now = time.monotonic()
                if now - last_poll >= 0.4:
                    last_poll = now
                    new_meta = C.player_metadata()
                    if new_meta:
                        new_key = track_key(new_meta)
                        if new_key != meta_key:
                            meta_key = new_key
                            with LOCK:
                                STATE["art_for"] = new_key
                                STATE["art_fetching"] = new_key
                                STATE["art_src"] = None
                                STATE["lyrics_for"] = new_key
                                STATE["lyrics"] = None
                            # lyrics from cache / background lookup
                            cached = load_lyrics_cache(new_key)
                            if cached is not None:
                                with LOCK:
                                    STATE["lyrics"] = cached
                            elif new_key not in STATE["lyrics_attempted"] and new_meta.get("title") and new_meta.get("artist"):
                                STATE["lyrics_attempted"].add(new_key)
                                C.spawn_bg(fetch_lyrics_bg, new_key, new_meta.get("artist", ""), new_meta.get("title", ""),
                                           new_meta.get("album", ""), new_meta.get("length", 0.0))
                            url = new_meta.get("art_url", "")
                            C.spawn_bg(fetch_art_bg, new_key, url)
                            lyrics_loaded_for = new_key
                        meta = new_meta
                        meta_at = time.monotonic()
                    else:
                        if meta_key != "":
                            with LOCK:
                                STATE["art_for"] = ""
                                STATE["lyrics_for"] = ""
                            meta_key = ""
                        meta = None
                # refresh cached lyrics once the background thread has written them
                if meta and lyrics_loaded_for == track_key(meta) and STATE.get("lyrics") is None:
                    cached = load_lyrics_cache(lyrics_loaded_for)
                    if cached is not None:
                        with LOCK:
                            STATE["lyrics"] = cached

                key = term.read_key(0.0)
                while key is not None:
                    if key in ("q", "esc", "ctrl-c"):
                        running = False
                        break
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
                    elif key == "c":
                        show_cava = not show_cava
                    key = term.read_key(0.0)
                if not running or stop_requested:
                    break
                now = time.monotonic()
                if now - last_render >= 0.066:
                    last_render = now
                    with LOCK:
                        art_src = STATE.get("art_src")
                    del art_src
                    render(term, pal, meta, meta_at, cava.get(), show_cava, art_cache, {}, now)
                else:
                    time.sleep(0.005)
    finally:
        cava.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
