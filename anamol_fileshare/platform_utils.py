"""OS-aware folders, browser opening, Termux extras, safe filenames and history."""

import os
import platform
import re
import shutil
import subprocess
import sys
import time

DEFAULT_WATERMARK = "Powered by Anamol"
_WIN_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
                 *(f"LPT{i}" for i in range(1, 10))}


def is_termux():
    return "com.termux" in os.environ.get("PREFIX", "") or os.path.isdir("/data/data/com.termux")


def is_windows():
    return os.name == "nt" or platform.system() == "Windows"


def is_macos():
    return platform.system() == "Darwin"


def os_label():
    if is_termux():
        return "Android (Termux)"
    if is_windows():
        return "Windows"
    if is_macos():
        return "macOS"
    return platform.system() or "Linux"


def _xdg_download():
    conf = os.path.expanduser("~/.config/user-dirs.dirs")
    try:
        with open(conf, encoding="utf-8") as f:
            for line in f:
                if line.startswith("XDG_DOWNLOAD_DIR="):
                    v = line.split("=", 1)[1].strip().strip('"')
                    return os.path.expandvars(v.replace("$HOME", os.path.expanduser("~")))
    except OSError:
        pass
    return None


def download_home():
    custom = os.environ.get("FILESHARE_DOWNLOAD_DIR")
    if custom:
        return os.path.abspath(os.path.expanduser(custom))
    if is_termux():
        shared = os.path.expanduser("~/storage/downloads")
        return shared if os.path.isdir(shared) else os.path.expanduser("~/storage/shared/Download")
    if is_windows():
        return os.path.join(os.path.expanduser("~"), "Downloads")
    return _xdg_download() or os.path.expanduser("~/Downloads")


def receive_dir(custom=None):
    return os.path.abspath(os.path.expanduser(custom)) if custom else os.path.join(download_home(), "FileShareReceive")


def app_home():
    return os.path.join(os.path.expanduser("~"), ".fileshare")


def staging_dir():
    return os.path.join(app_home(), "staging")


def ensure_termux_storage():
    """Termux: ask for storage permission only when needed (no blind sleep)."""
    if not is_termux():
        return
    if os.access("/sdcard/Download", os.W_OK) or os.access(os.path.expanduser("~/storage/downloads"), os.W_OK):
        return
    try:
        subprocess.run(["termux-setup-storage"], check=False, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        pass


def wake_lock():
    if is_termux() and shutil.which("termux-wake-lock"):
        subprocess.run(["termux-wake-lock"], capture_output=True, check=False)


def wake_unlock():
    if is_termux() and shutil.which("termux-wake-unlock"):
        subprocess.run(["termux-wake-unlock"], capture_output=True, check=False)


def media_scan(path):
    """Gallery / Music app refresh. Termux: termux-media-scan / am broadcast."""
    if not is_termux():
        return

    def work():
        for cmd in (["termux-media-scan", path],
                    ["am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE",
                     "-d", "file://" + path]):
            try:
                subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=20, check=False)
                return
            except (OSError, subprocess.TimeoutExpired):
                continue

    import threading
    threading.Thread(target=work, daemon=True).start()


def open_url(url):
    """Open a local URL in the default browser on any OS."""
    if is_termux() and shutil.which("termux-open-url"):
        try:
            subprocess.Popen(["termux-open-url", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError:
            pass
    try:
        import webbrowser
        return bool(webbrowser.open(url, new=2))
    except Exception:
        pass
    if is_windows():
        try:
            os.startfile(url)  # noqa: S606
            return True
        except OSError:
            pass
    for cmd in (["xdg-open", url], ["open", url]):
        if shutil.which(cmd[0]):
            try:
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True
            except OSError:
                pass
    return False


def safe_name(raw):
    """Sanitize an untrusted upload filename (traversal, NUL, Windows reserved)."""
    name = os.path.basename(str(raw or "file").replace("\\", "/"))
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip(" .")
    if name in ("", ".", ".."):
        name = "file"
    if is_windows():
        stem, ext = os.path.splitext(name)
        if stem.upper() in _WIN_RESERVED:
            name = "_" + name
    return name[:180]


def unique_path(folder, name):
    name = safe_name(name)
    p = os.path.join(folder, name)
    base, ext = os.path.splitext(p)
    k = 1
    while os.path.exists(p):
        p = f"{base}_{k}{ext}"
        k += 1
    return p


def log_transfer(direction, name, size, peer, note=""):
    try:
        os.makedirs(app_home(), exist_ok=True)
        with open(os.path.join(app_home(), "history.txt"), "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} | {direction:8} | "
                    f"{size:>14} | {peer:<15} | {safe_name(name)} {note}\n")
    except OSError:
        pass
