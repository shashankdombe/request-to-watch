#!/usr/bin/env bash
# Remove the apps. Your films, shows and downloads stay where they are, always.
#   ./uninstall.sh              keeps settings and passwords, so ./install.sh brings everything back
#   ./uninstall.sh --settings   deletes those too
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
[ "$EUID" = 0 ] || exec sudo bash "$PWD/uninstall.sh" "$@"
[ $# = 0 ] || [ "$*" = --settings ] || { echo "usage: ./uninstall.sh [--settings]"; exit 2; }
docker compose --progress quiet down --remove-orphans --rmi all
if [ "${1:-}" = --settings ]; then
  rm -rf ./config ./certs ./.env
  echo "The apps, their settings and passwords are gone. Your media folder was not touched."
else
  echo "The apps are gone. Settings and passwords are still here, and your media folder was not touched."
fi
