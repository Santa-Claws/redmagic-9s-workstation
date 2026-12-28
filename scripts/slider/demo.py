#!/usr/bin/env python3
"""One temporary ON/OFF test via USB. No app installation or device settings changes."""
import select
import subprocess
import time
from control import ADB, AWAKE, adb, check, decode_event, node

FOCUS = "dumpsys window | grep mCurrentFocus | grep -qF org.lineageos.settings/org.lineageos.settings.fan.FanActivity"
if adb('shell', 'getprop ro.product.device') != 'NX769J':
    raise SystemExit('Expected NX769J')
path = node()
proc = subprocess.Popen([*ADB, 'shell', '-tt', 'getevent', '-lt', path], stdout=subprocess.PIPE)
deadline = time.monotonic() + 150
opened = False
pending = b''
print('Listening for one ON/OFF cycle.', flush=True)
try:
    while (remaining := deadline - time.monotonic()) > 0:
        if not select.select([proc.stdout], [], [], remaining)[0]:
            break
        chunk = proc.stdout.read1(4096)
        if not chunk:
            break
        pending += chunk
        while b'\n' in pending:
            line, pending = pending.split(b'\n', 1)
            state = decode_event(line)
            if state is None:
                continue
            print('State', state, flush=True)
            if not check(AWAKE):
                print('Skipped while locked.', flush=True)
                continue
            if state and not opened:
                adb('shell','am start -W -a org.lineageos.settings.FAN_SETTINGS -p org.lineageos.settings')
                opened = check(FOCUS)
                print('Fan Settings focused:', opened, flush=True)
            elif state == 0 and opened:
                if check(AWAKE+' && '+FOCUS+' && input keyevent HOME'):
                    print('Home sent.', flush=True)
                raise SystemExit
finally:
    proc.terminate()
    proc.wait(timeout=5)
