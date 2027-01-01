"""Compile and replay frozen app-op copy-on-write state on an offline Android 16 host."""
from hashlib import sha256
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'android-lab'))
import host

PINS = runpy.run_path(str(HERE.parent / 'installer-appops/test.py'))['FILES']
STDLIB = '65d12d85a3b865c160db9147851712a64b10dadd68b22eea22a95bf8a8670dca'
PACKAGE = 'com.android.server.permission.access'
MAPS = '13fc83fbde79b9ffc5e2ed645bafa92539d74e4cdfb2f5678f473a6ccdc974f2'


def stage(frozen, tmp, out):
    base = frozen / 'frameworks'
    pinned = {}
    for name in ('state', 'uid', 'pkg', 'policy', 'access', 'manager', 'info'):
        path, digest = PINS[name]
        data = (base / path).read_bytes()
        host.require(sha256(data).hexdigest() == digest, 'review ' + name)
        pinned[name] = data.decode()
    access = (base / PINS['state'][0]).parent
    paths = sorted((access / 'immutable').glob('*.kt')) + [access / 'collection/ArraySetExtensions.kt']
    maps = {p.name: p.read_bytes() for p in paths}
    data = b''.join(name.encode() + b'\0' + source + b'\0' for name, source in maps.items())
    host.require(sha256(data).hexdigest() == MAPS, 'review frozen map implementations')

    def inject(m):
        name, lo, hi = m.groups()
        return '\n'.join(pinned[name].splitlines()[int(lo)-1:int(hi)])

    sources = {name: source.decode() for name, source in maps.items()}
    sources['AccessState.kt'] = pinned['state']
    sources['Editor.kt'] = re.sub(r'/\* (\w+):(\d+)-(\d+) \*/', inject,
                                  (HERE / 'Editor.kt.in').read_text())
    for name in ('InstallerGeneration.kt', 'Cases.kt'):
        sources[name] = (HERE / name).read_text()
    for name, source in sources.items():
        # Keep the distinct platform Permission class. Avoid jarjar duplicates in android-all.
        source = re.sub(PACKAGE.replace('.', r'\.') + r'(?!\.permission\.)', 'fixture.access', source)
        (tmp / name).write_text(source)

    libs = frozen / 'external/kotlinc/lib'
    std = libs / 'kotlin-stdlib.jar'
    host.require(sha256(std.read_bytes()).hexdigest() == STDLIB, 'review Kotlin runtime')
    sdk = frozen / 'prebuilts/misc/common/robolectric/android-all' / host.ALL
    java = frozen / 'prebuilts/jdk/jdk21/linux-x86/bin/java'
    deps = out / 'deps'
    subprocess.run([
        java, '-Xmx650m', '-XX:-UsePerfData', '-XX:ActiveProcessorCount=2', '-XX:+UseSerialGC',
        '-Djava.io.tmpdir=' + str(tmp), '-Duser.home=' + str(tmp), '-cp', libs / '*',
        'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler', '-kotlin-home', libs.parent,
        '-cp', sdk, '-d', deps, *sorted(sources)
    ], check=True, cwd=tmp, timeout=100, env={'HOME': str(tmp), 'LANG': 'C.UTF-8'})
    for meta in (deps / 'META-INF').glob('*.kotlin_module'):
        meta.unlink()
    with ZipFile(std) as jar:
        for item in jar.namelist():
            if item.startswith('kotlin/') and item.endswith('.class'):
                jar.extract(item, deps)
    shutil.copyfile(HERE / 'GenerationTest.java', out / 'GenerationTest.java')


def main(args):
    os.umask(0o077)
    if len(args) != 3:
        sys.exit('test.py FROZEN ANDROID_LAB_CACHE SCRATCH')
    frozen, cache, scratch = (Path(p).resolve(strict=True) for p in args)
    scratch = host.private(scratch)
    host.require(not scratch.is_relative_to(frozen) and not scratch.is_relative_to(cache),
                 'use independent scratch')
    with TemporaryDirectory(dir=scratch) as tmp:
        host.run(frozen, cache, scratch, lambda out: stage(frozen, Path(tmp), out),
                 'fixture.access.GenerationTest')


if __name__ == '__main__':
    main(sys.argv[1:])
