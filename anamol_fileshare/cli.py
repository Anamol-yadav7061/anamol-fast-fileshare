"""ANAMOL FAST FILE SHARE — command line & interactive interface."""

import argparse
import os
import secrets
import sys
import urllib.parse

from . import __version__, net, platform_utils as P, server, theme as T

HELP = """fileshare                          Interactive menu: 1 = Send, 2 = Receive, 0 = Exit
fileshare send                     Pick files in your browser, then share them
fileshare receive                  Receive files onto this device
fileshare <file/folder ...>        Share given files or whole folders directly

Options:
  --pin CODE                       Set access code (default: random 6-digit code)
  --no-pin                         Disable access code (token link only)
  --ip IP[,IP]                     Use specific LAN IP(s) instead of auto-detection
  --bind-all                       Listen on all interfaces (shows Alt links)
  --allow-public                   OPT-IN: allow public IP / public-network peers
  --port PORT                      Prefer a specific port (auto-increments if busy)
  --download-dir DIR               Where received files are saved
  --max-size SIZE                  Per-file limit, e.g. 500M, 5G (default 10G)
  --checksums                      Compute SHA-256 for each shared file + manifest
  --no-qr                          Do not print a QR code
  --no-browser                     Do not auto-open the local file picker
  --watermark TEXT                 Footer text (default: 'Powered by Anamol')
  --history                        Show local transfer history
  --no-color / --no-banner         Plain output / hide banner
  --version / --about              Version / environment info

Commands: fileshare, fs, anamol-share
Examples:
  fileshare send --pin 123456
  fileshare receive --download-dir ~/Downloads
  fileshare movie.mp4 photos/ --checksums
"""


def banner():
    line = "━" * 40
    T.say(f"{T.CY}{T.B}{line}{T.R}")
    T.say(f"{T.CY}{T.B}⚡ FAST FILE SHARE   {T.sym('📶', 'LAN')}   {T.sym('📷', 'QR')}{T.R}")
    T.say(f"{T.MA}{T.B}✨ {P.DEFAULT_WATERMARK}{T.R}")
    T.say(f"{T.CY}{T.B}{line}{T.R}\n")


def parse_size(s):
    s = str(s).strip().upper().rstrip("B")
    mult = {"": 1, "K": 1024, "M": 1024 ** 2, "G": 1024 ** 3, "T": 1024 ** 4}
    for suffix in ("T", "G", "M", "K"):
        if s.endswith(suffix):
            return int(float(s[:-1]) * mult[suffix])
    try:
        return int(float(s))
    except ValueError:
        raise argparse.ArgumentTypeError(f"Invalid size: {s} (use e.g. 500M, 10G)")


def choose_ips(explicit=None, allow_public=False):
    ips = net.pick_ips(explicit=explicit, allow_public=allow_public)
    if ips:
        if not allow_public and any(not net.is_private_ip(ip) for ip in ips):
            T.say(f"{T.YE}{T.sym('⚠️', '!')} Non-private IP given; other devices may be blocked. "
                  f"Use --allow-public if you really want that.{T.R}")
        return ips
    T.say(f"{T.RE}{T.sym('❌', '!')} No usable LAN IP found.{T.R}")
    T.say(f"{T.YE}👉 Turn ON your hotspot, or connect to the same WiFi/hotspot as the other device.{T.R}")
    manual = input(f"{T.GR}✍️  Type the IP manually (or press Enter to quit): {T.R}").strip()
    return [manual] if manual else []


def configure(handler, **attrs):
    for k, v in attrs.items():
        setattr(handler, k, v)
    return handler


def print_links(ips, port, path, bind_all, allow_public, pin):
    primary = f"http://{ips[0]}:{port}{path}"
    T.say(f"{T.GR}{T.sym('🔗', 'LINK')} LINK : {T.B}{primary}{T.R}")
    if bind_all or allow_public:
        for ip in ips[1:]:
            T.say(f"{T.CY}   {T.sym('↔', 'ALT')}  : http://{ip}:{port}{path}{T.R}")
    if pin:
        T.say(f"{T.YE}{T.sym('🔐', 'CODE')} CODE: {T.B}{pin}{T.R}  {T.YE}(already included in the QR / link){T.R}")
    return primary


def common_notes(allow_public):
    if allow_public:
        T.say(f"{T.RE}{T.sym('⚠️', '!')} PUBLIC-NETWORK MODE: only share the link with the intended person.{T.R}")
    else:
        T.say(f"{T.YE}{T.sym('📶', 'LAN')} Both devices must be on the same hotspot / WiFi. No internet relay is used.{T.R}")
    T.say(f"{T.YE}{T.sym('💡', 'TIP')} Use a 5 GHz hotspot for the fastest speed; keep this terminal open.{T.R}")


