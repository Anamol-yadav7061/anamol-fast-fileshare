"""HTTP file-transfer engine: browser picker, send/receive pages, Range, checksums, meter."""

import hashlib
import html
import http.server
import inspect
import json
import os
import re
import shutil
import socket
import threading
import time
import urllib.parse

from . import net
from . import platform_utils as P
from . import theme as T

CHUNK = 2 * 1024 * 1024
SEND_CHUNK = 4 * 1024 * 1024
_SF_KW = "offset" if "offset" in inspect.signature(socket.socket.sendfile).parameters else "off"

CSS = """<style>
:root{color-scheme:light dark;--bg:#f2f5fb;--card:#fff;--tx:#1b1f2a;--mut:#6b7280;--pri:#1a73e8;--ok:#188038;--bd:#c3cad8}
@media(prefers-color-scheme:dark){:root{--bg:#0f131a;--card:#1b2130;--tx:#eef1f8;--mut:#9aa3b5;--bd:#38405a}}
body{font-family:sans-serif;background:var(--bg);color:var(--tx);max-width:520px;margin:0 auto;padding:16px}
h2{margin:6px 0 4px}
.card{background:var(--card);border-radius:14px;padding:12px 14px;margin:10px 0;box-shadow:0 1px 4px rgba(0,0,0,.18)}
.btn{display:block;width:100%;padding:16px;font-size:18px;border:0;border-radius:12px;background:var(--pri);color:#fff;margin-top:12px;cursor:pointer}
.btn.ok{background:var(--ok)}.btn:disabled{opacity:.5}
input[type=file]{width:100%;padding:18px;border:2px dashed var(--bd);border-radius:12px;box-sizing:border-box;background:var(--card);color:var(--tx);margin-top:10px}
.drop{border:2px dashed var(--bd);border-radius:12px;padding:20px;text-align:center;margin-top:10px;color:var(--mut)}
.drop.hi{border-color:var(--pri);color:var(--pri)}
.bar{height:8px;border-radius:4px;background:var(--bd);overflow:hidden;margin-top:8px}
.bar i{display:block;height:100%;width:0;background:var(--pri)}
.mut{color:var(--mut);font-size:13px;word-break:break-all}
a.f{color:var(--pri);text-decoration:none;word-break:break-all;font-size:17px}
code{font-size:12px;background:var(--bg);padding:2px 5px;border-radius:4px}
</style>"""


class Meter:
    def __init__(self):
        self.lock = threading.Lock()
        self.bytes = 0
        self.active = 0

    def start(self):
        with self.lock:
            if self.active == 0:
                self.bytes = 0
            self.active += 1

    def end(self):
        with self.lock:
            self.active = max(0, self.active - 1)

    def add(self, n):
        with self.lock:
            self.bytes += n


meter = Meter()
_reporter_started = False


def start_reporter():
    global _reporter_started
    if _reporter_started:
        return
    _reporter_started = True

    def reporter():
        last_b, last_t, k = 0, time.time(), 0
        while True:
            time.sleep(0.4)
            with meter.lock:
                active, b = meter.active, meter.bytes
            now = time.time()
            if active and (sys_isatty() or os.environ.get("FORCE_COLOR") == "1"):
                sp = max(0, b - last_b) / 1048576 / max(now - last_t, 0.001)
                k += 1
                T.say(f"\r\033[K{T.CY}{T.SPIN[k % len(T.SPIN)]} {T.speed_icon(sp)} "
                      f"{sp:.1f} MB/s   {T.sym('📊', 'data')} {T.human(b)}   "
                      f"{T.sym('🔗', 'conn')} {active} active{T.R}")
            last_b, last_t = (b if active else 0), now

    threading.Thread(target=reporter, daemon=True).start()


def sys_isatty():
    import sys
    return sys.stdout.isatty()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


