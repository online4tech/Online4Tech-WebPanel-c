# -*- coding: utf-8 -*-
# Online4Tech Web Panel - IPTV helpers (parse any line, add to plugins, build bouquets)
import os, re, json, urllib.request
from urllib.parse import quote, unquote, urlparse, parse_qs

E2 = os.environ.get("O4T_E2_DIR", "/etc/enigma2")
PLUGIN_BASE = os.environ.get("O4T_PLUGIN_BASE", "/usr/lib/enigma2/python/Plugins/Extensions")
PLUGINS = [("xstreamity", "XStreamity"), ("xklass", "XKlass")]
UA = {"User-Agent": "Mozilla/5.0"}
MAX_ITEMS = 40000
URL_RE = re.compile(r"https?://[^\s\"'<>|]+", re.I)


# ------------------------------------------------------------ parsing
def creds_from_url(url):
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
    return "%s://%s" % (u.scheme, u.netloc), user, pw


def _base(h):
    h = h.strip().rstrip("/")
    if not re.match(r"^https?://", h, re.I):
        h = "http://" + h
    u = urlparse(h)
    return "%s://%s" % (u.scheme, u.netloc) if u.netloc else None


def _looks_host(x):
    return bool(re.match(r"^(https?://)?([A-Za-z0-9\-]+\.)+[A-Za-z0-9\-]{2,}(:\d+)?(/\S*)?$", x)
                or re.match(r"^(https?://)?\d+\.\d+\.\d+\.\d+(:\d+)?(/\S*)?$", x))


def parse_any(text):
    """Accepts almost any way people paste an IPTV line. Returns
    {'kind':'xtream','base','user','pw'} or {'kind':'m3u','url'} or None."""
    t = (text or "").strip()
    if not t or len(t) > 3000:
        return None
    urls = URL_RE.findall(t)
    for u in urls:                                   # 1) link that carries user/pass
        c = creds_from_url(u)
        if c:
            return {"kind": "xtream", "base": c[0], "user": c[1], "pw": c[2]}

    def lab(names):
        m = re.search(r"(?i)(?:^|[\s,;|])(?:%s)\s*[:=]\s*([^\s,;|]+)" % names, t)
        return m.group(1) if m else None
    user = lab("username|user|login")                 # 2) labelled fields
    pw = lab("password|pass|pwd")
    host = lab("server|host|portal|panel|dns|url|link") or (urls[0] if urls else None)
    if host and user and pw:
        b = _base(host)
        if b:
            return {"kind": "xtream", "base": b, "user": user, "pw": pw}
    m = re.search(r"([^\s:@/]+):([^\s@/]+)@((?:[A-Za-z0-9\-]+\.)+[A-Za-z0-9\-]+(?::\d+)?)", t)
    if m:                                             # 3) user:pass@host
        return {"kind": "xtream", "base": "http://" + m.group(3), "user": m.group(1), "pw": m.group(2)}
    toks = [x for x in re.split(r"[\s|,;]+", t) if x]  # 4) host user pass
    if len(toks) == 3 and _looks_host(toks[0]):
        b = _base(toks[0])
        if b:
            return {"kind": "xtream", "base": b, "user": toks[1], "pw": toks[2]}
    if urls:                                          # 5) plain M3U link
        return {"kind": "m3u", "url": urls[0]}
    return None


def host_of(p):
    return urlparse(p["base"] if p["kind"] == "xtream" else p["url"]).netloc


def get_url(p):
    return "%s/get.php?username=%s&password=%s&type=m3u_plus&output=ts" % (
        p["base"], quote(p["user"], safe=""), quote(p["pw"], safe=""))


# ------------------------------------------------------------ plugins
def plugins_status():
    out = []
    for pid, folder in PLUGINS:
        inst = os.path.isdir(os.path.join(PLUGIN_BASE, folder))
        out.append({"id": pid, "name": folder, "installed": inst})
    return out


