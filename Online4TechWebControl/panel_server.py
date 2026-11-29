#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# online4tech-web-control server - pure Python 3 standard library (no extra modules)
import os, re, sys, json, time, glob, socket, signal, threading, subprocess
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn
from http.cookies import SimpleCookie
from urllib.parse import quote, unquote, urlparse, parse_qs
import urllib.request
import hmac, random

PORT = int(os.environ.get("O4T_PORT", "9090"))
CONF = os.environ.get("O4T_CONF", "/etc/o4t_panel")
BASE = os.path.dirname(os.path.abspath(__file__))
PIN_FILE = os.path.join(CONF, "pin")
USER_LIB = os.path.join(CONF, "library_user.json")
LIB_FILE = os.path.join(BASE, "library.json")
LIB_CATS = ("tools", "system", "plugins", "network")
PID_FILE = os.path.join(CONF, "panel.pid")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iptv_tools as it
ALLOWED_DIRS = ["/etc/tuxbox/config", "/etc/enigma2", "/usr/script", "/etc/opkg"]
SESSIONS, FAILS, JOBS = {}, {}, {}
LOCK = threading.Lock()


# ------------------------------------------------------------ helpers
def get_pin():
    try:
        os.makedirs(CONF, exist_ok=True)
        if os.path.exists(PIN_FILE):
            p = open(PIN_FILE).read().strip()
            if p:
                return p
        p = str(random.SystemRandom().randint(100000, 999999))
        with open(PIN_FILE, "w") as f:
            f.write(p)
        os.chmod(PIN_FILE, 0o600)
        return p
    except Exception:
        return "000000"


def sh(cmd, timeout=25):
    try:
        p = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=timeout)
        return p.returncode, p.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as e:
        return 124, (e.stdout or b"").decode("utf-8", "replace") + "\n[timeout]"
    except Exception as e:
        return 1, str(e)


def start_job(cmd):
    jid = os.urandom(4).hex()
    now = time.time()
    with LOCK:
        for k in [k for k, v in JOBS.items() if now - v["t"] > 1800]:
            del JOBS[k]
        JOBS[jid] = {"out": "", "done": False, "rc": None, "t": now}

    def work():
        rc = 1
        try:
            p = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT)
            for line in iter(p.stdout.readline, b""):
                o = JOBS[jid]["out"] + line.decode("utf-8", "replace")
                JOBS[jid]["out"] = o[-200000:]
            p.wait()
            rc = p.returncode
        except Exception as e:
            JOBS[jid]["out"] += "\n" + str(e)
        JOBS[jid]["rc"] = rc
        JOBS[jid]["done"] = True

    threading.Thread(target=work, daemon=True).start()
    return jid


def start_pyjob(fn):
    jid = os.urandom(4).hex()
    with LOCK:
        JOBS[jid] = {"out": "", "done": False, "rc": None, "t": time.time()}

    def log(msg):
        JOBS[jid]["out"] = (JOBS[jid]["out"] + str(msg) + "\n")[-200000:]

    def work():
        rc = 0
        try:
            fn(log)
        except Exception as e:
            log("ERROR: %s" % e)
            rc = 1
        JOBS[jid]["rc"] = rc
        JOBS[jid]["done"] = True

    threading.Thread(target=work, daemon=True).start()
    return jid