def run_share(files, a):
    if not files:
        T.say(f"{T.RE}{T.sym('❌', '!')} No files selected.{T.R}")
        return 0
    token = secrets.token_urlsafe(18)  # 144-bit unguessable link token
    ips = choose_ips(explicit=a.ip, allow_public=a.allow_public)
    if not ips:
        return 1
    bind_all = a.bind_all or a.allow_public
    host = "0.0.0.0" if bind_all else ips[0]
    pin = a.pin if a.pin is not None else ("" if a.no_pin else f"{secrets.randbelow(900000) + 100000}")
    checksums = None
    if a.checksums:
        T.say(f"{T.CY}{T.sym('🧮', '#')} Computing SHA-256 checksums...{T.R}")
        checksums = [server.sha256_file(p) for _, p in files]
    handler = configure(server.make_share_handler(files, token, pin=pin,
                                                  allow_public=a.allow_public,
                                                  watermark=a.watermark,
                                                  checksums=checksums),
                        pin=pin, allow_public=a.allow_public,
                        watermark=a.watermark, max_size=a.max_size)
    try:
        srv, port = net.start_server(handler, host, a.port or 8000)
    except RuntimeError as e:
        T.say(f"{T.RE}{T.sym('❌', '!')} {e}{T.R}")
        return 1

    pin_q = ("?pin=" + urllib.parse.quote(pin)) if pin else ""
    path = (f"/{token}/0/{urllib.parse.quote(os.path.basename(files[0][0]))}{pin_q}"
            if len(files) == 1 else f"/{token}/{pin_q}")
    total = sum(os.path.getsize(p) for _, p in files)
    T.say(f"\n{T.GR}{T.sym('📡', 'MODE')} MODE : {T.sym('🔒', 'LOCAL')} local-network transfer (no cloud / no relay){T.R}")
    T.say(f"{T.GR}{T.sym('📦', 'FILES')} FILES: {len(files)} ({T.human(total)}){T.R}")
    for i, (n, p) in enumerate(files[:8]):
        cs = f"  SHA256 {checksums[i][:12]}…" if checksums else ""
        T.say(f"{T.GR}   {T.icon(n)} {n}  ({T.human(os.path.getsize(p))}){cs}{T.R}")
    if len(files) > 8:
        T.say(f"{T.GR}   … and {len(files) - 8} more{T.R}")
    url = print_links(ips, port, path, bind_all, a.allow_public, pin)
    if not bind_all and len(ips) > 1:
        T.say(f"{T.CY}   ({len(ips) - 1} other LAN address(es) available with --bind-all){T.R}")
    common_notes(a.allow_public)
    if not a.no_qr:
        net.show_qr(url)
    T.say(f"\n{T.CY}{T.sym('📷', 'QR')} Scan the QR (or open the link) to download.   "
          f"{T.sym('🛑', 'STOP')} Ctrl+C to stop.{T.R}\n")
    P.wake_lock()
    try:
        while True:
            import time
            time.sleep(1)
    except KeyboardInterrupt:
        T.say(f"\n{T.YE}{T.sym('🛑', 'STOP')} Sharing stopped.{T.R}")
    finally:
        srv.shutdown()
        P.wake_unlock()
    return 0


def run_receive(a):
    folder = P.receive_dir(a.download_dir)
    os.makedirs(folder, exist_ok=True)
    token = secrets.token_urlsafe(18)
    ips = choose_ips(explicit=a.ip, allow_public=a.allow_public)
    if not ips:
        return 1
    bind_all = a.bind_all or a.allow_public
    host = "0.0.0.0" if bind_all else ips[0]
    pin = a.pin if a.pin is not None else ("" if a.no_pin else f"{secrets.randbelow(900000) + 100000}")
    handler = configure(server.make_recv_handler(token, folder, pin=pin,
                                                 max_size=a.max_size,
                                                 allow_public=a.allow_public,
                                                 watermark=a.watermark),
                        pin=pin, max_size=a.max_size, allow_public=a.allow_public,
                        watermark=a.watermark)
    try:
        srv, port = net.start_server(handler, host, a.port or 8080)
    except RuntimeError as e:
        T.say(f"{T.RE}{T.sym('❌', '!')} {e}{T.R}")
        return 1

    pin_q = ("?pin=" + urllib.parse.quote(pin)) if pin else ""
    url = print_links(ips, port, f"/{token}{pin_q}", bind_all, a.allow_public, pin)
    T.say(f"{T.GR}{T.sym('📁', 'SAVE')} SAVE : {folder}{T.R}")
    T.say(f"{T.GR}{T.sym('📏', 'LIMIT')} LIMIT: {T.human(a.max_size)} per file{T.R}")
    common_notes(a.allow_public)
    if not a.no_qr:
        net.show_qr(url)
    T.say(f"\n{T.CY}{T.sym('📷', 'QR')} Friend scans the QR → picks files → taps Send.   "
          f"{T.sym('🛑', 'STOP')} Ctrl+C to stop.{T.R}\n")
    P.wake_lock()
    try:
        while True:
            import time
            time.sleep(1)
    except KeyboardInterrupt:
        T.say(f"\n{T.YE}{T.sym('🛑', 'STOP')} Receiving stopped.{T.R}")
    finally:
        srv.shutdown()
        P.wake_unlock()
    return 0


