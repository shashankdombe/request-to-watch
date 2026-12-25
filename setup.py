#!/usr/bin/env python3
"""Set up and check the apps. install.sh and check.sh run this as root. It never prints a password or key.

  setup.py prepare   before the start: check .env, make folders, passwords and keys, write the first logins
  setup.py connect   after the start: set the logins and connect the apps through their own APIs
  setup.py check     test everything; prints PASS or FAIL lines and changes nothing
  setup.py add LINK  hand a film from archive.org to Radarr; add-film.sh runs this
  setup.py own-logins   only before going back to 1.0.1 (see docs/MAINTENANCE.md): Bazarr and qBittorrent ask people themselves again
Both prepare and connect are safe to run again. What .env says wins over a change made in an app's own screen.
"""
import base64, hashlib, http.client, http.cookiejar, json, os, re, secrets, shutil, socket, ssl, subprocess, sys, time, unicodedata
import urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = "request-to-watch"
MADE = "# Made by install.sh. Below this line, change nothing but ADMIN_PASSWORD (see docs/MAINTENANCE.md)."
USER = "admin"
ARRS = {"radarr": (7878, "v3"), "sonarr": (8989, "v3"), "prowlarr": (9696, "v1")}
PORTS = {"home": 3000, "seerr": 5055, **{a: p for a, (p, _) in ARRS.items()}, "bazarr": 6767, "qbittorrent": 8080, "jellyfin": 8096}
FOLDER = {"radarr": "/data/Movies", "sonarr": "/data/TV"}
KEEP_FREE = 20_000   # MB on the media disk; below that nothing is imported
PROFILES = {"Normal": 1080, "4K": 2160}   # name and best height; the first is the default in Seerr
SIZES = {720: (15, 45), 1080: (25, 60), 2160: (60, 150)}   # smallest and best copy in MB per minute; smaller ones look blurred. The largest is in .env
SCAN, SCAN_1_0 = "0 */5 * * * *", "0 0 * * * *"   # how often Seerr looks for new films in Jellyfin; version 1.0 did it hourly
STANDARD = {"Any", "SD", "HD-720p", "HD-1080p", "Ultra-HD", "HD - 720p/1080p"}   # the apps' own profiles, removed when unused
NEVER = {"WORKPRINT", "CAM", "TELESYNC", "TELECINE", "REGIONAL", "DVDSCR", "BR-DISK", "Raw-HD"}   # cinema copies, raw discs
SUBTITLE_SOURCES = ["subtitlecat", "subvault", "tvsubtitles"]   # they need no account
ARCHIVE = "Internet Archive"
VIDEO = (".mp4", ".mkv", ".avi", ".m4v", ".mpg", ".mpeg", ".ogv", ".webm", ".mov")
OUR_NAME = "request-to-watch/1.1 (+https://github.com/shashankdombe/request-to-watch)"   # what archive.org sees from add-film.sh


def stop(text: str):
    raise SystemExit(f"FAIL {text}")


# ---------------------------------------------------------------- .env

def read_env() -> dict:
    values = {}
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            values[key.strip()] = re.sub(r"\s+#.*$", "", value).strip().strip("\"'")
    return values


def checked_env() -> dict:
    """The person's part of .env; every wrong value stops with one sentence."""
    if not (ROOT / ".env").exists():
        stop("there is no .env yet. Run: cp .env.example .env    then fill in MEDIA and ADDRESS")
    e = read_env()

    def need(key, pattern, hint):
        if not re.fullmatch(pattern, e.get(key, "")):
            stop(f".env: {key}={e.get(key, '')} is not right. {hint}")

    need("MEDIA", r"/[^\s:\"'$]*[^\s:\"'$/]", "Give a full path without spaces, for example /srv/media")
    if ROOT in (Path(e["MEDIA"]), *Path(e["MEDIA"]).parents):
        stop(f".env: MEDIA={e['MEDIA']} is inside this project's folder, where uninstalling could delete your films. Give another folder")
    need("ADDRESS", r"[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?", "Give the IP address or name of this machine, without http:// and port")
    need("TZ", r"[A-Za-z0-9_+/-]+", "Example: Europe/Berlin")
    if Path("/usr/share/zoneinfo").is_dir() and not Path("/usr/share/zoneinfo", e["TZ"]).is_file():
        stop(f".env: TZ={e['TZ']} is not a known time zone. Example: Europe/Berlin")
    for key in ("PUID", "PGID"):
        need(key, r"[1-9]\d{0,8}", "Give the number that `id -u` (PUID) or `id -g` (PGID) shows; not 0")
    need("JELLYFIN", r"bundled|https?://[A-Za-z0-9.-]+(:\d+)?", "Write bundled, or an address such as http://192.0.2.20:8096")
    need("SUBTITLES", r"[a-z]{2}(,[a-z]{2})*", "Two-letter codes with commas, for example en,de")
    for key in ("MAX_MB_PER_MINUTE", "MAX_MB_PER_MINUTE_4K"):
        need(key, r"[1-9]\d*", "Give a whole number")
    need("UPLOAD_LIMIT", r"\d+", "Give a whole number in KB per second; 0 means no limit")
    need("INTERNET_ARCHIVE", r"on|off", "Write on or off")
    ports = [f"PORT_{a.upper()}" for a in PORTS]
    for key in ports:
        need(key, r"[1-9]\d{0,4}", "Give a port number")
        if int(e[key]) > 65535:
            stop(f".env: {key}={e[key]} is not right. The highest port number is 65535")
    if len({e[k] for k in ports}) < len(ports):
        stop(".env: two of the PORT_ lines have the same number")
    if bool(e.get("TLS_CERT")) != bool(e.get("TLS_KEY")):
        stop(".env: fill in both TLS_CERT and TLS_KEY, or neither")
    for key in ("TLS_CERT", "TLS_KEY"):
        if e.get(key) and not Path(e[key]).is_file():
            stop(f".env: {key}={e[key]} is not there")
    if e.get("TLS_CERT"):
        try:
            ssl.create_default_context(ssl.Purpose.CLIENT_AUTH).load_cert_chain(e["TLS_CERT"], e["TLS_KEY"], password="")
        except (ssl.SSLError, OSError, ValueError):
            stop(".env: TLS_CERT and TLS_KEY are not a certificate and its own key in PEM format without a password")
    if e["JELLYFIN"] != "bundled" and re.search(r"//(localhost|127\.)", e["JELLYFIN"]):
        stop(".env: JELLYFIN needs the address that other devices use; localhost means something else inside a container")
    return e


