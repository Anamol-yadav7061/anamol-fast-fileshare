"""Cross-platform local IP discovery, QR codes and server startup."""

import ipaddress
import os
import re
import shutil
import socket
import subprocess
import threading

from . import platform_utils as P
from . import theme as T

_BAD_IFACE = re.compile(r"(lo|rmnet|v4-|clat|ccmni|tun|dummy|ppp|rev_)", re.I)
_GOOD_IFACE = re.compile(r"(wlan|ap|swlan|eth|softap|wigig|wi-fi|wifi)", re.I)


def is_private_ip(ip):
    """Only RFC1918 / local-network addresses — never expose a public IP by accident."""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.version == 4 and not (a.is_loopback or a.is_link_local or a.is_multicast
                                   or a.is_unspecified or a.is_reserved) and (
        ip.startswith("10.") or ip.startswith("192.168.") or
        (ip.startswith("172.") and 16 <= int(ip.split(".")[1]) <= 31))


def _run(cmd, timeout=3):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout or ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def get_local_ips(allow_public=False):
    """Find hotspot / WiFi IPs with no internet relay required."""
    found = []

    out = _run(["ip", "-o", "-4", "addr"])
    found += re.findall(r"^\d+:\s+(\S+)\s+inet (\d+\.\d+\.\d+\.\d+)", out, re.M)

    out = _run(["ifconfig"])
    for blk in re.split(r"\n(?=\S)", out):
        m = re.match(r"(\S+?):?\s", blk)
        for ip in re.findall(r"inet (?:addr:)?(\d+\.\d+\.\d+\.\d+)", blk):
            found.append((m.group(1) if m else "", ip))

    if P.is_windows():
        out = _run(["ipconfig"])
        for line in out.splitlines():
            m = re.search(r"IPv4(?: Address)?[^\d]*(\d+\.\d+\.\d+\.\d+)", line, re.I)
            if m:
                found.append(("lan", m.group(1)))

    # Connected to a friend's hotspot / WiFi — sends no data, just asks the OS for the route
    for target in ("10.255.255.255", "192.168.43.1", "192.168.1.1", "192.168.0.1", "172.20.10.1"):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.3)
            s.connect((target, 1))
            found.append(("", s.getsockname()[0]))
            s.close()
        except OSError:
            pass

    if P.is_termux():
        out = _run(["termux-wifi-connectioninfo"], timeout=4)
        for ip in re.findall(r'"ip":\s*"(\d+\.\d+\.\d+\.\d+)"', out):
            found.append(("wlan0", ip))
        # Android often hides the hotspot interface from ip/ifconfig; binding succeeds
        # only on addresses this device actually owns.
        if not any(is_private_ip(ip) for _, ip in found):
            cands = ["192.168.43.1", "192.168.49.1", "172.20.10.1", "10.0.0.1"]
            cands += [f"192.168.{n}.1" for n in range(256)]
            for ip in cands:
                try:
                    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    s.bind((ip, 0))
                    s.close()
                    found.append(("ap0", ip))
                except OSError:
                    pass

    res, seen = [], set()
    for iface, ip in found:
        if ip in seen or ip.startswith(("127.", "0.", "169.254.", "192.0.0.")):
            continue
        if _BAD_IFACE.match(iface or ""):
            continue
        if not allow_public and not is_private_ip(ip):
            continue
        seen.add(ip)
        res.append((iface, ip))

    res.sort(key=lambda x: (not _GOOD_IFACE.match(x[0] or ""),
                            0 if x[1].startswith("192.168") else 1 if x[1].startswith("10.") else 2))
    return [ip for _, ip in res]


def pick_ips(explicit=None, allow_public=False):
    if explicit:
        return [ip.strip() for ip in explicit.split(",") if ip.strip()]
    return get_local_ips(allow_public=allow_public)


def show_qr(url, force=True):
    if shutil.which("qrencode"):
        try:
            subprocess.run(["qrencode", "-t", "ANSIUTF8", "-m", "1", url], check=False)
            return True
        except OSError:
            pass
    try:
        import qrcode
        qr = qrcode.QRCode(border=1)
        qr.add_data(url)
        qr.make(fit=True)
        qr.print_ascii(invert=True)
        return True
    except ImportError:
        pass
    except Exception:
        pass
    T.say(f"{T.RE}{T.sym('❌', '!')} QR library not available. Install with: python -m pip install qrcode")
    T.say(f"{T.B}{url}{T.R}")
    return False


def start_server(handler, host, port=8000, max_tries=100):
    import http.server
    import socketserver

    class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True
        allow_reuse_address = True
        request_queue_size = 128

    last = None
    for _ in range(max_tries):
        try:
            srv = Server((host, port), handler)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            return srv, srv.server_address[1]
        except OSError as e:
            last = e
            port += 1
    raise RuntimeError(f"Could not bind a port on {host}: {last}")