def _add_line(pid, url, name):
    folder = os.path.join(E2, pid)
    os.makedirs(folder, exist_ok=True)
    f = os.path.join(folder, "playlists.txt")
    lines = open(f, encoding="utf-8", errors="replace").read().splitlines() if os.path.exists(f) else []
    key = creds_from_url(url)
    for l in lines:
        c = creds_from_url(l.partition(" #")[0]) if l.startswith("http") else None
        if c and key and c[0].lower() == key[0].lower() and c[1] == key[1] and c[2] == key[2]:
            return "exists"
    if os.path.exists(f):
        try:
            open(f + ".bak", "wb").write(open(f, "rb").read())
        except Exception:
            pass
    lines.append("%s #%s" % (url, name))
    with open(f, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return "added"


def smart_add(p, name):
    name = re.sub(r"[^\w .\-]", " ", name or "", flags=re.U).strip()[:40] or host_of(p)
    res = {"kind": p["kind"], "host": host_of(p), "user": p.get("user", ""), "added": [],
           "existing": [], "created": False, "note": ""}
    if p["kind"] != "xtream":
        res["note"] = "Plain M3U link: XStreamity / XKlass need username + password, so favourites are built from it directly."
        return res
    url = get_url(p)
    targets = [x["id"] for x in plugins_status() if x["installed"]]
    if not targets:
        targets, res["created"] = ["xstreamity"], True
    for t in targets:
        (res["added"] if _add_line(t, url, name) == "added" else res["existing"]).append(t)
    return res


# ------------------------------------------------------------ bouquets
def _slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:24] or "iptv"


def _clean(s):
    return re.sub(r"[\r\n\t:]+", " ", str(s)).strip() or "-"


def _xt(base, user, pw, action, **kw):
    url = "%s/player_api.php?username=%s&password=%s&action=%s" % (
        base, quote(user, safe=""), quote(pw, safe=""), action)
    for k, v in kw.items():
        url += "&%s=%s" % (k, quote(str(v)))
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


class Builder(object):
    KINDS = (("live", "LIVE"), ("vod", "VOD"), ("series", "SERIES"))

    def __init__(self, title, nested, log):
        self.title, self.nested, self.log = title, nested, log
        self.slug = _slug(title)
        self.parts = dict((k, []) for k, _ in self.KINDS)   # kind -> list of lines
        self.count, self.nsub, self.files = 0, 0, []
        self.clean_old()

    def w(self, fn, name, body):
        with open(os.path.join(E2, fn), "w", encoding="utf-8") as f:
            f.write("#NAME %s\n%s" % (name, body))
        self.files.append(fn)

    def clean_old(self):
        pre = ("userbouquet.o4t_%s_" % self.slug, "subbouquet.o4t_%s_" % self.slug)
        try:
            for fn in os.listdir(E2):
                if fn.startswith(pre):
                    os.remove(os.path.join(E2, fn))
        except Exception:
            pass
        bt = os.path.join(E2, "bouquets.tv")
        if os.path.exists(bt):
            keep = [l for l in open(bt, encoding="utf-8", errors="replace").read().splitlines()
                    if not any(p in l for p in pre)]
            open(bt, "w", encoding="utf-8").write("\n".join(keep) + "\n")

    @staticmethod
    def service(url, name, sid):
        ref = quote(url, safe="/").replace("%3A", "%3a")
        n = _clean(name)
        return "#SERVICE 4097:0:1:%X:0:0:0:0:0:0:%s:%s\n#DESCRIPTION %s\n" % (sid, ref, n, n)

    def category(self, kind, cat, entries):
        if not entries or self.count >= MAX_ITEMS:
            return
        body = ""
        for name, url in entries:
            self.count += 1
            body += self.service(url, name, self.count)
        cat = _clean(cat)
        if self.nested:
            self.nsub += 1
            fn = "subbouquet.o4t_%s_%s_%d.tv" % (self.slug, kind, self.nsub)
            self.w(fn, cat, body)
            self.parts[kind].append('#SERVICE 1:7:1:0:0:0:0:0:0:0:FROM BOUQUET "%s" ORDER BY bouquet\n#DESCRIPTION %s\n' % (fn, cat))
        else:
            self.parts[kind].append("#SERVICE 1:64:0:0:0:0:0:0:0:0:\n#DESCRIPTION ---- %s ----\n%s" % (cat, body))
        self.log("  %s / %s: %d" % (kind, cat, len(entries)))

    def finish(self):
        mains = []
        for kind, label in self.KINDS:
            if self.parts[kind]:
                fn = "userbouquet.o4t_%s_%s.tv" % (self.slug, kind)
                self.w(fn, "%s | %s" % (self.title, label), "".join(self.parts[kind]))
                mains.append(fn)
        bt = os.path.join(E2, "bouquets.tv")
        text = open(bt, encoding="utf-8", errors="replace").read() if os.path.exists(bt) else "#NAME Bouquets (TV)\n"
        if os.path.exists(bt) and not os.path.exists(bt + ".o4t.bak"):
            open(bt + ".o4t.bak", "w", encoding="utf-8").write(text)
        lines = text.splitlines()
        for fn in mains:
            lines.append('#SERVICE 1:7:1:0:0:0:0:0:0:0:FROM BOUQUET "%s" ORDER BY bouquet' % fn)
        open(bt, "w", encoding="utf-8").write("\n".join(lines) + "\n")
        self.log("Bouquets: %s | channels: %d" % (", ".join(mains) or "none", self.count))
        reload_bouquets(self.log)


