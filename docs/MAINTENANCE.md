# Maintenance

Run every command in the folder `request-to-watch`. Start with `./check.sh`: it tests every app and every connection, and changes nothing.

## Something is wrong
| You see | Usual reason | Do |
|---|---|---|
| `./check.sh` says FAIL for one app | it stopped or hangs | `sudo docker compose restart radarr` (or its name), wait a minute, check again |
| `./check.sh` says "Homepage doesn't answer", or the pages of the apps show an error 502 | Homepage is down, and so all pages behind its sign-in are shut | [The start page is down](#the-start-page-is-down) |
| `./check.sh` says FAIL settings | a value in `.env` is wrong, and the line names it | correct it, then `./install.sh` |
| still FAIL | its settings are not right | `./install.sh`, it repairs all connections |
| the reason isn't clear | | `sudo docker compose logs --tail 50 radarr` |
| "Host validation failed" on the start page, or links that lead nowhere | this machine has a new address | correct `ADDRESS` in `.env`, then `./install.sh`. Give the machine a fixed address in your router |
| "! Not found" or "! Search source didn't answer" on the start page | Internet Archive doesn't have it, or didn't answer | wait, or use `./add-film.sh`. To search again: Radarr → the film → the magnifying glass |
| `add-film.sh`: "no requested film has this title" | Radarr doesn't know the film yet | request it in Seerr first; Radarr has it a few seconds later |
| `add-film.sh`: "no video file within the film's quality and your size limit" | every file on that page is too large, or 4K while you asked for Normal | raise the limit in `.env` and run `./install.sh`, or take another page |
| "! Nothing suitable found" | there are copies, but too small, too large or filmed in a cinema | Radarr → the film → the person icon (Interactive Search): it says why it refused each copy, and takes the one you choose |
| "! Stuck", nobody shares it | the only person who shared it is gone | wait, or Radarr → Activity → Queue → the x → "Blocklist and Search" for another copy |
| a download is slow | few people share it | wait. In qBittorrent, "Seeds" shows how many share it |
| a download is at 100 % but isn't filed | Radarr doesn't understand the name of the file | Radarr → Activity → Queue → the person icon at the end of the line: choose the film, then Import |
| a finished film isn't in Jellyfin after 5 minutes | Jellyfin missed it | Jellyfin → Dashboard → Libraries → Scan All Libraries |
| Radarr: "Not enough free space" | under 20 GB free | make room on the media disk |
| the right password is refused by qBittorrent | five wrong tries, from anywhere, lock it for an hour; downloads go on | `sudo docker compose restart qbittorrent` |
| you deleted a film by mistake | it waits 30 days | take it back from `_downloads/_deleted` in the media folder |
| Radarr warns "No indexers available with RSS sync enabled" | on purpose: regular polling makes Prowlarr pause the Archive | nothing |

Restart the machine and the apps start by themselves.

## The start page is down
Homepage holds the one sign-in. While it is down, Radarr, Sonarr, Prowlarr, Bazarr and qBittorrent stay shut. Nothing is lost: downloads, Seerr and Jellyfin go on.
1. `sudo docker compose restart homepage`, wait a minute, then `./check.sh`.
2. Still down? `./install.sh`, then `sudo docker compose logs --tail 50 homepage`.
3. You need an app before that is solved? The machine itself always gets in. This command shows the address of Radarr inside Docker; its port is `7878`, Sonarr's `8989`, Prowlarr's `9696`, Bazarr's `6767`, qBittorrent's `8080`:
   ```bash
   sudo docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' request-to-watch-radarr-1
   ```
   Then on your computer, with that address, and your own name and machine: `ssh -N -L 7878:172.18.0.5:7878 you@192.0.2.10`. While it runs, `http://localhost:7878` on your computer is Radarr.

## Back up the settings
Films are not in this backup. It holds your password, so only root may read it; keep every copy just as private. The apps stop for a few seconds; running downloads go on afterwards.
```bash
sudo docker compose stop
sudo sh -c 'umask 077; tar -czf ../rtw-backup.tgz config .env'
sudo docker compose start
sudo tar -tzf ../rtw-backup.tgz | wc -l
```
The last line shows the number of files, some hundreds; an error means that the backup is no good. Copy `rtw-backup.tgz` to another machine.

## Put a backup back
Everything requested or changed after the backup is gone; films stay. On a new machine first install Docker, clone this project and put the backup next to its folder.
1. Is the backup good? This shows the number of files, some hundreds. Stop here if there is an error.
   ```bash
   sudo tar -tzf ../rtw-backup.tgz | wc -l
   ```
2. Only where the apps are installed already: stop them, and keep the settings of today aside.
   ```bash
   sudo docker compose down
   sudo mv config "config.old-$(date +%F-%H%M)"
   ```
3. Put the backup in place and start.
   ```bash
   sudo tar -xzpf ../rtw-backup.tgz
   ./install.sh
   ./check.sh
   ```
4. On a new machine, `ADDRESS` in `.env` is still the old one: correct it, then `./install.sh` again. When everything works, delete the settings you put aside; they hold your password too: `sudo rm -r config.old-*`.

## Update one app
Usually you update everything together with `git pull && ./install.sh`. To take a newer version of one app before this project does:
1. Make a backup. An app may change its database, and then only a backup brings the old version back.
2. Find the newest version on the app's releases page, and write it in the same style as in the `image:` line in `compose.yaml` (Jellyfin: `compose.jellyfin.yaml`):
   - Radarr, Sonarr, Prowlarr, Bazarr, qBittorrent: `github.com/linuxserver/docker-radarr/releases`, `docker-sonarr` and so on. Skip names with `develop` or `nightly`.
   - `github.com/seerr-team/seerr/releases`, `github.com/gethomepage/homepage/releases`, `github.com/jellyfin/jellyfin/releases` (without the `v`), `github.com/caddyserver/caddy/releases` (without the `v`).
3. In that `image:` line change the version, and delete everything from `@sha256` to the end of the line.
4. `./install.sh`, then `./check.sh`. If Bazarr sees an old version: `sudo docker compose restart bazarr`.
5. Pin it again, so that you always get exactly these files. This shows a line that ends in `@sha256:...`; copy that ending, from the `@` on, to the end of the `image:` line. For Homepage, with your version in place of `vX.Y.Z`:
   ```bash
   sudo docker image inspect -f '{{index .RepoDigests 0}}' ghcr.io/gethomepage/homepage:vX.Y.Z
   ```

To go back: undo your change with `git checkout compose.yaml`, then put the backup back. Undo it also before the next `git pull`, which otherwise refuses to run.

## Change the password
Letters and digits only.
1. Jellyfin (if it was installed here): the person icon → Profile → Password. Seerr uses this one too.
2. In `.env` change `ADMIN_PASSWORD`, then run `./install.sh` and `./check.sh`.

Devices that are signed in stay so. To sign out all of them, for example after losing a phone, delete the line `HOMEPAGE_AUTH_SECRET` in `.env` as well, before `./install.sh`; it makes a new one. In Jellyfin: Dashboard → Devices.

## Back to version 1.0.1
Your requests, films and password stay. The first line comes first, because 1.0.1 would otherwise leave Bazarr and qBittorrent without a sign-in.
```bash
sudo python3 -B setup.py own-logins
sudo docker compose down --remove-orphans
git checkout a44afef
./install.sh
./check.sh
```
What stays from 1.1.0: the smallest sizes, and Seerr looking into Jellyfin every five minutes. Forward again: `git checkout main`, then `./install.sh`.

## Films on a network folder
`MEDIA` may be a folder of another machine, mounted by Linux. We ran a set-up like this one on a Windows share for days. What matters:
- **Mount it so that `PUID` can write.** For a Windows or Samba share, one line in `/etc/fstab`, with your own names:
  ```
  //your-server/media /mnt/media cifs credentials=/root/.smb-media,uid=1000,gid=1000,nolease,_netdev,nofail 0 0
  ```
  Without `nolease`, filing a finished film failed with "Invalid argument". `nofail` lets the machine start when the other one is off.
- **Leave qBittorrent's "Disk IO type" on "Pread/pwrite"** (Tools → Options → Advanced). With "POSIX-compliant" the same share gave 1.5 MB/s instead of 40.
- **Start the apps only when the folder is there.** Otherwise Docker can start them before the mount, and they fail until you run `sudo docker compose up -d`. On a machine that does nothing else, run
  `sudo systemctl edit docker.service` and add these two lines. If other things run in Docker, don't: they would wait for the folder too.
  ```
  [Unit]
  RequiresMountsFor=/mnt/media
  ```
- **Jellyfin on the machine that holds the films** notices new files at once. Over the network it may not; then a scan every hour helps: Dashboard → Scheduled Tasks → Scan Media Library.
