"""Construct one guest initramfs from trusted, locally staged Android outputs."""
import hashlib
import os
from pathlib import Path as P
import re
import stat
import struct
import subprocess as sp

if __name__ != '__main__' or 'SCENARIO' not in os.environ:
    raise RuntimeError("use test.py from private scratch")

tp = P(os.environ['tp'])
art = '/apex/com.android.art'
i18n = '/apex/com.android.i18n'
runtime = '/apex/com.android.runtime'
bcp = [art + '/javalib/' + c + '.jar' for c in ['core-oj', 'core-libart', 'okhttp', 'bouncycastle', 'apache-xml']] + [i18n + '/javalib/core-icu4j.jar']
bcp += ['/system/framework/framework.jar', '/apex/com.android.conscrypt/javalib/conscrypt.jar']
bcp += ['/apex/com.android.tethering/javalib/framework-connectivity.jar', '/apex/com.android.tethering/javalib/framework-connectivity-t.jar']
app = os.environ.get('APP') == '1'
receipt = os.environ['SCENARIO'] == 'receipt'
if receipt:
    bcp.append('/system/framework/startup.dex')
# Freestanding entry point. No Bionic, libc or C startup before exec.
defines = ['-DRECEIPT'] if receipt else ['-DAPP'] if app else []
sp.run([os.environ['cc'], *defines, '--target=aarch64-linux-android36', '-fuse-ld=lld',
        '-fno-stack-protector', '-fno-builtin', '-Os', '-static', '-nostdlib',
        '-DDBCP="' + ':'.join(bcp[:7]) + '"', '-DBCP="' + ':'.join(bcp) + '"', 'init.c', '-o', 'init'], check=True)
files = {}

def add(path, data=b'', mode=stat.S_IFDIR | 0o755, dev=(0, 0), uid=0):
    if path in files:
        return
    if '/' in path[1:]:
        add(path.rsplit('/', 1)[0])
    files[path] = (data, mode, dev, uid)
for path in ['proc', 'sys', 'dev', 'dev/socket', 'data', 'data/local', 'system', 'apex', 'linkerconfig']:
    add('/' + path)
for path in ['local/tmp', 'dalvik-cache', 'dalvik-cache/arm64']:
    add('/data/' + path, uid=10000)
for path, dev in [('console', (5, 1)), ('null', (1, 3)), ('zero', (1, 5)), ('random', (1, 8)), ('urandom', (1, 9))]:
    add('/dev/' + path, b'', stat.S_IFCHR | 0o666, dev)
add('/init', P('init').read_bytes(), 0o100755)
add('/classes.dex', P('classes.dex').read_bytes(), 0o100444)
if receipt:
    add('/system/framework/startup.dex', P('startup.dex').read_bytes(), 0o100444)
add('/system/bin/linker64', b'/apex/com.android.runtime/bin/linker64', 0o120777)
search = [runtime + '/lib64/bionic', art + '/lib64', i18n + '/lib64', '/system/lib64', '/apex/com.android.os.statsd/lib64', '/apex/com.android.tethering/lib64']
config = ('dir.smoke = /apex/com.android.art/bin\ndir.smoke = /system/bin\n[smoke]\nnamespace.default.isolated = true\nnamespace.default.visible = true\nnamespace.default.search.paths = ' + ':'.join(search) + '\n').encode()

def lib(name):
    if '/' in name or not name:
        raise ValueError('bad dependency')
    for base in search:
        path = base + '/' + name
        if (tp / path[1:]).is_file():
            return pull(path)
    raise Exception(name)

def pull(path):
    if path in files:
        return
    f = tp / path[1:]
    if not f.is_file() or f.is_symlink() or not f.resolve().is_relative_to(tp):
        raise ValueError(path)
    data = f.read_bytes()
    print(path, hashlib.sha256(data).hexdigest())
    add(path, data, 0o100555 if data.startswith(b'\x7fELF') else 0o100444)
    if data.startswith(b'\x7fELF'):
        for name in re.findall('NEEDED.*?\\[(.*?)\\]', sp.check_output(['readelf', '-d', f], text=True)):
            lib(name)