class BaseH(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    token = ""
    pin = ""
    max_size = 10 * 1024 ** 3
    watermark = P.DEFAULT_WATERMARK
    allow_public = False
    loopback_only = False

    def log_message(self, *a):
        pass

    def setup(self):
        super().setup()
        try:
            self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass

    def _peer_ok(self):
        ip = self.client_address[0]
        if self.loopback_only:
            return ip.startswith("127.") or ip == "::1"
        return True if self.allow_public else (net.is_private_ip(ip) or ip.startswith("127.") or ip == "::1")

    def _deny(self, code=403, body="Access denied"):
        self.close_connection = True
        return self._send(code, body)

    def _send(self, code, body=b"ok", ctype="text/plain"):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, OSError):
            self.close_connection = True

    def _has_pin(self):
        if not self.pin:
            return True
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("pin", [""])[0]
        return self.headers.get("X-PIN") == self.pin or q == self.pin

    def _pin_gate(self, next_url):
        page = f"""<!DOCTYPE html><html><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>Access code</title>{CSS}</head>
<body><h2>🔐 Access code</h2><div class=card>
<input type=password id=p placeholder="Code shown in the terminal" autofocus>
<button class=btn onclick="go()">Unlock</button><p class=mut id=e></p></div>
<script>const dest={next_url!r};
function go(){{const p=document.getElementById('p').value;
if(!p){{document.getElementById('e').textContent='Enter the access code';return}}
sessionStorage.setItem('fs_pin',p);location.href=dest+(dest.includes('?')?'&':'?')+'pin='+encodeURIComponent(p);}}
document.getElementById('p').addEventListener('keydown',e=>{{if(e.key==='Enter')go()}});
</script></body></html>"""
        return self._send(200, page, "text/html")

    def save_body(self, path, n):
        """Stream request bytes to disk with reusable 2 MB buffers."""
        if n > self.max_size:
            raise ValueError(f"File larger than {T.human(self.max_size)}")
        buf = bytearray(CHUNK)
        mv = memoryview(buf)
        left = n
        with open(path, "wb") as fh:
            while left > 0:
                k = self.rfile.readinto(mv[:min(CHUNK, left)])
                if not k:
                    break
                fh.write(mv[:k])
                left -= k
                meter.add(k)
        return n - left


# ─────────────────── 1) Local browser file picker ───────────────────

PICK_PAGE = """<!DOCTYPE html><html><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>Pick files</title>__CSS__</head>
<body>
<h2>📂 Pick files to share</h2>
<p class=mut>Tap below → your file manager opens → select one or many files → tap ✓ at the top.</p>
<input type=file id=f multiple onchange="go()">
<h3 id=tot></h3><div id=l></div>
<button class="btn ok" id=ok onclick="fin()" style="display:none">✅ Start sharing</button>
<script>
let total=0,doneN=0,okN=0;
const inp=document.getElementById('f'),list=document.getElementById('l'),tot=document.getElementById('tot'),btn=document.getElementById('ok');
function go(){
  const fs=[...inp.files]; if(!fs.length) return;
  btn.style.display='none'; total+=fs.length;
  let i=0;
  function next(){
    if(i>=fs.length) return;
    const x=fs[i++];
    const d=document.createElement('div'); d.className='card';
    d.innerHTML='<div></div><div class=bar><i></i></div>';
    const t=d.firstChild, bar=d.querySelector('i');
    t.textContent='⏳ '+x.name; list.appendChild(d);
    const r=new XMLHttpRequest(); r.open('POST','/pu');
    r.setRequestHeader('X-Name',encodeURIComponent(x.name));
    r.upload.onprogress=e=>{const p=x.size?e.loaded/x.size*100:100; bar.style.width=p+'%'; t.textContent='⏳ '+x.name+' — '+p.toFixed(0)+'%'};
    const end=good=>{
      if(good){okN++; bar.style.width='100%'; t.textContent='✅ '+x.name}else{t.textContent='❌ '+x.name}
      if(++doneN>=total){tot.textContent='📦 '+okN+' file(s) ready'; btn.style.display='block'}
      next();
    };
    r.onload=()=>end(r.status==200); r.onerror=()=>end(false);
    r.send(x);
  }
  for(let k=0;k<Math.min(3,fs.length);k++) next();
}
function fin(){fetch('/done',{method:'POST'}).then(()=>{document.body.innerHTML='<h2>✅ Done!</h2><p>👉 Go back to your terminal — the link and QR code are waiting there.</p>'})}
</script></body></html>""".replace("__CSS__", CSS)


def make_pick_handler(state, max_size):
    class H(BaseH):
        loopback_only = True

        def do_GET(self):
            if self.path.split("?")[0] == "/pick" and self._peer_ok():
                return self._send(200, PICK_PAGE, "text/html")
            return self._deny(404, "no")

        def do_POST(self):
            if not self._peer_ok():
                return self._deny()
            n = int(self.headers.get("Content-Length", 0) or 0)
            if self.path == "/done":
                state["ev"].set()
                return self._send(200)
            if self.path != "/pu":
                self.close_connection = True
                return self._send(404, "no")
            name = P.safe_name(urllib.parse.unquote(self.headers.get("X-Name", "file")))
            if n > max_size:
                self.close_connection = True
                return self._send(413, "File too large")
            p = P.unique_path(state["staging"], name)
            try:
                ok = self.save_body(p, n) == n
            except (Exception, OSError):
                ok = False
            if not ok:
                try:
                    os.remove(p)
                except OSError:
                    pass
                self.close_connection = True
                return self._send(500, "fail")
            state["files"].append((os.path.basename(p), p))
            P.log_transfer("STAGE", name, n, self.client_address[0])
            return self._send(200)
    return H


