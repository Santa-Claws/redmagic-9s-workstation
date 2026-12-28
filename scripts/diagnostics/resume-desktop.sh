#!/usr/bin/env bash
# Foreground an existing USB-connected Trierarch session. No automatic taps or text.
set -euo pipefail
adb -d shell 'pidof Hyprland >/dev/null && pidof app.trierarch >/dev/null' ||
    { echo "No active Hyprland session detected" >&2; exit 1; }
adb -d shell am start --activity-single-top -a android.intent.action.MAIN \
    -c android.intent.category.LAUNCHER -n app.trierarch/.MainActivity