def reload_bouquets(log):
    try:
        urllib.request.urlopen("http://127.0.0.1/web/servicelistreload?mode=2", timeout=8).read()
        log("Favourites reloaded.")
    except Exception:
        log("Done. Restart the GUI (Commands > Restart GUI) to see the new favourites.")


def build_xtream(p, title, nested, series_limit, log):
    base, user, pw = p["base"], p["user"], p["pw"]
    qu, qp = quote(user, safe=""), quote(pw, safe="")
    b = Builder(title, nested, log)
    log("Live ...")
    for c in _xt(base, user, pw, "get_live_categories") or []:
        ss = _xt(base, user, pw, "get_live_streams", category_id=c.get("category_id", ""))
        b.category("live", c.get("category_name", "-"), [
            (s.get("name", "-"), "%s/live/%s/%s/%s.ts" % (base, qu, qp, s.get("stream_id")))
            for s in (ss or []) if s.get("stream_id")])
    log("VOD ...")
    for c in _xt(base, user, pw, "get_vod_categories") or []:
        ss = _xt(base, user, pw, "get_vod_streams", category_id=c.get("category_id", ""))
        b.category("vod", c.get("category_name", "-"), [
            (s.get("name", "-"), "%s/movie/%s/%s/%s.%s" % (base, qu, qp, s.get("stream_id"), s.get("container_extension") or "mp4"))
            for s in (ss or []) if s.get("stream_id")])
    if series_limit > 0:
        log("Series (first %d series) ..." % series_limit)
        left = series_limit
        for c in _xt(base, user, pw, "get_series_categories") or []:
            if left <= 0:
                break
            ents = []
            for s in (_xt(base, user, pw, "get_series", category_id=c.get("category_id", "")) or [])[:left]:
                left -= 1
                try:
                    eps = (_xt(base, user, pw, "get_series_info", series_id=s.get("series_id")) or {}).get("episodes") or {}
                except Exception:
                    continue
                if isinstance(eps, list):
                    eps = {"1": eps}
                for sn in sorted(eps, key=lambda x: int(x) if str(x).isdigit() else 0):
                    for e in eps[sn]:
                        ents.append(("%s S%02dE%02d" % (s.get("name", "-"), int(sn) if str(sn).isdigit() else 0,
                                                       int(e.get("episode_num") or 0)),
                                     "%s/series/%s/%s/%s.%s" % (base, qu, qp, e.get("id"), e.get("container_extension") or "mp4")))
            b.category("series", c.get("category_name", "-"), ents)
    else:
        log("Series skipped (limit = 0).")
    b.finish()


def build_m3u(url, title, nested, log):
    b = Builder(title, nested, log)
    groups = dict((k, {}) for k, _ in Builder.KINDS)
    name = group = None
    n = 0
    log("Downloading M3U ...")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        for raw in r:
            line = raw.decode("utf-8", "replace").strip()
            if line.startswith("#EXTINF"):
                m = re.search(r'group-title="([^"]*)"', line)
                group = m.group(1) if m else "Other"
                name = line.rsplit(",", 1)[-1].strip() if "," in line else "-"
            elif line and not line.startswith("#") and name is not None and n < MAX_ITEMS:
                kind = "vod" if "/movie/" in line else "series" if "/series/" in line else "live"
                groups[kind].setdefault(group or "Other", []).append((name, line))
                n += 1
                name = None
    for kind, _ in Builder.KINDS:
        for g in sorted(groups[kind]):
            b.category(kind, g, groups[kind][g])
    b.finish()


def build(p, title, nested, series_limit, log):
    if p["kind"] == "xtream":
        build_xtream(p, title, nested, series_limit, log)
    else:
        build_m3u(p["url"], title, nested, log)
