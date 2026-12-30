#!/usr/bin/env bash
set -euo pipefail
xml=$(pkg-config --variable=pkgdatadir wayland-protocols)/stable/xdg-shell/xdg-shell.xml
wayland-scanner server-header "$xml" "$1/xdg-shell-server.h"
wayland-scanner private-code "$xml" "$1/xdg-shell-protocol.c"
