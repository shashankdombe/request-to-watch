#!/usr/bin/env bash
# Test everything and change nothing. No line may say FAIL.
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1
[ "$EUID" = 0 ] || exec sudo bash "$PWD/check.sh"
python3 -B setup.py check
