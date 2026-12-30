"""Validate configuration, pacing and shutdown against the system Weston client."""
import os
import signal
import struct
import subprocess
import sys
import select

signal.alarm(10)
with subprocess.Popen(["./server"], cwd=sys.argv[1], env=dict(os.environ,TIRO_WESTON="1"),
                      stdin=subprocess.PIPE, stdout=subprocess.PIPE) as server:
    frames=set()
    for i in range(8):
        header=server.stdout.read(12)
        assert len(header)==12, header
        magic,w,h=struct.unpack(">4sII",header)
        assert magic==b"WL02" and 0<w<=1024 and 0<h<=1024
        data=server.stdout.read(w*h*4)
        assert len(data)==w*h*4
        frames.add(hash(data))
        assert not select.select([server.stdout],[],[],.04)[0]
        if i<7:
            server.stdin.write(bytes(4))
            server.stdin.flush()
    assert len(frames)>1
    server.stdin.close()
    assert server.wait(timeout=2)==0
    print(f"Weston {w}x{h}: {len(frames)} distinct frames, pacing and shutdown passed")
