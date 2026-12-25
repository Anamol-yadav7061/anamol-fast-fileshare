# Contributing

Contributions are welcome!

## Local setup
```bash
git clone https://github.com/Anamol-yadav7061/anamol-fast-fileshare.git
cd anamol-fast-fileshare
python3 -m pip install -e ".[qr]"
fileshare --about
```

## Guidelines
- Keep `anamol_fileshare` **dependency-free** (Python 3.9+ standard library only); `qrcode` stays optional.
- Keep all OS-specific logic inside `anamol_fileshare/platform_utils.py`; never hardcode Termux,
  Windows or `/sdcard` paths.
- Never weaken the local-network defaults: private LAN peers only, unguessable token + PIN by default,
  `--allow-public` must remain an explicit opt-in.
- Never add destructive file operations to installers or transfer handlers.
- Run the quick checks below before opening a PR.

## Quick checks
```bash
python3 -m compileall -q anamol_fileshare bootstrap.py
python3 -m anamol_fileshare --help
python3 -m anamol_fileshare --version
bash -n install.sh
```
