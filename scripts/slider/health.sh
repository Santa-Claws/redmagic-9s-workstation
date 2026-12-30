#!/bin/bash
# Run from a terminal in the desktop. Avoid user names, window titles and network details.
set -uo pipefail
echo "Guest $(uname -m)"
timeout 5 hyprctl version | head -1
timeout 5 hyprctl -j monitors | python3 -c '
import json, sys
for m in json.load(sys.stdin):
    print("Output %dx%d %.2f Hz" % (m["width"], m["height"], m["refreshRate"]))'
timeout 5 pactl info | grep -E '^(Default Sink|Server Name):'
timeout 10 glxinfo -B | grep -E '^OpenGL renderer string:'
