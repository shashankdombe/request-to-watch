# For AI helpers

This project installs eight apps, and Caddy as the door to them, with Docker so that a person can request a film in Seerr and watch it in Jellyfin. `README.md` explains it, `docs/MAINTENANCE.md` solves problems.

Asked to install it? Follow "Let an AI install it for you" in `README.md`: look first, ask the person, show the plan, then install and test.

| File | Holds |
|---|---|
| `.env` | the person's settings, the password and the keys (not in git) |
| `compose.yaml`, `compose.jellyfin.yaml` | the apps, their exact versions, folders and ports; the second one only with a bundled Jellyfin |
| `setup.py` | checks `.env`, makes passwords, connects the apps through their APIs, tests them |
| `install.sh`, `check.sh`, `add-film.sh`, `uninstall.sh` | the four commands |
| `caddy/Caddyfile` | which port leads to which app |
| `homepage/` | the start page; `install.sh` copies it to `config/homepage/` |
| `config/`, `certs/` | made by `install.sh`, never in git |

## Rules
1. Never print, save or send the password or a key. They are in `.env` and in `config/`. The person can read the password with `grep ADMIN_PASSWORD .env`; give that command, don't run it.
2. Never delete a film or stop a download unless the person asks for exactly that.
3. Never open a port on the router, and never remove a login.
4. Ask before an update, a restore, a password change or `./uninstall.sh`.
5. Internet Archive is the only search source here. Don't add others to this project, and never disguise Prowlarr as a browser.
6. `./check.sh` and reading logs are always fine. After any change, run `./install.sh`, then `./check.sh`; no line may say FAIL.

## Looks wrong, is right
| You may notice | Why |
|---|---|
| "No indexers available with RSS sync enabled" in Radarr and Sonarr | regular polling makes Prowlarr pause the Archive for hours |
| `DiskIOType=PreadPwrite` | "Posix" is about 25 times slower on a network folder |
| `about.txt` in `Movies` and `TV` | Jellyfin doesn't watch an empty folder, so it would miss the first film |
| no health check for Homepage in `compose.yaml` | its image has its own |
| the install scripts call `sudo` themselves | they write files for several users, and Docker needs it |
