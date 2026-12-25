#!/usr/bin/env python3
"""Universal installer — run `python3 bootstrap.py` on ANY OS with Python 3.9+.

Safe by design: no rm -rf of user/system paths, no hardcoded Termux paths,
no blind package-manager updates.
"""

import argparse
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))


def say(msg):
    print(msg, flush=True)


def run(cmd, check=False):
    say(f"\n$ {' '.join(cmd)}")
    try:
        return subprocess.call(cmd)
    except OSError as e:
        say(f"  ! {e}")
        return 127 if check else 1


def pip_prefix():
    if "com.termux" in os.environ.get("PREFIX", ""):
        return []
    if sys.prefix != sys.base_prefix:
        return []
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        return []
    return ["--user"]


def scripts_dir():
    if "com.termux" in os.environ.get("PREFIX", ""):
        return os.path.join(os.environ["PREFIX"], "bin")
    if os.name == "nt":
        ver = f"Python{sys.version_info.major}{sys.version_info.minor}"
        return os.path.join(os.path.expanduser("~"), "AppData", "Roaming", "Python", ver, "Scripts")
    return os.path.join(os.path.expanduser("~"), ".local", "bin")


def add_to_path(folder):
    if not folder or folder in os.environ.get("PATH", "").split(os.pathsep):
        return False
    if os.name == "nt":
        ps = (
            "$p=[Environment]::GetEnvironmentVariable('Path','User');"
            f"if($p -notlike '*{folder}*'){{"
            f"[Environment]::SetEnvironmentVariable('Path',($p + ';{folder}').Trim(';'),'User')}}"
        )
        if run(["powershell", "-NoProfile", "-Command", ps]) == 0:
            say(f"  Added to PATH: {folder} (open a new terminal)")
            return True
        say(f"  Add to PATH manually: {folder}")
        return False

    rc = os.path.join(os.path.expanduser("~"), ".profile")
    line = 'export PATH="$HOME/.local/bin:$PATH"'
    try:
        existing = open(rc, encoding="utf-8").read() if os.path.isfile(rc) else ""
        if line not in existing:
            with open(rc, "a", encoding="utf-8") as f:
                f.write("\n# anamol-fast-fileshare\n" + line + "\n")
            say(f"  Added to {rc} (run `source ~/.profile` or open a new terminal)")
            return True
    except OSError as e:
        say(f"  Could not update PATH: {e}")
    return False


def check_pip():
    if run([sys.executable, "-m", "pip", "--version"], check=True) == 0:
        return True
    say("\n[!] pip not found — trying `python -m ensurepip --upgrade`...")
    if run([sys.executable, "-m", "ensurepip", "--upgrade"]) == 0:
        return run([sys.executable, "-m", "pip", "--version"], check=True) == 0
    say("[X] pip unavailable. Install python3-pip for your OS and re-run.")
    return False


def install():
    say("=" * 64)
    say(" ANAMOL FAST FILE SHARE — Universal Installer v2.0.0")
    say("=" * 64)
    say(f"Python : {sys.version.split()[0]}")
    say(f"Source : {ROOT}")
    if "com.termux" in os.environ.get("PREFIX", ""):
        say("Mode   : Termux (Android)")

    if sys.version_info < (3, 9):
        say("[X] Python 3.9+ required: https://www.python.org/downloads/")
        return 1
    if not check_pip():
        return 1

    code = run([sys.executable, "-m", "pip", "install", "--upgrade", *pip_prefix(), ROOT], check=True)
    if code != 0:
        say("[X] Installation failed — see the error above.")
        return code

    # Optional terminal QR renderer (best-effort; link is always printed)
    if shutil.which("qrencode") is None:
        try:
            import qrcode  # noqa: F401
        except ImportError:
            run([sys.executable, "-m", "pip", "install", *pip_prefix(), "qrcode>=7.0"])

    folder = scripts_dir()
    os.makedirs(folder, exist_ok=True)
    if shutil.which("fileshare") is None:
        add_to_path(folder)
        if folder not in os.environ.get("PATH", "").split(os.pathsep):
            os.environ["PATH"] = folder + os.pathsep + os.environ.get("PATH", "")

    exe = shutil.which("fileshare") or os.path.join(folder, "fileshare.exe" if os.name == "nt" else "fileshare")
    say("\n" + "=" * 64)
    say("[+] INSTALL COMPLETE")
    say(f"Commands : {exe}  (aliases: fs, anamol-share)")
    say("  Start  : fileshare       (1 = Send, 2 = Receive)")
    say("  Help   : fileshare --help")
    say("  Status : fileshare --about")
    say("=" * 64)
    subprocess.call([sys.executable, "-m", "anamol_fileshare", "--version"])
    return 0


def uninstall():
    code = run([sys.executable, "-m", "pip", "uninstall", "-y", "anamol-fast-fileshare"])
    say("[+] Uninstalled." if code == 0 else "[X] Uninstall failed.")
    return code


def main():
    global add_to_path
    p = argparse.ArgumentParser(description="ANAMOL FAST FILE SHARE universal installer")
    p.add_argument("--uninstall", action="store_true")
    p.add_argument("--no-path", action="store_true")
    a = p.parse_args()
    if a.uninstall:
        return uninstall()
    if a.no_path:
        add_to_path = lambda folder: False
    return install()


if __name__ == "__main__":
    sys.exit(main())
