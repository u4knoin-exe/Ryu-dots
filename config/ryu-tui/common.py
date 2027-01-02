"""Shared helpers for Ryu-dots' small terminal overlays (ryu-now, ryu-saver, ryu-board).

Only the Python standard library plus ImageMagick / cava / playerctl on PATH.
Files here are symlinked into ~/.config/ryu-tui by theme/apply.sh.
"""
from __future__ import annotations

import base64
import hashlib
import os
import re
import select
import shutil
import subprocess
import sys
import tempfile
import threading
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urlparse

ESC = "\x1b"
RESET = ESC + "[0m"
ALT_ON = ESC + "[?1049h"
ALT_OFF = ESC + "[?1049l"
CURSOR_HIDE = ESC + "[?25l"
CURSOR_SHOW = ESC + "[?25h"
CLEAR = ESC + "[2J" + ESC + "[H"
SYNC_ON = ESC + "[?2026h"
SYNC_OFF = ESC + "[?2026l"
MOUSE_ON = ESC + "[?1000h" + ESC + "[?1006h"
MOUSE_OFF = ESC + "[?1006l" + ESC + "[?1000l"

REPO = Path(__file__).resolve().parents[2]
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")

DEFAULT_PALETTE = {
    "bg": "0a0a0a", "surface": "141414", "overlay": "262626",
    "fg": "e8e8e8", "muted": "7a7a7a", "accent": "d4d4d4",
    "accent2": "ffffff", "accent_dim": "5a5a5a",
    "red": "c97b7b", "green": "9bb59b", "yellow": "c9b98a",
    "blue": "8fa3b8", "cyan": "8fb5b0", "font": "JetBrainsMono Nerd Font",
}


def palette_path() -> Path:
    return REPO / "theme" / "palette.env"


def load_palette() -> dict[str, str]:
    pal = dict(DEFAULT_PALETTE)
    path = palette_path()
    try:
        for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k in pal or k in ("scheme", "theme", "desc"):
                pal[k] = v
    except OSError:
        pass
    return pal


def _rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except (ValueError, IndexError):
        return 255, 255, 255


def fg(hex_color: str) -> str:
    r, g, b = _rgb(hex_color)
    return f"{ESC}[38;2;{r};{g};{b}m"


def bg(hex_color: str) -> str:
    r, g, b = _rgb(hex_color)
    return f"{ESC}[48;2;{r};{g};{b}m"


def paint(text: str, fg_hex: str | None = None, bg_hex: str | None = None, bold: bool = False) -> str:
    prefix = ""
    if bold:
        prefix += ESC + "[1m"
    if fg_hex:
        prefix += fg(fg_hex)
    if bg_hex:
        prefix += bg(bg_hex)
    return f"{prefix}{text}{RESET}" if prefix else text


def mix_hex(a: str, b: str, t: float) -> str:
    ar, ag, ab = _rgb(a)
    br, bg_, bb = _rgb(b)
    t = max(0.0, min(1.0, t))
    return "%02x%02x%02x" % (
        round(ar + (br - ar) * t),
        round(ag + (bg_ - ag) * t),
        round(ab + (bb - ab) * t),
    )


def lum(hex_color: str) -> float:
    r, g, b = _rgb(hex_color)
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0


def contrast_text(bg_hex: str, pal: dict[str, str]) -> str:
    return pal["bg"] if lum(bg_hex) > 0.55 else pal["fg"]


def move(row: int, col: int) -> str:
    """1-based cursor move."""
    return f"{ESC}[{max(1, row)};{max(1, col)}H"


def char_width(ch: str) -> int:
    if not ch or unicodedata.combining(ch):
        return 0
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 2
    if ch in ("\ufe0f", "\ufe0e", "\u200d"):
        return 0
    return 1


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def vis_len(text: str) -> int:
    return sum(char_width(c) for c in strip_ansi(text))


def clip_plain(text: str, width: int, ellipsis: str = "…") -> str:
    if width <= 0:
        return ""
    if vis_len(text) <= width:
        return text
    if width == 1:
        return ellipsis[:1] if ellipsis else text[:1]
    out, used = [], 0
    limit = width - vis_len(ellipsis)
    for ch in text:
        w = char_width(ch)
        if used + w > limit:
            break
        out.append(ch)
        used += w
    return "".join(out) + ellipsis


def pad_plain(text: str, width: int, align: str = "left") -> str:
    text = clip_plain(text, width)
    gap = max(0, width - vis_len(text))
    if align == "right":
        return " " * gap + text
    if align == "center":
        left = gap // 2
        return " " * left + text + " " * (gap - left)
    return text + " " * gap


