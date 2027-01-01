"""Compare 1011 changed DEX members with the stock flags and Android 36 public jar."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from runpy import run_path
from struct import unpack_from
import sys
from zipfile import ZipFile


def check(ok, why):
    if not ok:
        raise ValueError(why)


def pinned(path, digest):
    check(sha256(path.read_bytes()).hexdigest() == digest, 'review ' + path.name)
    return path


def rows(path):
    previous = ''
    with path.open() as f:
        for row in f:
            key, labels = row.rstrip().split(',', 1)
            check(key > previous, 'unordered or duplicate member')
            previous = key
            yield key, labels


def difference(original, candidate):
    # Compare sorted IDs in bounded memory. The sole historical deletion is synthetic.
    added, removed = {}, {}
    stock = rows(original)
    current = next(stock, None)
    for key, labels in rows(candidate):
        while current and current[0] < key:
            removed[current[0]] = current[1]
            current = next(stock, None)
        if current and current[0] == key:
            check(current[1] == labels, 'changed retained flags ' + key)
            current = next(stock, None)
        else:
            added[key] = labels
    check(not current and removed ==
          {'Landroid/app/ActivityManager$$ExternalSyntheticLambda2;-><init>()V': 'blocked'}, 'removed IDs')
    return added


def declarations(data, dex, parents, access):
    # Share the DEX parser with the linkage check. Read access bits in class_def order.
    class SkipSymbols:
        def add(self, value):
            pass
    local = {}
    dex(data, local, SkipSymbols())
    count, pos = unpack_from('<II', data, 96)
    check(count == len(local) and not local.keys() & parents.keys(), 'DEX classes')
    parents.update(local)
    for i, name in enumerate(local):
        access[name], = unpack_from('<I', data, pos + 32 * i + 4)


def inspect(frozen, stock, build, flags_pin, dex_pin):
    ref = Path(__file__).resolve().parents[1] / 'sdk-joint-dex/references.py'
    dex = run_path(str(pinned(ref, 'fe123af58054ddbf100744233dddb86262be8c2ba311707549ff5e4ca4e56ef5')))['dex']
    original = pinned(stock / 'soong/hiddenapi/hiddenapi-flags.csv',
                      '4c99912dd5c53b2e56683f26faf586e294f90cad7709ec787989d967b9e4751c')
    added = difference(original, pinned(build / 'flags', flags_pin))
    print(len(added), 'additions. No changed flags on retained IDs.')
    for labels, count in Counter(added.values()).most_common():
        print(count, labels)
    watched = {k: v for k, v in added.items() if v != 'blocked'}
    check(all('(' in k and '-><' not in k for k in watched), 'method inventory')
    inputs = sorted(build.glob('changed-framework*/*.dex'), key=str)
    records = ''.join(sha256(p.read_bytes()).hexdigest() + '  ' + str(p.relative_to(build)) + '\n'
                      for p in inputs)
    check(sha256(records.encode()).hexdigest() == dex_pin, 'changed DEX')
    parents, access = {}, {}
    for file in inputs:
        declarations(file.read_bytes(), dex, parents, access)
    sdk = pinned(frozen / 'prebuilts/sdk/36/public/android.jar',
                 'd9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a')
    with ZipFile(sdk) as jar:
        public = {'L' + n[:-6] + ';' for n in jar.namelist() if n.endswith('.class')}
    owners = {k.split('->')[0] for k in watched}
    print(len(owners), 'watched owners,', sum(bool(access[k] & 1) for k in owners), 'ACC_PUBLIC')
    check(not public & owners, 'added visible methods on SDK classes')
    methods = {k.split('->')[1] for k in watched}
    stock_methods = {k: labels for k, labels in rows(original) if k.split('->')[1] in methods}
    for k, labels in watched.items():
        owner, member = k.split('->')
        seen = set()
        pending = list(parents[owner])
        while pending:
            cls = pending.pop()
            if cls in seen:
                continue
            seen.add(cls)
            inherited = stock_methods.get(cls + '->' + member)
            if inherited and set(labels.split(',')) - {'blocked'} <= set(inherited.split(',')):
                break
            pending.extend(parents.get(cls, ()))
        else:
            raise ValueError('unmatched inherited label ' + k)
    print(len(watched), 'inherited method labels on owners absent from SDK 36.')
    component_types = {'Landroid/app/Service;', 'Landroid/content/BroadcastReceiver;',
                       'Landroid/content/ContentProvider;', 'Landroid/app/Activity;', 'Landroid/app/Application;'}
    components = set()
    for k in sorted({key.split('->')[0] for key in added}):
        if set(parents[k]) & component_types and access[k] & 1:
            print('public component class', k, added.get(k + '-><init>()V'))
            components.add(k)
    return components, Counter(added.values())


if __name__ == '__main__':
    frozen, stock, build = (Path(p).resolve(strict=True) for p in sys.argv[1:])
    components, counts = inspect(frozen, stock, build,
                                '5bc58ec5b2374b04197d8e8739edca88d7625edd29796821887e3580e08cb8a6',
                                '2af621ed8ef9058b8794f28d8f328447462876d7a05695062f213521c44e91e2')
    check(len(components) == 5 and counts.total() == 1438, '1011 inventory')
