#!/usr/bin/env python3
"""The list "Your requests" on the start page: the last 5 requests from Seerr and where each one stands, from what Seerr, Radarr, Sonarr
and Prowlarr report. Runs in the container `requests`; only Homepage reads it. It only asks: it changes nothing and starts no search.
A status that starts with "!" needs attention. homepage/custom.js and custom.css know that, and "ownloading 43 %" for the bar."""
import json, os, re, threading, time, traceback, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LINK = {app: os.environ.get(app.upper() + "_LINK", f"http://{app.lower()}.example") for app in ("Home", "Seerr", "Radarr", "Sonarr")}   # what a tap opens
APPS = {"Seerr": "http://seerr:5055/api/v1/", "Radarr": "http://radarr:7878/api/v3/", "Sonarr": "http://sonarr:8989/api/v3/",
        "Prowlarr": "http://prowlarr:9696/api/v1/"}
SHOWN = 5
FRESH = 10   # seconds an answer is used again, so several open pages don't ask more often


def get(app: str, path: str):
    request = urllib.request.Request(APPS[app] + path, headers={"X-Api-Key": os.environ[app.upper() + "_API_KEY"]})
    with urllib.request.urlopen(request, timeout=8) as answer:
        return json.load(answer)


def ask(app: str, path: str):
    """None when the app doesn't answer."""
    try:
        return get(app, path)
    except (OSError, ValueError):
        return None


