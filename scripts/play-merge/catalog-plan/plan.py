"""Read-only rehearsal of a two-child import. Produces only a blocked evidence digest."""
from argparse import ArgumentParser
from contextlib import redirect_stdout
import fcntl
from hashlib import sha256
from io import StringIO
import os
from pathlib import Path
import runpy
import stat

ROOT = Path(__file__).resolve().parents[1]
cache = runpy.run_path(str(ROOT / 'catalog-trial/cache.py'))
trial = cache['trial']
cp = runpy.run_path(str(ROOT / 'catalog-checkpoint/checkpoint.py'))
split = runpy.run_path(str(ROOT / 'sdk-split-plan/test.py'))
require = trial['require']
CORE, STORE, HOLDER = trial['NAMES']
RECEIPT = '3b44b274334289c60a1d67e89e5d5fb762192d4f78ef5d95f318d56c3f2ba3c8'


def consume(path, spec):
    """Discard each bounded chunk after hashing. Never return a path or an APK."""
    size, expected = spec
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        initial = os.fstat(fd)
        require(stat.S_ISREG(initial.st_mode) and initial.st_size == size, 'Wrong input')
        digest = sha256()
        left = size
        while left:
            block = stream.read(min(left, 256 * 1024))
            require(block, 'Truncated input')
            digest.update(block)
            left -= len(block)
        require(not stream.read(1) and digest.hexdigest() == expected, 'Changed bytes')
        final = os.fstat(fd)
        require(initial.st_ctime_ns == final.st_ctime_ns and os.path.samestat(
            final, path.lstat()), 'Changed source')


def manifest(row, checkpoint):
    require(trial['digest'](row) == trial['PROJECTION'], 'Unreviewed selection')
    require(checkpoint == (row['timestamp'], row['catalog']), 'Different checkpoint')
    packages = row['packages']
    children = []
    for name in (CORE, STORE):
        package = packages[name]
        entries = package['files']
        order = ['base.apk', *sorted(set(entries) - {'base.apk'})]
        children.append(dict(package=name, version=package['version'], signer=package['signer'],
                             bytes=sum(v[0] for v in entries.values()),
                             full=[(key, *entries[key]) for key in order], userAction='required'))
    return dict(projection=trial['PROJECTION'], checkpoint=checkpoint, children=children,
                externalHolder=packages[HOLDER], caps=trial['policy']['CAPS'],
                preview=trial['policy']['PINS'], owner=0, parentPayloadBytes=0)


def measure(catalog, holder, row, checkpoint):
    plan = manifest(row, checkpoint)
    cache['layout'](catalog, holder, row)
    consume(holder / 'base.apk', plan['externalHolder']['files']['base.apk'])
    for child in plan['children']:
        folder = catalog / child['package'] / str(child['version'])
        for filename, size, checksum in child['full']:
            consume(folder / filename, (size, checksum))
    cache['layout'](catalog, holder, row)
    return trial['digest'](plan)


def rehearse(catalog, holder, frozen, preview, tools, state, now, max_age):
    frozen, preview, tools = (item.resolve() for item in (frozen, preview, tools))
    pin = split['pin']
    pin(tools / 'apksigner', 'b47549e373b895ce6ca620d0c7887e674d9615ffa837a86ac601dcfd04adb0f0')
    pin(tools.parent / 'framework/apksigner.jar', '3eddf6fcaf31c0fcbfab9998cbf75962becd8bc480ea433a0d740a02b20684a7')
    pin(tools / 'aapt2', 'b1780a9109c450912a75cd3b6ff7e8eac9cb02533bd771f0bdc43762c38e9811')
    catalog, holder, state = map(cache['directory'], (catalog, holder, state))
    require(type(now) is int and type(max_age) is int and max_age > 0, 'Time policy')
    with cp['directory'](state) as fd:
        s = os.fstat(fd)
        require(s.st_uid == os.geteuid() and stat.S_IMODE(s.st_mode) == 0o700, 'Private state')
        fcntl.flock(fd, fcntl.LOCK_SH)
        source = trial['index']['read'](catalog / 'build.gradle.kts', 128 * 1024)
        checkpoint = cp['authenticated'](source, cp['previous'](fd), trial['index']['FIRST_TIME'])
        require(0 <= now - checkpoint[0] <= max_age, 'Outside review window')
        with redirect_stdout(StringIO()):
            row = trial['authenticate'](catalog, checkpoint[0])
        manifest(row, checkpoint)
        trial['check_preview'](trial['preview_inputs'](preview))
        # The authenticated fixture must still reproduce both independent cap denials.
        require(all(v > limit for v, limit in zip(trial['VERSIONS'][:2],
                    trial['policy']['CAPS'], strict=True)), 'Policy changed, re-review')
        require(cache['audit'](catalog, holder, frozen, tools).startswith('BLOCKED'), 'Policy drift')
        for name in (CORE, STORE):
            split['inspect'](tools / 'aapt2', name, catalog / name / str(row['packages'][name]['version']))
        receipt = measure(catalog, holder, row, checkpoint)
        require(cp['previous'](fd) == cp['index']['read'](catalog / 'metadata.1.0.sjson',
                                                        cp['LIMIT']), 'Snapshot changed')
        return receipt


if __name__ == '__main__':
    p = ArgumentParser(description=__doc__)
    for key in ('catalog', 'holder', 'frozen', 'preview', 'tools', 'state'):
        p.add_argument(key, type=Path)
    p.add_argument('--now', type=int, required=True)
    p.add_argument('--max-age', type=int, required=True)
    args = p.parse_args()
    try:
        result = rehearse(**vars(args))
        require(result == RECEIPT, 'Receipt drift')
    except Exception:
        p.exit(1, 'BLOCKED. Failed to reproduce the reviewed inputs.\n')
    print('BLOCKED. Both versions exceed caps. Preview denies ordinary installer. Evidence', result)