def clip_ansi(text: str, width: int) -> str:
    """Trim an ANSI-styled string to a visible width, keeping escape sequences intact."""
    if width <= 0:
        return ""
    out, used = [], 0
    pos = 0
    for m in ANSI_RE.finditer(text):
        plain = text[pos:m.start()]
        for ch in plain:
            w = char_width(ch)
            if used + w > width:
                return "".join(out) + RESET
            out.append(ch)
            used += w
        out.append(m.group(0))
        pos = m.end()
    for ch in text[pos:]:
        w = char_width(ch)
        if used + w > width:
            break
        out.append(ch)
        used += w
    return "".join(out) + RESET


def slice_ansi(text: str, start: int, end: int) -> str:
    """Return the visible columns [start, end) of an ANSI-styled string."""
    if end <= start or not text:
        return ""
    out: list[str] = []
    col = 0
    started = False
    active = ""
    pos = 0
    for m in ANSI_RE.finditer(text):
        plain = text[pos:m.start()]
        for ch in plain:
            w = char_width(ch)
            if start <= col and col + w <= end:
                if not started:
                    out.append(active)
                    started = True
                out.append(ch)
            col += w
        seq = m.group(0)
        if seq in (RESET, ESC + "[0m", ESC + "[m"):
            active = ""
        else:
            active += seq
        if started:
            out.append(seq)
        pos = m.end()
    for ch in text[pos:]:
        w = char_width(ch)
        if start <= col and col + w <= end:
            if not started:
                out.append(active)
                started = True
            out.append(ch)
        col += w
    if started and active:
        out.append(RESET)
    return "".join(out)


def pad_ansi(text: str, width: int, align: str = "left") -> str:
    visible = vis_len(text)
    if visible > width:
        return clip_ansi(text, width)
    gap = width - visible
    if align == "right":
        return " " * gap + text
    if align == "center":
        left = gap // 2
        return " " * left + text + " " * (gap - left)
    return text + " " * gap


class RawTerminal:
    """Raw-mode full-screen terminal with a buffered key reader and clean teardown."""

    def __init__(self, mouse: bool = False):
        self.mouse = mouse
        self.fd = -1
        self.saved = None
        self._buf = bytearray()
        self.sent_images: set[int] = set()

    def __enter__(self):
        import termios
        import tty
        self.fd = sys.stdin.fileno()
        try:
            self.saved = termios.tcgetattr(self.fd)
            tty.setraw(self.fd)
        except Exception:
            self.saved = None
        sys.stdout.write(ALT_ON + CURSOR_HIDE + CLEAR + (MOUSE_ON if self.mouse else ""))
        sys.stdout.flush()
        return self

    def __exit__(self, *exc):
        try:
            cleanup = kitty_delete_escape(self.sent_images) if self.sent_images else ""
            self.sent_images.clear()
            sys.stdout.write(cleanup + (MOUSE_OFF if self.mouse else "") + RESET + CURSOR_SHOW + ALT_OFF)
            sys.stdout.flush()
        except Exception:
            pass
        if self.saved is not None:
            import termios
            try:
                termios.tcsetattr(self.fd, termios.TCSADRAIN, self.saved)
            except Exception:
                pass

    def size(self) -> tuple[int, int]:
        sz = shutil.get_terminal_size((110, 38))
        return max(20, sz.columns), max(10, sz.lines)

    def write(self, data: str, flush: bool = True):
        sys.stdout.write(data)
        if flush:
            sys.stdout.flush()

    def _parse_key(self) -> str | None:
        b = bytes(self._buf)
        if not b:
            return None
        c = b[0]
        if c == 0x1B:
            if len(b) == 1:
                del self._buf[:1]
                return "esc"
            nxt = b[1]
            if nxt == ord("["):
                # CSI: parameters/intermediates ending in 0x40..0x7e
                if b[:3] == b"\x1b[M":
                    if len(b) < 6:
                        return None
                    raw = b[3:6]
                    del self._buf[:6]
                    code, mx, my = raw[0] - 32, raw[1] - 32, raw[2] - 32
                    if code & 64:
                        return ("mouse:scroll-up" if (code & 1) == 0 else "mouse:scroll-down") + f":{mx}:{my}"
                    button = code & 3
                    if button == 3:
                        return "mouse"
                    name = {0: "left", 1: "middle", 2: "right"}.get(button, "mouse")
                    return f"mouse:{name}:{mx}:{my}"
                for i in range(2, len(b)):
                    if 0x40 <= b[i] <= 0x7E:
                        seq = b[: i + 1].decode("ascii", "ignore")
                        del self._buf[: i + 1]
                        if seq.startswith("\x1b[<"):
                            final = seq[-1]
                            try:
                                code, mx, my = (int(v) for v in seq[3:-1].split(";")[:3])
                            except (ValueError, IndexError):
                                return "mouse"
                            if final == "m" or (code & 32):
                                return "mouse"
                            if code & 64:
                                return ("mouse:scroll-up" if (code & 1) == 0 else "mouse:scroll-down") + f":{mx}:{my}"
                            button = code & 3
                            name = {0: "left", 1: "middle", 2: "right"}.get(button, "mouse")
                            return f"mouse:{name}:{mx}:{my}"
                        final = seq[-1]
                        if seq == "\x1b[A":
                            return "up"
                        if seq == "\x1b[B":
                            return "down"
                        if seq == "\x1b[C":
                            return "right"
                        if seq == "\x1b[D":
                            return "left"
                        if seq in ("\x1b[H", "\x1b[1~", "\x1b[7~"):
                            return "home"
                        if seq in ("\x1b[F", "\x1b[4~", "\x1b[8~"):
                            return "end"
                        if seq == "\x1b[3~":
                            return "delete"
                        if seq == "\x1b[5~":
                            return "pageup"
                        if seq == "\x1b[6~":
                            return "pagedown"
                        if final == "Z":
                            return "shift-tab"
                        return "esc"
                return None
            if nxt == ord("O"):
                if len(b) < 3:
                    return None
                seq = b[:3].decode("ascii", "ignore")
                del self._buf[:3]
                return {"A": "up", "B": "down", "C": "right", "D": "left", "H": "home", "F": "end"}.get(seq[2], "esc")
            del self._buf[:1]
            return "esc"
        if c == 0x03:
            del self._buf[:1]
            return "ctrl-c"
        if c in (0x0D, 0x0A):
            del self._buf[:1]
            if self._buf[:1] == b"\n" and c == 0x0D:
                del self._buf[:1]
            return "enter"
        if c == 0x09:
            del self._buf[:1]
            return "tab"
        if c == 0x20:
            del self._buf[:1]
            return "space"
        if c in (0x7F, 0x08):
            del self._buf[:1]
            return "backspace"
        if 1 <= c <= 26:
            del self._buf[:1]
            return "ctrl-" + chr(ord("a") + c - 1)
        # UTF-8 character (possibly multi-byte); wait for the full sequence
        if c < 0x80:
            n = 1
        elif c >> 5 == 0b110:
            n = 2
        elif c >> 4 == 0b1110:
            n = 3
        elif c >> 3 == 0b11110:
            n = 4
        else:
            del self._buf[:1]
            return None
        if len(b) < n:
            return None
        try:
            ch = bytes(self._buf[:n]).decode("utf-8")
        except UnicodeDecodeError:
            del self._buf[:1]
            return None
        del self._buf[:n]
        return ch

    def read_key(self, timeout: float = 0.0) -> str | None:
        key = self._parse_key()
        if key is not None:
            return key
        if self.fd < 0:
            return None
        try:
            ready, _, _ = select.select([self.fd], [], [], timeout)
        except (OSError, ValueError):
            return None
        if not ready:
            return None
        try:
            data = os.read(self.fd, 256)
        except OSError:
            return None
        if not data:
            return None
        self._buf.extend(data)
        return self._parse_key()


