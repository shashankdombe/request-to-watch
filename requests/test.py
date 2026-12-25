"""Every status of "Your requests", tested with made-up answers of the apps. No network, no real titles. Run: python3 requests/test.py"""
import sys, urllib.error
from datetime import datetime, timedelta, timezone

sys.dont_write_bytecode = True
import status as r

ago = lambda minutes: (datetime.now(timezone.utc) - timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
LAST = ago(30)   # the last search
SOURCES = [{"id": n, "enable": True, "added": ago(9000)} for n in (1, 2)]
LINKED = [{"enableAutomaticSearch": True, "fields": [{"name": "baseUrl", "value": f"http://prowlarr:9696/{n}/"}]} for n in (1, 2)]
OLD = {"eventType": "indexerRss", "date": ago(9000), "successful": True, "indexerId": 1, "data": {}}


def answer(source, results, title="Paper Moon Harbour 2024", app="Radarr", **more):
    return {"eventType": "indexerQuery", "date": ago(31), "successful": True, "indexerId": source,
            "data": {"source": app, "query": title, "queryResults": str(results)}, **more}


def world(movie=None, queue=(), commands=(), history=(), prowlarr=(), request=None, media=None, silent=(), broken=(), sources=SOURCES, linked=LINKED, series=None, episodes=(), more=(), shows=False):
    """The answers of all apps for one request."""
    kind = "tv" if series else "movie"
    the_movie = {"id": 7, "tmdbId": 70, "titleSlug": "70", "title": "Paper Moon Harbour", "imdbId": "tt70", "hasFile": False, "isAvailable": True, "lastSearchTime": LAST, **(movie or {})}
    ask = {"id": 3, "type": kind, "status": 2, "createdAt": ago(60), "seasons": [{"seasonNumber": 1}] if series else [], "media": {"tmdbId": 70, "externalServiceId": 7, "status": 3, **(media or {})}, **(request or {})}
    arr = "Sonarr" if series else "Radarr"
    pages = {("Seerr", "request"): {"results": [ask, *more]}, ("Seerr", f"{kind}/70"): {"title": "Paper Moon Harbour"},
             ("Radarr", "movie"): [] if series or movie == {"gone": True} else [the_movie], ("Sonarr", "series"): [series] if series else [],
             ("Sonarr", "episode"): list(episodes), ("Sonarr", "episodefile"): [{"dateAdded": ago(5)}],
             ("Seerr", "settings/jellyfin/library"): [{"type": "movie", "enabled": True}, {"type": "show", "enabled": shows}], ("Prowlarr", "indexer"): sources, ("Prowlarr", "history"): {"records": [*prowlarr, OLD]}}
    for app in ("Radarr", "Sonarr"):
        pages[app, "queue"] = {"records": list(queue) if app == arr else []}
        pages[app, "command"] = list(commands) if app == arr else []
        pages[app, "indexer"] = linked
        pages[app, "history/movie" if app == "Radarr" else "history/series"] = list(history)

    def get(app, path):
        if app in silent or path.split("?")[0] in broken:
            raise urllib.error.URLError("silent")
        return pages[app, path.split("?")[0]]
    return get


def job(status, **more):
    return {"id": 1, "movieId": 7, "seriesId": 7, "downloadId": "A", "status": status, "trackedDownloadState": "downloading", "size": 1000, "sizeleft": 570, "timeleft": "00:12:30", "added": ago(9), **more}


def series(have, out, total):
    return {"id": 7, "tmdbId": 70, "tvdbId": 71, "titleSlug": "lantern-street", "title": "Lantern Street", "seasons": [
        {"seasonNumber": 1, "monitored": True, "statistics": {"episodeFileCount": have, "episodeCount": out, "totalEpisodeCount": total}},
        {"seasonNumber": 2, "monitored": False, "statistics": {"episodeFileCount": 0, "episodeCount": 0, "totalEpisodeCount": 9}}]}


def per_season(*stats, done=()):
    """A series: (on the disk, broadcast, all) per season; done = the seasons that Seerr has seen in Jellyfin."""
    return dict(series={**series(0, 0, 0), "seasons": [{"seasonNumber": n, "monitored": True, "statistics": dict(zip(("episodeFileCount", "episodeCount", "totalEpisodeCount"), s))} for n, s in enumerate(stats, 1)]},
                request={"seasons": [{"seasonNumber": n, "status": 5 if n in done else 2} for n in range(1, len(stats) + 1)]}, media={"status": 4}, shows=True)


missing = [{"id": 5, "seasonNumber": 1, "hasFile": False, "lastSearchTime": LAST}]
grabbed = lambda minutes: {"eventType": "grabbed", "date": ago(minutes), "data": {}}
searching = {"name": "MoviesSearch", "status": "started", "body": {"movieIds": [7]}}
CASES = [   # what is tested, the status must start with this, where a tap leads, the apps' answers
    ("just asked, Radarr doesn't have it yet", "Requested", "//seerr.", dict(movie={"gone": True}, request={"createdAt": ago(1)})),
    ("in Radarr, not searched yet", "Requested", "//seerr.", dict(movie={"lastSearchTime": None})),
    ("waits for approval", "Requested, waiting for approval", "//seerr.", dict(request={"status": 1})),
    ("declined", "Declined", "//seerr.", dict(request={"status": 3})),
    ("Seerr couldn't pass it on", "! Failed: Seerr", "//seerr.", dict(request={"status": 4})),
    ("searching", "Searching", "//seerr.", dict(commands=[searching])),
    ("all sources answered, nothing", "! Not found, searched ", "//radarr.", dict(prowlarr=[answer(1, 0), answer(2, 0)])),
    ("found by number, not by name", "! Not found, searched ", "//radarr.", dict(prowlarr=[answer(1, 0, "", data={"source": "Radarr", "query": "", "imdbId": "tt70", "queryResults": "0"}), answer(2, 0)])),
    ("found, but refused", "! Nothing suitable found, searched ", "//radarr.", dict(prowlarr=[answer(1, 0), answer(2, 12)])),
    ("one source silent", "! 1 of 2 search sources didn't answer", "//radarr.", dict(prowlarr=[answer(1, 0)])),
    ("a source that failed is silent", "! 1 of 2 search sources didn't answer", "//radarr.", dict(prowlarr=[answer(1, 0), answer(2, 0, successful=False)])),
    ("answers for another film don't count", "! 2 of 2 search sources didn't answer", "//radarr.", dict(prowlarr=[answer(1, 5, "Copper Garden"), answer(2, 5, "Copper Garden")])),
    ("search older than Prowlarr's memory", "! Nothing suitable found", "//radarr.", dict(movie={"lastSearchTime": ago(99999)})),
    ("every source switched off", "! No search source was asked", "//radarr.", dict(sources=[{**s, "enable": False} for s in SOURCES])),
    ("no source linked to Radarr", "! No search source was asked", "//radarr.", dict(linked=[])),
    ("sources added after the search", "! No search source was asked", "//radarr.", dict(sources=[{**s, "added": ago(5)} for s in SOURCES])),
    ("only the history is silent", "! Not known, Radarr is not answering", "//seerr.", dict(broken=["history/movie"])),
    ("only the episodes are silent", "! Not known, Sonarr is not answering", "//seerr.", dict(series=series(3, 8, 8), broken=["episode"])),
    ("Prowlarr silent", "! Nothing taken", "//radarr.", dict(silent=["Prowlarr"])),
    ("not released", "Not released yet", "//seerr.", dict(movie={"isAvailable": False})),
    ("found a moment ago", "Found, waiting its turn", "//seerr.", dict(history=[grabbed(1)], movie={"lastSearchTime": ago(1)})),
    ("in the queue", "Found, waiting its turn", "//seerr.", dict(queue=[job("queued")])),
    ("just started", "Downloading, just started", "//seerr.", dict(queue=[job("downloading", sizeleft=1000, added=ago(1))])),
    ("nothing came in yet", "Downloading 0 %", "//seerr.", dict(queue=[job("downloading", sizeleft=1000, timeleft=None)])),
    ("downloading", "Downloading 43 %, 12 min left", "//seerr.", dict(queue=[job("downloading")])),
    ("handed over by add-film.sh, without a date", "Downloading 43 %, 12 min left", "//seerr.", dict(queue=[{k: v for k, v in job("downloading").items() if k != "added"}])),
    ("hours left", "Downloading 43 %, 2 h 5 min left", "//seerr.", dict(queue=[job("downloading", timeleft="02:05:00")])),
    ("days left", "Downloading 43 %, more than a day left", "//seerr.", dict(queue=[job("downloading", timeleft="1.02:03:04")])),
    ("paused", "Paused at 43 %", "//seerr.", dict(queue=[job("paused")])),
    ("nobody shares it", "! Stuck at 43 %, nobody shares it now", "//seerr.", dict(queue=[job("warning", errorMessage="The download is stalled with no connections")])),
    ("nobody connected yet", "Downloading, just started", "//seerr.", dict(queue=[job("warning", errorMessage="The download is stalled with no connections", added=ago(1))])),
    ("another trouble", "! Stuck at 43 %: disk is full", "//seerr.", dict(queue=[job("warning", errorMessage="disk is full")])),
    ("failed", "! Failed", "//seerr.", dict(queue=[job("failed")])),
    ("failed before", "! Failed: broken file", "//seerr.", dict(history=[{"eventType": "downloadFailed", "date": ago(20), "data": {"message": "broken file"}}, grabbed(29)])),
    ("download taken away", "! Stopped, the download was removed", "//seerr.", dict(history=[grabbed(29)])),
    ("searched again after that", "! Not found", "//radarr.", dict(history=[grabbed(500)], prowlarr=[answer(1, 0), answer(2, 0)])),
    ("qBittorrent silent", "! qBittorrent is not answering", "//seerr.", dict(queue=[job("downloadClientUnavailable")])),
    ("importing", "Adding to the library", "//seerr.", dict(queue=[job("completed", trackedDownloadState="importing")])),
    ("import by hand", "! Downloaded, import it by hand", "//seerr.", dict(queue=[job("completed", trackedDownloadState="importBlocked")])),
    ("on the disk, just now", "Downloaded, soon in Jellyfin", "//seerr.", dict(movie={"hasFile": True, "movieFile": {"dateAdded": ago(5)}})),
    ("on the disk for hours", "Downloaded, but Jellyfin doesn't show it", "//seerr.", dict(movie={"hasFile": True, "movieFile": {"dateAdded": ago(200)}})),
    ("series on the disk", "Downloaded, soon in Jellyfin", "//seerr.", dict(series=series(8, 8, 8), shows=True)),
    ("series, no library for it", "Downloaded, Seerr sees no Shows library yet", "//seerr.", dict(series=series(8, 8, 8))),
    ("in Jellyfin", "Ready to watch", "//seerr.", dict(movie={"hasFile": True}, media={"status": 5})),
    ("removed from Radarr", "Removed from Radarr", "//seerr.", dict(movie={"gone": True})),
    ("series downloading", "3 of 8 episodes. Downloading 43 %", "//seerr.", dict(series=series(3, 8, 8), queue=[job("downloading"), job("downloading", id=2)])),
    ("series, rest not found", "! 3 of 8 episodes. Not found", "//sonarr.", dict(series=series(3, 8, 8), episodes=missing, prowlarr=[answer(n, 0, "Lantern Street S01", "Sonarr") for n in (1, 2)])),
    ("series, all of it", "Ready to watch", "//seerr.", dict(series=series(8, 8, 8), media={"status": 5})),
    ("series, the requested season", "Ready to watch", "//seerr.", dict(series=series(8, 8, 8), request={"status": 5}, media={"status": 4})),
    ("series, all so far", "3 of 8 episodes, the rest isn't out yet", "//seerr.", dict(series=series(3, 3, 8), media={"status": 4})),
    ("season 1 is there, season 2 isn't broadcast yet", "Season 2: not released yet", "//seerr.", dict(series=series(8, 8, 8), request={"seasons": [{"seasonNumber": 1}, {"seasonNumber": 2}]}, media={"status": 5}, shows=True)),
    ("only season 2 asked for, not broadcast yet", "Not released yet", "//seerr.", dict(series=series(8, 8, 8), request={"seasons": [{"seasonNumber": 2}]}, media={"status": 5}, shows=True)),
    ("two seasons are there, the third isn't broadcast yet", "Seasons 1 and 2 ready, season 3 not released yet", "//seerr.", per_season((8, 8, 8), (6, 6, 6), (0, 0, 9), done=(1, 2))),
    ("the same, announced without episodes", "Seasons 1 and 2 ready, season 3 not released yet", "//seerr.", per_season((8, 8, 8), (6, 6, 6), (0, 0, 0), done=(1, 2))),
    ("the last season is still running", "Season 1 ready, season 2 still running", "//seerr.", per_season((8, 8, 8), (3, 3, 9), done=(1,))),
    ("one running, one to come", "Seasons 1, 2 and 3 ready, season 4 still running, season 5 not released yet", "//seerr.", per_season((8, 8, 8), (8, 8, 8), (8, 8, 8), (3, 3, 9), (0, 0, 9), done=(1, 2, 3))),
    ("the second isn't in Jellyfin yet", "Season 1 ready, season 2 soon in Jellyfin, season 3 not released yet", "//seerr.", per_season((8, 8, 8), (6, 6, 6), (0, 0, 9), done=(1,))),
    ("the second is downloading, the third to come", "8 of 23 episodes. Downloading 43 %", "//seerr.", {**per_season((8, 8, 8), (0, 6, 6), (0, 0, 9), done=(1,)), "queue": [job("downloading")]}),
    ("three seasons, all there", "Ready to watch", "//seerr.", {**per_season((8, 8, 8), (6, 6, 6), (9, 9, 9), done=(1, 2, 3)), "media": {"status": 5}}),
    ("series not broadcast yet", "Not released yet", "//seerr.", dict(series=series(0, 0, 8))),
    ("Radarr silent", "! Not known, Radarr is not answering", "//seerr.", dict(silent=["Radarr"])),
]
bad = 0


def say(ok, name, seen):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", f"{name}: {seen}")


for name, start, link, given in CASES:
    r.get = world(**given)
    out = r.rows()
    row = next(x for x in out if x["name"] not in r.APPS)
    row["status"] = row["status"].replace("\u00a0", " ")
    say(row["status"].startswith(start) and link in row["link"] and (start != "Requested" or row["status"] == start), name, row["status"])

other = {"id": 4, "type": "movie", "status": 3, "createdAt": ago(90), "seasons": []}
many = [{**other, "media": {"tmdbId": n, "externalServiceId": 0, "status": 1}} for n in (70, 81, 82, 83, 84, 85)]
base = world(more=many)
r.get = lambda app, path: {"title": "Copper Garden"} if path.startswith("movie/") else base(app, path)
say(len(r.rows()) == 5, "five rows, the same film once", f"{len(r.rows())} rows")
r.get = world(queue=[job("downloading")], request={"media": {"tmdbId": 99, "externalServiceId": 0, "status": 1}, "status": 3})
page = r.get
r.get = lambda app, path: {"title": "Copper Garden"} if path.startswith("movie/") else page(app, path)
out = r.rows()
say([x["status"][:11] for x in out] == ["Declined", "Downloading"], "a download outside the five is shown too", f"{len(out)} rows")
r.get = world(silent=["Seerr"], queue=[job("downloading")])
out = r.rows()
say(out[0]["name"] == "Seerr" and out[0]["status"].startswith("! Not answering") and out[1]["status"].startswith("Downloading"), "Seerr silent, downloads stay", out[0]["status"])
r.get = lambda app, path: {"results": []} if app == "Seerr" else {"records": []} if path.startswith("queue") else []
say(r.rows()[0]["name"] == "Nothing requested yet", "no request at all", r.rows()[0]["name"])
asleep = world(silent=["Seerr"])
r.get = lambda app, path: {"initialized": False} if path == "settings/public" else asleep(app, path)
say([x["status"] for x in r.rows()] == ["! Waits for your first sign-in"], "Seerr isn't set up yet", r.rows()[0]["status"])
sys.exit(bool(bad))