def pick_files(max_size=10 * 1024 ** 3, cleanup=True):
    staging = P.staging_dir()
    if cleanup:
        shutil.rmtree(staging, ignore_errors=True)
    os.makedirs(staging, exist_ok=True)
    state = {"files": [], "ev": threading.Event(), "staging": staging}
    pick_h = make_pick_handler(state, max_size)
    pick_h.max_size = max_size
    srv, port = net.start_server(pick_h, "127.0.0.1", 9000)
    url = f"http://127.0.0.1:{port}/pick"
    T.say(f"{T.CY}{T.sym('🌐', 'WEB')} Opening your browser... pick your files there and tap ✓{T.R}")
    T.say(f"{T.YE}   (If it doesn't open, open this link: {url}){T.R}")
    T.say(f"{T.YE}   {T.sym('🛑', 'STOP')} Ctrl+C to cancel{T.R}")
    P.open_url(url)
    try:
        while not state["ev"].wait(0.5):
            pass
    except KeyboardInterrupt:
        srv.shutdown()
        return []
    srv.shutdown()
    return state["files"]


def collect(paths):
    files = []
    for raw in paths:
        p = os.path.abspath(os.path.expanduser(str(raw).strip().strip("'\"")))
        if os.path.isfile(p):
            files.append((os.path.basename(p), p))
        elif os.path.isdir(p):
            base = os.path.dirname(p)
            for r, dirs, fs in os.walk(p):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for f in sorted(fs):
                    fp = os.path.join(r, f)
                    files.append((os.path.relpath(fp, base), fp))
        else:
            T.say(f"{T.RE}{T.sym('❌', '!')} Not found: {p}{T.R}")
    return files


# ─────────────────── 2) SEND (download page) ───────────────────

def share_page(files, token, pin="", watermark=P.DEFAULT_WATERMARK, checksums=None):
    pin_q = ("?pin=" + urllib.parse.quote(pin)) if pin else ""
    rows = "".join(
        f'<div class=card>{T.icon(n)} <a class=f download '
        f'href="/{token}/{i}/{urllib.parse.quote(os.path.basename(n))}{pin_q}">{html.escape(n)}</a>'
        f'<div class=mut>{T.sym("📏", "size")} {T.human(os.path.getsize(p))}'
        + (f' &bull; <code>SHA256 {checksums[i][:16]}…</code>' if checksums and checksums[i] else "")
        + '</div></div>'
        for i, (n, p) in enumerate(files))
    total = T.human(sum(os.path.getsize(p) for _, p in files))
    return (
        '<!DOCTYPE html><html><head><meta charset=utf-8>'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Download files</title>'
        + CSS + '</head><body>'
        '<h2>📥 Your files are ready</h2>'
        f'<p class=mut>{T.sym("📶", "LAN")} Local network transfer &bull; {len(files)} file(s) &bull; {total}</p>'
        '<button class="btn ok" onclick="dl()">⬇️ Download all</button>'
        f'{rows}<p class=mut><a href="/{token}/manifest.json{pin_q}">📋 File list / checksums (JSON)</a></p>'
        f'<p class=mut>✨ {html.escape(watermark)}</p>'
        '<script>function dl(){document.querySelectorAll("a.f").forEach((x,i)=>setTimeout(()=>x.click(),i*900))}</script>'
        '</body></html>')