def fmt_time(seconds: float, hours: bool | None = None, tenths: bool = False) -> str:
    seconds = max(0.0, float(seconds))
    if tenths:
        tenth = int(seconds * 10)
        s = tenth // 10
        return f"{s // 60:02d}:{s % 60:02d}.{tenth % 10}"
    if hours is None:
        hours = seconds >= 3600
    total = int(seconds)
    if hours:
        return f"{total // 3600}:{(total % 3600) // 60:02d}:{total % 60:02d}"
    return f"{total // 60:02d}:{total % 60:02d}"


def progress_bar(frac: float, width: int, filled: str, empty: str, full: str = "█", rest: str = "░") -> str:
    width = max(1, width)
    frac = max(0.0, min(1.0, frac))
    n = int(round(frac * width))
    left = full * n
    right = rest * (width - n)
    out = (paint(left, filled) if n else "") + (paint(right, empty) if n < width else "")
    return out


class Frame:
    """Simple cell composer for ANSI truecolor lines (1-based positions).

    An optional base background plus rectangular background fills let overlays
    paint an opaque glass backdrop even when the terminal itself is translucent.
    """

    def __init__(self, w: int, h: int, bg: str | None = None, row_bg: list[str] | None = None):
        self.w, self.h = w, h
        self.bg = bg
        self.row_bg: list[str] | None = list(row_bg[:h]) if row_bg else None
        self.cell_bg: list[list[str | None]] | None = None
        self.parts: list[list[tuple[int, str]]] = [[] for _ in range(h)]
        self.images: list[tuple[int, str]] = []

    def add_image(self, image_id: int, transmit: str) -> None:
        """Queue a kitty image upload; flush() emits it once before the next frame."""
        self.images.append((image_id, transmit))

    def fill_rect(self, row: int, col: int, w: int, h: int, color: str) -> None:
        """Paint a background colour rectangle behind subsequent text."""
        if w <= 0 or h <= 0:
            return
        if self.cell_bg is None:
            self.cell_bg = [[None] * self.w for _ in range(self.h)]
        r0, r1 = max(1, row), min(self.h, row + h - 1)
        c0, c1 = max(1, col), min(self.w, col + w - 1)
        if c0 > c1 or r0 > r1:
            return
        span = [color] * (c1 - c0 + 1)
        for r in range(r0, r1 + 1):
            self.cell_bg[r - 1][c0 - 1:c1] = span

    def erase_rect(self, row: int, col: int, w: int, h: int) -> None:
        """Remove existing text in a cell rectangle so an opaque overlay can draw over it."""
        if w <= 0 or h <= 0:
            return
        r0, r1 = max(1, row), min(self.h, row + h - 1)
        c0, c1 = max(1, col), min(self.w, col + w - 1)
        if c0 > c1 or r0 > r1:
            return
        for r in range(r0 - 1, r1):
            kept: list[tuple[int, str]] = []
            for start, text in self.parts[r]:
                tlen = vis_len(text)
                if tlen <= 0:
                    continue
                tend = start + tlen - 1
                if tend < c0 or start > c1:
                    kept.append((start, text))
                    continue
                if start < c0:
                    left = slice_ansi(text, 0, c0 - start)
                    if vis_len(left) > 0:
                        kept.append((start, left))
                if tend > c1:
                    off = c1 + 1 - start
                    right = slice_ansi(text, off, tlen)
                    if vis_len(right) > 0:
                        kept.append((c1 + 1, right))
            self.parts[r] = kept

    def put(self, row: int, col: int, text: str, width: int | None = None) -> None:
        if row < 1 or row > self.h or col < 1 or col > self.w or not text:
            return
        maxw = self.w - col + 1
        if width is not None:
            maxw = min(maxw, width)
            text = pad_ansi(text, width)
        if maxw <= 0:
            return
        if vis_len(text) > maxw:
            text = clip_ansi(text, maxw)
        self.parts[row - 1].append((col, text))

    def put_plain(self, row: int, col: int, text: str, color: str | None, width: int | None = None,
                  bold: bool = False, bg_hex: str | None = None) -> None:
        self.put(row, col, paint(text, color, bg_hex, bold), width)

    def fill(self, row: int, col: int, width: int, color: str) -> None:
        if width > 0:
            self.put(row, col, paint(" " * width, None, color), width)

    def _bg_at(self, row: int, col: int) -> str | None:
        if self.cell_bg is not None:
            color = self.cell_bg[row - 1][col - 1]
            if color:
                return color
        if self.row_bg is not None and 1 <= row <= len(self.row_bg):
            return self.row_bg[row - 1]
        return self.bg

    def _bg_gap(self, row: int, start_col: int, length: int) -> str:
        if length <= 0:
            return ""
        if self.bg is None and self.cell_bg is None and self.row_bg is None:
            return " " * length
        out: list[str] = []
        pos = start_col
        end = start_col + length - 1
        while pos <= end:
            color = self._bg_at(row, pos)
            nxt = pos + 1
            while nxt <= end and self._bg_at(row, nxt) == color:
                nxt += 1
            seg = " " * (nxt - pos)
            out.append(bg(color) + seg + RESET if color else seg)
            pos = nxt
        return "".join(out)

    def _compose_bg_row(self, row: int) -> str:
        parts = sorted(self.parts[row], key=lambda x: x[0])
        chunks: list[str] = []
        cur = 1
        r = row + 1
        for col, text in parts:
            if col < cur:
                continue
            if col > cur:
                chunks.append(self._bg_gap(r, cur, col - cur))
            wlen = vis_len(text)
            if wlen <= 0:
                chunks.append(text)
                continue
            color = self._bg_at(r, col)
            if color:
                text = bg(color) + text.replace(RESET, RESET + bg(color)) + RESET
            chunks.append(text)
            cur = col + wlen
        if cur <= self.w:
            chunks.append(self._bg_gap(r, cur, self.w - cur + 1))
        return "".join(chunks)

    def compose(self) -> list[str]:
        if self.bg is not None or self.cell_bg is not None or self.row_bg is not None:
            return [self._compose_bg_row(row) for row in range(self.h)]
        out: list[str] = []
        for row in range(self.h):
            parts = sorted(self.parts[row], key=lambda x: x[0])
            line, cur = "", 1
            for col, text in parts:
                if col > cur:
                    line += " " * (col - cur)
                elif col < cur:
                    continue
                line += text
                cur = col + vis_len(text)
            if cur <= self.w:
                line += " " * (self.w - cur + 1)
            out.append(clip_ansi(line, self.w) if line else " " * self.w)
        return out

    def flush(self, term: "RawTerminal") -> None:
        lines = self.compose()
        prelude = ""
        if self.images:
            sent = getattr(term, "sent_images", None)
            if sent is None:
                sent = set()
                setattr(term, "sent_images", sent)
            for image_id, transmit in self.images:
                if image_id not in sent:
                    prelude += transmit
                    sent.add(image_id)
        term.write(SYNC_ON + prelude + "".join(move(i + 1, 1) + line for i, line in enumerate(lines)) + SYNC_OFF)


