# SPDX-License-Identifier: Apache-2.0
"""Replay the full implementation AIDL set, including unedited importers."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import re
import shutil
import subprocess
from zipfile import ZipFile

GEN = 'soong/.intermediates/frameworks/base/framework-minus-apex/android_common/gen/aidl/'
CORE = 'frameworks/base/core/java/'
TOOL = 'host/linux-x86/bin/aidl'
WARN = ['-Wmissing-permission-annotation', '-Werror']


def replay(tmp, frozen, out, stage, inventory, discovered, pinned, check):
    pinned(frozen, 'build/soong/java/gen.go', '152b914351857fea383aec623fd1dac185a207b43025cc22be264022f047b1ed')
    pinned(frozen, 'build/soong/java/base.go', '6ca31ca9df0b60a178016769119fdd2cee589cf6d4d89f6b90a800947a3ae570')
    exe = pinned(out, TOOL, '2f7c4260143406ab7feb9cf7e27fd6746f512b71250d30e76d271a9f0dcf6324')
    with (out / 'soong/build.lineage_tiro.5.ninja').open() as fp:
        edges = [s for s in fp if s.startswith('    command = rm -rf out/' + GEN + 'aidl')]
    check(sha256(''.join(edges).encode()).hexdigest() ==
          '53d1fcc4b015b2ee3e31b29a8f261f6aede67df0dfa455f288006b832b0841d6', 'AIDL graph')
    # Parse only the reviewed input names and options, never execute rule text.
    raw, = {line.split("FLAGS='")[1].split("'")[0] for line in edges}
    flags = raw.split()
    check(flags[-3:] == ['-t', '--transaction_names', '--min_sdk_version=current'], 'AIDL options')
    args = [s.split(' out/')[0].split() for line in edges for s in line.split('$$FLAGS')[1:]]
    order = [part[-1] for part in args]
    check(len(order) == len(set(order)) == 2319, 'AIDL order')
    strict = set()
    for part in args:
        if len(part) != 1:
            check(part[:-1] == WARN, 'unknown per-source AIDL flags')
            strict.add(part[-1])
    delta = {name for name in inventory if name.endswith('.aidl')}
    old = [name for name in discovered if name in order]
    index = order.index(old[0])
    # The unmodified framework-minus-apex-defaults excludes this entire group
    # from the annotation warning. Keep the stock flags on all other inputs.
    check(len(strict) == 11 and not strict.intersection(discovered) and
          order[index:index + len(old)] == old and set(discovered) - set(old) == delta - set(order),
          'unexpected framework-core-sources layout')
    candidate = order[:index] + discovered + order[index + len(old):]
    jars = sorted((out / GEN).glob('*.srcjar'))
    check(len(jars) == 47 and sha256(b''.join(j.read_bytes() for j in jars)).hexdigest() ==
          '6fa85583f9d662d16473a56e98d9e3d6782fd620f398f5e2d8a6d17418103539', 'AIDL source jars')
    stock = {}
    for jar in jars:
        with ZipFile(jar) as z:
            for name in z.namelist():
                check(name not in stock, 'duplicate generated Java path')
                stock[name] = sha256(z.read(name)).digest()
    # Mirror all import roots including files outside the module source list.
    for flag in flags[:-3]:
        check(flag.startswith('-I'), 'unexpected non-import flag')
        for path in (frozen / flag[2:]).rglob('*.aidl'):
            dest = tmp / path.relative_to(frozen)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                shutil.copyfile(path, dest)

    def generate(item):
        i, src = item
        stem = 'out/' + GEN
        target = stem + 'aidl%d.tmp/' % (i // 50) + src.removesuffix('.aidl') + '.java'
        # Use the original argv[0] for an exact stock generator banner.
        cmd = ['out/' + TOOL, '-d' + stem + src + '.d', *flags, *(WARN if src in strict else []), src, target]
        subprocess.run(cmd, executable=exe, cwd=tmp, env={}, stdin=subprocess.DEVNULL, timeout=15, check=True)
        path = tmp / target
        if not path.exists() or not path.stat().st_size:
            return src, None
        data = path.read_bytes()
        key = re.search(rb'^package ([\w.]+);', data, re.MULTILINE).group(1).decode().replace('.', '/')
        return src, (key + '/' + path.name, sha256(data).digest(), sha256(body(data)).digest())

    def body(data):
        # Inserting inputs shifts output paths in the generated command comment.
        lines = data.split(b'\n', 3)
        check(lines[2].startswith(b' * Using: out/host/linux-x86/bin/aidl '), 'unexpected banner')
        lines[2], count = re.subn(rb'(/gen/aidl/aidl)\d+(\.tmp/)', rb'\1N\2', lines[2])
        check(count == 1, 'unexpected output path')
        return b'\n'.join(lines)

    with ThreadPoolExecutor(max_workers=3) as executor:
        original = dict(executor.map(generate, enumerate(order)))
        check({v[0]: v[1] for v in original.values() if v} == stock and
              sum(bool(v) for v in original.values()) == len(stock), 'AIDL stock generator parity')
        print('Stock AIDL generated', len(stock), 'exact files from', len(original), 'sources')
        shutil.rmtree(tmp / 'out')
        for name in delta:
            (tmp / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(stage / name, tmp / name)
        current = dict(executor.map(generate, enumerate(candidate)))
    check(len(current) == len(candidate) and len({v[0] for v in current.values() if v}) ==
          sum(bool(v) for v in current.values()), 'duplicate AIDL output')
    def content(value):
        return value and (value[0], value[2])
    changed = {k for k, v in current.items() if content(v) != content(original.get(k))}
    check(len(current) == 2325 and sum(bool(v) for v in current.values()) == 1303 and
          changed == {k for k in delta if current[k]}, 'unexpected generated Java delta')
    print('Overlay AIDL generated', sum(bool(v) for v in current.values()), 'files from', len(current),
          'sources with', len(changed), 'changed or added Java bodies')
