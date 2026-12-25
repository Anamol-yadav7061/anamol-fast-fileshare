# Changelog

## [2.0.0] - 2026-12-25

### Added
- Full cross-platform support: Termux (Android), Windows, Linux, macOS, WSL.
- Universal `bootstrap.py`, `install.sh`, `install.bat`, `install.ps1` installers.
- Python package with `fileshare`, `fs`, `anamol-share` console commands and `python -m anamol_fileshare`.
- Browser multi-file picker with progress bars, drag & drop on receive page, upload auto-retry.
- QR code + direct link + alternate LAN links; live MB/s speed meter with spinner and icons.
- HTTP `Range` resume (206/416), zero-copy `sendfile()` with buffered fallback, `TCP_NODELAY`.
- File-type icons, "Download all", per-file size, `"Powered by Anamol"` watermark (customizable).
- Termux extras: wake lock, storage permission check only when needed, `termux-open-url`, media scan.
- Access control: 144-bit random token + default random 6-digit PIN; private-LAN-only peer filtering.
- Safety flags and options: `--max-size`, `--checksums` + JSON manifest, `--pin`, `--no-pin`, `--ip`,
  `--bind-all`, `--allow-public`, `--download-dir`, `--port`, `--no-qr`, `--no-browser`, `--history`.
- Transfer history log at `~/.fileshare/history.txt`; complete English README, CONTRIBUTING, LICENSE.

### Removed / Security fixes (from original `fileshare_setup.sh`)
- Replaced the unconditional `"100% OFFLINE"` claim with accurate local-network wording; no more
  unauthenticated `0.0.0.0` server on fixed ports (8000/8080).
- Removed Termux-only shebang, `$PREFIX` / `/sdcard` hardcoding and blind `pkg install` / `sleep` loops.
- Removed weak 6-character URL token in favor of 144-bit token + PIN.
- Sanitized upload filenames (traversal, control chars, Windows reserved names) and avoided overwrites.
- Replaced `termux-open-url`-only browser launch with cross-platform detection.
