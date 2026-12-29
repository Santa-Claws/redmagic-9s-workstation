"""Build a one-shot ARM64 probe from a pinned Arch Linux ARM archive."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

DIGEST = '42a4eeaa038994ffd31fa173256ef2f0ef511358eeb41b9ea1f8626391b9b319'
FILES = {
    './usr/bin/bash': 'bash',
    './usr/bin/id': 'id',
    './usr/bin/uname': 'uname',
    './usr/lib/ld-linux-aarch64.so.1': 'ld-linux-aarch64.so.1',
    './usr/lib/libc.so.6': 'libc.so.6',
    './usr/lib/libncursesw.so.6.6': 'libncursesw.so.6',
    './usr/lib/libreadline.so.8.3': 'libreadline.so.8',
    './usr/lib/os-release': 'os-release',
}


def build(archive, output):
    env = dict(os.environ, GOOS='linux', GOARCH='arm64', CGO_ENABLED='0', GOPROXY='off')
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copyfile(Path(__file__).with_name('main.go'), work/'main.go')
        payload = work/'payload'
        payload.mkdir()
        with open(archive, 'rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != DIGEST:
                raise SystemExit('Archive differs from reviewed release. Stop and review.')
            stream.seek(0)
            with tarfile.open(fileobj=stream, mode='r|gz') as src:
                for entry in src:
                    if entry.name in FILES:
                        if not entry.isfile() or entry.size > 8 * 1024 * 1024:
                            raise ValueError('Unexpected archive entry')
                        with (payload/FILES[entry.name]).open('xb') as dst:
                            shutil.copyfileobj(src.extractfile(entry), dst)
        if {f.name for f in payload.iterdir()} != set(FILES.values()):
            raise ValueError('Incomplete archive')
        subprocess.run(['go', 'vet', 'main.go'], cwd=tmp, env=env, check=True)
        subprocess.run(['go', 'build', '-trimpath', '-ldflags=-s -w',
                        '-o', str(output), 'main.go'], cwd=tmp, env=env, check=True)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Usage: build.py ARCHIVE OUTPUT')
    build(sys.argv[1], Path(sys.argv[2]).absolute())