def send_flow(a):
    if a.no_browser:
        T.say(f"{T.YE}Browser picker disabled (--no-browser). Pass file paths instead.{T.R}")
        return 1
    P.ensure_termux_storage()
    files = server.pick_files(max_size=a.max_size, cleanup=True)
    if not files:
        T.say(f"{T.RE}{T.sym('❌', '!')} No files selected.{T.R}")
        return 1
    T.say(f"{T.GR}{T.sym('✅', '+')} {len(files)} file(s) ready{T.R}")
    return run_share(files, a)


def show_history():
    p = os.path.join(P.app_home(), "history.txt")
    if not os.path.isfile(p):
        T.say("No transfers recorded yet.")
        return
    T.say(f"{T.CY}=== TRANSFER HISTORY ({p}) ==={T.R}")
    with open(p, encoding="utf-8") as f:
        for line in f:
            T.say(line.rstrip())


def main(argv=None):
    T.init_console()
    raw = list(sys.argv[1:] if argv is None else argv)
    if "--no-color" in raw or os.environ.get("NO_COLOR"):
        os.environ["NO_COLOR"] = "1"
        T.init_console()

    p = argparse.ArgumentParser(prog="fileshare", description="Fast local-network file sharing",
                                epilog=HELP, formatter_class=argparse.RawDescriptionHelpFormatter,
                                add_help=False)
    p.add_argument("paths", nargs="*")
    p.add_argument("-h", "--help", action="store_true")
    p.add_argument("--version", action="store_true")
    p.add_argument("--about", action="store_true")
    p.add_argument("--history", action="store_true")
    p.add_argument("--pin")
    p.add_argument("--no-pin", action="store_true")
    p.add_argument("--ip")
    p.add_argument("--bind-all", action="store_true")
    p.add_argument("--allow-public", action="store_true")
    p.add_argument("--port", type=int)
    p.add_argument("--download-dir")
    p.add_argument("--max-size", type=parse_size, default=10 * 1024 ** 3)
    p.add_argument("--checksums", action="store_true")
    p.add_argument("--no-qr", action="store_true")
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--watermark", default=P.DEFAULT_WATERMARK)
    p.add_argument("--no-color", action="store_true")
    p.add_argument("--no-banner", action="store_true")
    a = p.parse_args(raw)
    if a.no_banner:
        os.environ["NO_BANNER"] = "1"

    if a.help:
        print(HELP)
        return 0
    if a.version:
        print(f"ANAMOL FAST FILE SHARE {__version__} | {P.os_label()}")
        return 0
    if a.about:
        print(f"ANAMOL FAST FILE SHARE {__version__}\nOS: {P.os_label()}\n"
              f"Python: {sys.version.split()[0]}\n"
              f"qrencode: {'yes' if __import__('shutil').which('qrencode') else 'no'}\n"
              f"qrcode: {'yes' if _has_qrcode() else 'no'}\n"
              f"Download folder: {P.download_home()}\n"
              f"LAN IPs: {', '.join(net.get_local_ips()) or '(none detected)'}")
        return 0
    if a.history:
        show_history()
        return 0
    if a.pin and a.no_pin:
        T.say(f"{T.RE}--pin and --no-pin cannot be used together.{T.R}")
        return 1

    server.start_reporter()
    if not a.no_banner and not os.environ.get("NO_BANNER"):
        banner()

    try:
        if a.paths:
            first = a.paths[0].lower()
            if not os.path.exists(a.paths[0]):
                if first in ("r", "receive", "recv"):
                    P.ensure_termux_storage()
                    return run_receive(a)
                if first in ("s", "send"):
                    return send_flow(a)
            P.ensure_termux_storage()
            files = server.collect(a.paths)
            if not files:
                T.say(f"{T.RE}{T.sym('❌', '!')} No valid file found.{T.R}")
                return 1
            return run_share(files, a)

        while True:
            T.say(f"{T.B}1){T.R} 📤 Send files      {T.YE}(share to a friend){T.R}")
            T.say(f"{T.B}2){T.R} 📥 Receive files    {T.YE}(get from a friend){T.R}")
            T.say(f"{T.B}0){T.R} 🚪 Exit\n")
            c = input(f"{T.GR}👉 Press 1, 2 or 0: {T.R}").strip()
            if c == "1":
                return send_flow(a)
            if c == "2":
                P.ensure_termux_storage()
                return run_receive(a)
            if c == "0":
                T.say(f"{T.CY}👋 Bye!{T.R}")
                return 0
            T.say(f"{T.RE}❌ Please press only 1, 2 or 0.{T.R}\n")
    except (KeyboardInterrupt, EOFError):
        T.say(f"\n{T.RE}{T.sym('🛑', 'STOP')} Cancelled.{T.R}")
        return 0
    finally:
        import shutil
        shutil.rmtree(P.staging_dir(), ignore_errors=True)


def _has_qrcode():
    try:
        import qrcode  # noqa: F401
        return True
    except ImportError:
        return False


if __name__ == "__main__":
    sys.exit(main())
