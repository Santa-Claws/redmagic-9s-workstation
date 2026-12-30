#!/usr/bin/env python3
"""Arm one temporary 15-minute trial from a verified empty Trierarch prompt."""
import argparse
import os
import re
import subprocess
import tempfile
import time
from control import ADB, ROOT, AWAKE, FOCUS, adb, check, node, running

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--arm', required=True, action='store_true',
                    help='Confirm visible empty Trierarch internal terminal')
parser.add_argument('--rehearse', action='store_true',
                    help='Simulate ON from Home, then request an idle exit and disarm')
args = parser.parse_args()
guard = AWAKE + " && " + FOCUS + " && ! pidof Hyprland >/dev/null"
if adb('shell', 'getprop ro.product.device') != 'NX769J' or running() or not check(guard):
    raise SystemExit('Expected idle unlocked NX769J with Trierarch in front')
path = node()
mapping = {}
for line in (ROOT/'configs/hardware/slider.conf').read_text().splitlines():
    fields = line.partition('#')[0].split()
    if fields:
        key, value = fields
        if key in mapping or value not in ('android', 'workstation', 'ignore'):
            raise SystemExit('Invalid slider mapping')
        mapping[key] = value
if set(mapping) != {'0', '1'}:
    raise SystemExit('Expected 0 and 1')
if args.rehearse:
    mapping = {'0': 'test', '1': 'test'}
remote = '/data/local/tmp/rm9s-trial'
with tempfile.TemporaryDirectory() as tmp:
    binary = tmp + '/controller'
    subprocess.run(['go', 'build', '-trimpath', '-ldflags=-s -w', '-o', binary,
                    ROOT/'scripts/slider/portable/main.go'], check=True,
                   env=dict(os.environ, GOOS='linux', GOARCH='arm64', CGO_ENABLED='0'))
    adb('shell', f'umask 077; mkdir {remote}')
    adb('push', binary, remote+'/controller')
# Exclusive directory prevents overlapping trials. Remove only files we created.
adb('shell', f"""umask 077; cd {remote} && chmod 700 controller || exit 1
nohup setsid sh -c './controller {path} {mapping["0"]} {mapping["1"]}
rm -f controller status; cd ..; rmdir {remote}' </dev/null >status 2>&1 &""")
time.sleep(1)
port = adb('shell', f'head -1 {remote}/status')
if not re.fullmatch(r'port [0-9]+', port):
    raise SystemExit('Controller did not bind')
if not check(guard + ' && input text sh%srm9s-usb/bridge.sh%s' + port.split()[1]
             + ' && ' + guard + ' && input keyevent ENTER'):
    raise SystemExit('Check prompt. Trial expires automatically.')
time.sleep(1)
if not check(f'grep -qx armed {remote}/status'):
    raise SystemExit('Bridge did not connect')
if args.rehearse:
    previous = ''
    for _ in range(100):
        status = adb('shell', f'cat {remote}/status 2>/dev/null || :')
        if not status:
            break
        if status != previous:
            print(status[len(previous):].strip(), flush=True)
            previous = status
        time.sleep(.4)
    if 'desktop active' not in previous or 'sent Home' not in previous or running():
        raise SystemExit('Check desktop startup and idle exit')
    print('Rehearsal exited. Verify Android launcher focus separately.')
    raise SystemExit(0)
print('Armed for 15 minutes. Keep the phone unlocked for each switch.')