def make_share_handler(files, token, pin="", allow_public=False,
                       watermark=P.DEFAULT_WATERMARK, checksums=None):
    class H(BaseH):
        def do_GET(self):
            if not self._peer_ok():
                return self._deny()
            parsed = urllib.parse.urlparse(self.path)
            parts = parsed.path.strip("/").split("/", 2)
            if not parts or parts[0] != token:
                return self._deny(404, "Not found")
            if len(parts) == 1:
                if not self._has_pin():
                    return self._pin_gate(f"/{token}/")
                T.say(f"{T.CY}{T.sym('👋', '>')} {self.client_address[0]} opened the download page{T.R}")
                return self._send(200, share_page(files, token, pin, watermark, checksums), "text/html")
            if len(parts) == 2 and parts[1] == "manifest.json":
                if not self._has_pin():
                    return self._pin_gate(f"/{token}/manifest.json")
                data = [{"name": n, "size": os.path.getsize(p),
                         "sha256": checksums[i] if checksums else None}
                        for i, (n, p) in enumerate(files)]
                return self._send(200, json.dumps(data, indent=2, ensure_ascii=False), "application/json")
            try:
                idx = int(parts[1])
                name, path = files[idx]
                if os.path.basename(name) != urllib.parse.unquote(parts[2]):
                    return self._deny(404, "Not found")
            except (ValueError, IndexError):
                return self._deny(404, "Not found")
            if not self._has_pin():
                return self._pin_gate(f"/{token}/{idx}/{urllib.parse.quote(os.path.basename(name))}")
            return self.send_file(name, path)

        def send_file(self, name, path):
            try:
                size = os.path.getsize(path)
            except OSError:
                return self._send(404, "Not found")
            start, end, code = 0, size - 1, 200
            m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
            if m and (m.group(1) or m.group(2)):
                if m.group(1):
                    start = int(m.group(1))
                    if m.group(2):
                        end = min(int(m.group(2)), size - 1)
                else:
                    start = max(0, size - int(m.group(2)))
                if start > end or start >= size:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                code = 206
            length = end - start + 1
            self.send_response(code)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(length))
            self.send_header("Accept-Ranges", "bytes")
            if code == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Content-Disposition",
                             "attachment; filename*=UTF-8''" + urllib.parse.quote(os.path.basename(name)))
            self.end_headers()
            self.wfile.flush()
            who = self.client_address[0]
            ok = False
            t0 = time.time()
            meter.start()
            try:
                old_timeout = self.connection.gettimeout()
                self.connection.settimeout(60)
                try:
                    with open(path, "rb") as f:
                        remaining = length
                        try:
                            if hasattr(os, "sendfile"):
                                off = start
                                while remaining > 0:
                                    n = os.sendfile(self.connection.fileno(), f.fileno(), off,
                                                    min(remaining, SEND_CHUNK))
                                    if n == 0:
                                        break
                                    off += n
                                    remaining -= n
                                    meter.add(n)
                            else:
                                sent = self.connection.sendfile(f, **{_SF_KW: start}, count=length)
                                remaining = max(0, length - sent)
                                meter.add(sent)
                        except (AttributeError, NotImplementedError):
                            f.seek(start)
                            while remaining > 0:
                                buf = f.read(min(CHUNK, remaining))
                                if not buf:
                                    break
                                self.wfile.write(buf)
                                remaining -= len(buf)
                                meter.add(len(buf))
                        ok = remaining == 0
                finally:
                    self.connection.settimeout(old_timeout)
            except (BrokenPipeError, ConnectionResetError, TimeoutError, OSError):
                pass
            finally:
                meter.end()
            dt = max(time.time() - t0, 0.001)
            if ok:
                T.say(f"{T.GR}{T.sym('✅', '+')} {T.icon(name)} Sent '{name}' → {who}   "
                      f"{T.sym('⚡', '')} {length / 1048576 / dt:.1f} MB/s{T.R}")
                P.log_transfer("SENT", name, length, who)
            else:
                T.say(f"{T.YE}{T.sym('⚠️', '!')} Transfer interrupted by {who}{T.R}")
                self.close_connection = True
    return H


# ─────────────────── 3) RECEIVE (upload page) ───────────────────

