#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
out=../out/wl-host-tests
mkdir -p "$out"
bash protocol.sh "$out"
cc -Wall -Werror -O2 client.c -lwayland-client -o "$out/client"
cc -Wall -Werror -O2 -I"$out" server.c shell.c "$out/xdg-shell-protocol.c" -lwayland-server -o "$out/server"
python3 -B test.py "$out"
cp "$(command -v weston-simple-shm)" "$out/weston-simple-shm"
python3 -B test-weston.py "$out"
