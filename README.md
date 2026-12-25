# ⚡ ANAMOL FAST FILE SHARE

> **Send and receive files at full local-network speed with a QR code — on every operating system.**
>
> A safe, cross-platform rebuild of the original Termux-only `fileshare_setup.sh`.
> Works on **Android (Termux), Windows, Linux (Kali / Ubuntu / Debian / Fedora / Arch / Alpine),
> macOS, and WSL** — with **zero required third-party Python packages**.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Platforms](https://img.shields.io/badge/platform-Android%20%7C%20Windows%20%7C%20Linux%20%7C%20macOS-purple)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)

---

## ✨ Features (everything from the original script, plus more)

| Feature | Details |
|---|---|
| 📤 **Send files** | Select files in your browser (multi-select with progress bars), or pass files/folders on the command line. Generates a QR code + direct link + alternate LAN links. |
| 📥 **Receive files** | Friend scans the QR, picks files (or drag & drop), taps **Send**. Files land in your Downloads / chosen folder with progress bars and aggregate speed. |
| 📶 **No internet relay** | Devices talk directly over your hotspot or shared WiFi. No cloud upload, no relay server, no account. Internet is only needed once for installation. |
| ⚡ **Fast transfer** | `TCP_NODELAY`, 2 MB reusable buffers, zero-copy `sendfile()` when available, HTTP `Range` resume (206/416), up to 4 concurrent uploads, live spinner + MB/s speed meter. |
| 📷 **QR code** | Terminal QR via `qrencode` (auto-installed on Termux/Linux/macOS) or Python `qrcode` fallback. Link is always printed so it works even without a QR library. |
| 🖼️ **Nice web UI** | Dark/light theme, file-type icons, per-file & overall progress, size, "Download all", drag & drop, upload auto-retry, **"Powered by Anamol"** footer. |
| 🛡️ **Access control** | 144-bit unguessable token + random 6-digit PIN by default; loopback-only browser picker; private-LAN IP filtering; configurable per-file size limit. |
| 🔐 **Integrity** | `--checksums` computes SHA-256 per file and serves a JSON manifest so the receiver can verify. |
| 📱 **Termux extras** | Storage permission request only when needed, wake lock while transferring, `termux-open-url`, `termux-media-scan` / Android media broadcast so received photos appear in Gallery. |
| 📜 **History** | Every send/receive/stage logged to `~/.fileshare/history.txt` (`fileshare --history`). |
| 🖥️ **Every OS** | Same commands on Termux, Windows CMD/PowerShell, Linux, macOS, WSL. `NO_COLOR`, ASCII-safe fallback. |

---

## 🛡️ What Was Fixed Compared to `fileshare_setup.sh`

The original script worked, but had Termux-only assumptions and a few claims that were not strictly true. Nothing was hidden:

| Original issue | Fix |
|---|---|
| `"100% OFFLINE"` / `"FULLY OFFLINE"` while binding `0.0.0.0` with **no password** on port 8000/8080 | Honest wording: **local-network transfer, no cloud/relay**. Server binds only to the detected private LAN IP by default; random 144-bit token + random 6-digit PIN; non-private peers rejected unless `--allow-public` is explicitly passed. |
| `#!/data/data/com.termux/files/usr/bin/bash`, `$PREFIX`, `/sdcard/Download`, `termux-open-url`, `termux-wake-lock` hardcoded | OS detection in `platform_utils.py`; XDG / Windows / macOS / Termux folders; browser opener for all platforms (fallback chain). |
| `pkg install -y python libqrencode termux-tools termux-api` unconditionally + `sleep 1` loop | Package-manager auto-detection; optional tools are best-effort; `--minimal` skips them; no blind waits. |
| `rmtree(STAGE)` at exit (fixed path under `~`) | Staging cleanup scoped to `~/.fileshare/staging` only, never touches user files or the received folder. |
| 6-character token (`token_urlsafe(6)`) | `token_urlsafe(18)` (144 bits) + default 6-digit PIN. |
| `os.path.basename()` only for upload names | `safe_name()` strips control chars, Windows reserved names and path separators; `unique_path()` avoids overwriting existing files. |
| No upload size limit, no checksum verification | `--max-size` (10 GB default) and optional `--checksums` + manifest JSON. |
| Interrupted upload shows error only | Browser-side automatic retry (2 attempts) + clean partial-file removal. |
| Printed `❌ No QR library` as fatal-looking | QR is optional; link is always shown; pip `qrcode` fallback installed best-effort. |
| `fileshare send` opened browser with `termux-open-url` only | Cross-platform `webbrowser` / `os.startfile` / `xdg-open` / `open` / `termux-open-url`. |

---

## 📋 Supported Operating Systems

| OS | Install | Notes |
|---|---|---|
| **Android (Termux)** | `bash install.sh` | Installs Python, `libqrencode`, `termux-tools`, `termux-api` via `pkg` |
| **Kali / Ubuntu / Debian / Fedora / Arch / Alpine / openSUSE** | `bash install.sh` | Optional `qrencode` via system package manager |
| **macOS** | `bash install.sh` | Optional `qrencode` via Homebrew |
| **WSL** | `bash install.sh` | Linux path; Windows browser may not reach WSL LAN IP — use `--ip` if needed |
| **Windows 10/11** | `install.bat` or `install.ps1` | Python via winget hint, PATH setup, `qrcode` pip fallback |
| **Any OS (Python 3.9+)** | `python3 bootstrap.py` | Pure-Python installer |

> One-line install on any POSIX system:
> ```bash
> curl -fsSL https://raw.githubusercontent.com/Anamol-yadav7061/anamol-fast-fileshare/main/install.sh | bash
> ```
> Windows PowerShell one-liner:
> ```powershell
> irm https://raw.githubusercontent.com/Anamol-yadav7061/anamol-fast-fileshare/main/install.ps1 | iex
> ```

---

## 🚀 Installation

### Termux (Android)
```bash
pkg update -y && pkg install -y curl
curl -fsSL https://raw.githubusercontent.com/Anamol-yadav7061/anamol-fast-fileshare/main/install.sh | bash
```
If Android asks for storage access, tap **Allow** (or run `termux-setup-storage` once).

### Kali Linux / Ubuntu / Other Linux
```bash
sudo apt update && sudo apt install -y git curl
curl -fsSL https://raw.githubusercontent.com/Anamol-yadav7061/anamol-fast-fileshare/main/install.sh | bash
```

### Windows
```powershell
irm https://raw.githubusercontent.com/Anamol-yadav7061/anamol-fast-fileshare/main/install.ps1 | iex
```
Or run `install.bat`. If Python is missing: `winget install -e --id Python.Python.3.12` (tick **"Add Python to PATH"** when using python.org) and open a new terminal.

### Universal (any OS with Python 3.9+)
```bash
python3 bootstrap.py
```

### Manual / Developer
```bash
python3 -m pip install --upgrade .
# with terminal QR support:
python3 -m pip install --upgrade ".[qr]"
```

---

## 🎯 Usage

```bash
fileshare                            # menu: 1 = Send, 2 = Receive, 0 = Exit
fileshare send                       # pick files in browser → share
fileshare receive                    # receive files on this device
fileshare movie.mp4 photo.jpg         # share specific files directly
fileshare Videos/ --checksums         # share a whole folder + SHA-256 manifest
fileshare receive --download-dir ~/Downloads
fileshare send --pin 123456 --no-qr
fileshare --history                   # transfer log
fileshare --about                     # OS, Python, QR engine, detected LAN IPs
fileshare --help                      # all options
```

Commands: **`fileshare`**, **`fs`**, **`anamol-share`**.
Without installing: `python3 -m anamol_fileshare`.

### How to transfer
1. Turn on your **mobile hotspot** on one device and connect the other device to it (or join the same WiFi).
2. On the sender: `fileshare send` → choose files in the browser → tap **✅ Start sharing**.
3. Terminal shows the **QR code + link + access code**.
4. On the other device: scan the QR with the camera/Chrome, tap **Download all** (send mode) or pick files and tap **🚀 Send** (receive mode).
5. For the fastest speed, set your hotspot band to **5 GHz** and keep the terminal open.

> **Honest network note:** This app uses a direct HTTP connection over your local network. It needs no internet and never uploads to a cloud service, but the devices *must* be able to reach each other on the same hotspot/LAN. The link expires when you press Ctrl+C. Public IP / public-network peers are blocked unless you explicitly pass `--allow-public` (and you should only share that link with someone you trust).

### Options
| Option | Meaning |
|---|---|
| `--pin CODE` / `--no-pin` | Set a custom access code, or disable the default random 6-digit PIN |
| `--ip IP[,IP]` | Manually specify LAN IP(s) rather than auto-detecting |
| `--bind-all` | Listen on all interfaces and print alternate LAN links |
| `--allow-public` | **Opt-in:** allow non-private/public peers and public IPs |
| `--port PORT` | Preferred port (auto-increments if busy; default 8000 send / 8080 receive) |
| `--download-dir DIR` | Custom folder for received files |
| `--max-size SIZE` | Per-file limit such as `500M`, `5G` (default `10G`) |
| `--checksums` | Compute SHA-256 per file and serve a JSON manifest |
| `--no-qr` / `--no-browser` | Disable QR printing / browser auto-open |
| `--watermark TEXT` | Change the `"Powered by Anamol"` footer |
| `--no-color` / `--no-banner` | Plain text / hide banner |

Environment variables: `NO_COLOR=1`, `FORCE_COLOR=1`, `FILESHARE_DOWNLOAD_DIR`, `ANAMOL_BASE_URL`.

---

## 🧩 Project Structure

```
anamol-fast-fileshare/
├── bootstrap.py                 # Universal Python installer
├── install.sh                   # POSIX installer (Termux / Linux / macOS / WSL)
├── install.bat                  # Windows CMD installer
├── install.ps1                  # Windows PowerShell installer
├── pyproject.toml               # Package + console commands (fileshare, fs, anamol-share)
├── anamol_fileshare/
│   ├── __init__.py
│   ├── __main__.py              # python -m anamol_fileshare
│   ├── cli.py                   # Menu, shortcuts, CLI flags, share/receive flows
│   ├── server.py                # Browser picker, send/receive pages, Range, checksums, meter
│   ├── net.py                   # LAN IP discovery, QR display, threaded HTTP server
│   ├── platform_utils.py        # OS folders, browser open, Termux extras, safe names, history
│   └── theme.py                 # Cross-platform colors, icons, speed meter helpers
├── CHANGELOG.md
├── CONTRIBUTING.md
├── LICENSE                      # MIT
└── README.md
```

---

## 🛠️ Troubleshooting

| Problem | Fix |
|---|---|
| `No usable LAN IP found` | Turn on hotspot / join the same WiFi; or pass `--ip 192.168.43.1` manually |
| Other device can't open the link | Both devices must be on the same hotspot/WiFi; try `--bind-all`; check device firewall |
| QR code does not print | Install `qrencode` or `python3 -m pip install qrcode`; the plain link always works |
| `fileshare: command not found` | Open a new terminal, or run `python3 -m anamol_fileshare`; check `~/.local/bin` (Unix) / `%APPDATA%\Python\Python3xx\Scripts` (Windows) is on PATH |
| Received photos not in Gallery (Termux) | Allow storage permission (`termux-setup-storage`); media scan runs automatically |
| Slow speed | Use 5 GHz hotspot; avoid 2.4 GHz congestion; keep devices close |
| Want to reset saved transfer history | Delete `~/.fileshare/history.txt` |

### Uninstall
```bash
python3 bootstrap.py --uninstall
# or
python3 -m pip uninstall -y anamol-fast-fileshare
```

---

## 📝 Credits

- Based on the original Termux `fileshare_setup.sh` (Fast File Share by Anamol)
- Terminal QR: [qrencode](https://fukuchi.org/works/qrencode/) / [qrcode](https://pypi.org/project/qrcode/)
- Optional engines used by `anamol-file-analyzer`, the companion tool: ExifTool, FFprobe

## 📄 License

[MIT](LICENSE) — free to use, modify, and share.

---

<div align="center">✨ Powered by Anamol — works on Termux, Windows, Linux & macOS</div>
