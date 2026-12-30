"""Exercise the real server, client and tap protocol with no desktop session."""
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
    for x, y, color in [(100, 80, 0xffad62), (390, 208, 0xb59aff), (24, 36, 0x70c9ff)]:
        server.stdin.write(struct.pack(">HH", x, y))
        server.stdin.flush()
        frame(x, y, color)
    server.stdin.close()
    assert server.wait(timeout=2) == 0
print("Wayland frames, pointer updates and shutdown passed")
