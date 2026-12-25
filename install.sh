#!/usr/bin/env bash
# Install, update or repair. Safe to run again: it keeps passwords, settings and films.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
[ "$EUID" = 0 ] || exec sudo bash "$PWD/install.sh"
need() { echo "FAIL $1"; exit 1; }
command -v docker >/dev/null || need "Docker is not installed. See README, \"What you need\""
docker compose version >/dev/null 2>&1 || need "Docker Compose v2 is missing. See README, \"What you need\""
docker info >/dev/null 2>&1 || need "Docker is not running. Try: sudo systemctl start docker"
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null || need "Python 3.9 or newer is missing. See README, \"What you need\""

python3 -B setup.py prepare
docker compose config -q
echo "getting the apps; the first time this takes some minutes"
for i in 1 2 3 4 5; do   # a registry may refuse a moment of many downloads; what is there already stays
  docker compose --progress quiet pull && break
  [ "$i" -lt 5 ] || need "the apps could not be downloaded, see the line above. Run ./install.sh again later; it goes on where it stopped"
  echo "trying again in 20 seconds"; sleep 20
done
# Caddy first: after an update from 1.0 it must ask for the one sign-in before the apps stop asking for theirs
docker compose --progress quiet up -d --no-deps caddy
for i in 1 2 3 4 5 6 7 8 9 10; do   # takes over a new Caddyfile or certificate without a restart
  said=$(docker compose exec -T caddy caddy reload --config /etc/caddy/Caddyfile --force </dev/null 2>&1) && break
  [ "$i" -lt 10 ] || need "Caddy refused its settings: $(tail -n 1 <<<"$said")"
  sleep 1
done
docker compose --progress quiet up -d --remove-orphans
docker compose --progress quiet restart requests   # takes over a new version of its script
python3 -B setup.py connect
