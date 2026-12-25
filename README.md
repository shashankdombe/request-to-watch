# request-to-watch

Ask for a film on your phone. It is searched, downloaded, given subtitles, and appears in Jellyfin.

This is an installer for eight well-known open-source apps on one Linux machine. It starts them with Docker, connects them to each other, and gives
them one password. It is small enough to read: two Compose files, one Python file, a few short scripts.

<img src="docs/images/start-page.png" width="300" alt="The start page on a phone: a film at 47 percent, and the buttons Request a film and Watch"> <img src="docs/images/request.png" width="300" alt="Asking for a film in Seerr, with the quality Normal chosen">

## Use it for films you may share
Films and shows are protected by copyright. Use this only for what you may download and share where you live: films in the public domain, films with a
free licence, or your own. The one search source it sets up is [Internet Archive](https://archive.org/details/movies). The Archive doesn't check every upload, so look
at the licence on the film's page. Further sources are your own choice and your own responsibility, in Prowlarr.

## What you need
- A 64-bit Linux machine that stays on, with 4 GB of memory, 10 GB of disk for the apps, and space for films. A user who may use `sudo`.
- Docker with Compose v2, Python 3.9 or newer, and git. On Ubuntu: `sudo apt update && sudo apt install -y docker.io docker-compose-v2 python3 git`.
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
The start page asks only for the password; everywhere else the user name is `admin`. Then test everything; no line may say FAIL:
```bash
./check.sh
```
On your phone, open the start page and choose "Add to Home Screen" in the share menu.

## Your first film
Big Buck Bunny is a short animated film that its makers, the Blender Foundation, gave away with a free licence.
1. Open the start page and give your password. Choose **Request a film**, and sign in to Seerr with **Login with Jellyfin**, as `admin` with the same password.
2. Search for `Big Buck Bunny`. Tap the first hit, the one with the picture of the rabbit (another one without a picture is not the film), choose **Request**, and confirm with **Request**.
   If you don't see it: add `/movie/10378` to the address of Seerr, for example `http://192.0.2.10:5055/movie/10378`.
3. Radarr now searches Internet Archive by itself. The Archive often doesn't answer Prowlarr, the app that searches. So hand over the film directly:
   ```bash
   ./add-film.sh https://archive.org/details/BigBuckBunnyFULLHD60FPS
   ```
4. Watch it arrive on the start page. It takes from two minutes to half an hour, as the Archive's speed varies a lot. About a minute after that
   it is in Jellyfin: choose **Watch**, and sign in with the same name and password. Seerr itself notices it within the hour.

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
**Homepage** is the start page, and **Caddy** is the door through which you reach all of them.

| Address | App | You need it |
|---|---|---|
| `:3000` | Homepage | every day, it links to all the others |
| `:5055` | Seerr | to ask for films and shows |
| `:8096` | Jellyfin | to watch; there is an app for phones and TVs |
| `:7878` `:8989` | Radarr, Sonarr | to pick another copy, or to delete a film |
| `:8080` | qBittorrent | to see the downloads in detail |
| `:9696` `:6767` | Prowlarr, Bazarr | rarely |

What the installer decides for you:
- **Two qualities.** "Normal" is up to 1080p and the default, "4K" is up to 2160p. Both have a size limit. Files named as filmed in a cinema are not taken.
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
Read [CHANGELOG.md](CHANGELOG.md) and make a [backup](docs/MAINTENANCE.md#back-up-the-settings) first. [docs/MAINTENANCE.md](docs/MAINTENANCE.md) also says how to update a single app, and what to do when something is wrong.

## Remove
```bash
./uninstall.sh              # removes the apps, keeps settings and password
./uninstall.sh --settings   # removes those too
```
Neither touches your media folder. After the second one you can delete the folder `request-to-watch`.

## Known limits
- **Internet Archive often doesn't answer Prowlarr.** Prowlarr says who it is when it asks, and on our test days the Archive let many of those requests wait without an answer. We don't
  disguise it. `./add-film.sh` asks under this project's own name, and only when you run it.
- It has few recent films and shows. That is what a legal and free source looks like.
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

## Licence
[MIT](LICENSE) for the files here. The apps have their own licences, and this project belongs to none of them: [Seerr](https://github.com/seerr-team/seerr), [Radarr](https://github.com/Radarr/Radarr), [Sonarr](https://github.com/Sonarr/Sonarr),
[Prowlarr](https://github.com/Prowlarr/Prowlarr), [qBittorrent](https://www.qbittorrent.org), [Bazarr](https://github.com/morpheus65535/bazarr), [Jellyfin](https://jellyfin.org), [Homepage](https://github.com/gethomepage/homepage) and [Caddy](https://caddyserver.com).
The pictures show Big Buck Bunny and Sintel, (c) Blender Foundation, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
