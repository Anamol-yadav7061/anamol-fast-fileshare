"""Cross-platform console colors, speed meter formatting and file-category icons."""

import os
import shutil
import sys

R = B = GR = CY = YE = RE = MA = DIM = ""
SPIN = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
UNICODE = True

ICONS = (
    ("🎬", (".mp4", ".mkv", ".avi", ".mov", ".webm", ".3gp", ".flv", ".wmv", ".m4v", ".ts")),
    ("📷", (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".heic", ".heif", ".tif", ".tiff", ".svg")),
    ("🎵", (".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg", ".opus", ".aiff")),
    ("📕", (".pdf", ".epub", ".mobi")),
    ("📝", (".doc", ".docx", ".txt", ".odt", ".rtf", ".md")),
    ("📊", (".xls", ".xlsx", ".csv", ".ppt", ".pptx", ".ods", ".odp")),
    ("📦", (".zip", ".rar", ".7z", ".tar", ".gz", ".xz", ".bz2")),
    ("📱", (".apk", ".xapk", ".apks", ".ipa")),
    ("💻", (".py", ".sh", ".bat", ".ps1", ".js", ".ts", ".html", ".css", ".json",
           ".c", ".cpp", ".java", ".go", ".rs", ".php", ".sql", ".yaml", ".yml")),
)

_ASCII_ICONS = ("[V]", "[I]", "[A]", "[P]", "[T]", "[S]", "[Z]", "[M]", "[C]")
_ICON_MAP = {}


def init_console():
    global R, B, GR, CY, YE, RE, MA, DIM, SPIN, UNICODE
    plain = bool(os.environ.get("NO_COLOR")) or os.environ.get("TERM") == "dumb"

    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.windll.kernel32
            h = k.GetStdHandle(-11)
            mode = ctypes.c_uint32()
            if k.GetConsoleMode(h, ctypes.byref(mode)):
                k.SetConsoleMode(h, mode.value | 0x0004)
        except Exception:
            plain = True

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    enc = (getattr(sys.stdout, "encoding", None) or "utf-8").lower()
    if "utf" not in enc and "65001" not in enc:
        UNICODE = False
        plain = True
    if not sys.stdout.isatty() and os.environ.get("FORCE_COLOR") != "1":
        plain = True

    if plain:
        R = B = GR = CY = YE = RE = MA = DIM = ""
        SPIN = "|/-\\"
    else:
        R, B, GR, CY = "\033[0m", "\033[1m", "\033[92m", "\033[96m"
        YE, RE, MA, DIM = "\033[93m", "\033[91m", "\033[95m", "\033[90m"
        if not UNICODE:
            SPIN = "|/-\\"
    if not UNICODE:
        for n, (emoji, _) in enumerate(ICONS):
            _ICON_MAP[emoji] = _ASCII_ICONS[n]
        _ICON_MAP["📄"] = "[F]"


def icon(name):
    ext = os.path.splitext(name)[1].lower()
    for e, exts in ICONS:
        if ext in exts:
            return _ICON_MAP.get(e, e)
    return _ICON_MAP.get("📄", "📄")


def sym(emoji, ascii_text):
    return emoji if UNICODE else ascii_text


def human(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{int(n)} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} TB"


def speed_icon(sp):
    if not UNICODE:
        return "<" if sp < 2 else ">" if sp < 10 else ">>" if sp < 30 else ">>>"
    return "🐢" if sp < 2 else "🚗" if sp < 10 else "🚀" if sp < 30 else "⚡"


def say(msg, spin=False):
    """Print a clean line, clearing any live speed line first."""
    if sys.stdout.isatty() or os.environ.get("FORCE_COLOR") == "1":
        sys.stdout.write("\r\033[K")
    print(msg, flush=True)
