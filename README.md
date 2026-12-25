# request-to-watch

Ask for a film on your phone. It is searched, downloaded, given subtitles, and appears in Jellyfin.

This is an installer for eight well-known open-source apps on one Linux machine. It starts them with Docker, connects them to each other, and gives
them one password and one sign-in. It is small enough to read: two Compose files, two Python files, a few short scripts.

<img src="docs/images/start-page.png" width="300" alt="The start page on a phone: five requests with their state, two of them downloading, and the buttons Request a film and Watch"> <img src="docs/images/request.png" width="300" alt="Asking for a film in Seerr, with the quality Normal chosen">

**In short:** free, for one Linux machine at home. About 5 minutes to install, plus Docker if you don't have it. You need to be able to use a terminal, or [let an AI do it with you](#let-an-ai-install-it-for-you).

[Install](#install) · [Your first film](#your-first-film) · [How it works](#how-it-works) · [Settings](#settings) · [Questions](#questions) · [Something is wrong](docs/MAINTENANCE.md#something-is-wrong) · [Known limits](#known-limits) · [How it was made](#how-it-was-made)

## Use it for films you may share
Films and shows are protected by copyright. Use this only for what you may download and share where you live: films in the public domain, films with a
free licence, or your own. The one search source it sets up is [Internet Archive](https://archive.org/details/movies). The Archive doesn't check every upload, so look
at the licence on the film's page. Further sources are your own choice and your own responsibility, in Prowlarr.

## What you need
- A 64-bit Linux machine that stays on, with 4 GB of memory, 10 GB of disk for the apps, and space for films. A user who may use `sudo`.
- Docker 28 or newer with Compose v2, Python 3.9 or newer, and git. On Ubuntu: `sudo apt update && sudo apt install -y docker.io docker-compose-v2 python3 git`.
  On other systems: [Docker's own guide](https://docs.docker.com/engine/install/).

Tested on Ubuntu 26.04 with Docker 29 and Compose 2.40, on an Intel/AMD machine. All images also exist for arm64 (Raspberry Pi 4 and 5), but that is not tested.
Neither are other Linux systems, SELinux, IPv6-only networks, rootless Docker and Podman.

## Install
```bash
git clone https://github.com/shashankdombe/request-to-watch
cd request-to-watch
cp .env.example .env
nano .env
./install.sh
```
In `.env` fill in two lines, `MEDIA` (the folder for films) and `ADDRESS` (the address of this machine; `hostname -I` shows it, take the first).
Give the machine a fixed address in your router, so that it stays right. Every other line has a comment and a sensible value. If something in it is wrong, `install.sh` says what, and nothing is started.

`install.sh` and the other scripts ask for your `sudo` password themselves, so you need no other rights for Docker. The first run takes about 5 minutes, most of it downloading 2 GB. "Trying again in 20 seconds"
is no fault: the servers with the apps sometimes refuse a moment of many downloads. At the end it shows the address of your start page. To see your password:
```bash
grep ADMIN_PASSWORD .env
```
The start page asks for this password, and that one sign-in opens Radarr, Sonarr, Prowlarr, Bazarr and qBittorrent too. A device stays signed in for 30 days after its last visit. Seerr and Jellyfin ask once
more, because there everybody can have an own account; yours is `admin` with the same password. Then test everything; no line may say FAIL:
```bash
./check.sh
```
On your phone, open the start page and choose "Add to Home Screen" in the share menu.

## Let an AI install it for you
This works with an AI that can run commands on the machine, such as Claude Code. An AI in a chat window can guide you too: then you type its commands and paste the answers back. Copy all of this:

```text
Install "request-to-watch" on my Linux machine and explain each step in plain words. I may be new to this.
Project: https://github.com/shashankdombe/request-to-watch

Before anything else, read these files of the project completely: README.md, AGENTS.md, .env.example, docs/MAINTENANCE.md, SECURITY.md.
Follow them. If they and this text disagree, the files are right. Don't invent commands or settings that they don't have.

1. LOOK FIRST, change nothing. Find out and tell me in a short table: the Linux version, 64-bit or not, memory, free disk space, whether git, Python 3.9 or
   newer, Docker 28 or newer and Docker Compose v2 are there and running, and whether one of the ports in .env.example is in use. Say clearly if something is missing
   or not tested by the project.
2. ASK ME, all in one message, with your suggestion for each:
   - Which folder for the films? It needs a lot of space and must not be inside the project's folder.
   - Do I have Jellyfin already? If yes, its address.
   - Which languages for subtitles, and which time zone?
   - Are the size limits in .env.example right for my disk?
   - Is this machine only in my home network? If it has a public address, stop and tell me why this is not the place for it.
   Find out ADDRESS, PUID and PGID yourself and show me what you found.
3. SHOW ME THE PLAN: every command that installs software or needs sudo. Wait for my yes.
4. INSTALL: what is missing, then the project as in README, "Install". Fill in .env with my answers. Run ./install.sh. If I have to type my sudo password,
   tell me to do it in my own terminal; never ask me for it.
5. TEST: run ./check.sh. No line may say FAIL. A NOTE about Internet Archive is normal. If something fails, use the table "Something is wrong" in
   docs/MAINTENANCE.md, change one thing at a time, and test again. After three tries without success, stop and give me the exact message.
6. FIRST FILM: take me through "Your first film" in README, until it plays in Jellyfin.
7. FINISH with a short summary: the address of the start page, how to put it on my phone, how I see my password myself, how to update, how to make a backup,
   what is still open, and how to remove everything.

Rules, all the time:
- Never show, repeat, store or send a password or key. After ./install.sh has run, .env holds them: don't print that file. To change a setting there, change only
  its line. Give me the command to see the password; I run it.
- Never open a port on my router, and don't switch off a firewall. Never weaken the sign-in: the apps stay reachable only through Caddy, and Caddy asks Homepage.
- Don't delete anything of mine. Ask before every step that can't be undone.
- The project sets up one search source, Internet Archive. Don't add others.
- If you are not sure, say so and ask.
```

**Later on**, open your AI in the folder `request-to-watch` and use one of these:

| You want | Say |
|---|---|
| help with a fault | `Read AGENTS.md and docs/MAINTENANCE.md. This is wrong: ... . Run ./check.sh, tell me the likely cause, and ask me before you change something. Never show my password.` |
| an update | `Read AGENTS.md, CHANGELOG.md and docs/MAINTENANCE.md. Make a backup, then update as README says, then run ./check.sh. Ask me before each step, and never show my password.` |
| to understand it | `Read README.md, compose.yaml and setup.py. Explain in plain words what each app does and what happens after I request a film.` |

## Your first film
Big Buck Bunny is a short animated film that its makers, the Blender Foundation, gave away with a free licence.
1. Open the start page and give your password. Choose **Request a film**. Seerr shows "Login with Jellyfin": sign in as `admin` with the same password.
2. Search for `Big Buck Bunny`. Tap the first hit, the one with the picture of the rabbit (another one without a picture is not the film), choose **Request**, and confirm with **Request**.
   If you don't see it: add `/movie/10378` to the address of Seerr, for example `http://192.0.2.10:5055/movie/10378`.
3. Radarr now searches Internet Archive by itself. The Archive often doesn't answer Prowlarr, the app that searches. So hand over the film directly:
   ```bash
   ./add-film.sh https://archive.org/details/BigBuckBunnyFULLHD60FPS
   ```
4. Watch it arrive on the start page. It takes from two minutes to half an hour, as the Archive's speed varies a lot. About a minute after that
   it is in Jellyfin: choose **Watch**, and sign in with the same name and password. Up to five minutes later the start page says "Ready to watch".

For any other film: request it in Seerr, wait a few minutes, and if nothing starts, look for it on [archive.org](https://archive.org/details/movies) and give the address of its page to
`./add-film.sh`. It works for films, not for shows.

## How it works
```mermaid
flowchart LR
  you([You]) -->|request| Seerr
  Seerr --> Radarr["Radarr (films)<br>Sonarr (shows)"]
  Radarr -->|search| Prowlarr
  Radarr -->|download| qBittorrent
  qBittorrent --> folder[("your media folder")]
  Bazarr -->|subtitles| folder
  folder --> Jellyfin
  Jellyfin -->|watch| you
```
**Homepage** is the start page, and **Caddy** is the door through which you reach all of them. Before it opens Radarr, Sonarr, Prowlarr, Bazarr or qBittorrent, it asks Homepage whether you are signed in.

**Your requests** on the start page shows the last five, everything that is downloading, and where each one stands: searching, found, how many percent, ready to watch. A line with "!" needs you. "! Not found" means that
no search source has it: wait, or look for it on archive.org and use `./add-film.sh`. "! Stuck at 43 %, nobody shares it now" means that the download waits for somebody who has the file. Tap a line to get to the film. For a show it also says which seasons are ready while another one
isn't broadcast yet. More is in [docs/MAINTENANCE.md](docs/MAINTENANCE.md#something-is-wrong).

| Address | App | You need it |
|---|---|---|
| `:3000` | Homepage | every day, it links to all the others |
| `:5055` | Seerr | to ask for films and shows |
| `:8096` | Jellyfin | to watch; there is an app for phones and TVs |
| `:7878` `:8989` | Radarr, Sonarr | to pick another copy, or to delete a film |
| `:8080` | qBittorrent | to see the downloads in detail |
| `:9696` `:6767` | Prowlarr, Bazarr | rarely |

What the installer decides for you:
- **Two qualities.** "Normal" is up to 1080p and the default, "4K" is up to 2160p. The best height wins, and then the copy that most people share. Lower quality is taken only if there is nothing better.
- **Neither blurred nor huge.** A two-hour film in 1080p is taken from 3 to 12 GB, in 720p from 1.8 to 12 GB, in 4K from 7 to 30 GB. The largest sizes are yours to change: `MAX_MB_PER_MINUTE` in `.env`. Files named as filmed in a cinema are not taken.
- **Five downloads at once.** The others wait their turn. A very slow one doesn't count.
- **Sharing stops when a download is finished**, and uploads are limited to 50 KB/s until then.
- **30 days to change your mind:** what you delete in Radarr or Sonarr waits in `_downloads/_deleted` in your media folder.
- **20 GB of your disk stay free:** below that, no film is downloaded or filed any more.
- **Nothing updates by itself.** Every app is pinned to an exact version.
- **No usage reports.** Radarr, Sonarr, Prowlarr and Bazarr would send some to their makers; that is switched off.

Your media folder gets `Movies`, `TV` and `_downloads`. Leave the small file `about.txt` in the first two: Jellyfin doesn't watch an empty folder. Everything else stays in the folder `request-to-watch`: `config/` holds the settings of the apps, `.env` your settings and the password.

## Settings
All of them are in `.env`, each with a comment. After a change, run `./install.sh` again. It is always safe to run again: it keeps your password, requests and films.
It does put its own settings back, for example the size limits, if you changed those inside an app.

### You already have Jellyfin
Write its address in `.env` before you install, for example `JELLYFIN=http://192.0.2.20:8096`. Then two steps are yours:
1. In Jellyfin, add `Movies` and `TV` from your media folder as libraries, if it doesn't have them.
2. Do this right after the installation, because until then anybody in your network can take Seerr over. Open Seerr from the start page: **Configure Jellyfin**, type the address without `http://` and without
   the port, which has its own box; tick **Use SSL** if yours starts with `https`. Then an e-mail address of your choice, and the name and password of a Jellyfin administrator, **Sign In**. Then **Sync Libraries**, tick them, **Continue**, **Finish Setup**. Radarr and Sonarr are filled in already.

### Messages on your phone
Seerr can send a message when a film is ready. It needs no other app, but on a phone it works **only with https** (next section). First allow it once, as `admin`:
in Seerr, Settings → Notifications → Web Push → tick **Enable Agent** → **Save Changes**. Then on the iPhone, with iOS 16.4 or newer:
1. In Safari open Seerr and sign in. Share → **Add to Home Screen** → **Add**.
2. Open Seerr from the new icon, and sign in again if it asks.
3. Your picture at the top right → Settings → Notifications → Web Push → **Enable web push** → **Allow**. On that page you also choose which messages you want, then **Save Changes**; **Request Available** is the one that says it is ready.

These taps were checked in a browser, not on a real iPhone. Seerr has other ways too, such as e-mail, Telegram or ntfy: Settings → Notifications.

### Use it away from home, and https
Don't open ports on your router for this. Use a private network between your own devices, for example [Tailscale](https://tailscale.com). It encrypts everything, so plain http is fine there.

At home, plain http means that somebody in your network could read your password on its way. For https you need a name and a certificate for it. With
Tailscale, after switching on [HTTPS certificates](https://tailscale.com/kb/1153/enabling-https) (not tested by us with this version):
```bash
sudo tailscale cert --cert-file /root/rtw.crt --key-file /root/rtw.key your-machine.your-net.ts.net
```
Put that name into `ADDRESS` and the two files into `TLS_CERT` and `TLS_KEY`, then run `./install.sh`. Such a certificate lasts 90 days; repeat both commands before that.

### Films on another machine
`MEDIA` can be a network folder. Two things matter, or films fail to be filed or downloads crawl: see [docs/MAINTENANCE.md](docs/MAINTENANCE.md#films-on-a-network-folder).

## Update
```bash
git pull
./install.sh
```
Read [CHANGELOG.md](CHANGELOG.md) and make a [backup](docs/MAINTENANCE.md#back-up-the-settings) first. From every earlier version, your password, settings, requests and films stay as they are. [docs/MAINTENANCE.md](docs/MAINTENANCE.md) also says how to update a single app, and what to do when something is wrong.

## Remove
```bash
./uninstall.sh              # removes the apps, keeps settings and password
./uninstall.sh --settings   # removes those too
```
Neither touches your media folder. After the second one you can delete the folder `request-to-watch`.

## Questions
| Question | Answer |
|---|---|
| Does it cost anything? | No. All the apps are free and need no subscription. |
| Windows or Mac? | Not directly. A virtual machine with Ubuntu works: we tested it in one on Windows (Hyper-V). On a Mac it is not tested. |
| A Raspberry Pi or a NAS? | A Raspberry Pi 4 or 5 should work, but is not tested. For a NAS look at [Alternatives](#alternatives). |
| Do I need to understand all the apps? | No. For every day there are two: Seerr to ask, Jellyfin to watch. The start page leads to both. |
| Can my family use it? | Yes. Make an account for each in Jellyfin, then Seerr → Users → Import. Each signs in to Seerr and Jellyfin with that own account. Keep the `admin` password to yourself: it opens everything. |
| Why do I sign in three times? | Once on the start page, which also opens the five apps behind it, once in Seerr, once in Jellyfin. The last two have an account for each person. A device then remembers all three. |
| Does it work on the TV? | Yes, with the Jellyfin app. Give it the address that **Watch** on the start page opens, up to the port, for example `http://192.0.2.10:8096`. |
| Does a film download again after I delete it? | Not if you delete it in Radarr, with its files. It then waits 30 days in `_downloads/_deleted`. |
| Can I choose the quality? | Yes, as `admin`, in the request form: Normal (up to 1080p) or 4K. Others get Normal. The size limits are in `.env`. |
| Can I request several films at once? | Yes. Five download at the same time, a few more if some are very slow. The others wait. |
| Why is a download slow? | Mostly because few people share that file. More in [docs/MAINTENANCE.md](docs/MAINTENANCE.md#something-is-wrong). |
| Does it change my existing films? | Files that are already in `Movies` or `TV` are left alone. |
| How do I get rid of it? | `./uninstall.sh`. Your films stay. |

## Known limits
- **Internet Archive often doesn't answer Prowlarr.** Prowlarr says who it is when it asks, and on our test days the Archive let many of those requests wait without an answer. We don't
  disguise it. `./add-film.sh` asks under this project's own name, and only when you run it.
- It has few recent films and shows. That is what a legal and free source looks like.
- **The one sign-in is Homepage's.** If Homepage is down, the five apps behind it are shut, for you too; downloads, Seerr and Jellyfin go on. [What to do](docs/MAINTENANCE.md#the-start-page-is-down).
- **Don't share this machine.** Everybody who has a login on the Linux machine itself, and some programs on it, can open those five apps without the password ([SECURITY.md](SECURITY.md)). Other people in your network can't.
- Other people in your home need their own account: make one in Jellyfin, then Seerr → Users → Import. Everybody who knows the `admin` password can change everything.
- No VPN, no Usenet, no music, no Plex.
- Search in Seerr, posters, subtitles and the small pictures on the start page come from the internet, and those services see what is asked for. While you download, others who share the same file see your internet address.

## Alternatives
They do more, or something else. We read their pages in December 2026 and tried none of them.

| Take this one | If you want |
|---|---|
| [LavX/arrstack](https://github.com/LavX/arrstack) | a finished program that connects 12 services by itself, with an optional VPN, video conversion, trailers and several public search sources. The closest to this project, and it does more. It always takes the newest version of most apps |
| [navilg/media-stack](https://github.com/navilg/media-stack) | a well-known Compose file with a VPN and a guide, and to connect the apps yourself |
| [Pharkie/ultimate-arr-stack](https://github.com/Pharkie/ultimate-arr-stack) (also known through its copy RichDaMan/arr-stack) | a NAS from Synology, QNAP or Ugreen, or any Docker machine, with all downloads through a VPN, Usenet, and a long guide with a script for part of the settings |
| [Luctia/ezarr](https://github.com/Luctia/ezarr) | to choose from the widest list of apps, also Plex, music and audiobooks, and to connect them yourself |
| [iamngoni/media-server](https://github.com/iamngoni/media-server) | more than films on one machine: also music, Home Assistant and monitoring; you connect the apps yourself |

Take **this one** if you want few parts that you can read in an evening, exact versions that change only when you say so, a start page made for the phone, your existing Jellyfin or a new one, and a legal search source set up and no other.

## How it was made
Claude, the AI from Anthropic, helped to build this. It wrote most of the code and of these texts, in Claude Code, in December 2026. [Shashank Dombe](https://github.com/shashankdombe) decided what it should do, and uses a set-up like this one at home.

What was done so that you don't have to take that on trust:
- Installed on new Ubuntu machines again and again by following this page: a second installation, restart, backup and restore, https, removal, and a film from request to Jellyfin.
- A fresh AI installed it on an empty machine with only the prompt above, up to a playing film.
- Two fresh AI reviewers looked for security holes and mistakes. Those were corrected; what stays open is in [SECURITY.md](SECURITY.md).
- GitHub installs and tests every change on a new machine: [the results](https://github.com/shashankdombe/request-to-watch/actions).

**What is missing:** no independent programmer has read the code yet. It is short, so please do, and [tell us](https://github.com/shashankdombe/request-to-watch/issues) what you find. When you report a fault, add the lines of `./check.sh` that say FAIL, the version of your Linux and of Docker,
and never your `.env`.

## Licence
[MIT](LICENSE) for the files here. The apps have their own licences, and this project belongs to none of them: [Seerr](https://github.com/seerr-team/seerr), [Radarr](https://github.com/Radarr/Radarr), [Sonarr](https://github.com/Sonarr/Sonarr),
[Prowlarr](https://github.com/Prowlarr/Prowlarr), [qBittorrent](https://www.qbittorrent.org), [Bazarr](https://github.com/morpheus65535/bazarr), [Jellyfin](https://jellyfin.org), [Homepage](https://github.com/gethomepage/homepage) and [Caddy](https://caddyserver.com).
The pictures show Big Buck Bunny and Sintel, (c) Blender Foundation, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
