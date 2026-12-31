#!/usr/bin/env python3
"""USB snapshot of Android resources and selected desktop processes, without command lines."""
import json
import subprocess
from datetime import datetime, timezone


def device(cmd):
    return subprocess.check_output(['adb', '-d', 'shell', cmd], timeout=12, text=True)


def fields(cmd):
    return {k.strip(): int(v.split()[0]) for line in device(cmd).splitlines()
            for k, v in [line.split(':', 1)] if v.strip()}


names = {'org.redmagicworkstation.desktop', 'app.trierarch', 'libtrierarch-cli.so', 'libproot.so', 'proot', 'Hyprland',
         'start-hyprland', 'Xwayland', 'quickshell', 'noctalia', 'kitty', 'waybar', 'kwin_wayland', 'pipewire'}
ps = {}
for row in device('ps -A -o NAME,RSS').splitlines():
    parts = row.split()
    if len(parts) == 2 and parts[0] in names and parts[1].isdigit():
        ps.setdefault(parts[0], []).append(int(parts[1]))
mem = fields("grep -E '^(MemAvailable|SwapFree):' /proc/meminfo")
battery = fields("dumpsys battery |grep -E '^ +level:|^ +temperature:'")
print(json.dumps({
    'utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
    'battery_percent': battery['level'], 'battery_c': battery['temperature']/10,
    'available_mib': round(mem['MemAvailable']/1024),
    'free_swap_mib': round(mem['SwapFree']/1024),
    'process_rss_kib': ps,
}, sort_keys=True))