def when(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def clock(moment: datetime) -> str:
    here, today = moment.astimezone(), datetime.now().astimezone().date()
    return f"{here:%H:%M}" if here.date() == today else f"{here.day} {here:%b}"


def plain(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def left(text) -> str:   # "00:48:12", or "1.02:03:04" from one day up
    if not text:
        return ""
    if "." in text.split(":")[0]:
        return ", more than a day left"
    hours, minutes = (int(n) for n in text.split(":")[:2])
    return f", {hours} h {minutes} min left" if hours else f", {minutes} min left" if minutes else ", nearly done"


def download(items: list) -> str:
    """What Radarr's or Sonarr's queue says. A season in one download is one item per episode there."""
    jobs = list({i.get("downloadId") or i["id"]: i for i in items}.values())
    order = ["downloading", "warning", "queued", "delay", "paused"]
    job = min(jobs, key=lambda i: order.index(i["status"]) if i["status"] in order else 9)
    size = sum(i["size"] for i in jobs)
    percent = int(100 * (size - sum(i["sizeleft"] for i in jobs)) / size) if size else 0
    state, step, reason = job["status"], job.get("trackedDownloadState"), job.get("errorMessage") or ""
    if step == "importBlocked":
        return "! Downloaded, import it by hand"
    if state == "failed" or step in ("failed", "failedPending"):
        return f"! Failed{': ' + reason[:50] if reason else ''}"
    if state == "completed" or step in ("importPending", "importing"):
        return "Adding to the library"
    new = job.get("added") and datetime.now(timezone.utc) - when(job["added"]) < timedelta(minutes=2)   # without a date: not fetched by Radarr, as from add-film.sh
    if new and (state == "downloading" or "stalled" in reason):
        return "Downloading, just started"   # the time left is far off at first, and nobody may be connected yet
    if state == "downloading":
        return f"Downloading {percent} %{left(job.get('timeleft'))}"
    if state in ("queued", "delay"):
        return "Found, waiting its turn"
    if state == "paused":
        return f"Paused at {percent} %"
    if state == "downloadClientUnavailable":
        return "! qBittorrent is not answering"
    if "stalled" in reason:
        return f"! Stuck at {percent} %, nobody shares it now"
    return f"! Stuck at {percent} %{': ' + reason[:50] if reason else ''}"


def searched(app: str, title: str, ids: dict, last: datetime) -> str:
    """Why the last search took nothing. Prowlarr keeps one line per answer of a source; a silent source leaves none."""
    history = ask("Prowlarr", "history?pageSize=1000&sortKey=date&sortDirection=descending")
    sources, linked = ask("Prowlarr", "indexer"), ask(app, "indexer")
    at = f", searched {clock(last)}"
    if history is None or sources is None or linked is None:
        return "! Nothing taken" + at + ". Prowlarr is not answering, so the reason isn't known"
    lines = history["records"]
    if not lines or when(lines[-1]["date"]) > last:   # older than what Prowlarr remembers
        return "! Nothing suitable found" + at
    used = {int(m[1]) for i in linked if i["enableAutomaticSearch"] for f in i["fields"]
            if f["name"] == "baseUrl" and (m := re.search(r"/(\d+)/?$", str(f.get("value"))))}
    asked = {s["id"] for s in sources if s["enable"] and s["id"] in used and when(s["added"]) < last}
    if not asked:
        return "! No search source was asked" + at
    mine = [r for r in lines if r["eventType"] == "indexerQuery" and r["successful"] and r["data"].get("source") == app
            and last - timedelta(minutes=10) < when(r["date"]) < last + timedelta(seconds=10)
            and (any(v and str(r["data"].get(k)) == str(v) for k, v in ids.items()) or plain(title) in plain(r["data"].get("query") or ""))]
    silent = asked - {r["indexerId"] for r in mine}
    if silent:
        return (f"! {len(silent)} of {len(asked)} search sources" if len(asked) > 1 else "! Search source") + " didn't answer" + at
    return ("! Nothing suitable found" if any(int(r["data"].get("queryResults") or 0) for r in mine) else "! Not found") + at


def nothing_here(app: str, title: str, ids: dict, last, history, busy: bool) -> str:
    """Released, not on the disk and not in the queue."""
    if busy:
        return "Searching"
    if history is None:
        return f"! Not known, {app} is not answering"
    if not last:
        return "Requested"
    last = when(last)
    events = [e for e in history if e["eventType"] in ("grabbed", "downloadFailed") and when(e["date"]) > last - timedelta(minutes=1)]
    if events:
        newest = max(events, key=lambda e: when(e["date"]))
        if newest["eventType"] == "downloadFailed":
            return "! Failed: " + (newest["data"].get("message") or "the download broke off")[:50]
        if datetime.now(timezone.utc) - when(newest["date"]) < timedelta(minutes=2):   # not in the queue yet
            return "Found, waiting its turn"
        return "! Stopped, the download was removed"
    return searched(app, title, ids, last)


def not_seen(imported: str) -> str:
    """On the disk, and Seerr hasn't seen it in Jellyfin; it looks there every 5 minutes."""
    hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)
    return "Downloaded, but Jellyfin doesn't show it" if when(imported) < hour_ago else "Downloaded, soon in Jellyfin"


def film(movie: dict, known: bool, queue: list, commands: list) -> str:
    items = [i for i in queue if i.get("movieId") == movie["id"]]
    if items:
        return download(items)
    if movie["hasFile"]:
        return "Ready to watch" if known else not_seen(movie["movieFile"]["dateAdded"])
    if not movie["isAvailable"]:
        return "Not released yet"
    busy = any(c["name"] == "MoviesSearch" and c["status"] in ("queued", "started") and movie["id"] in c["body"].get("movieIds", []) for c in commands)
    history = [] if busy else ask("Radarr", f"history/movie?movieId={movie['id']}")
    return nothing_here("Radarr", movie["title"], {"imdbId": movie.get("imdbId"), "tmdbId": movie["tmdbId"]}, movie.get("lastSearchTime"), history, busy)


def requested(series: dict, seasons: set) -> dict:
    return {s["seasonNumber"]: s["statistics"] for s in series["seasons"] if s["seasonNumber"] in seasons or not seasons and s["monitored"]}


def ready_seasons(numbers: dict, seen: set) -> list:
    """Complete and seen in Jellyfin, while another requested season isn't broadcast to its end. Without such a one the whole request gets ready."""
    waits = any(s["episodeCount"] < s["totalEpisodeCount"] or not s["episodeCount"] for s in numbers.values())
    return [n for n, s in sorted(numbers.items()) if n in seen and s["episodeFileCount"] >= s["totalEpisodeCount"] > 0] if waits else []


def named(numbers: list) -> str:   # "season 3", "seasons 1, 2 and 4"
    *first, last = map(str, numbers)
    return f"seasons {', '.join(first)} and {last}" if first else f"season {last}"


def show(series: dict, seasons: set, seen: set, known: bool, queue: list, commands: list) -> str:
    numbers = requested(series, seasons)
    wanted, later = list(numbers.values()), [str(n) for n, s in sorted(numbers.items()) if not s["episodeCount"]]
    have, out, total = (sum(s[k] for s in wanted) for k in ("episodeFileCount", "episodeCount", "totalEpisodeCount"))
    items = [i for i in queue if i.get("seriesId") == series["id"]]
    count = f"{have} of {total} episodes"
    if items:
        text = download(items)
        return f"! {count}. {text[2:]}" if text.startswith("!") else f"{count}. {text}"
    if have and have >= out:   # everything that has been broadcast is here
        if ready := ready_seasons(numbers, seen):
            running = [n for n, s in sorted(numbers.items()) if 0 < s["episodeCount"] < s["totalEpisodeCount"]]
            soon = [n for n in sorted(numbers) if n not in ready + running and str(n) not in later]
            parts = [f"{named(which)} {word}" for which, word in ((ready, "ready"), (soon, "soon in Jellyfin"), (running, "still running"), (later, "not released yet")) if which]
            return "S" + ", ".join(parts)[1:]
        if later:   # Seerr calls the whole series available as soon as its earlier seasons are
            return f"Season {', '.join(later)}: not released yet"
        if known:
            return "Ready to watch"
        if have < total:
            return f"{count}, the rest isn't out yet"
        libraries, files = ask("Seerr", "settings/jellyfin/library"), ask("Sonarr", f"episodefile?seriesId={series['id']}")
        if libraries is not None and not any(x["type"] == "show" and x["enabled"] for x in libraries):
            return "Downloaded, Seerr sees no Shows library yet"
        return not_seen(max(f["dateAdded"] for f in files)) if files else "Downloaded"
    if not out:
        return "Not released yet"
    episodes = ask("Sonarr", f"episode?seriesId={series['id']}")
    if episodes is None:
        return "! Not known, Sonarr is not answering"
    episodes = [e for e in episodes if (not seasons or e["seasonNumber"] in seasons) and not e["hasFile"]]
    busy = any(c["name"] in ("SeriesSearch", "SeasonSearch", "EpisodeSearch", "MissingEpisodeSearch") and c["status"] in ("queued", "started")
               and (c["body"].get("seriesId") == series["id"] or {e["id"] for e in episodes} & set(c["body"].get("episodeIds", []))) for c in commands)
    history = [] if busy else ask("Sonarr", f"history/series?seriesId={series['id']}")
    last = max((e["lastSearchTime"] for e in episodes if e.get("lastSearchTime")), default=None)
    text = nothing_here("Sonarr", series["title"], {"tvdbId": series["tvdbId"]}, last, history, busy)
    if not have:
        return text
    return f"! {count}. {text[2:]}" if text.startswith("!") else f"{count}. {text}"


def rows() -> list:
    paths = {"requests": ("Seerr", "request?take=50&sort=added"), "movies": ("Radarr", "movie"), "series": ("Sonarr", "series"),
             "films": ("Radarr", "queue?pageSize=200"), "shows": ("Sonarr", "queue?pageSize=200"),
             "Radarr": ("Radarr", "command"), "Sonarr": ("Sonarr", "command")}
    with ThreadPoolExecutor(len(paths)) as pool:
        got = dict(zip(paths, pool.map(lambda p: ask(*p), paths.values())))
    if got["requests"] is None and (ask("Seerr", "settings/public") or {}).get("initialized") is False:
        return [{"name": "Seerr", "status": "! Waits for your first sign-in", "link": LINK["Seerr"]}]
    silent = [a for a in ("Seerr", "Radarr", "Sonarr") if any(got[k] is None for k, (app, _) in paths.items() if app == a)]
    movies, series = ({m["id"]: m for m in got[k] or []} for k in ("movies", "series"))
    queue = {k: (got[k] or {"records": []})["records"] for k in ("films", "shows")}
    out = [{"name": a, "status": "! Not answering, so this list isn't complete", "link": LINK["Home"]} for a in silent]

    def row(kind, item, status, tmdb, title=None):
        if status.startswith("!") and re.search(r"searched \d", status):   # there the magnifying glass searches again
            link = f"{LINK['Radarr']}/movie/{item['titleSlug']}" if kind == "movie" else f"{LINK['Sonarr']}/series/{item['titleSlug']}"
        else:
            link = f"{LINK['Seerr']}/{kind}/{tmdb}"
        out.append({"name": title or item["title"], "status": status.replace(" %", "\u00a0%"), "link": link})   # the number and its % stay together

    seen = {"movie": set(), "tv": set()}
    asked = (got["requests"] or {"results": []})["results"]
    for r in asked:
        kind, media = r["type"], r["media"]
        same = [q for q in asked if q["type"] == kind and q["media"]["tmdbId"] == media["tmdbId"]]
        if media["tmdbId"] in seen[kind]:
            continue
        if sum(map(len, seen.values())) == SHOWN:
            break
        seen[kind].add(media["tmdbId"])
        app, item = ("Radarr", movies.get(media["externalServiceId"])) if kind == "movie" else ("Sonarr", series.get(media["externalServiceId"]))
        known = media["status"] == 5   # Seerr has seen it in Jellyfin; it looks there every 5 minutes
        if r["status"] == 1:
            status = "Requested, waiting for approval"
        elif r["status"] == 3:
            status = "Declined"
        elif r["status"] == 4:
            status = f"! Failed: Seerr couldn't pass it to {app}"
        elif app in silent:
            status = f"! Not known, {app} is not answering"
        elif not item:
            new = datetime.now(timezone.utc) - when(r["createdAt"]) < timedelta(minutes=5)
            status = "Requested" if new else "Ready to watch" if known else f"Removed from {app}"
        elif kind == "movie":
            status = film(item, known, queue["films"], got["Radarr"])
        else:
            known = known or all(q["status"] == 5 for q in same)   # these seasons are there, others were never requested
            seasons = {s["seasonNumber"] for q in same for s in q["seasons"]}
            seen_seasons = {s["seasonNumber"] for q in same for s in q["seasons"] if s.get("status") == 5}
            status = show(item, seasons, seen_seasons, known, queue["shows"], got["Sonarr"])
        title = None
        if not item:
            page = ask("Seerr", f"{kind}/{media['tmdbId']}") or {}
            title = page.get("title") or page.get("name") or ("A film" if kind == "movie" else "A series")
        row(kind, item, status, media["tmdbId"], title)
    for kind, key, field, items in (("movie", "films", "movieId", movies), ("tv", "shows", "seriesId", series)):
        for number in dict.fromkeys(i.get(field) for i in queue[key]):   # downloading, but not one of the five
            item = items.get(number)
            if item and item.get("tmdbId") not in seen[kind]:
                row(kind, item, download([i for i in queue[key] if i.get(field) == number]), item.get("tmdbId"))
    return out or [{"name": "Nothing requested yet", "status": "", "link": LINK["Seerr"]}]


class Handler(BaseHTTPRequestHandler):
    lock, made, body = threading.Lock(), 0.0, b""   # when the last answer was made, and the answer

    def do_GET(self):
        with Handler.lock:
            if time.monotonic() - Handler.made > FRESH or not Handler.body:
                try:
                    Handler.body = json.dumps({"rows": rows()}).encode()
                except Exception:   # never an old list: Homepage then says that the list isn't there
                    traceback.print_exc()
                    Handler.body = b""
                Handler.made = time.monotonic()
            body = Handler.body
        self.send_response(200 if body else 500)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):   # nothing about films in the log
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("", 8000), Handler).serve_forever()