def write(path: Path, text: str, uid: int, gid: int, mode: int) -> None:
    """Put a new file in place of the old one. Never writes through a link: an app that was broken into could lay one towards the system's own files."""
    if path.parent.is_symlink():
        stop(f"{path.parent} is a link, which is not right. Remove it and run this again")
    new = path.with_name(f".{path.name}.{secrets.token_hex(6)}")
    fd = os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)
        os.fchown(fd, uid, gid)
        os.fchmod(fd, mode)
    os.replace(new, path)


def complete_env(e: dict) -> dict:
    """Add what the person doesn't choose: password, keys, and values that follow from the rest."""
    made = {"ADMIN_PASSWORD": secrets.token_urlsafe(18), "HOMEPAGE_AUTH_SECRET": secrets.token_hex(32),
            **{f"{a}_API_KEY": secrets.token_hex(16) for a in ("RADARR", "SONARR", "PROWLARR", "BAZARR")}}
    seerr = ROOT / "config/seerr/settings.json"   # with version 1.0, Seerr made its own key; that one stays
    made["SEERR_API_KEY"] = json.loads(seerr.read_text())["main"]["apiKey"] if seerr.exists() else secrets.token_hex(16)
    made = {k: e.get(k) or v for k, v in made.items()}   # never replaces a value that is in use
    bundled, https = e["JELLYFIN"] == "bundled", bool(e.get("TLS_CERT"))
    link = f"{'https' if https else 'http'}://{e['ADDRESS']}:{e['PORT_JELLYFIN']}" if bundled else e["JELLYFIN"]
    made.update(SCHEME="https" if https else "http", TLS="tls /certs/tls.crt /certs/tls.key" if https else "",
                COOKIE="; Secure" if https else "", COMPOSE_FILE="compose.yaml:compose.jellyfin.yaml" if bundled else "compose.yaml",
                JELLYFIN_LINK=link, JELLYFIN_CHECK=("http://jellyfin:8096" if bundled else link) + "/health")
    path = ROOT / ".env"
    own = path.read_text().split(MADE)[0].rstrip("\n")
    owner = path.stat()
    write(path, f"{own}\n\n{MADE}\n" + "".join(f"{k}={v}\n" for k, v in made.items()), owner.st_uid, owner.st_gid, 0o600)
    return {**e, **made}


# ---------------------------------------------------------------- prepare

