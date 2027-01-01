"""Run with an optional offline catalog directory. Exit zero reproduces denial."""
import argparse
from copy import deepcopy
from pathlib import Path
import runpy

t = runpy.run_path(str(Path(__file__).with_name('trial.py')))
core, store, holder = t['NAMES']
versions = t['VERSIONS']
prior = tuple(v - 1 for v in versions)  # synthetic, not installed versions
count = 0


def reject(reason, fn, *args):
    global count
    try:
        fn(*args)
    except ValueError as exc:
        if str(exc) == reason:
            count += 1
            return
        raise
    raise AssertionError('expected ' + reason)


def transitions():
    check = t['check_transition']
    check(prior, versions)
    check((*versions[:2], 178), versions)
    reject('replay', check, versions, versions)
    for i in range(3):
        prev = list(prior)
        prev[i] = versions[i] + 1
        reject('rollback', check, tuple(prev), versions)
    for version in (False, 0, -1, 2**63, '179', None, 179.0):
        reject('bad version tuple', check, prior, (*versions[:2], version))
    reject('bad version tuple', check, versions[:2], versions)
    reject('inventory mismatch', t['assess'], {}, prior)


def snapshot(directory, tree):
    stamp = t['index']['FIRST_TIME']
    reject('stale snapshot', t['authenticate'], directory, stamp + 1)
    row = t['authenticate'](directory, stamp)
    assess = t['assess']
    preview = t['preview_inputs'](tree) if tree else None
    decision = assess(row, prior, preview)
    lines = decision.splitlines()
    if len(lines) != 3 or any(not line.startswith('BLOCKED ') for line in lines):
        raise AssertionError('unexpected admission')
    if ('project-wide caps' not in lines[0] or 'Store session ceilings' not in lines[1]
            or 'REQUEST_INSTALL_PACKAGES' not in lines[2] or 'cap' in lines[2]
            or ('unverified' in decision) != (tree is None)):
        raise AssertionError('channel reasons conflated')
    if preview is not None:
        if decision.count('preview denies ordinary installers') != 2 or 'default parser' not in lines[2]:
            raise AssertionError('missing preview evidence')
        for name, source in preview.items():
            reject('preview source drift', assess, row, prior, {**preview, name: source + b' '})
        reject('preview source drift', assess, row, prior, {})
    print('Historical metadata matched. Synthetic prior.', decision)
    reject('replay', assess, row, versions)
    reject('rollback', assess, row, (*prior[:2], 180))

    def change(*edits):
        sample = deepcopy(row)
        for path, value in edits:
            target = sample
            for key in path[:-1]:
                target = target[key]
            if value is None:
                del target[path[-1]]
            else:
                target[path[-1]] = value
        reject('inventory mismatch', assess, sample, prior)

    for key, value in [('user', 10), ('user', False), ('sdk', 37), ('abi', 'x86_64'),
                       ('locale', 'fr'), ('origin', 'play-store'), ('origin', 'shell'),
                       ('channel', 'beta'), ('catalog', '1'*64), ('timestamp', stamp - 1),
                       ('companion', 1011), ('trial', True)]:
        change(((key,), value))
    change((('companion',), 1011), (('packages', core, 'version'), 264032035),
           (('packages', store, 'version'), 85354840))
    change((('packages', 'com.google.android.gsf'), {}))
    for name, alternative in zip(t['NAMES'], (264032035, 84251530, 170)):
        pkg = ('packages', name)
        change((pkg, None))
        change((pkg + ('version',), alternative))
        change((pkg + ('signer',), '0'*64))
        change((pkg + ('deps',), ['unexpected']))
        files = pkg + ('files',)
        change((files + ('extra.apk',), [1, '0'*64]))
        for filename, (size, checksum) in row['packages'][name]['files'].items():
            key = files + (filename,)
            change((key, None))
            change((key, [size + 1, checksum]))
            change((key, [size, '0'*64]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', nargs='?', type=Path)
    parser.add_argument('--tree', type=Path, help='reviewed disabled preview tree')
    args = parser.parse_args()
    if args.tree and not args.directory:
        parser.error('--tree requires a catalog directory')
    transitions()
    if args.directory:
        snapshot(args.directory, args.tree)
    else:
        print('Synthetic only. Authenticated catalog checks skipped.')
    print('PASS', count, 'expected rejections. No APK or device checks.')