def recv_page(token, pin="", watermark=P.DEFAULT_WATERMARK, max_size=10 * 1024 ** 3):
    pin_js = f"r.setRequestHeader('X-PIN',sessionStorage.getItem('fs_pin')||{pin!r});" if pin else ""
    return f"""<!DOCTYPE html><html><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>Send files</title>{CSS}</head>
<body>
<h2>📤 Send files</h2>
<p class=mut>{T.sym('📶', 'LAN')} Local network transfer — max {T.human(max_size)} per file</p>
<div class=drop id=drop>📂 Drag &amp; drop files here, or choose below</div>
<input type=file id=f multiple>
<button class="btn" id=b onclick="go()">🚀 Send</button>
<h3 id=tot></h3><div id=l></div>
<p class=mut>✨ {html.escape(watermark)}</p>
<script>
const inp=document.getElementById('f'),list=document.getElementById('l'),tot=document.getElementById('tot'),btn=document.getElementById('b'),drop=document.getElementById('drop');
drop.ondragover=e=>{{e.preventDefault();drop.classList.add('hi')}};
drop.ondragleave=()=>drop.classList.remove('hi');
drop.ondrop=e=>{{e.preventDefault();drop.classList.remove('hi');inp.files=e.dataTransfer.files;drop.textContent='📦 '+(inp.files.length||0)+' file(s) selected'}};
let T0,all=0,prog={{}},fs=[],i=0,fin=0,okN=0;
function go(){{
  fs=[...inp.files]; if(!fs.length){{alert('📂 Pick at least one file first'); return}}
  all=fs.reduce((a,x)=>a+x.size,0)||1; prog={{}}; i=0; fin=0; okN=0;
  T0=Date.now(); list.innerHTML=''; btn.disabled=true;
  for(let k=0;k<Math.min(4,fs.length);k++) next();
}}
function next(){{
  if(i>=fs.length) return;
  const idx=i++, x=fs[idx];
  const d=document.createElement('div'); d.className='card';
  d.innerHTML='<div></div><div class=bar><i></i></div>';
  const t=d.firstChild, bar=d.querySelector('i');
  t.textContent='⏳ '+x.name; list.appendChild(d);
  function attempt(tries){{
    const r=new XMLHttpRequest(); r.open('POST','/{token}/up');
    r.setRequestHeader('X-Name',encodeURIComponent(x.name));
    {pin_js}
    r.upload.onprogress=e=>{{
      prog[idx]=e.loaded;
      const sent=Object.values(prog).reduce((a,c)=>a+c,0);
      const s=sent/1048576/(((Date.now()-T0)/1000)||1);
      tot.textContent='⚡ '+s.toFixed(1)+' MB/s  •  '+(sent/all*100).toFixed(0)+'%';
      const p=x.size?e.loaded/x.size*100:100; bar.style.width=p+'%';
      t.textContent='⏳ '+x.name+' — '+p.toFixed(0)+'%';
    }};
    const end=good=>{{
      if(good){{okN++; prog[idx]=x.size; bar.style.width='100%'; t.textContent='✅ '+x.name}}
      else if(tries<2){{t.textContent='🔁 Retrying '+x.name+'…'; setTimeout(()=>attempt(tries+1),600); return}}
      else{{t.textContent='❌ '+x.name}}
      if(++fin>=fs.length){{tot.textContent+=okN==fs.length?'  🎉 All done':'  ⚠️ '+okN+'/'+fs.length+' sent'; btn.disabled=false}}
      next();
    }};
    r.onload=()=>end(r.status==200); r.onerror=()=>end(false);
    r.send(x);
  }}
  attempt(0);
}}
</script></body></html>"""


def make_recv_handler(token, folder, pin="", max_size=10 * 1024 ** 3,
                      allow_public=False, watermark=P.DEFAULT_WATERMARK):
    class H(BaseH):
        def do_GET(self):
            if not self._peer_ok():
                return self._deny()
            path = urllib.parse.urlparse(self.path).path.strip("/")
            if path != token:
                return self._deny(404, "Not found")
            if not self._has_pin():
                return self._pin_gate(f"/{token}")
            T.say(f"{T.CY}{T.sym('👋', '>')} {self.client_address[0]} connected{T.R}")
            return self._send(200, recv_page(token, pin, watermark, max_size), "text/html")

        def do_POST(self):
            if not self._peer_ok():
                return self._deny()
            if urllib.parse.urlparse(self.path).path != f"/{token}/up":
                self.close_connection = True
                return self._deny(404, "Not found")
            if not self._has_pin():
                self.close_connection = True
                return self._send(403, "Access code required")
            n = int(self.headers.get("Content-Length", 0) or 0)
            name = P.safe_name(urllib.parse.unquote(self.headers.get("X-Name", "file")))
            if n > max_size:
                T.say(f"{T.RE}{T.sym('❌', '!')} Rejected '{name}': larger than {T.human(max_size)}{T.R}")
                self.close_connection = True
                return self._send(413, "File too large")
            p = P.unique_path(folder, name)
            ok = False
            t0 = time.time()
            meter.start()
            try:
                ok = self.save_body(p, n) == n
            except (Exception, OSError) as e:
                T.say(f"{T.RE}{T.sym('❌', '!')} Could not save: {e}{T.R}")
            finally:
                meter.end()
            if not ok:
                try:
                    os.remove(p)
                except OSError:
                    pass
                self.close_connection = True
                T.say(f"{T.YE}{T.sym('⚠️', '!')} Upload interrupted: {os.path.basename(p)}{T.R}")
                try:
                    self._send(500, "fail")
                except OSError:
                    pass
                return
            dt = max(time.time() - t0, 0.001)
            T.say(f"{T.GR}{T.sym('✅', '+')} {T.icon(p)} Received {os.path.basename(p)}   "
                  f"{T.human(n)}   {T.sym('⚡', '')} {n / 1048576 / dt:.1f} MB/s{T.R}")
            P.log_transfer("RECV", name, n, self.client_address[0])
            P.media_scan(p)
            return self._send(200)
    return H
