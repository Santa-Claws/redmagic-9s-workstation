#!/usr/bin/env python3
"""Short USB CPU sample for Tiro Desktop. Does not measure power or wake the screen."""
import argparse
import subprocess
import time

HOST = 'org.redmagicworkstation.desktop'


def snapshot():
    output = subprocess.check_output(
        ['adb', '-d', 'shell', 'ps -A -o USER,PID,NAME,TIME+'], text=True, timeout=8)
    rows = [r.split() for r in output.splitlines() if len(r.split()) == 4]
    owners = [uid for uid, _, name, _ in rows if name == HOST]
    if len(owners) != 1:
        raise SystemExit('Need one live Tiro Desktop host')
    counters = {}
    for uid, pid, name, elapsed in rows:
        if uid == owners[0]:
            total = 0.
            for field in elapsed.split(':'):
                total = total * 60 + float(field)
            counters[pid, name] = total
    return counters


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seconds', type=int, default=30)
    seconds = parser.parse_args().seconds
    if seconds < 1:
        parser.error('positive duration required')
    initial = snapshot()
    start = time.monotonic()
    time.sleep(seconds)
    final = snapshot()
    duration = time.monotonic() - start
    common = initial.keys() & final.keys()
    if not any(name == HOST for _, name in common):
        raise SystemExit('Host restarted during sample')
    print(f'{duration:.2f}s, {len(common)} shared processes, '
          f'{len(initial)-len(common)} exited, {len(final)-len(common)} new')
    for label in [HOST, 'Hyprland', 'noctalia', 'kitty', 'other']:
        group = [k for k in common if k[1] == label or
                 (label == 'other' and k[1] not in {HOST, 'Hyprland', 'noctalia', 'kitty'})]
        if group:
            delta = sum(final[k] - initial[k] for k in group)
            print(f'{label}: {delta:.2f} CPU seconds ({100*delta/duration:.2f}% of one core)')