def detached(cmd):
    subprocess.Popen(["sh", "-c", "sleep 2; " + cmd], stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def rd(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except Exception:
        return ""


def cpu_pct():
    def s():
        v = [int(x) for x in open("/proc/stat").readline().split()[1:]]
        return v[3] + (v[4] if len(v) > 4 else 0), sum(v)
    try:
        a = s(); time.sleep(0.25); b = s()
        dt = b[1] - a[1]
        return int(100 * (dt - (b[0] - a[0])) / dt) if dt > 0 else 0
    except Exception:
        return 0


def ram():
    info = {}
    for line in rd("/proc/meminfo").splitlines():
        k, _, v = line.partition(":")
        try:
            info[k] = int(v.split()[0])
        except Exception:
            pass
    tot = info.get("MemTotal", 0)
    av = info.get("MemAvailable", info.get("MemFree", 0) + info.get("Buffers", 0) + info.get("Cached", 0))
    used = max(tot - av, 0)
    return {"used": used // 1024, "total": tot // 1024, "pct": int(used * 100 / tot) if tot else 0}


def disk(path):
    try:
        if path != "/" and not os.path.ismount(path):
            return None
        s = os.statvfs(path)
        tot = s.f_blocks * s.f_frsize
        used = tot - s.f_bavail * s.f_frsize
        return {"used": used // 1048576, "total": tot // 1048576, "pct": int(used * 100 / tot) if tot else 0}
    except Exception:
        return None


def temp():
    for p in ("/proc/stb/fp/temp_sensor_avs", "/proc/stb/fp/temp_sensor",
              "/proc/stb/sensors/temp0/value", "/sys/class/thermal/thermal_zone0/temp"):
        v = rd(p)
        if v:
            try:
                n = int(float(v.split()[0]))
                if n > 1000:
                    n //= 1000
                if 0 < n < 150:
                    return n
            except Exception:
                pass
    return None


def uptime():
    try:
        s = int(float(rd("/proc/uptime").split()[0]))
        d, r = divmod(s, 86400); h, r = divmod(r, 3600)
        return "%dd %02dh %02dm" % (d, h, r // 60)
    except Exception:
        return "-"


def my_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80)); ip = s.getsockname()[0]; s.close()
        return ip
    except Exception:
        return "N/A"


def image_name():
    d = ""
    for line in rd("/etc/image-version").splitlines():
        if line.startswith(("distro=", "imageversion=", "version=")):
            d += line.split("=", 1)[1] + " "
    return (d.strip() or rd("/etc/issue").split("\\")[0].strip() or "Enigma2")


def status():
    try:
        load = "%.2f %.2f %.2f" % os.getloadavg()
    except Exception:
        load = "-"
    hd = None
    for p in ("/media/hdd", "/media/usb", "/media/mmc"):
        hd = disk(p)
        if hd:
            hd["name"] = p
            break
    return {"cpu": cpu_pct(), "ram": ram(), "flash": disk("/"), "disk": hd, "temp": temp(),
            "uptime": uptime(), "ip": my_ip(), "image": image_name(), "load": load,
            "port": PORT}


COMMANDS = [
    ("restart_gui", "إعادة تشغيل الواجهة", "Restart GUI", "systemctl restart enigma2 2>/dev/null || (init 4; sleep 3; init 3)", "detached", False),
    ("reboot", "إعادة تشغيل الجهاز", "Reboot", "sync; reboot", "detached", True),
    ("poweroff", "إطفاء الجهاز", "Power off", "sync; poweroff", "detached", True),
    ("drop_cache", "تنظيف الرام", "Free RAM cache", "sync; echo 3 > /proc/sys/vm/drop_caches && echo done", "job", False),
    ("clean_tmp", "مسح الملفات المؤقتة", "Clean /tmp", "rm -rf /tmp/*.ipk /tmp/*.tar.gz /tmp/*.zip /tmp/*.deb; echo done", "job", False),
    ("opkg_update", "تحديث قوائم الحزم", "Update package lists", "opkg update", "job", False),
    ("opkg_upgrade", "ترقية كل الحزم", "Upgrade all packages", "opkg update && opkg upgrade", "job", True),
    ("net_info", "معلومات الشبكة", "Network info", "ifconfig 2>/dev/null || ip addr", "job", False),
    ("df", "مساحات التخزين", "Disk usage", "df -h", "job", False),
    ("ps", "العمليات الجارية", "Running processes", "ps | head -60", "job", False),
]


def safe_path(p):
    rp = os.path.realpath(p)
    for d in ALLOWED_DIRS:
        r = os.path.realpath(d)
        if rp == r or rp.startswith(r + os.sep):
            return rp
    return None


def scripts():
    out = []
    for f in sorted(glob.glob("/etc/init.d/*")):
        n = os.path.basename(f)
        if re.match(r"^(softcam|oscam|ncam|cccam|gcam|mgcamd)", n, re.I):
            out.append(n)
    return out


IPTV_BASE = os.environ.get("O4T_IPTV_BASE", os.environ.get("O4T_E2_DIR", "/etc/enigma2"))
IPTV_TARGETS = ("xstreamity", "xklass")


def iptv_paths(t):
    if t not in IPTV_TARGETS:
        return None, None
    folder = os.path.join(IPTV_BASE, t)
    return folder, os.path.join(folder, "playlists.txt")


def iptv_lines(t):
    folder, f = iptv_paths(t)
    if not folder or not os.path.isdir(folder):
        return None
    if not os.path.exists(f):
        return []
    return open(f, encoding="utf-8", errors="replace").read().splitlines()


def iptv_save(t, lines):
    _, f = iptv_paths(t)
    if os.path.exists(f):
        try:
            open(f + ".bak", "wb").write(open(f, "rb").read())
        except Exception:
            pass
    with open(f, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + ("\n" if lines else ""))


def iptv_view():
    out = {}
    for t in IPTV_TARGETS:
        ls = iptv_lines(t)
        if ls is None:
            out[t] = {"installed": False, "items": []}
            continue
        items = []
        for i, l in enumerate(ls):
            if not l.strip():
                continue
            url, _, tail = l.partition(" #")
            host = re.sub(r"^https?://", "", url.strip()).split("/")[0]
            px = parse_xtream(url)
            items.append({"i": i, "name": re.sub(r"^Name=", "", tail.strip()), "host": host, "user": px[2] if px else ""})
        out[t] = {"installed": True, "items": items}
    return out


def emu_list():
    _, ps = sh("ps")
    default = ""
    try:
        if os.path.islink("/etc/init.d/softcam"):
            default = os.path.basename(os.path.realpath("/etc/init.d/softcam"))
    except Exception:
        pass
    out = []
    for n in scripts():
        if n == "softcam":
            continue
        core = re.split(r"[._\-\d]", re.sub(r"^softcam[._-]?", "", n, flags=re.I))[0] or n
        running = bool(re.search(re.escape(core), ps, re.I))
        out.append({"name": n, "core": core, "running": running, "default": n == default})
    return out


def parse_xtream(url):
    """Extract (scheme, host:port, user, password) from an M3U / Xtream link.
    Supports ...?username=U&password=P and path styles /live/U/P/ID.ts , /U/P/ID"""
    u = urlparse(url.strip())
    if u.scheme not in ("http", "https") or not u.netloc:
        return None
    qs = dict((k.lower(), v[0]) for k, v in parse_qs(u.query).items())
    user, pw = qs.get("username", ""), qs.get("password", "")
    if not (user and pw):
        seg = [unquote(x) for x in u.path.split("/") if x]
        if len(seg) >= 3 and seg[0].lower() in ("live", "movie", "series", "timeshift"):
            user, pw = seg[1], seg[2]
        elif len(seg) == 3 and re.match(r"^\d+(\.\w+)?$", seg[2]):
            user, pw = seg[0], seg[1]
    if not (user and pw):
        return None
    return u.scheme, u.netloc, user, pw


def xtream_check(line):
    url = line.partition(" #")[0].strip()
    p = parse_xtream(url)
    if not p:
        raise ValueError("no username/password found in this link")
    u = urlparse(url)
    user, pw = p[2], p[3]
    api = "%s://%s/player_api.php?username=%s&password=%s" % (
        u.scheme, u.netloc, quote(user, safe=""), quote(pw, safe=""))
    req = urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0"})
    data = json.loads(urllib.request.urlopen(req, timeout=12).read().decode("utf-8", "replace"))
    ui = data.get("user_info") or {}
    if not ui:
        raise ValueError("no account info returned")
    res = {"status": ui.get("status"), "max": ui.get("max_connections"),
           "active": ui.get("active_cons"), "trial": str(ui.get("is_trial")) == "1",
           "expires": None, "days": None}
    exp = ui.get("exp_date")
    if exp and str(exp).isdigit():
        ts = int(exp)
        res["expires"] = time.strftime("%Y-%m-%d", time.localtime(ts))
        res["days"] = int((ts - time.time()) // 86400)
    return res


PKG_RE = re.compile(r"^[A-Za-z0-9._+\-]{1,120}$")


def lib_items():
    out = []
    for path, builtin in ((LIB_FILE, True), (USER_LIB, False)):
        try:
            for x in json.load(open(path, encoding="utf-8")):
                x["builtin"] = builtin
                out.append(x)
        except Exception:
            pass
    return out


def lib_user_write(items):
    os.makedirs(CONF, exist_ok=True)
    keep = [dict((k, v) for k, v in x.items() if k != "builtin") for x in items if not x.get("builtin")]
    with open(USER_LIB, "w", encoding="utf-8") as f:
        json.dump(keep, f, ensure_ascii=False, indent=1)
_inst = {"t": 0, "s": set()}


def installed():
    if time.time() - _inst["t"] > 30:
        _, o = sh("opkg list-installed", 40)
        _inst["s"] = set(l.split(" ")[0] for l in o.splitlines() if " - " in l)
        _inst["t"] = time.time()
    return _inst["s"]


# ------------------------------------------------------------ http
class Srv(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class H(BaseHTTPRequestHandler):
    server_version = "O4TPanel/1.0"

    def log_message(self, *a):
        pass

    def send_(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or []):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def json_(self, obj, code=200, extra=None):
        self.send_(code, json.dumps(obj, ensure_ascii=False), extra=extra)

    def token(self):
        c = SimpleCookie(self.headers.get("Cookie", ""))
        return c["o4t"].value if "o4t" in c else None

    def authed(self):
        t = self.token()
        return bool(t) and SESSIONS.get(t, 0) > time.time()

    def body(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n > 2000000:
                return {}
            return json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            return {}

    # ---- GET
    def do_GET(self):
        u = self.path.split("?", 1)
        path = u[0]
        q = dict(p.split("=", 1) for p in u[1].split("&") if "=" in p) if len(u) > 1 else {}
        from urllib.parse import unquote_plus
        q = {k: unquote_plus(v) for k, v in q.items()}
        if path in ("/", "/index.html"):
            try:
                return self.send_(200, open(os.path.join(BASE, "index.html"), "rb").read(), "text/html; charset=utf-8")
            except Exception:
                return self.send_(500, "index.html missing", "text/plain")
        if path == "/favicon.ico":
            return self.send_(204, b"", "image/x-icon")
        if not path.startswith("/api/"):
            return self.send_(404, "not found", "text/plain")
        if not self.authed():
            return self.json_({"ok": False, "error": "auth"}, 401)
        if path == "/api/status":
            return self.json_(status())
        if path == "/api/commands":
            return self.json_([{"id": c[0], "ar": c[1], "en": c[2], "danger": c[5]} for c in COMMANDS])
        if path == "/api/job":
            j = JOBS.get(q.get("id", ""))
            return self.json_({"ok": True, **{k: j[k] for k in ("out", "done", "rc")}} if j else {"ok": False}, 200 if j else 404)
        if path == "/api/pkgs":
            s = q.get("q", "").strip()
            if not PKG_RE.match(s):
                return self.json_({"ok": False, "error": "bad query"}, 400)
            _, o = sh("opkg list | grep -i -F -- %s | head -80" % json.dumps(s).replace("$", ""), 40)
            inst = installed()
            res = []
            for l in o.splitlines():
                p = l.split(" - ", 2)
                if len(p) >= 2:
                    res.append({"name": p[0], "ver": p[1], "desc": p[2] if len(p) > 2 else "", "installed": p[0] in inst})
            return self.json_({"ok": True, "items": res})
        if path == "/api/services":
            _, ps = sh("ps | grep -i -E 'oscam|ncam|cccam|gcam|mgcamd' | grep -v grep")
            return self.json_({"scripts": scripts(), "procs": [l.strip() for l in ps.splitlines() if l.strip()]})
        if path == "/api/iptv":
            return self.json_({"ok": True, "targets": iptv_view()})
        if path == "/api/library":
            items = lib_items()
            inst = installed() if any(x.get("pkg") for x in items) else set()
            for x in items:
                if x.get("pkg"):
                    x["installed"] = x["pkg"] in inst
            return self.json_({"ok": True, "items": items})
        if path == "/api/iptv_plugins":
            return self.json_({"ok": True, "plugins": it.plugins_status()})
        if path == "/api/emu":
            _, ps = sh("ps | grep -i -E 'oscam|ncam|cccam|gcam|mgcamd' | grep -v grep")
            return self.json_({"ok": True, "emus": emu_list(), "procs": [l.strip() for l in ps.splitlines() if l.strip()]})
        if path == "/api/files":
            d = q.get("dir", "")
            if not d:
                return self.json_({"dir": "", "roots": [x for x in ALLOWED_DIRS if os.path.isdir(x)], "entries": []})
            rp = safe_path(d)
            if not rp or not os.path.isdir(rp):
                return self.json_({"ok": False, "error": "not allowed"}, 403)
            ents = []
            for n in sorted(os.listdir(rp)):
                fp = os.path.join(rp, n)
                try:
                    ents.append({"name": n, "dir": os.path.isdir(fp), "size": os.path.getsize(fp)})
                except Exception:
                    pass
            return self.json_({"dir": rp, "entries": ents})
        if path == "/api/file":
            rp = safe_path(q.get("path", ""))
            if not rp or not os.path.isfile(rp) or os.path.getsize(rp) > 512 * 1024:
                return self.json_({"ok": False, "error": "not allowed or too large"}, 403)
            return self.json_({"ok": True, "path": rp, "content": open(rp, "rb").read().decode("utf-8", "replace")})
        return self.json_({"ok": False, "error": "unknown"}, 404)

    # ---- POST
    def do_POST(self):
        path = self.path.split("?", 1)[0]
        b = self.body()
        ip = self.client_address[0]
        if path == "/api/login":
            now = time.time()
            f = [t for t in FAILS.get(ip, []) if now - t < 60]
            if len(f) >= 5:
                return self.json_({"ok": False, "error": "locked"}, 429)
            if hmac.compare_digest(str(b.get("pin", "")), get_pin()):
                tok = os.urandom(16).hex()
                SESSIONS[tok] = now + 12 * 3600
                FAILS.pop(ip, None)
                return self.json_({"ok": True}, extra=[("Set-Cookie", "o4t=%s; Path=/; HttpOnly; SameSite=Strict; Max-Age=43200" % tok)])
            f.append(now)
            FAILS[ip] = f
            return self.json_({"ok": False, "error": "wrong"}, 403)
        if not self.authed():
            return self.json_({"ok": False, "error": "auth"}, 401)
        if path == "/api/logout":
            SESSIONS.pop(self.token(), None)
            return self.json_({"ok": True})
        if path == "/api/cmd":
            for c in COMMANDS:
                if c[0] == b.get("id"):
                    if c[4] == "detached":
                        detached(c[3])
                        return self.json_({"ok": True, "msg": "scheduled"})
                    return self.json_({"ok": True, "job": start_job(c[3])})
            return self.json_({"ok": False, "error": "unknown"}, 404)
        if path == "/api/shell":
            cmd = str(b.get("cmd", "")).strip()
            if not cmd:
                return self.json_({"ok": False, "out": ""})
            rc, out = sh(cmd, 25)
            return self.json_({"ok": True, "rc": rc, "out": out[-100000:]})
        if path == "/api/pkg":
            name, act = str(b.get("name", "")), b.get("action")
            if not PKG_RE.match(name) or act not in ("install", "remove"):
                return self.json_({"ok": False, "error": "bad request"}, 400)
            _inst["t"] = 0
            return self.json_({"ok": True, "job": start_job("opkg %s %s" % (act, name))})
        if path == "/api/pkg_url":
            url = str(b.get("url", "")).strip()
            if not re.match(r"^https?://[^\s'\"`$;|&<>]+$", url):
                return self.json_({"ok": False, "error": "bad url"}, 400)
            ext = ".ipk" if url.lower().endswith(".ipk") else ".tmp"
            if ext != ".ipk":
                return self.json_({"ok": False, "error": "only .ipk links"}, 400)
            _inst["t"] = 0
            return self.json_({"ok": True, "job": start_job("wget -O /tmp/o4t_pkg.ipk '%s' && opkg install --force-reinstall /tmp/o4t_pkg.ipk; rm -f /tmp/o4t_pkg.ipk" % url)})
        if path == "/api/iptv":
            t = b.get("target")
            ls = iptv_lines(t)
            if ls is None:
                return self.json_({"ok": False, "error": "plugin folder not found"}, 404)
            name = str(b.get("name", "")).strip()
            if not re.match(r"^[\w .\-]{1,40}$", name):
                return self.json_({"ok": False, "error": "bad name"}, 400)
            m3u = str(b.get("url", "")).strip()
            if m3u:
                if not re.match(r"^https?://[^\s#'\"`]+$", m3u):
                    return self.json_({"ok": False, "error": "bad url"}, 400)
                url = m3u
            else:
                host, port = str(b.get("host", "")).strip(), str(b.get("port", "80")).strip() or "80"
                user, pw = str(b.get("user", "")), str(b.get("pass", ""))
                if not re.match(r"^[A-Za-z0-9.\-]{1,100}$", host) or not re.match(r"^\d{1,5}$", port) \
                        or not user or not pw or len(user) > 100 or len(pw) > 100 \
                        or re.search(r"[\x00-\x1f]", user + pw):
                    return self.json_({"ok": False, "error": "bad fields"}, 400)
                url = "http://%s:%s/get.php?username=%s&password=%s&type=m3u_plus&output=ts" % (
                    host, port, quote(user, safe=""), quote(pw, safe=""))
            ls.append("%s #%s" % (url, name))
            try:
                iptv_save(t, ls)
            except Exception as e:
                return self.json_({"ok": False, "error": str(e)}, 500)
            return self.json_({"ok": True})
        if path == "/api/emu":
            name, act = b.get("name"), b.get("action")
            emus = emu_list()
            if name not in [e["name"] for e in emus] or act not in ("restart", "switch", "stop"):
                return self.json_({"ok": False, "error": "bad request"}, 400)
            if act == "restart":
                cmd = "/etc/init.d/%s restart" % name
            elif act == "stop":
                cmd = "/etc/init.d/%s stop" % name
            else:
                others = [e["name"] for e in emus if e["running"] and e["name"] != name]
                cmd = "; ".join("/etc/init.d/%s stop" % o for o in others)
                cmd += ("; " if cmd else "") + "sleep 1; /etc/init.d/%s start" % name
                cmd += "; [ -L /etc/init.d/softcam ] && ln -sf /etc/init.d/%s /etc/init.d/softcam; echo switched" % name
            return self.json_({"ok": True, "job": start_job(cmd)})
        if path == "/api/lib_run":
            x = next((y for y in lib_items() if y.get("id") == b.get("id")), None)
            act = b.get("action")
            if not x:
                return self.json_({"ok": False, "error": "unknown item"}, 404)
            if x.get("pkg"):
                if not PKG_RE.match(x["pkg"]) or act not in ("install", "remove"):
                    return self.json_({"ok": False, "error": "bad request"}, 400)
                _inst["t"] = 0
                return self.json_({"ok": True, "job": start_job("opkg %s %s" % (act, x["pkg"]))})
            if act != "run" or not x.get("cmd"):
                return self.json_({"ok": False, "error": "bad request"}, 400)
            _inst["t"] = 0
            return self.json_({"ok": True, "job": start_job(x["cmd"])})
        if path == "/api/lib_save":
            title, cmd = str(b.get("title", "")).strip(), str(b.get("cmd", "")).strip()
            cat, desc, iid = b.get("cat"), str(b.get("desc", "")).strip()[:200], str(b.get("id", ""))
            if not (1 <= len(title) <= 60) or not (1 <= len(cmd) <= 1500) or cat not in LIB_CATS:
                return self.json_({"ok": False, "error": "bad fields"}, 400)
            items = lib_items()
            ex = next((y for y in items if y.get("id") == iid and not y.get("builtin")), None)
            if ex:
                ex.update({"title": title, "cat": cat, "cmd": cmd, "desc": desc})
            else:
                items.append({"id": "u_" + os.urandom(4).hex(), "title": title, "cat": cat, "cmd": cmd, "desc": desc, "builtin": False})
            lib_user_write(items)
            return self.json_({"ok": True})
        if path == "/api/lib_delete":
            items = lib_items()
            keep = [y for y in items if not (y.get("id") == b.get("id") and not y.get("builtin"))]
            lib_user_write(keep)
            return self.json_({"ok": True})
        if path == "/api/iptv_smart":
            p = it.parse_any(str(b.get("text", "")))
            if not p:
                return self.json_({"ok": False, "error": "couldn't read this IPTV line"}, 400)
            try:
                info = it.smart_add(p, str(b.get("name", "")))
            except Exception as e:
                return self.json_({"ok": False, "error": str(e)}, 500)
            job = None
            if b.get("bouquets") or p["kind"] == "m3u":
                title = str(b.get("name", "")).strip() or it.host_of(p)
                nested, lim = bool(b.get("nested", True)), max(0, min(300, int(b.get("series_limit", 30) or 0)))
                job = start_pyjob(lambda log: it.build(p, title, nested, lim, log))
            return self.json_({"ok": True, "info": info, "job": job})
        if path == "/api/iptv_bouquets":
            ls = iptv_lines(b.get("target"))
            try:
                i = int(b.get("index"))
                line = ls[i]
            except Exception:
                return self.json_({"ok": False, "error": "bad request"}, 400)
            url, _, tail = line.partition(" #")
            p = it.parse_any(url)
            if not p:
                return self.json_({"ok": False, "error": "no username/password in this line"}, 400)
            title = re.sub(r"^Name=", "", tail.strip()) or it.host_of(p)
            nested, lim = bool(b.get("nested", True)), max(0, min(300, int(b.get("series_limit", 30) or 0)))
            return self.json_({"ok": True, "job": start_pyjob(lambda log: it.build(p, title, nested, lim, log))})
        if path == "/api/iptv_plugin_install":
            if b.get("id") != "xstreamity":
                return self.json_({"ok": False, "error": "bad request"}, 400)
            cmd = ("wget -q --no-check-certificate https://raw.githubusercontent.com/kiddac/XStreamity/master/installer.sh "
                   "-O /tmp/xs_installer.sh && /bin/sh /tmp/xs_installer.sh; rm -f /tmp/xs_installer.sh")
            return self.json_({"ok": True, "job": start_job(cmd)})
        if path == "/api/iptv_check":
            ls = iptv_lines(b.get("target"))
            try:
                i = int(b.get("index"))
                if ls is None or not 0 <= i < len(ls):
                    raise ValueError("bad request")
                return self.json_({"ok": True, "info": xtream_check(ls[i])})
            except Exception as e:
                return self.json_({"ok": False, "error": str(e)[:200]})
        if path == "/api/iptv_del":
            t = b.get("target")
            ls = iptv_lines(t)
            try:
                i = int(b.get("index"))
                if ls is None or not 0 <= i < len(ls):
                    raise ValueError
            except Exception:
                return self.json_({"ok": False, "error": "bad request"}, 400)
            del ls[i]
            iptv_save(t, ls)
            return self.json_({"ok": True})
        if path == "/api/service":
            name, act = b.get("name"), b.get("action")
            if name not in scripts() or act not in ("start", "stop", "restart"):
                return self.json_({"ok": False, "error": "bad request"}, 400)
            return self.json_({"ok": True, "job": start_job("/etc/init.d/%s %s" % (name, act))})
        if path == "/api/file":
            rp = safe_path(str(b.get("path", "")))
            if not rp or not os.path.isfile(rp):
                return self.json_({"ok": False, "error": "not allowed"}, 403)
            try:
                try:
                    open(rp + ".bak", "wb").write(open(rp, "rb").read())
                except Exception:
                    pass
                with open(rp, "wb") as f:
                    f.write(str(b.get("content", "")).replace("\r\n", "\n").encode("utf-8"))
                return self.json_({"ok": True})
            except Exception as e:
                return self.json_({"ok": False, "error": str(e)}, 500)
        return self.json_({"ok": False, "error": "unknown"}, 404)


def main():
    get_pin()
    try:
        with open(PID_FILE, "w") as f:
            f.write(str(os.getpid()))
    except Exception:
        pass
    srv = Srv(("0.0.0.0", PORT), H)
    signal.signal(signal.SIGTERM, lambda *a: (srv.server_close(), os._exit(0)))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