def docker(*args) -> str:
    return subprocess.run(["docker", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def check_ports(e: dict) -> None:
    ours = docker("ps", "--filter", f"label=com.docker.compose.project={PROJECT}", "--format", "{{.Ports}}")
    for app in PORTS:
        port = int(e[f"PORT_{app.upper()}"])
        if (app == "jellyfin" and e["JELLYFIN"] != "bundled") or f":{port}->" in ours:
            continue
        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("0.0.0.0", port))
            except OSError:
                stop(f"port {port} is already used by another program. Choose another number for PORT_{app.upper()} in .env")


MEDIA_TEST = """
import os, sys
base = sys.argv[1]
for name in ("Movies", "TV", "_downloads", "_downloads/_deleted") * (sys.argv[2] == "make"):
    os.makedirs(os.path.join(base, name), exist_ok=True)
for name, app in (("Movies", "Radarr"), ("TV", "Sonarr")) * (sys.argv[2] == "make"):   # Jellyfin skips an empty folder and would never notice the first film in it
    if not os.listdir(os.path.join(base, name)):
        with open(os.path.join(base, name, "about.txt"), "w") as f:
            f.write(app + " puts finished files here. Keep this file: Jellyfin doesn't watch an empty folder.\\n")
a, b = os.path.join(base, "_downloads", ".write-test"), os.path.join(base, "Movies", ".write-test")
for path in (a, b):
    if os.path.lexists(path): os.remove(path)
    open(path, "w").close(); os.remove(path)
open(a, "w").close()
try: os.link(a, b); os.remove(b)
except OSError: print("no hard links")
os.remove(a)
"""


def test_media(e: dict, task: str = "test") -> str:
    """Write in the folders as the user of the apps, after making them if task is "make"; "" or what is wrong."""
    r = subprocess.run([sys.executable, "-c", MEDIA_TEST, e["MEDIA"], task], cwd="/", user=int(e["PUID"]), group=int(e["PGID"]),
                       extra_groups=[], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else (r.stderr.strip().splitlines() or ["unknown error"])[-1]


def prepare() -> None:
    e = checked_env()
    version = docker("version", "--format", "{{.Server.Version}}")
    if int(re.match(r"\d*", version)[0] or 0) < 28:   # since 28, Docker itself keeps other machines from the apps behind Caddy
        stop(f"Docker 28 or newer is needed, and this is {version}: with an older one, other devices could get past the sign-in. Update Docker first; nothing was changed")
    check_ports(e)
    uid, gid, media = int(e["PUID"]), int(e["PGID"]), Path(e["MEDIA"])
    if media.exists() and not media.is_dir():
        stop(f".env: MEDIA={media} is a file. Give a folder")
    if not media.exists():
        try:
            media.mkdir(parents=True)
            os.chown(media, uid, gid)
        except OSError as err:
            stop(f".env: MEDIA={media} can't be made ({err.strerror}). Give a folder on a disk that can be written to")
    if (problem := test_media(e, "make")) == "no hard links":
        print(f"NOTE {media} can't make hard links, so every film is copied after its download; that takes longer")
    elif problem:
        stop(f"the user {uid} can't write in {media} ({problem}). If the films belong to another user, correct PUID and PGID in .env; "
             f"is it a disk or network folder, see that it is mounted; otherwise give the folder to that user: sudo chown -R {uid}:{gid} {media}")
    if shutil.which("getenforce") and subprocess.run(["getenforce"], capture_output=True, text=True).stdout.strip() == "Enforcing":
        print("NOTE SELinux is on. That was not tested; it may keep the apps out of their folders")

    e = complete_env(e)
    config = ROOT / "config"
    for name in ("seerr", "radarr", "sonarr", "prowlarr", "bazarr", "qbittorrent", "homepage", "jellyfin/config", "jellyfin/cache", "caddy"):
        (config / name).mkdir(parents=True, exist_ok=True)
        os.chown(config / name, *((0, 0) if name == "caddy" else (uid, gid)))
    config.chmod(0o700)   # the apps keep keys in files that everyone may read
    certs = ROOT / "certs"
    certs.mkdir(exist_ok=True)
    certs.chmod(0o700)
    if e.get("TLS_CERT"):
        write(certs / "tls.crt", Path(e["TLS_CERT"]).read_text(), 0, 0, 0o600)
        write(certs / "tls.key", Path(e["TLS_KEY"]).read_text(), 0, 0, 0o600)

    changed = False
    for name in ("settings.yaml", "services.yaml", "bookmarks.yaml", "widgets.yaml", "custom.css", "custom.js"):
        page, copy = ROOT / "homepage" / name, config / "homepage" / name
        text = page.read_text() if page.exists() else "# none\n"
        if not copy.exists() or copy.read_text() != text:
            write(copy, text, uid, gid, 0o644)
            changed = True
    if changed and docker("compose", "ps", "-q", "homepage"):
        docker("compose", "restart", "homepage")   # it reads its pages at start

    pw = e["ADMIN_PASSWORD"].encode()
    conf = config / "qbittorrent/qBittorrent/qBittorrent.conf"
    if not conf.exists():
        conf.parent.mkdir(exist_ok=True)
        os.chown(conf.parent, uid, gid, follow_symlinks=False)
        salt = secrets.token_bytes(16)
        hashed = base64.b64encode(salt).decode() + ":" + base64.b64encode(hashlib.pbkdf2_hmac("sha512", pw, salt, 100000, 64)).decode()
        # PreadPwrite keeps files open. "Posix" opens them again for every small write: on a network share that gave 1.5 instead of 40 MB/s
        write(conf, f"""[AutoRun]
enabled=false

[BitTorrent]
Session\\DefaultSavePath=/data/_downloads
Session\\DiskIOType=PreadPwrite
Session\\Port=6881

[LegalNotice]
Accepted=true

[Network]
PortForwardingEnabled=false

[Preferences]
WebUI\\Address=*
WebUI\\AuthSubnetWhitelistEnabled=false
WebUI\\HostHeaderValidation=false
WebUI\\LocalHostAuth=true
WebUI\\Password_PBKDF2="@ByteArray({hashed})"
WebUI\\ServerDomains=*
WebUI\\Username={USER}
""", uid, gid, 0o600)
    conf = config / "bazarr/config/config.yaml"
    if not conf.exists():
        conf.parent.mkdir(exist_ok=True)
        os.chown(conf.parent, uid, gid, follow_symlinks=False)
        salt = secrets.token_hex(8)
        digest = hashlib.pbkdf2_hmac("sha256", pw, salt.encode(), 600000).hex()
        write(conf, f"auth:\n  apikey: '{e['BAZARR_API_KEY']}'\n  password: 'pbkdf2:sha256:600000${salt}${digest}'\n  type: form\n  username: {USER}\n",
              uid, gid, 0o600)
    print("folders, password and keys are in place")


# ---------------------------------------------------------------- talking to the apps

E = {}   # the finished .env, read by connect and check


def url(app: str) -> str:
    """The app's address on this machine, without Caddy in between."""
    try:
        ip = docker("inspect", "-f", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", f"{PROJECT}-{app}-1")
    except subprocess.CalledProcessError:
        ip = ""
    if "." not in ip:   # Docker says "invalid IP" for a stopped container
        stop(f"{app} is not running")
    return f"http://{ip}:{PORTS[app]}"


def outside(app: str) -> str:
    """The address that people open."""
    return f"{E['SCHEME']}://{E['ADDRESS']}:{E['PORT_' + app.upper()]}"


def browser():
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def call(target: str, data=None, headers=None, method=None, opener=None, timeout=120):
    """One request; returns (status, final URL, text) for error statuses too."""
    req = urllib.request.Request(target, data=data, headers=headers or {}, method=method)
    try:
        with (opener or urllib.request.build_opener()).open(req, timeout=timeout) as r:
            return r.status, r.geturl(), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as err:
        return err.code, err.url, err.read().decode("utf-8", "replace")


def ask(target: str, data=None, headers=None, method=None, opener=None):
    """A JSON request that must work; returns the JSON answer."""
    body = None if data is None else json.dumps(data).encode()
    try:
        status, _, text = call(target, body, {"Content-Type": "application/json", **(headers or {})}, method, opener)
    except (OSError, http.client.HTTPException):
        stop(f"{urllib.parse.urlsplit(target).netloc} doesn't answer. Try again later")
    if status >= 300:
        errors = json.loads(text) if text.startswith("[") else [{"errorMessage": text[:200]}]
        stop(f"{urllib.parse.urlsplit(target).path}: HTTP {status} " + "; ".join(f"{x.get('propertyName', '')} {x.get('errorMessage', '')}" for x in errors))
    try:
        return json.loads(text) if text else None
    except ValueError:
        stop(f"{urllib.parse.urlsplit(target).netloc} gave an unexpected answer. Try again later")


def api(app: str, path: str, data=None, method=None):
    """Radarr, Sonarr or Prowlarr, with its key."""
    return ask(f"{url(app)}/api/{ARRS[app][1]}/{path}", data, {"X-Api-Key": E[f"{app.upper()}_API_KEY"]}, method)


def wait_up(app: str, path: str = "/") -> None:
    for _ in range(90):
        try:
            if call(url(app) + path, timeout=5)[0] < 500:
                return
        except OSError:
            pass
        time.sleep(2)
    stop(f"{app} doesn't answer after 3 minutes. See: sudo docker compose logs --tail 50 {app}")


# ---------------------------------------------------------------- connect

def provider(app: str, kind: str, implementation: str, name: str, values: dict, **top) -> None:
    """Create or update a download client, application or search source from the app's own template. Saving runs the app's own test."""
    current = next((x for x in api(app, kind) if x["name"] == name), None)
    item = current or next(x for x in api(app, f"{kind}/schema")
                           if x["implementation"] == implementation and (implementation != "Cardigann" or x["name"] == name))
    for field in item["fields"]:
        if field["name"] in values:
            field["value"] = values[field["name"]]
    item.update(top, name=name)
    api(app, f"{kind}/{current['id']}" if current else kind, item, "PUT" if current else "POST")


def qbittorrent():
    """Log in to qBittorrent; returns a function that sends one command and gives back the answer."""
    base, opener = url("qbittorrent"), browser()

    def post(path, **fields):
        status, _, text = call(f"{base}/api/v2/{path}", urllib.parse.urlencode(fields).encode(), {"Referer": base}, opener=opener)
        if path == "auth/login" and status >= 300:
            stop("qBittorrent refuses the password of .env. If you changed ADMIN_PASSWORD: put the old one back, run ./install.sh, then change it again. "
                 "Otherwise: sudo docker compose restart qbittorrent, then ./install.sh")
        if status >= 300 and status != 409:   # 409: the category exists
            stop(f"qbittorrent {path}: HTTP {status}")
        return text

    post("auth/login", username=USER, password=E["ADMIN_PASSWORD"])
    return post


def apps_network() -> str:
    return ",".join(docker("network", "inspect", "-f", "{{range .IPAM.Config}}{{.Subnet}} {{end}}", f"{PROJECT}_apps").split())


def connect_qbittorrent() -> None:
    wait_up("qbittorrent")
    post = qbittorrent()
    limit = int(E["UPLOAD_LIMIT"]) * 1024
    post("app/setPreferences", json=json.dumps({
        "save_path": "/data/_downloads", "queueing_enabled": True, "max_active_downloads": 5, "max_active_torrents": 8,   # 8 in all: 5 and the 3 uploads
        "dont_count_slow_torrents": True,   # a download without sharers doesn't hold up the others
        "disk_io_type": 4,   # PreadPwrite, see prepare(); a change counts from the next start of qBittorrent
        "up_limit": limit, "alt_up_limit": limit,
        "max_ratio_enabled": True, "max_ratio": 0, "max_seeding_time_enabled": True, "max_seeding_time": 0,
        "max_ratio_act": 0,   # stop sharing once finished; Radarr and Sonarr then remove the download after its import
        "upnp": False,
        # people sign in on Homepage, and only Caddy, the other apps and this machine itself can reach qBittorrent. Its password stays for Radarr, Sonarr and Homepage
        "web_ui_password": E["ADMIN_PASSWORD"], "bypass_auth_subnet_whitelist_enabled": True, "bypass_auth_subnet_whitelist": apps_network()}))
    for category in FOLDER:
        post("torrents/createCategory", category=category, savePath="")
    print("qBittorrent is ready")


def quality_profile(app: str, name: str) -> int:
    """The best height first, then lower ones; SD and unknown last, because free films are often only there like that. Per height all good copies
    (web, Blu-ray) share one rank, so the one that most people share wins, then the one nearest to the best size. TV recordings rank just below.
    Upgrades stop at the first good copy of the best height."""
    best = PROFILES[name]
    current = next((p for p in api(app, "qualityprofile") if p["name"] == name), None)
    profile = current or api(app, "qualityprofile/schema")
    every = [q["quality"] for item in profile["items"] for q in item["items"] or [item]]
    one = lambda q, allowed: {"quality": q, "items": [], "allowed": allowed}
    never = [one(q, False) for q in every if q["name"] in NEVER]
    ranks = [one(q, True) for q in sorted(every, key=lambda q: q["resolution"]) if q["resolution"] not in SIZES and q["name"] not in NEVER]
    for height in SIZES:
        same = [q for q in every if q["resolution"] == height and q["name"] not in NEVER]
        ranks += [one(q, height <= best) for q in same if q["name"].startswith("HDTV")]
        ranks.append({"id": 1000 + height, "name": f"{height}p", "allowed": height <= best,
                      "items": [one(q, height <= best) for q in same if not q["name"].startswith("HDTV")]})
    profile.update(name=name, upgradeAllowed=True, cutoff=1000 + best, items=never + ranks)   # last is best
    return api(app, f"qualityprofile/{current['id']}" if current else "qualityprofile", profile, "PUT" if current else "POST")["id"]


def connect_arr(app: str) -> int:
    category = "movieCategory" if app == "radarr" else "tvCategory"
    provider(app, "downloadclient", "QBittorrent", "qBittorrent",
             {"host": "qbittorrent", "port": 8080, "username": USER, "password": E["ADMIN_PASSWORD"], category: app},
             enable=True, removeCompletedDownloads=True, removeFailedDownloads=True)
    media = api(app, "config/mediamanagement")
    media.update(copyUsingHardlinks=True, minimumFreeSpaceWhenImporting=KEEP_FREE, skipFreeSpaceCheckWhenImporting=False,
                 recycleBin="/data/_downloads/_deleted", recycleBinCleanupDays=30)
    api(app, f"config/mediamanagement/{media['id']}", media, "PUT")
    if FOLDER[app] not in [r["path"].rstrip("/") for r in api(app, "rootfolder")]:
        api(app, "rootfolder", {"path": FOLDER[app]})
    sizes = api(app, "qualitydefinition")
    for size in sizes:
        low, best = SIZES.get(size["quality"]["resolution"], (0, 95))
        most = int(E["MAX_MB_PER_MINUTE_4K" if size["quality"]["resolution"] == 2160 else "MAX_MB_PER_MINUTE"])
        size.update(minSize=min(low, most // 2), preferredSize=min(best, most), maxSize=most)
    api(app, "qualitydefinition/update", sizes, "PUT")
    profiles = {name: quality_profile(app, name) for name in PROFILES}
    # the standard profiles only invite a wrong choice in Seerr, and some of them accept cinema copies
    users = ("movie", "collection", "importlist") if app == "radarr" else ("series", "importlist")
    used = {t["qualityProfileId"] for kind in users for t in api(app, kind)}
    for other in api(app, "qualityprofile"):
        if other["name"] in STANDARD and other["id"] not in used:
            api(app, f"qualityprofile/{other['id']}", method="DELETE")
    print(f"{app.capitalize()} is ready")
    return next(iter(profiles.values()))


def connect_prowlarr() -> None:
    for app in FOLDER:
        provider("prowlarr", "applications", app.capitalize(), app.capitalize(),
                 {"prowlarrUrl": "http://prowlarr:9696", "baseUrl": f"http://{app}:{PORTS[app]}", "apiKey": E[f"{app.upper()}_API_KEY"]}, syncLevel="fullSync")
    print("Prowlarr is ready")


def bazarr(path: str):
    return ask(url("bazarr") + path, headers={"X-API-KEY": E["BAZARR_API_KEY"]})


def set_bazarr(fields: list) -> None:
    status, _, body = call(url("bazarr") + "/api/system/settings", urllib.parse.urlencode(fields).encode(), {"X-API-KEY": E["BAZARR_API_KEY"]})
    if status >= 300:
        stop(f"Bazarr's settings: HTTP {status} {body[:200]}")


def own_logins() -> None:
    """Version 1.0.1 doesn't switch these on again by itself, and its Caddy asks nobody."""
    qbittorrent()("app/setPreferences", json=json.dumps({"bypass_auth_subnet_whitelist_enabled": False}))
    set_bazarr([("settings-auth-type", "form"), ("settings-auth-username", USER), ("settings-auth-password", E["ADMIN_PASSWORD"])])
    print("Bazarr and qBittorrent ask for the password themselves again. Go on with the next step in docs/MAINTENANCE.md")


def connect_bazarr() -> None:
    wait_up("bazarr")
    languages = E["SUBTITLES"].split(",")
    known = {x["code2"]: x for x in bazarr("/api/system/languages")}
    if unknown := [c for c in languages if c not in known]:
        stop(f".env: SUBTITLES has a code that Bazarr doesn't know: {', '.join(unknown)}")
    item = {"audio_exclude": "False", "audio_only_include": "False", "hi": "False", "forced": "False"}
    profile = {"profileId": 1, "name": "Subtitles", "cutoff": None, "mustContain": [], "mustNotContain": [],
               "originalFormat": None, "tag": None, "items": [{"id": n, "language": c, **item} for n, c in enumerate(languages, 1)]}
    # keep what was added in Bazarr itself: other profiles, their languages, and subtitle sources
    others = [p for p in bazarr("/api/system/languages/profiles") if p["profileId"] != 1]
    enabled = dict.fromkeys([*languages, *(c for c, x in known.items() if x["enabled"])])
    sources = dict.fromkeys([*SUBTITLE_SOURCES, *bazarr("/api/system/settings")["general"]["enabled_providers"]])
    fields = [("languages-enabled", c) for c in enabled] + [("languages-profiles", json.dumps([profile, *others]))]
    fields += [("settings-general-enabled_providers", p) for p in sources]
    fields += [(f"settings-general-{k}", v) for k, v in {
        "use_radarr": "true", "use_sonarr": "true", "use_embedded_subs": "true", "serie_default_enabled": "true",
        "serie_default_profile": "1", "movie_default_enabled": "true", "movie_default_profile": "1"}.items()]
    fields += [("settings-analytics-enabled", "false"), ("settings-auth-type", "None")]   # people sign in on Homepage
    for app in FOLDER:
        fields += [(f"settings-{app}-ip", app), (f"settings-{app}-port", PORTS[app]), (f"settings-{app}-apikey", E[f"{app.upper()}_API_KEY"])]
    set_bazarr(fields)
    print("Bazarr is ready")


def jellyfin(path: str, data=None, token: str = "", method=None):
    ident = f'MediaBrowser Client="{PROJECT}", Device="setup", DeviceId="{PROJECT}", Version="1"' + (f', Token="{token}"' if token else "")
    return ask(url("jellyfin") + path, data, {"Authorization": ident}, method)


def connect_jellyfin() -> None:
    """Jellyfin's own first questions, answered: the same admin and password, and a library for each folder."""
    wait_up("jellyfin", "/health")
    for _ in range(60):   # while it starts, a small helper answers first and then goes away for a moment
        try:
            status, _, text = call(url("jellyfin") + "/System/Info/Public")
            if status == 200 and "StartupWizardCompleted" in text:
                break
        except OSError:
            pass
        time.sleep(2)
    else:
        stop("jellyfin doesn't get ready. See: sudo docker compose logs --tail 50 jellyfin")
    if first := not json.loads(text)["StartupWizardCompleted"]:
        jellyfin("/Startup/Configuration", {"ServerName": "Jellyfin", "UICulture": "en-US", "MetadataCountryCode": "US", "PreferredMetadataLanguage": "en"})
        jellyfin("/Startup/User")
        jellyfin("/Startup/User", {"Name": USER, "Password": E["ADMIN_PASSWORD"]})
        jellyfin("/Startup/RemoteAccess", {"EnableRemoteAccess": True})   # it takes Tailscale addresses for remote ones
        jellyfin("/Startup/Complete", {})
    try:
        token = jellyfin("/Users/AuthenticateByName", {"Username": USER, "Pw": E["ADMIN_PASSWORD"]})["AccessToken"]
    except SystemExit:
        if first:
            stop("somebody else in your network was faster and set up Jellyfin. Run ./uninstall.sh --settings, then ./install.sh")
        print("NOTE Jellyfin's password was changed, so its libraries were not checked")
        return
    there = {p for library in jellyfin("/Library/VirtualFolders", token=token) for p in library["Locations"]}
    for name, kind, folder in (("Movies", "movies", "/media/Movies"), ("Shows", "tvshows", "/media/TV")):
        if folder not in there:
            jellyfin(f"/Library/VirtualFolders?name={name}&collectionType={kind}&refreshLibrary=true",
                     {"LibraryOptions": {"EnableRealtimeMonitor": True, "PathInfos": [{"Path": folder}]}}, token)
    jellyfin("/Sessions/Logout", token=token, method="POST")
    print("Jellyfin is ready")


def change_seerr(change) -> dict:
    """Edit Seerr's settings file while Seerr is stopped."""
    path = ROOT / "config/seerr/settings.json"
    docker("compose", "stop", "seerr")
    try:
        data = json.loads(path.read_text())
        change(data)
        write(path, json.dumps(data, indent=1), int(E["PUID"]), int(E["PGID"]), 0o600)
    finally:
        docker("compose", "start", "seerr")
    wait_up("seerr", "/api/v1/settings/public")
    return data


def connect_seerr(profiles: dict) -> None:
    """Fill in Radarr and Sonarr before the first sign-in. With the bundled Jellyfin, sign in as well; otherwise that is the person's step."""
    wait_up("seerr", "/api/v1/settings/public")
    data = json.loads((ROOT / "config/seerr/settings.json").read_text())

    def links(data):   # where Seerr's own links lead; they follow a new address in .env
        if data["jobs"]["jellyfin-recently-added-scan"]["schedule"] == SCAN_1_0:
            data["jobs"]["jellyfin-recently-added-scan"]["schedule"] = SCAN
        data["jellyfin"]["externalHostname"] = E["JELLYFIN_LINK"]
        for app in FOLDER:
            data[app][0]["externalUrl"] = outside(app)

    def first(data):
        for app in FOLDER:
            server = {"id": 0, "name": app.capitalize(), "hostname": app, "port": PORTS[app], "useSsl": False,
                      "apiKey": E[f"{app.upper()}_API_KEY"], "baseUrl": "", "activeProfileId": profiles[app],
                      "activeProfileName": next(iter(PROFILES)), "activeDirectory": FOLDER[app], "tags": [], "is4k": False, "isDefault": True,
                      "syncEnabled": True, "preventSearch": False, "tagRequests": False, "overrideRule": []}
            server.update({"minimumAvailability": "released"} if app == "radarr" else
                          {"seriesType": "standard", "animeSeriesType": "standard", "enableSeasonFolders": True, "monitorNewItems": "all"})
            data[app] = [server]
        data["jobs"]["jellyfin-recently-added-scan"]["schedule"] = SCAN
        data["main"]["newPlexLogin"] = False   # only the first person gets in; that person lets others in
        links(data)

    if data["public"]["initialized"]:
        before = json.dumps(data)
        if data["radarr"] and data["sonarr"]:   # not when someone removed them in Seerr
            links(data)
            if json.dumps(data) != before:
                change_seerr(links)
        print("Seerr was set up before, only its links are kept right")
        return
    data = change_seerr(first)
    if E["JELLYFIN"] != "bundled":
        print(f"NOW IS YOUR TURN: open {outside('seerr')} and sign in with your Jellyfin account (README, \"You already have Jellyfin\").\n"
              "Do it at once: until then, anybody in your network can take Seerr over")
        return
    base, me = url("seerr") + "/api/v1", browser()
    # an address given twice is refused, so a set-up that was interrupted goes on without it
    where = {} if data["jellyfin"]["ip"] else {"hostname": "jellyfin", "port": 8096, "useSsl": False, "urlBase": ""}
    ask(f"{base}/auth/jellyfin", {"username": USER, "password": E["ADMIN_PASSWORD"], "serverType": 2, "email": "", **where}, opener=me)
    for library in ask(f"{base}/settings/jellyfin/library/sync", {}, opener=me):
        ask(f"{base}/settings/jellyfin/library/{library['id']}", {"enabled": True}, method="PUT", opener=me)
    ask(f"{base}/settings/initialize", {}, opener=me)
    print("Seerr is ready")


def connect_archive() -> bool:
    """The only search source this project sets up. Others, if you add any in Prowlarr, are left alone."""
    on = E["INTERNET_ARCHIVE"] == "on"

    def right(app):
        found = [x for x in api(app, "indexer") if x["name"].startswith(ARCHIVE)]
        return [(x["enableRss"], x["enableAutomaticSearch"], x["enableInteractiveSearch"]) for x in found] == [(False, on, on)] or not (on or found)

    # Its own profile without a routine look for new uploads: every one the Archive leaves unanswered makes Prowlarr pause its searches, up to hours
    profile = next((p for p in api("prowlarr", "appprofile") if p["name"] == ARCHIVE), None) or api("prowlarr", "appprofile", {
        "name": ARCHIVE, "enableRss": False, "enableAutomaticSearch": True, "enableInteractiveSearch": True, "minimumSeeders": 1})
    current = next((x for x in api("prowlarr", "indexer") if x["name"] == ARCHIVE), None)
    if (current and current["enable"] != on) or (on and not current):
        try:   # Prowlarr switches it on only after a live search that worked
            if on:
                print(f"asking {ARCHIVE} through Prowlarr, this can take 5 minutes", flush=True)
            provider("prowlarr", "indexer", "Cardigann", ARCHIVE, {"noMagnet": True}, enable=on, appProfileId=profile["id"])
        except SystemExit:
            return False
    # Radarr and Sonarr test their own copy with another live search; after one without an answer, Prowlarr pauses the source for a minute
    for again in (False, True, True):
        if all(right(a) for a in FOLDER):
            print(f"{ARCHIVE} is {'on' if on else 'off'}")
            return True
        if again:
            time.sleep(65)
        job = api("prowlarr", "command", {"name": "ApplicationIndexerSync", "forceSync": True})
        for _ in range(30):
            if api("prowlarr", f"command/{job['id']}")["status"] in ("completed", "failed"):
                break
            time.sleep(2)
    return all(right(a) for a in FOLDER)


def connect() -> None:
    with ThreadPoolExecutor() as pool:
        bundled = pool.submit(connect_jellyfin) if E["JELLYFIN"] == "bundled" else None
        list(pool.map(lambda app: wait_up(app, "/ping"), ARRS))
        connect_qbittorrent()
        profiles = dict(zip(FOLDER, pool.map(connect_arr, FOLDER)))
        connect_prowlarr()
        connect_bazarr()
        if bundled:
            bundled.result()
    connect_seerr(profiles)
    if not connect_archive():
        print(f"NOTE {ARCHIVE}: {check_archive()[1]} (README, \"Your first film\")")
    for _ in range(60):
        if check_containers()[0]:
            break
        time.sleep(3)
    else:
        stop(f"after 3 minutes: {check_containers()[1]}. See: sudo docker compose logs --tail 50")
    print(f"\nDone. Open {outside('home')}\nThe password is in .env. To see it: grep ADMIN_PASSWORD .env")


# ---------------------------------------------------------------- check

def own_test(app: str, kind: str, name: str):
    """The app's own Test button."""
    item = next((x for x in api(app, kind) if x["name"] == name), None)
    if not item:
        return False, "not there"
    status, _, _ = call(f"{url(app)}/api/{ARRS[app][1]}/{kind}/test", json.dumps(item).encode(),
                        {"X-Api-Key": E[f"{app.upper()}_API_KEY"], "Content-Type": "application/json"})
    return status in (200, 204), f"its own test: HTTP {status}"


def check_containers():
    rows = [json.loads(line) for line in docker("compose", "ps", "-a", "--format", "{{json .}}").splitlines()]
    want = 10 if E["JELLYFIN"] == "bundled" else 9
    bad = [r["Service"] for r in rows if r["Health"] != "healthy"]
    return len(rows) == want and not bad, f"{len(rows)} of {want} there" + (f", not healthy: {', '.join(bad)}" if bad else "")


def check_media():
    problem = test_media(E)
    return problem in ("", "no hard links"), problem or "the apps can write, hard links work"


def door(target: str):
    """Open an address without signing in; returns (status, final URL). Caddy answers with a 5xx when the app behind it is down."""
    status, final, _ = call(target)
    if status >= 500:
        stop(f"the app doesn't answer (HTTP {status})")
    return status, final


def sign_in(password: str):
    """The one sign-in, on Homepage, like a browser. Returns the browser, signed in if the password is right."""
    base, me = outside("home"), browser()
    door(base + "/api/auth/csrf")
    token = json.loads(call(base + "/api/auth/csrf", opener=me)[2])["csrfToken"]
    call(base + "/api/auth/callback/credentials", urllib.parse.urlencode({"csrfToken": token, "password": password}).encode(), opener=me)
    return me


def check_home():
    page = outside("home") + "/api/services"
    opens = lambda me: (seen := call(page, opener=me))[0] == 200 and "signin" not in seen[1]
    door(page)
    if opens(browser()):
        return False, "shows its data without a sign-in"
    if opens(sign_in("wrong-" + secrets.token_hex(4))):
        return False, "takes a wrong password"
    return opens(sign_in(E["ADMIN_PASSWORD"])), "refuses a wrong password, takes the right one"


BEHIND = {**{a: "/initialize.json" for a in ARRS}, "bazarr": "/bazarr.log", "qbittorrent": "/api/v2/app/version"}   # data that only a signed-in person may see


def check_behind(app: str):
    """Shut without Homepage's sign-in and with an invented one, open after the real one."""
    page = outside(app) + BEHIND[app]
    cookie = ("__Secure-" if E["SCHEME"] == "https" else "") + "next-auth.session-token=eyJhbGciOiJkaXIiLCJlbmMiOiJBMjU2R0NNIn0..aaaa.bbbb.cccc"
    for headers in ({}, {"Cookie": cookie}):
        status = call(page, headers=headers)[0]
        if status >= 500:
            return False, f"shut for everybody, because Homepage doesn't answer (HTTP {status})"
        if status != 401:
            return False, f"opens without a sign-in on Homepage (HTTP {status})"
    status = call(page, opener=sign_in(E["ADMIN_PASSWORD"]))[0]
    if status >= 500:
        return False, f"the app doesn't answer (HTTP {status})"
    return status == 200, "shut without the sign-in on Homepage, open after it"


def check_list():
    me = sign_in(E["ADMIN_PASSWORD"])
    for again in (True, True, False):   # just after a start, an app may take longer than the list waits
        status, _, text = call(outside("home") + "/api/services/proxy?group=Your%20requests&service=Requests&index=0", opener=me)
        rows = json.loads(text).get("rows") if status == 200 else None
        trouble = [r["name"] for r in rows or [] if r["status"].startswith("! Not answering")]
        if rows and not trouble:
            return True, "is on the start page"
        if again:
            time.sleep(12)
    return False, f"no answer from {', '.join(trouble)}" if trouble else "is not there"


def check_seerr():
    base = outside("seerr") + "/api/v1"
    if door(base + "/settings/main")[0] not in (401, 403):
        return False, "shows its settings without a login"
    data = json.loads((ROOT / "config/seerr/settings.json").read_text())
    if not data["public"]["initialized"]:
        return False, f"waits for your first sign-in at {outside('seerr')}"
    names = {data[a][0]["activeProfileName"] for a in FOLDER}
    return names == {"Normal"}, f"set up; default quality {', '.join(sorted(names))}"


def check_jellyfin():
    door(E["JELLYFIN_LINK"])
    status, _, text = call(E["JELLYFIN_LINK"] + "/System/Info/Public")
    if status != 200 or not json.loads(text).get("StartupWizardCompleted"):
        return False, f"is not set up yet at {E['JELLYFIN_LINK']}"
    return True, f"answers at {E['JELLYFIN_LINK']}"


def check_bazarr(app: str):
    real = api(app, "system/status")["version"]
    for _ in range(45):   # after a restart Bazarr may take 3 minutes to try the connection again
        seen = bazarr("/api/system/status")["data"][f"{app}_version"]
        live = bazarr("/api/badges")[f"{app}_signalr"]
        if seen == real and live == "LIVE":
            break
        time.sleep(5)
    return seen == real and live == "LIVE", f"sees version {seen or 'none'} (real {real}), connection {live or 'down'}"


def check_archive():
    on = {a: [x.get("enable", x.get("enableAutomaticSearch")) for x in api(a, "indexer") if x["name"].startswith(ARCHIVE)] for a in ARRS}
    if E["INTERNET_ARCHIVE"] == "off":
        return not any(any(v) for v in on.values()), "off, as in .env"
    if all(v == [True] for v in on.values()):
        return True, "on in Prowlarr, Radarr and Sonarr"
    have = ", ".join(a.capitalize() for a, v in on.items() if v == [True])
    missing = ", ".join(a.capitalize() for a, v in on.items() if v != [True])
    return None, f"{f'on in {have}, but ' if have else ''}not on in {missing}, because it didn't answer the test search. ./install.sh tries again; ./add-film.sh works without it"


def check() -> int:
    tests = {
        "settings": lambda: (bool(checked_env()), "every value in .env can be used"),
        "all apps are up": check_containers,
        "media folder": check_media,
        "Homepage": check_home,
        '"Your requests"': check_list,
        **{f"{a} page": (lambda a=a: check_behind(a)) for a in BEHIND},
        "Seerr": check_seerr,
        "Jellyfin": check_jellyfin,
        "Radarr to qBittorrent": lambda: own_test("radarr", "downloadclient", "qBittorrent"),
        "Sonarr to qBittorrent": lambda: own_test("sonarr", "downloadclient", "qBittorrent"),
        "Prowlarr to Radarr": lambda: own_test("prowlarr", "applications", "Radarr"),
        "Prowlarr to Sonarr": lambda: own_test("prowlarr", "applications", "Sonarr"),
        "Bazarr to Radarr": lambda: check_bazarr("radarr"),
        "Bazarr to Sonarr": lambda: check_bazarr("sonarr"),
        ARCHIVE: check_archive,
    }

    def run(name):
        try:
            ok, detail = tests[name]()
        except (Exception, SystemExit) as err:
            ok, detail = False, (str(err).removeprefix("FAIL ") or type(err).__name__)[:160]
        print(f"{'NOTE' if ok is None else 'PASS' if ok else 'FAIL'} {name}: {detail}", flush=True)
        return ok is not False
    with ThreadPoolExecutor(4) as pool:
        return not all(list(pool.map(run, tests)))


# ---------------------------------------------------------------- a film from archive.org

def words(text: str) -> list:
    """Lower case, without accents and punctuation."""
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return re.findall(r"[^\W_]+", text.lower())


def add_film(link: str = "", anyway: str = "") -> None:
    """The film must be requested first; then Radarr knows it, downloads this copy and files it."""
    match = re.fullmatch(r"(?:https?://(?:www\.)?archive\.org/(?:details|download)/)?([A-Za-z0-9._-]+)(?:[/?#].*)?", link)
    if not match or anyway not in ("", "anyway"):
        stop("give the address of a film's page on archive.org, for example: ./add-film.sh https://archive.org/details/BigBuckBunnyFULLHD60FPS")
    item = match[1]
    about = ask(f"https://archive.org/metadata/{item}", headers={"User-Agent": OUR_NAME})
    if not about.get("metadata"):
        stop(f"archive.org has no page named {item}")
    meta, files = about["metadata"], about["files"]
    torrent = next((f["name"] for f in files if f["name"].endswith("_archive.torrent")), None)
    if meta.get("mediatype") != "movies" or not torrent:
        stop(f"{item} is not a film that archive.org offers as a torrent")
    title = "".join(c for c in str(meta.get("title", item)) if c.isprintable())
    print(f"{title}\nthe page gives this licence (not checked by us): {str(meta.get('licenseurl') or 'none, so look at the page before you go on')[:200]}")

    waiting = [m for m in api("radarr", "movie") if not m["hasFile"]]
    page = f" {' '.join(words(title))} "
    fits = [m for m in waiting if words(m["title"]) and f" {' '.join(words(m['title']))} " in page]
    if not fits:
        names = ", ".join(f"{m['title']} ({m['year']})" for m in waiting) or "nothing"
        stop(f"no requested film has this title. Request it in Seerr first, then run this again. Waiting for a file now: {names}")
    film = max(fits, key=lambda m: (m["year"] > 0, len(m["title"])))
    if not film["year"]:
        stop(f"the {film['title']} that was requested has no year, so it is probably not the film you mean. Request the other hit in Seerr, then run this again")
    years = {int(y) for y in re.findall(r"\b(?:18|19|20)\d\d\b", f"{title} {meta.get('year', '')} {str(meta.get('date', ''))[:4]}")}
    if years and not anyway and not any(abs(y - film["year"]) <= 1 for y in years):
        stop(f"the page says {', '.join(map(str, sorted(years)))}, but {film['title']} is from {film['year']}. If it is the right film all the same, add the word anyway to your command")
    queued = lambda: [x for x in api("radarr", "queue?pageSize=1000")["records"] if x.get("movieId") == film["id"]]
    if queued():
        print(f"Radarr is downloading a copy of {film['title']} already. See {outside('home')}")
        return

    # A page often holds the same film several times. Take the largest file that the film's quality and size limit allow
    best = PROFILES.get(api("radarr", f"qualityprofile/{film['qualityProfileId']}")["name"], 2160)
    videos = []
    for f in files:
        if f["name"].lower().endswith(VIDEO):
            height = int(f["height"]) if str(f.get("height", "")).isdigit() else 480
            quality = next((q for q in (2160, 1080, 720) if height >= q * 0.7), 480)   # wide films are lower than their name says
            limit = int(E["MAX_MB_PER_MINUTE_4K" if quality == 2160 else "MAX_MB_PER_MINUTE"]) * (film["runtime"] or 120) * 1024 ** 2
            if quality <= best and int(f.get("size", 0)) <= limit:
                videos.append((int(f.get("size", 0)), quality, f["name"]))
    if not videos:
        stop("this page has no video file within the film's quality and your size limit in .env")
    size, quality, name = max(videos)
    # Straight into Radarr's category in qBittorrent: Radarr files whatever arrives there, if it understands the name. So the
    # download and the file get a clear one, and the page's other files are left out
    release = f"{re.sub(r'[^A-Za-z0-9 ]', '', film['title'])} {film['year']} {quality}p WEB-DL"
    if shutil.disk_usage(E["MEDIA"]).free < size + KEEP_FREE * 1024 ** 2:
        stop(f"not enough free space: this film needs {size / 1024 ** 2:.0f} MB, and {KEEP_FREE // 1000} GB stay free")
    post = qbittorrent()
    post("torrents/add", urls=f"https://archive.org/download/{item}/{urllib.parse.quote(torrent)}", category="radarr", rename=release, stopped="true")
    for _ in range(60):
        if mine := [x for x in json.loads(post("torrents/info", category="radarr")) if x["name"] == release and x["size"] > 0]:
            break
        time.sleep(2)
    else:
        stop("qBittorrent couldn't fetch the torrent from archive.org. Try again later")
    if any(h["eventType"] == "downloadFolderImported" for h in api("radarr", f"history?pageSize=50&downloadId={mine[0]['hash'].upper()}")["records"]):
        post("torrents/delete", hashes=mine[0]["hash"], deleteFiles="false")   # Radarr would clear it away without filing it again
        stop(f"Radarr filed exactly this copy before. If you deleted it, take it back from _downloads/_deleted, "
             f"or delete {film['title']} in Radarr (not only its file), request it again and repeat this")
    parts = json.loads(post("torrents/files", hash=mine[0]["hash"]))
    film_file = next((p for p in parts if p["name"].endswith("/" + name)), None) or max(parts, key=lambda p: p["size"])
    if others := "|".join(str(p["index"]) for p in parts if p is not film_file):
        post("torrents/filePrio", hash=mine[0]["hash"], id=others, priority=0)
    folder = film_file["name"].rpartition("/")[0]
    post("torrents/renameFile", hash=mine[0]["hash"], oldPath=film_file["name"], newPath=f"{folder}/{release}{Path(name).suffix}".lstrip("/"))
    post("torrents/start", hashes=mine[0]["hash"])
    api("radarr", "command", {"name": "RefreshMonitoredDownloads"})   # so that it is on the start page at once
    print(f"downloading {film['title']} ({film['year']}), {quality}p, {size / 1024 ** 2:.0f} MB. See {outside('home')}")


if __name__ == "__main__":
    task = {"prepare": prepare, "connect": connect, "check": check, "add": add_film, "own-logins": own_logins}[sys.argv[1]]
    if task is not prepare:
        E.update(read_env())
        if "ADMIN_PASSWORD" not in E:
            stop("not installed yet. Run ./install.sh first")
    sys.exit(task(*sys.argv[2:]))
