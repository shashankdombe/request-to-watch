#!/usr/bin/env bash
# Hand a film from archive.org to Radarr. Request it in Seerr first, then for example:
#   ./add-film.sh https://archive.org/details/BigBuckBunnyFULLHD60FPS
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1
[ "$EUID" = 0 ] || exec sudo bash "$PWD/add-film.sh" "$@"
python3 -B setup.py add "$@"
