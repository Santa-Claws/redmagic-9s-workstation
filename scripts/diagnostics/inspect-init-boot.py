#!/usr/bin/env python3
"""Offline inspection of a tiro v4 init_boot patched with Magisk 31.1. No USB or writes."""
import argparse
import hashlib
import lzma
from pathlib import Path
import struct
import subprocess
import zipfile

APK_SHA256 = '89cefac0a318afa39fb3880c45c87b036c05bc1ebf02a7a715b7f8d7c26ac6e7'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def ramdisk(image):
    require(len(image) >= 4096 and image[:8] == b'ANDROID!', 'bad boot magic')
    kernel, size, _, header = struct.unpack_from('<4I', image, 8)
    require(kernel == 0 and header == 1584 and struct.unpack_from('<I', image, 40)[0] == 4,
            'expected kernel-free v4 init_boot')
    require(0 < size <= len(image) - 4096, 'invalid ramdisk size')
    data = image[4096:4096+size]
    require(data.startswith(bytes.fromhex('02214c18')), 'expected legacy LZ4')
    raw = subprocess.run(['lz4', '-dc'], input=data, stdout=subprocess.PIPE, check=True).stdout
    files = {}
    pos = 0
    while True:
        require(raw[pos:pos+6] == b'070701', 'expected newc')
        fields = [int(raw[j:j+8], 16) for j in range(pos+6, pos+110, 8)]
        length, namesize = fields[6], fields[11]
        pos += 110
        require(0 < namesize <= len(raw)-pos and raw[pos+namesize-1] == 0, 'bad cpio name')
        name = raw[pos:pos+namesize-1].decode()
        if name == 'TRAILER!!!':
            break
        pos = (pos + namesize + 3) & ~3
        require(pos+length <= len(raw), 'truncated cpio entry')
        require(name not in files or (name == 'dev' and not length and not files[name]), 'duplicate entry')
        files[name] = raw[pos:pos+length]
        pos = (pos + length + 3) & ~3
    return files


def check_preinit(config, target):
    device = config.get('PREINITDEVICE', '')
    require(device not in ('', '.', '..') and '/' not in device
            and target == '/dev/block/' + device, 'pre-init block mapping mismatch')


def inspect(stock, patched, apk, expected, metadata_target=None):
    require(hashlib.sha256(stock).hexdigest() == expected, 'original digest mismatch')
    require(hashlib.sha256(apk.read_bytes()).hexdigest() == APK_SHA256, 'unexpected Magisk APK')
    require(len(patched) <= len(stock), 'patch exceeds original partition image')
    require(stock[:12] == patched[:12] and stock[16:1584] == patched[16:1584], 'header changed')
    original, changed = ramdisk(stock), ramdisk(patched)
    require('init' in original and '.backup/.magisk' not in original, 'expected unmodified ramdisk')
    for name, value in original.items():
        if name != 'init':
            require(changed.get(name) == value, 'original ramdisk contents changed: '+name)
    overlay = {'overlay.d', 'overlay.d/sbin', 'overlay.d/sbin/init-ld.xz', 'overlay.d/sbin/magisk.xz'}
    backup = {'.backup', '.backup/.magisk', '.backup/init.xz', '.backup/.rmlist'}
    require(changed.keys() - original.keys() == overlay | backup, 'unexpected patch entries')
    require(lzma.decompress(changed['.backup/init.xz']) == original['init'], 'init backup mismatch')
    require(set(changed['.backup/.rmlist'].decode().rstrip(chr(0)).split(chr(0))) == overlay,
            'unexpected restore removal list')
    lines = changed['.backup/.magisk'].decode().splitlines()
    config = dict(line.split('=', 1) for line in lines)
    require(len(config) == len(lines), 'duplicate Magisk config key')
    for key, value in [('KEEPVERITY', 'true'), ('KEEPFORCEENCRYPT', 'true'),
                       ('RECOVERYMODE', 'false'), ('VENDORBOOT', 'false'),
                       ('SHA1', hashlib.sha1(stock).hexdigest())]:
        require(config.get(key) == value, 'unexpected Magisk metadata: '+key)
    if metadata_target is not None:
        check_preinit(config, metadata_target)
        print('Pre-init device matches the supplied metadata target.')
    with zipfile.ZipFile(apk) as z:
        arm = 'lib/arm64-v8a/lib'
        require(changed['init'] == z.read(arm+'magiskinit.so'), 'init payload mismatch')
        for binary in ('magisk', 'init-ld'):
            content = lzma.decompress(changed['overlay.d/sbin/'+binary+'.xz'])
            require(content == z.read(arm+binary+'.so'), 'payload mismatch: '+binary)
    print('Original digest, v4 header, ramdisk contents, Magisk configuration and ARM64 payloads match.')
    print('Patched SHA256', hashlib.sha256(patched).hexdigest())
    print('This does not verify AVB acceptance, slot state or bootability.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('original', 'patched', 'apk'):
        parser.add_argument(arg, type=Path)
    parser.add_argument('--original-sha256', required=True)
    parser.add_argument('--metadata-target', help='Absolute block path from the same phone after reboot')
    args = parser.parse_args()
    inspect(args.original.read_bytes(), args.patched.read_bytes(), args.apk, args.original_sha256,
            args.metadata_target)