# 5x7 block digits used by ryu-saver and the board's countdown mode.
_BIG_DIGITS = {
    "0": [" ### ", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "],
    "1": ["  #  ", " ##  ", "  #  ", "  #  ", "  #  ", "  #  ", " ### "],
    "2": [" ### ", "#   #", "    #", "   # ", "  #  ", " #   ", "#####"],
    "3": ["#####", "   # ", "  #  ", "   # ", "    #", "#   #", " ### "],
    "4": ["   # ", "  ## ", " # # ", "#  # ", "#####", "   # ", "   # "],
    "5": ["#####", "#    ", "#### ", "    #", "    #", "#   #", " ### "],
    "6": [" ### ", "#    ", "#    ", "#### ", "#   #", "#   #", " ### "],
    "7": ["#####", "    #", "   # ", "  #  ", " #   ", " #   ", " #   "],
    "8": [" ### ", "#   #", "#   #", " ### ", "#   #", "#   #", " ### "],
    "9": [" ### ", "#   #", "#   #", " ####", "    #", "    #", " ### "],
    ":": ["     ", "  #  ", "  #  ", "     ", "  #  ", "  #  ", "     "],
    ".": ["     ", "     ", "     ", "     ", "     ", "  ## ", "  ## "],
    "-": ["     ", "     ", "     ", "#####", "     ", "     ", "     "],
    " ": ["     ", "     ", "     ", "     ", "     ", "     ", "     "],
}


def big_text(text: str, scale: int = 1, gap: int = 1, yscale: int = 1) -> list[str]:
    """Return block text; scale widens cells, yscale repeats rows for taller glyphs."""
    scale = max(1, int(scale))
    yscale = max(1, int(yscale))
    gap_s = " " * (scale * gap)
    rows: list[str] = []
    for r in range(7):
        line = ""
        for idx, ch in enumerate(text):
            pat = _BIG_DIGITS.get(ch, _BIG_DIGITS[" "])
            line += (gap_s if idx else "") + "".join(("█" * scale) if c == "#" else (" " * scale) for c in pat[r])
        rows.extend([line] * yscale)
    return rows


_IM_CACHE: str | None = None


def imagemagick() -> str | None:
    global _IM_CACHE
    if _IM_CACHE is None:
        _IM_CACHE = shutil.which("magick") or shutil.which("convert") or ""
    return _IM_CACHE or None


def render_image_ansi(path: str | os.PathLike, width: int, height: int) -> list[str] | None:
    """Render an image as width x height terminal cells using half blocks (truecolor)."""
    im = imagemagick()
    if not im or width < 2 or height < 1:
        return None
    p = Path(path)
    if not p.is_file():
        return None
    target = f"{width}x{height * 2}"
    try:
        res = subprocess.run(
            [im, str(p) + "[0]", "-auto-orient", "-resize", target + "^", "-gravity", "center",
             "-extent", target, "-depth", "8", "txt:-"],
            capture_output=True, text=True, timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if res.returncode != 0:
        return None
    px: list[str] = []
    for line in res.stdout.splitlines():
        if line.startswith("#") or ":" not in line:
            continue
        m = re.search(r"#([0-9A-Fa-f]{6})", line)
        if m:
            px.append(m.group(1).lower())
    if len(px) < width * height * 2:
        return None
    rows: list[str] = []
    for row in range(height):
        parts: list[str] = []
        top_base = (row * 2) * width
        bot_base = (row * 2 + 1) * width
        for col in range(width):
            parts.append(fg(px[top_base + col]) + bg(px[bot_base + col]) + "▀")
        rows.append("".join(parts) + RESET)
    return rows


# --- Kitty graphics protocol: crisp images via Unicode placeholders --------------------

KITTY_PLACEHOLDER = "\U0010EEEE"
# Combining diacritics from kitty's rowcolumn-diacritics.txt; list index = row / column.
KITTY_DIACRITICS = tuple(chr(int(h, 16)) for h in (
    "0305 030D 030E 0310 0312 033D 033E 033F 0346 034A 034B 034C "
    "0350 0351 0352 0357 035B 0363 0364 0365 0366 0367 0368 0369 "
    "036A 036B 036C 036D 036E 036F 0483 0484 0485 0486 0487 0592 "
    "0593 0594 0595 0597 0598 0599 059C 059D 059E 059F 05A0 05A1 "
    "05A8 05A9 05AB 05AC 05AF 05C4 0610 0611 0612 0613 0614 0615 "
    "0616 0617 0657 0658 0659 065A 065B 065D 065E 06D6 06D7 06D8 "
    "06D9 06DA 06DB 06DC 06DF 06E0 06E1 06E2 06E4 06E7 06E8 06EB "
    "06EC 0730 0732 0733 0735 0736 073A 073D 073F 0740 0741 0743 "
    "0745 0747 0749 074A 07EB 07EC 07ED 07EE 07EF 07F0 07F1 07F3 "
    "0816 0817 0818 0819 081B 081C 081D 081E 081F 0820 0821 0822 "
    "0823 0825 0826 0827 0829 082A 082B 082C 082D 0951 0953 0954 "
    "0F82 0F83 0F86 0F87 135D 135E 135F 17DD 193A 1A17 1A75 1A76 "
    "1A77 1A78 1A79 1A7A 1A7B 1A7C 1B6B 1B6D 1B6E 1B6F 1B70 1B71 "
    "1B72 1B73 1CD0 1CD1 1CD2 1CDA 1CDB 1CE0 1DC0 1DC1 1DC3 1DC4 "
    "1DC5 1DC6 1DC7 1DC8 1DC9 1DCB 1DCC 1DD1 1DD2 1DD3 1DD4 1DD5 "
    "1DD6 1DD7 1DD8 1DD9 1DDA 1DDB 1DDC 1DDD 1DDE 1DDF 1DE0 1DE1 "
    "1DE2 1DE3 1DE4 1DE5 1DE6 1DFE 20D0 20D1 20D4 20D5 20D6 20D7 "
    "20DB 20DC 20E1 20E7 20E9 20F0 2CEF 2CF0 2CF1 2DE0 2DE1 2DE2 "
    "2DE3 2DE4 2DE5 2DE6 2DE7 2DE8 2DE9 2DEA 2DEB 2DEC 2DED 2DEE "
    "2DEF 2DF0 2DF1 2DF2 2DF3 2DF4 2DF5 2DF6 2DF7 2DF8 2DF9 2DFA "
    "2DFB 2DFC 2DFD 2DFE 2DFF A66F A67C A67D A6F0 A6F1 A8E0 A8E1 "
    "A8E2 A8E3 A8E4 A8E5 A8E6 A8E7 A8E8 A8E9 A8EA A8EB A8EC A8ED "
    "A8EE A8EF A8F0 A8F1 AAB0 AAB2 AAB3 AAB7 AAB8 AABE AABF AAC1 "
    "FE20 FE21 FE22 FE23 FE24 FE25 FE26 10A0F 10A38 1D185 1D186 1D187 "
    "1D188 1D189 1D1AA 1D1AB 1D1AC 1D1AD 1D242 1D243 1D244 "
).split())
KITTY_CELL_PX_W = 20
KITTY_CELL_PX_H = 40
_KITTY_IDS: dict[tuple[str, int, int, int], int] = {}
_KITTY_NEXT_ID = 1
_KITTY_LOCK = threading.Lock()


def kitty_graphics_enabled() -> bool:
    """True when the terminal speaks kitty graphics with Unicode placeholders."""
    mode = os.environ.get("RYU_GRAPHICS", "").strip().lower()
    if mode in ("1", "kitty", "on", "true", "yes"):
        return True
    if mode in ("0", "off", "none", "false", "no", "half-block", "halfblocks"):
        return False
    if os.environ.get("KITTY_WINDOW_ID") or os.environ.get("KITTY_PID"):
        return True
    return os.environ.get("TERM", "").startswith("xterm-kitty")


def kitty_image_id(key: tuple) -> int:
    global _KITTY_NEXT_ID
    with _KITTY_LOCK:
        found = _KITTY_IDS.get(key)
        if found is None:
            found = _KITTY_NEXT_ID
            _KITTY_NEXT_ID += 1
            if _KITTY_NEXT_ID > 0xFFFFFF:
                _KITTY_NEXT_ID = 1
            _KITTY_IDS[key] = found
        return found


def render_image_png(path: str | os.PathLike, cols: int, rows: int) -> bytes | None:
    """Render an image as a PNG matching a cols x rows terminal-cell rectangle."""
    im = imagemagick()
    if not im or cols < 1 or rows < 1:
        return None
    p = Path(path)
    if not p.is_file():
        return None
    target = f"{cols * KITTY_CELL_PX_W}x{rows * KITTY_CELL_PX_H}"
    try:
        res = subprocess.run(
            [im, str(p) + "[0]", "-auto-orient", "-resize", target + "^", "-gravity", "center",
             "-extent", target, "-strip", "png:-"],
            capture_output=True, timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if res.returncode != 0 or not res.stdout.startswith(b"\x89PNG\r\n\x1a\n"):
        return None
    return res.stdout


def kitty_transmit_escape(image_id: int, png: bytes, cols: int, rows: int) -> str:
    """Transmit a PNG and register its virtual placement for Unicode placeholders."""
    payload = base64.b64encode(png).decode("ascii")
    chunks = [payload[i:i + 4096] for i in range(0, len(payload), 4096)] or [""]
    out: list[str] = []
    for idx, chunk in enumerate(chunks):
        more = 1 if idx < len(chunks) - 1 else 0
        if idx == 0:
            keys = f"a=T,f=100,U=1,i={image_id},c={cols},r={rows},q=2,m={more}"
        else:
            keys = f"m={more}"
        out.append(f"{ESC}_G{keys};{chunk}{ESC}\\")
    return "".join(out)


def kitty_placeholder_rows(image_id: int, cols: int, rows: int) -> list[str]:
    """Rows of U+10EEEE placeholder cells with row/column diacritics and truecolor id."""
    if cols < 1 or rows < 1 or cols > len(KITTY_DIACRITICS) or rows > len(KITTY_DIACRITICS):
        return []
    image_id &= 0xFFFFFF
    fg_seq = f"{ESC}[38;2;{(image_id >> 16) & 0xFF};{(image_id >> 8) & 0xFF};{image_id & 0xFF}m"
    out: list[str] = []
    for r in range(rows):
        row_d = KITTY_DIACRITICS[r]
        cells = "".join(KITTY_PLACEHOLDER + row_d + KITTY_DIACRITICS[c] for c in range(cols))
        out.append(fg_seq + cells + RESET)
    return out


def kitty_image_entry(path: str | os.PathLike, cols: int, rows: int) -> tuple[int, str] | None:
    """Return (image_id, transmit escape) for a source image at cols x rows, or None."""
    p = Path(path)
    try:
        st = p.stat()
    except OSError:
        return None
    key = (str(p), st.st_mtime_ns, cols, rows)
    image_id = kitty_image_id(key)
    png = render_image_png(p, cols, rows)
    if png is None:
        return None
    return image_id, kitty_transmit_escape(image_id, png, cols, rows)


def kitty_delete_escape(image_ids) -> str:
    """Free kitty image data for the given IDs (used when leaving an overlay)."""
    return "".join(f"{ESC}_Ga=d,d=I,i={int(i)},q=2{ESC}\\" for i in sorted(set(image_ids)))


def draw_art_tile(f: Frame, pal: dict, row: int, col: int, art_w: int, art_h: int,
                  src: str | os.PathLike | None, cache: dict) -> None:
    """Draw album art with kitty placeholders (crisp) or half-blocks, plus a fallback tile."""
    if art_w <= 0 or art_h <= 0:
        return
    lines = None
    entry = None
    if src:
        try:
            st = Path(src).stat()
            key = (str(src), st.st_mtime_ns, art_w, art_h)
        except OSError:
            key = None
        if key is not None:
            if cache.get("key") == key:
                lines = cache.get("lines")
                entry = cache.get("kitty")
            else:
                entry = None
                lines = None
                if kitty_graphics_enabled():
                    entry = kitty_image_entry(src, art_w, art_h)
                if entry is None:
                    lines = render_image_ansi(src, art_w, art_h)
                cache.clear()
                cache.update({"key": key, "lines": lines, "kitty": entry})
    if entry:
        image_id, transmit = entry
        f.add_image(image_id, transmit)
        for i, line in enumerate(kitty_placeholder_rows(image_id, art_w, art_h)[:art_h]):
            f.put(row + i, col, line, art_w)
        return
    if lines:
        for i, line in enumerate(lines[:art_h]):
            f.put(row + i, col, line, art_w)
        return
    note_row = row + art_h // 2
    for i in range(art_h):
        color = mix_hex(pal["surface"], pal["overlay"], i / max(1, art_h - 1))
        if row + i == note_row:
            left = max(0, (art_w - 2) // 2)
            right = max(0, art_w - left - 2)
            txt = (" " * left + "♪" + " " * right)[:art_w]
            f.put(row + i, col, paint(txt, pal["accent"], color, bold=True), art_w)
        else:
            f.put(row + i, col, paint(" " * art_w, None, color), art_w)


def resolve_art(url: str, cache_dir: str | os.PathLike, timeout: int = 5) -> Path | None:
    """Turn an MPRIS artUrl / path into a local file, caching remote images."""
    if not url:
        return None
    cache = Path(cache_dir)
    url = url.strip()
    if url.startswith("file://"):
        p = Path(unquote(urlparse(url).path))
        return p if p.is_file() else None
    if url.startswith("http://") or url.startswith("https://"):
        cache.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha1(url.encode("utf-8", "ignore")).hexdigest()[:16]
        dest = cache / f"art-{digest}"
        if dest.is_file() and dest.stat().st_size > 0:
            return dest
        tmp = cache / f"art-{digest}.{os.getpid()}.tmp"
        try:
            subprocess.run(
                ["curl", "-fsSL", "--max-time", str(timeout), "-o", str(tmp), url],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout + 2,
            )
            if tmp.is_file() and tmp.stat().st_size > 0:
                tmp.replace(dest)
                return dest
        except (OSError, subprocess.TimeoutExpired):
            pass
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        return None
    p = Path(url)
    return p if p.is_file() else None


def current_wallpaper() -> Path | None:
    cur = Path.home() / ".cache" / "ryu-wall" / "current"
    try:
        p = Path(cur.read_text(encoding="utf-8").strip())
        if p.is_file():
            return p
    except OSError:
        pass
    for d in (Path.home() / "Pictures" / "Wallpapers", REPO / "wallpapers"):
        if d.is_dir():
            for p in sorted(d.iterdir()):
                if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                    return p
    return None


def player_metadata() -> dict | None:
    """Read the active MPRIS player through playerctl (None when nothing is loaded)."""
    if not shutil.which("playerctl"):
        return None
    sep = "\x1f"
    fields = ["{{status}}", "{{title}}", "{{artist}}", "{{album}}", "{{position}}",
              "{{mpris:length}}", "{{mpris:artUrl}}", "{{xesam:url}}", "{{playerName}}", "{{mpris:trackid}}"]
    try:
        res = subprocess.run(
            ["playerctl", "metadata", "--format", sep.join(fields)],
            capture_output=True, text=True, timeout=1.5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    line = (res.stdout or "").splitlines()
    if res.returncode != 0 or not line:
        return None
    parts = (line[0] + sep * 10).split(sep)[:10]
    status, title, artist, album, pos, length, art, url, player, trackid = [
        re.sub(r"[\r\n\t]+", " ", p).strip() for p in parts
    ]
    if status not in ("Playing", "Paused", "Stopped"):
        return None
    if status == "Stopped":
        return None

    def digits(s: str) -> int:
        d = re.sub(r"[^0-9]", "", s or "")
        try:
            return int(d) if d else 0
        except ValueError:
            return 0

    return {
        "status": status, "title": title, "artist": artist, "album": album,
        "position": digits(pos) / 1_000_000.0, "length": digits(length) / 1_000_000.0,
        "art_url": art, "url": url, "player": player, "trackid": trackid,
    }


def player_action(*args: str) -> None:
    if not shutil.which("playerctl"):
        return
    try:
        subprocess.run(["playerctl", *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
    except (OSError, subprocess.TimeoutExpired):
        pass


class CavaProcess:
    """Runs cava in raw ascii mode and exposes normalised 0..1 bars from a thread."""

    def __init__(self, bars: int = 48, framerate: int = 30, scale: float = 1000.0, sensitivity: int = 100):
        self.bars = max(4, int(bars))
        self.framerate = max(10, int(framerate))
        self.scale = float(scale)
        self.sensitivity = int(sensitivity)
        self.values = [0.0] * self.bars
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._proc: subprocess.Popen | None = None
        self._thread: threading.Thread | None = None
        self._conf: Path | None = None

    def start(self) -> None:
        cava = shutil.which("cava")
        if not cava:
            return
        conf = Path(tempfile.gettempdir()) / f"ryu-cava-{os.getpid()}-{id(self) & 0xffff:x}.conf"
        conf.write_text(
            "[general]\n"
            f"bars = {self.bars}\n"
            f"framerate = {self.framerate}\n"
            "autosens = 1\n"
            f"sensitivity = {self.sensitivity}\n"
            "lower_cutoff_freq = 40\n"
            "higher_cutoff_freq = 14000\n\n"
            "[output]\n"
            "method = raw\n"
            "raw_output = true\n"
            "data_format = ascii\n"
            "channels = mono\n",
            encoding="utf-8",
        )
        self._conf = conf
        try:
            self._proc = subprocess.Popen(
                [cava, "-p", str(conf)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, bufsize=1,
            )
        except OSError:
            self._proc = None
            return
        self._thread = threading.Thread(target=self._reader, daemon=True)
        self._thread.start()

    def _reader(self) -> None:
        proc = self._proc
        if not proc or not proc.stdout:
            return
        try:
            for line in proc.stdout:
                if self._stop.is_set():
                    break
                vals: list[float] = []
                for tok in line.strip().split(";"):
                    tok = tok.strip()
                    if not tok:
                        continue
                    try:
                        v = float(tok) / self.scale
                    except ValueError:
                        v = 0.0
                    vals.append(0.0 if v < 0.01 else max(0.0, min(1.0, v)))
                    if len(vals) >= self.bars:
                        break
                if vals:
                    if len(vals) < self.bars:
                        vals += [0.0] * (self.bars - len(vals))
                    with self._lock:
                        self.values = vals[: self.bars]
        except (OSError, ValueError):
            pass

    def get(self) -> list[float]:
        with self._lock:
            return list(self.values)

    def stop(self) -> None:
        self._stop.set()
        proc = self._proc
        if proc and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=0.5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        if self._conf:
            try:
                self._conf.unlink(missing_ok=True)
            except OSError:
                pass
        self._proc = None


def spawn_bg(target, *args, **kwargs) -> threading.Thread:
    t = threading.Thread(target=target, args=args, kwargs=kwargs, daemon=True)
    t.start()
    return t


def run_bg(cmd: list[str], timeout: float = 5.0) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
