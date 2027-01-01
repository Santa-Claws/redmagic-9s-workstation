"""Synthetic lifecycle checks, optionally binding the local signed catalog metadata."""
from argparse import ArgumentParser
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
m = runpy.run_path(str(HERE / 'model.py'))
Stage, Review = m['Stage'], m['Review']
baseline = m['Evidence'](m['STORE'], m['VERSION'], (m['CURRENT'],), (m['OLD'], m['CURRENT']),
                         m['FILE_SET'], 12345, (0,), True, True, True, True)


def expect(actual, expected):
    if actual is not expected:
        raise AssertionError((actual, expected))


def lifecycle():
    review = Review()
    for event in ('install', 'boot', 'replace'):
        epoch = review.begin(event)
        expect(review.choose(epoch, baseline, True), Stage.INVALID)
        epoch = review.begin(event)
        expect(review.observe(epoch, baseline), Stage.WAIT_OWNER)
        expect(review.choose(epoch, baseline, True), Stage.BLOCKED_MISSING_REQUEST)
        expect(review.choose(epoch, baseline, True), Stage.INVALID)
        epoch = review.begin(event)
        expect(review.observe(epoch, baseline), Stage.WAIT_OWNER)
        replacement = review.begin(event)
        expect(review.choose(epoch, baseline, True), Stage.INVALID)
        expect(review.observe(replacement, baseline), Stage.INVALID)

    for event in ('revoke', 'uninstall', 'user-added', 'install-existing', 'cache',
                  'archive', 'restore', 'cancel', 'clear-data', 'unknown'):
        epoch = review.begin('install')
        expect(review.observe(epoch, baseline), Stage.WAIT_OWNER)
        expect(review.choose(epoch, baseline, True), Stage.BLOCKED_MISSING_REQUEST)
        expect(review.begin(event), None)
        expect(review.observe(epoch, baseline), Stage.INVALID)

    for choice in (False, 1, None, 'yes'):
        epoch = review.begin('boot')
        expect(review.observe(epoch, baseline), Stage.WAIT_OWNER)
        expect(review.choose(epoch, baseline, choice), Stage.INVALID)

    cases = [
        dict(package='other'), dict(version=85312739), dict(version=85312741),
        dict(version=85312740.0), dict(current=(m['OLD'],)), dict(current=()),
        dict(current=baseline.history), dict(history=(m['CURRENT'],)),
        dict(history=baseline.history[::-1]), dict(file_set='0' * 64),
        dict(uid=112345), dict(uid=1000), dict(users=()), dict(users=(0, 10)),
        dict(users=(False,)), dict(private_ordinary=False), dict(private_ordinary=1),
        dict(reconciled_and_committed=False), dict(owner_unlocked=False),
        dict(fresh_apk_verification=False),
    ]
    for changed in cases:
        altered = replace(baseline, **changed)
        epoch = review.begin('boot')
        expect(review.observe(epoch, altered), Stage.INVALID)
        epoch = review.begin('replace')
        expect(review.observe(epoch, baseline), Stage.WAIT_OWNER)
        expect(review.choose(epoch, altered, True), Stage.INVALID)
    epoch = review.begin('replace')
    expect(review.observe(epoch, baseline), Stage.WAIT_OWNER)
    expect(review.choose(epoch, replace(baseline, uid=12346), True), Stage.INVALID)
    print('Lifecycle passed. Three review paths, ten invalidations, four rejected choices,',
          len(cases), 'evidence mutations at two stages and UID change. Store blocked.')


def catalog(root):
    i = runpy.run_path(str(HERE.parent / 'play-index.py'))
    raw = i['read'](root / 'metadata.1.0.sjson', 4 * 1024**2)
    if sha256(raw).hexdigest() != i['FIRST_SHA256']:
        raise ValueError('Snapshot drift')
    packages = i['verified'](i['read'](root / 'build.gradle.kts', 128 * 1024),
                             raw, i['FIRST_TIME'])
    package = packages[m['STORE']]
    if package['signatures'] != [m['CURRENT']] or i['candidate'](package, 1009) != m['VERSION']:
        raise ValueError('Selection drift')
    v = package['variants'][str(m['VERSION'])]
    files = tuple((name, size, digest)
                  for name, size, digest in zip(v['apks'], v['apkSizes'], v['apkHashes'], strict=True)
                  if name == 'split_config.en.apk' or not re.fullmatch(r'split_config\.[a-z]{2}\.apk', name))
    inventory = m['inventory']
    if inventory(files) != baseline.file_set or inventory(files[::-1]) != baseline.file_set:
        raise ValueError('Store inventory drift')
    base, *rest = files
    for altered in (files[1:], files + (base,), files[:-1] + (base,),
                    (('other.apk', *base[1:]), *rest),
                    ((base[0], base[1]+1, base[2]), *rest),
                    ((base[0], base[1], '0'*64), *rest)):
        try:
            if inventory(altered) != baseline.file_set:
                continue
        except ValueError:
            continue
        raise AssertionError('Unexpected inventory accepted')
    print('Seven catalog entries matched. Six inventory mutations rejected. No APKs read.')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', type=Path)
    args = parser.parse_args()
    lifecycle()
    if args.catalog:
        catalog(args.catalog)
