#!/usr/bin/env python3
"""USB-only, foreground Game Space controller for an armed Trierarch terminal."""
import argparse
from contextlib import contextmanager
import re
from pathlib import Path
import select
import shlex
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
ADB = ['adb', '-d']
APP = 'app.trierarch/.MainActivity'
BRIDGE = 'tcp:36743'
FOCUS = 'dumpsys window | grep mCurrentFocus | grep -q app.trierarch/app.trierarch.MainActivity'
AWAKE = ('dumpsys power | grep mWakefulness=Awake >/dev/null && '
         'dumpsys window policy | grep " showing=false" >/dev/null')


def adb(*args):
    return subprocess.check_output([*ADB, *args], timeout=12, text=True).strip()


def check(cmd):
    return subprocess.run([*ADB, 'shell', cmd], stdout=subprocess.DEVNULL, timeout=8).returncode == 0


def running():
    return check('pidof Hyprland >/dev/null')


def wait_for(expected, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if running() == expected:
            return True
        time.sleep(.12)
    return False


def node():
    chunks = adb('shell', 'getevent -lp').split('add device ')
    matches = [part for part in chunks if '"gpio-keys_nubia"' in part]
    if len(matches) != 1:
        raise SystemExit('No unique dedicated slider found.')
    caps = matches[0].split('events:')[-1].split('input props:')[0].split()
    if caps not in (['SW', '(0005):', 'SW_PEN_INSERTED'],
                    ['KEY', '(0001):', 'KEY_RED', 'KEY_GREEN']):
        raise SystemExit('Unexpected slider capabilities.')
    path = matches[0].splitlines()[0].split()[-1]
    if not re.fullmatch(r'/dev/input/event\d+', path):
        raise SystemExit('Unexpected input path.')
    return path


@contextmanager
def bridge(arm, attach=False):
    with socket.socket() as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(('127.0.0.1', 36743))
        server.listen(1)
        server.settimeout(45)
        adb('reverse', '--no-rebind', BRIDGE, BRIDGE)
        print(f'USB reverse port {BRIDGE}')
        try:
            command = 'sh rm9s-usb/bridge.sh 36743'
            if attach:
                command = "trierarch status slider | grep -q '^slider[[:space:]][[:space:]]*running[[:space:]]' && " + command
            if arm:
                text = shlex.quote(command.replace(' ', '%s'))
                adb('shell', f'{AWAKE} && {FOCUS} && input text {text} && {FOCUS} && input keyevent ENTER')
            else:
                print('In the idle Trierarch terminal run', command)
            conn, _ = server.accept()
            with conn:
                conn.settimeout(5)
                request = b''
                while b'\r\n\r\n' not in request:
                    chunk = conn.recv(2048)
                    if not chunk or len(request) + len(chunk) > 8192:
                        raise SystemExit('Invalid bridge request')
                    request += chunk
                if not request.startswith(b'GET /slider HTTP/1.'):
                    raise SystemExit('Unexpected local connection')
                conn.sendall(b'HTTP/1.0 200 OK\r\nContent-Type: text/plain\r\n\r\n')
                yield conn
        finally:
            clean = subprocess.run([*ADB, 'reverse', '--remove', BRIDGE], timeout=6)
            if clean.returncode:
                print(f'Check adb -d reverse --list for {BRIDGE} after reconnecting.', file=sys.stderr)


def decode_event(line):
    """Use only key presses on Lineage and switch changes on stock."""
    fields = line.split()
    return {
        (b'EV_SW', b'SW_PEN_INSERTED', b'00000001'): 1,
        (b'EV_SW', b'SW_PEN_INSERTED', b'00000000'): 0,
        (b'EV_KEY', b'KEY_RED', b'DOWN'): 1,
        (b'EV_KEY', b'KEY_GREEN', b'DOWN'): 0,
    }.get(tuple(fields[-3:]))


def events(conn, path, manual):
    proc = None
    if not manual:
        proc = subprocess.Popen([*ADB, 'shell', '-tt', 'getevent', '-lt', path], stdout=subprocess.PIPE)
    stream = proc.stdout if proc else sys.stdin.buffer
    print('Ready. Enter 1 or 0, live for hardware, q to quit.' if manual else 'Listening for Game Space ON and OFF over USB.')
    try:
        pending = b''
        while True:
            ready, _, _ = select.select([stream, conn], [], [])
            if conn in ready:
                raise SystemExit('Terminal disconnected. No shutdown requested.')
            chunk = stream.read1(4096)
            if not chunk:
                return
            pending += chunk
            while b'\n' in pending:
                line, pending = pending.split(b'\n', 1)
                if manual:
                    if line.strip() == b'live':
                        yield None  # The first physical transition can repeat a simulated state.
                        yield from events(conn, path, False)
                        return
                    if line.strip() == b'q':
                        return
                    if line.strip() in (b'0', b'1'):
                        yield int(line.strip())
                else:
                    state = decode_event(line)
                    if state is not None:
                        yield state
    finally:
        if proc:
            proc.terminate()
            proc.wait(timeout=5)


def switch(conn, mode):
    def send(action):
        conn.sendall((action + '\n').encode())
    if mode == 'ignore' or not check(AWAKE):
        print('Skipped. Disabled or locked.')
        return
    if mode == 'workstation':
        if not check('test -n "$(getprop ro.lineage.version)"'):
            time.sleep(1.2)  # Let the stock game launcher finish handling the switch.
        if not check(AWAKE + ' && pidof app.trierarch >/dev/null'):
            raise SystemExit('Lost the armed terminal.')
        adb('shell', 'am', 'start', '-W', '--activity-single-top', '-a', 'android.intent.action.MAIN',
            '-c', 'android.intent.category.LAUNCHER', '-n', APP)
        if not check(FOCUS):
            raise SystemExit('Trierarch lost focus.')
        send('resume' if running() else 'start')
        if not wait_for(True, 16):
            raise SystemExit('No Hyprland process after launch.')
        print('Hyprland active.')
        return
    if mode == 'android':
        if running():
            send('idle-exit')
            if not wait_for(False, 7):
                print('Still active. Close desktop windows before switching OFF. No Home sent.')
                return
            if not check('pidof app.trierarch >/dev/null'):
                raise SystemExit('Trierarch exited unexpectedly. Check Android exit records.')
            send('finish')
            print('Hyprland exited.')
        if check(AWAKE + ' && ' + FOCUS + ' && ! pidof Hyprland >/dev/null && input keyevent HOME'):
            print('Returned to Android.')
        elif check('dumpsys window | grep mCurrentFocus | grep -q com.zte.mifavor.launcher'):
            print('Android launcher already in front.')
        else:
            print('No Home sent. Check current focus and session state.')


def launch():
    if not check(AWAKE):
        raise SystemExit('Unlock the phone before starting.')
    if check('pidof app.trierarch >/dev/null'):
        raise SystemExit('Trierarch is already open. Verify a clean internal shell prompt, then use --arm.')
    adb('shell', 'am', 'start', '-W', '--activity-single-top', '-n', APP)
    time.sleep(1)
    if not check(FOCUS + ' && ! pidof Hyprland >/dev/null'):
        raise SystemExit('No fresh Trierarch activity. No input sent.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    start = p.add_mutually_exclusive_group()
    start.add_argument('--launch', action='store_true', help='Open a closed Trierarch app and arm the slider')
    start.add_argument('--arm', action='store_true', help='Type bridge command into a confirmed idle Trierarch shell')
    p.add_argument('--manual', action='store_true', help='Test with 1 and 0 on host stdin')
    p.add_argument('--attach', action='store_true', help='Reconnect to a running slider profile after a link drop')
    args = p.parse_args()
    if args.launch and args.attach:
        p.error('Use --attach only from the existing internal terminal.')
    if adb('shell','getprop ro.product.device') != 'NX769J' or running() != args.attach:
        raise SystemExit('Expected NX769J. Use --attach only with an existing slider desktop.')
    mapping = {}
    for line in (ROOT/'configs/hardware/slider.conf').read_text().splitlines():
        fields = line.partition('#')[0].split()
        if fields:
            k, value = fields
            if k not in ('0','1') or int(k) in mapping or value not in ('android','workstation','ignore'):
                raise SystemExit('Invalid mapping.')
            mapping[int(k)] = value
    if len(mapping) != 2:
        raise SystemExit('Expected two mappings.')
    path = node()
    if args.launch:
        launch()
    with bridge(args.arm or args.launch, args.attach) as conn:
        previous = None
        for state in events(conn, path, args.manual):
            if state is None:
                previous = None
                continue
            if state != previous:
                print('Switch', state, '=>', mapping[state])
                switch(conn, mapping[state])
                previous = state


if __name__ == '__main__':
    sys.stdout.reconfigure(line_buffering=True)
    try:
        main()
    except KeyboardInterrupt:
        print('Listener closed. Existing sessions left intact.')
    except (OSError, subprocess.SubprocessError) as error:
        sys.exit(f'USB controller stopped ({type(error).__name__}). Check authorization and terminal state.')
