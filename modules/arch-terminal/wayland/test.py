"""Exercise the real server, client and drag protocol with no desktop session."""
import signal
import struct
import subprocess
import sys

signal.alarm(8)
with subprocess.Popen(["./server"], cwd=sys.argv[1], stdin=subprocess.PIPE,
                      stdout=subprocess.PIPE) as server:
    def frame(x, y, color):
        assert server.stdout.read(4) == b"WL01"
        pixels = server.stdout.read(480 * 288 * 4)
        def at(u, v):
            return struct.unpack_from("<I", pixels, 4 * (v * 480 + u))[0]
        assert at(x, y) == 0xfff4ffff
        assert at(x + 12, y) == 0xff000000 | color

    frame(240, 144, 0x64efd0)
    def send(action, x, y):
        server.stdin.write(struct.pack(">I", action << 30 | x << 16 | y))
        server.stdin.flush()

    send(2, 30, 30)  # ignored motion without a press
    send(1, 100, 80)
    frame(100, 80, 0xffad62)
    for x in range(101, 201):
        send(2, x, 80)
        frame(x, 80, 0xffad62)
    send(3, 390, 208)
    frame(390, 208, 0xffad62)
    send(2, 50, 40)  # ignored after release
    send(1, 24, 36)
    frame(24, 36, 0xb59aff)
    send(3, 24, 36)
    frame(24, 36, 0xb59aff)
    server.stdin.close()
    assert server.wait(timeout=2) == 0
print("Wayland frames, pointer updates and shutdown passed")
