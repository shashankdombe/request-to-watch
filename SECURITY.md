# Security

This is made for a home network or a private network such as Tailscale. **Don't forward its ports on your router**, and don't install it on a server with a public address. If your provider gives you IPv6,
check that your router blocks incoming connections. The apps get security fixes often, and nothing here updates by itself.

What it does:
- Every app asks for a login. The installer makes one random password; the keys of the apps are random too. They are kept in `.env` and `config/`, which only you and root can read. Whoever may use Docker on this machine can read them too.
- All apps are reachable only through Caddy, so a certificate covers all of them. No app can control Docker, and none can gain more rights than it starts with.
- A bundled Jellyfin can read your films but not change them.

What you should know:
- Without a certificate everything travels as plain http. Somebody in the same network could read the password. See "https" in the README.
- Docker opens its ports past `ufw`. A rule in `ufw` doesn't close them.
- The apps can reach other machines in your network, as any program on this machine can.
- Bazarr 1.6.3 has three published holes, all rated medium, that are fixed only in its test versions so far ([list](https://github.com/morpheus65535/bazarr/security/advisories)). A web page that you open while you are
  signed in to Bazarr could make it call addresses in your network, and a prepared subtitle file could make it hang. What limits the harm: it is not reachable from the internet, it can't control Docker, and you
  rarely need to sign in to it. We update when the fixed version is final.
- Homepage, Radarr and Sonarr know the password, because they sign in to qBittorrent. A break-in into one of them opens all.
- Jellyfin 12.4 has four published holes without a fix so far (CVE-2026-119549, -119550, -119551 and -152860). All need an account: give accounts only to people you trust, and don't rely on its parental controls.
- One password opens all apps. Give other people their own Jellyfin account instead.

## Report a problem
Please use "Report a vulnerability" on this project's Security page on GitHub. If that button isn't there, open an issue that only asks for a private contact, without any details. Problems in an app itself belong to that app's project.
This is a hobby project of one person: expect an answer within some days, not hours. Only the newest version gets fixes.
