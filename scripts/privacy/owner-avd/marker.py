"""Create a single blue/yellow guest test PNG in a new file. No Android connection."""
from hashlib import sha256
from pathlib import Path
import struct
import sys
import zlib


def chunk(name, data):
    return struct.pack('>I', len(data)) + name + data + struct.pack('>I', zlib.crc32(name + data))


def marker():
    header = struct.pack('>2I5B', 256, 256, 8, 2, 0, 0, 0)
    row = b'\0' + b'\x20\x80\xff' * 128 + b'\xff\xee\x00' * 128
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header)
            + chunk(b'IDAT', zlib.compress(row * 256)) + chunk(b'IEND', b''))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('usage: marker.py NEW_FILE')
    data = marker()
    with Path(sys.argv[1]).open('xb') as out:
        out.write(data)
    print(sha256(data).hexdigest())