pull('/system/etc/public.libraries.txt')
# Read as a version header by libbpf. No init language interpreter.
pull('/system/etc/init/netbpfload.rc')
for line in (tp / 'system/etc/public.libraries.txt').read_text().splitlines():
    if line and (not line.startswith('#')) and ('nopreload' not in line):
        lib(line)
if app:
    pull('/system/bin/app_process64')
for c in ('flag.info', 'flag.map', 'flag.val', 'package.map'):
    pull('/system/etc/aconfig/' + c)
for p in bcp + [art + '/bin/dalvikvm64', runtime + '/bin/linker64', i18n + '/etc/icu/icudt76l.dat']:
    pull(p)
for n in 'art openjdk openjdkjvm javacore androidio icu_jni perfetto_hprof artpalette-system'.split():
    lib('lib' + n + '.so')
lib('libframework-connectivity-jni.so')
lib('libframework-connectivity-tiramisu-jni.so')
names = ['com_android_art', 'com_android_i18n', 'com_android_tethering']
config += ('additional.namespaces = ' + ','.join(names) + '\n').encode()
for n in names:
    prefix = 'namespace.' + n
    libs = sorted((p.split('/')[-1] for p in files if p.endswith('.so')))
    config += f"{prefix}.isolated = true\n{prefix}.visible = true\n{prefix}.links = default\n{prefix}.link.default.shared_libs = {':'.join(libs)}\n".encode()
add('/linkerconfig/ld.config.txt', config, 0o100444)

def envprops():
    # Read-only bionic legacy property area. No property service or device identity.
    props = {
        'ro.product.cpu.abilist64': 'arm64-v8a',
        'ro.product.cpu.abilist': 'arm64-v8a',
        'ro.build.version.sdk': '36',
        'ro.build.version.preview_sdk': '0',
        'ro.build.version.sdk_full': '36.1',
        'ro.build.version.release': '16',
        'ro.build.version.codename': 'REL',
        'ro.build.version.all_codenames': 'REL',
        'ro.dalvik.vm.native.bridge': '0',
    }
    data = bytearray(112)
    labels = {}

    def alloc(blob):
        offset = len(data)
        data.extend(blob)
        data.extend(b'\x00' * (-len(data) % 4))
        return offset

    def child(parent, name):
        pos = parent + 16
        while (entry := struct.unpack_from('<I', data, pos)[0]):
            found = labels[entry]
            if name == found:
                return entry
            pos = entry + (8 if (len(name), name) < (len(found), found) else 12)
        node = alloc(struct.pack('<5I', len(name), 0, 0, 0, 0) + name.encode() + b'\x00')
        labels[node] = name
        struct.pack_into('<I', data, pos, node)
        return node
    for key, val in props.items():
        x = 0
        for token in key.split('.'):
            x = child(x, token)
        off = alloc(struct.pack('<I92s', len(val) << 24, val.encode()) + key.encode() + b'\x00')
        struct.pack_into('<I', data, x + 4, off)
    return (struct.pack('<4I112x', len(data), 0, 0x504f5250, 0xfc6ed0ab) + data).ljust(128 * 1024, b'\x00')
add('/dev/__properties__', envprops(), 0o100444)
add('/dev/binderfs')
for tz in (tp / 'apex/com.android.tzdata/etc/tz/versioned/9').rglob('*'):
    if tz.is_file():
        pull('/' + str(tz.relative_to(tp)))
files['/TRAILER!!!'] = (b'', 0, (0, 0), 0)

# SVR4 newc archive. Guest device numbers exist only inside the archive.
with open('ramfs', 'xb') as out:
    for idx, (path, (data, mode, dev, uid)) in enumerate(files.items(), 1):
        name = path[1:].encode() + b'\x00'
        out.write(b'070701' + b''.join((b'%08x' % v for v in (idx, mode, uid, uid, 1, 0, len(data), 0, 0, *dev, len(name), 0))) + name)
        out.write(b'\x00' * (-out.tell() % 4) + data)
        out.write(b'\x00' * (-out.tell() % 4))
