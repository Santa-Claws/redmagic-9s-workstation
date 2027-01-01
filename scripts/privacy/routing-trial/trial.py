"""Read-only ADB observer for a single Route Check session. No policy writes."""
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
LISTENER = HERE.parents[2] / "modules/route-check/listener.py"
WIFI, CELLULAR, VPN, ALL = 0x8000, 0x10000, 0x20000, 0x40000
LOCKDOWN = WIFI | CELLULAR
BITS = {"control": 0, "block": ALL, "vpn-off": VPN}


def decode(data):
    if not re.fullmatch(rb"1[0-9]{4} (0|[1-9][0-9]{0,5})\n", data):
        raise ValueError()
    uid, mask = map(int, data.split())
    if mask & ~(WIFI | CELLULAR | VPN | ALL | 5) or mask & 5 == 5:
        raise ValueError()
    return uid, mask


def sample(transport):
    if not re.fullmatch(r"[1-9][0-9]{0,8}", transport):
        raise ValueError()
    result = subprocess.run(["adb", "-t", transport, "shell", "-T", "sh", "-s"],
                            input=(HERE / "sample.sh").read_bytes(), timeout=7, check=True,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    return decode(result.stdout)


def label(mask):
    if mask & ALL:
        return "Network blocked by policy"
    return {0: "Default transports. Direct vs VPN depends on the client",
            LOCKDOWN: "VPN required by policy",
            VPN: "VPN data denied. No direct route implied"}.get(mask & ~5, "Custom transport policy")


def expected(initial, mode):
    if initial & ~5 not in (0, LOCKDOWN) or (mode == "vpn-off" and initial & LOCKDOWN):
        raise ValueError()
    return initial | BITS[mode]


def assess(initial, mode, readings, echoes, completed, closed=None):
    """Count server send timestamps only within a bracket of restrictive policy readings."""
    target = expected(initial, mode)
    if not readings or not echoes or readings[0][1] != initial:
        return "Inconclusive. Missing initial policy or replies."
    if mode == "control":
        if completed and len(echoes) == 45 and len(readings) >= 2 and all(
                mask == initial for _, mask in readings):
            return "Control sent 45 echoes with unchanged sampled policy. Verify phone count."
        return "Inconclusive. Repeat unchanged control."
    cut = next((i for i, (_, mask) in enumerate(readings) if mask != initial), None)
    if cut is None or any(mask != target for _, mask in readings[cut:]):
        return "Inconclusive. Expected one sustained policy transition."
    if sum(t <= readings[cut - 1][0] for t in echoes) < 5 or len(readings) - cut < 2:
        return "Inconclusive. Need five baseline echoes and two restrictive samples."
    begin, end = readings[cut][0], readings[-1][0]
    if closed is not None and begin >= closed:
        return "Inconclusive. Restriction first sampled after listener exit."
    count = sum(begin < t <= end for t in echoes)
    if count >= 2:
        return f"Investigate. {count} listener echoes between restrictive samples."
    return f"{count} listener echoes between restrictive samples. No proof of enforcement."


def read_listener(stream, events):
    for line in stream:
        events.put((time.monotonic(), line.rstrip()))
    events.put((time.monotonic(), None))


def observe(read, identity, mode):
    # Reuse the unmodified opt-in listener and its hidden prompts and source filter.
    events = queue.Queue()
    readings, echoes = [], []
    complete = prompted = False
    uid, initial = identity
    target = expected(initial, mode)
    with subprocess.Popen([sys.executable, "-IB", str(LISTENER)], stdout=subprocess.PIPE) as child:
        try:
            threading.Thread(target=read_listener, args=(child.stdout, events), daemon=True).start()
            while True:
                stamp, line = events.get(timeout=120 if not echoes else 10)
                if line is None:
                    closed = stamp
                    break
                if line == b"Ready for one connection for 45 seconds":
                    print("Listener ready. Start the phone session.", flush=True)
                    continue
                if line == b"Sent all 45 echoes":
                    complete = True
                    continue
                if line != b"Echo " + str(len(echoes) + 1).encode():
                    continue
                echoes.append(stamp)
                print("Listener echo", len(echoes), flush=True)
                if not readings or stamp - readings[-1][0] >= 1.5:
                    current, mask = read()
                    now = time.monotonic()
                    if current != uid or mask not in (initial, target):
                        raise ValueError()
                    if not readings or mask != readings[-1][1]:
                        print("Saved policy", label(mask), flush=True)
                    readings.append((now, mask))
                    if mode != "control" and not prompted and len(echoes) >= 5 and mask == initial:
                        prompted = True
                        switch = "Allow network access" if mode == "block" else "VPN data"
                        print("Turn OFF only", switch, "for Tiro Route Check now.", flush=True)
            complete = complete and child.wait(timeout=3) == 0
        finally:
            if child.poll() is None:
                child.terminate()

    # Rapid interruption may precede the next heartbeat. Sample after socket close too.
    if echoes:
        for _ in range(2):
            current, mask = read()
            if current != uid:
                raise ValueError()
            readings.append((time.monotonic(), mask))
            time.sleep(1)
    return assess(initial, mode, readings, echoes, complete, closed)


def restored(read, identity, delay=time.sleep, attempts=25):
    same = 0
    for _ in range(attempts):
        uid, mask = read()
        if uid != identity[0]:
            return False
        same = same + 1 if mask == identity[1] else 0
        if same == 2:
            return True
        delay(2)
    return False


def main(args):
    if len(args) != 2 or args[1] not in ("status", *BITS):
        sys.exit("usage: trial.py TRANSPORT_ID status|control|block|vpn-off")
    transport, mode = args
    read = lambda: sample(transport)
    identity = read()
    print("Tiro Route Check", label(identity[1]), flush=True)
    if mode == "status":
        return 0
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise ValueError()
    expected(identity[1], mode)
    if read() != identity:
        raise ValueError()
    try:
        result = observe(read, identity, mode)
        print(result)
    finally:
        if mode != "control":
            switch = "Allow network access" if mode == "block" else "VPN data"
            print("Restore", switch, "to ON for Tiro Route Check now if changed.", flush=True)
        print("Checking the original UID policy twice.", flush=True)
        if not restored(read, identity):
            raise ValueError()
        print("Original UID policy observed twice. Repeat the unchanged control.")
    if result.startswith("Inconclusive"):
        return 2
    if result.startswith("Investigate"):
        return 3
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError, KeyboardInterrupt, queue.Empty, subprocess.SubprocessError):
        sys.exit("Stopped. Check USB and Owner. Manually confirm original app settings before retrying.")
