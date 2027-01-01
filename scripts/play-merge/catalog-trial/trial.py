"""Offline metadata commitment for review only. No package or install authority."""
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parent.parent
index = runpy.run_path(str(ROOT / 'play-index.py'))
review = runpy.run_path(str(ROOT / 'play-apks.py'))
policy = runpy.run_path(str(ROOT / 'update-policy/audit.py'))
require = index['require']
CORE, STORE = index['PACKAGES']
HOLDER = 'app.grapheneos.gmscompat.config'
NAMES = (CORE, STORE, HOLDER)
VERSIONS = (263234035, 85312740, 179)
COUNTS = (12, 7, 1)
SIGNERS = (review['CORE'], review['MAIN'],
           '6ebb65c5daa95641f7a774ea35d26ff251575cb32e34a8a5d655b2742b57321f')
# Reproducible projection of the historical metadata, not a release pin.
PROJECTION = '6495af0936067f5fe1454849fca78ba3558d40b6e8e115ccb409b042fd967d05'


def digest(row):
    return sha256(json.dumps(row, sort_keys=True, separators=(',', ':'),
                             allow_nan=False).encode()).hexdigest()


def check_transition(previous, candidate):
    """Check the release tuple against an independent high-water record."""
    for row in (previous, candidate):
        require(type(row) is tuple and len(row) == 3 and
                all(type(v) is int and 0 < v < 2**63 for v in row), 'bad version tuple')
    require(all(old <= new for old, new in zip(previous, candidate)), 'rollback')
    require(previous != candidate, 'replay')


def project(packages):
    """Closed projection of API 36 ARM64 English stable metadata after authentication."""
    row = dict(user=0, sdk=36, abi='arm64-v8a', locale='en', companion=1009,
               origin='independent-catalog', channel='stable', packages={},
               catalog=index['FIRST_SHA256'], timestamp=index['FIRST_TIME'])
    for name, version, count, signer in zip(NAMES, VERSIONS, COUNTS, SIGNERS, strict=True):
        package = packages[name]
        require(index['candidate'](package, row['companion']) == version, 'selection drift')
        item = package['variants'][str(version)]
        require(item['channel'] == row['channel'] and signer in package['signatures'],
                'channel or certificate drift')
        files = {}
        for path, size, checksum in zip(item['apks'], item['apkSizes'], item['apkHashes'],
                                        strict=True):
            if path != 'split_config.en.apk' and re.fullmatch(r'split_config\.[a-z]{2}\.apk', path):
                continue
            require(re.fullmatch(r'(base|split_[A-Za-z0-9_.]+)\.apk', path) and path not in files
                    and type(size) is int and size > 0 and re.fullmatch('[a-f0-9]{64}', checksum),
                    'bad split record')
            files[path] = [size, checksum]
        require(len(files) == count and 'base.apk' in files, 'missing inventory')
        row['packages'][name] = dict(version=item['versionCode'], signer=signer, files=files,
                                     deps=package.get('deps2', package.get('deps', [])))
    return row


def authenticated_inputs(directory, floor):
    require(type(floor) is int and 0 < floor <= index['FIRST_TIME'], 'stale snapshot')
    raw = index['read'](directory / 'metadata.1.0.sjson', 4 * 1024**2)
    require(sha256(raw).hexdigest() == index['FIRST_SHA256'], 'unreviewed catalog')
    source = index['read'](directory / 'build.gradle.kts', 128 * 1024)
    packages = index['verified'](source, raw, floor)
    row = project(packages)
    require(digest(row) == PROJECTION, 'reviewed projection drift')
    return row, packages


def authenticate(directory, floor):
    return authenticated_inputs(directory, floor)[0]


def preview_inputs(tree):
    return {path: index['read'](tree / path, 1024**2) for path in policy['PINS']}


def check_preview(files):
    """Verify the prior source review against the actual candidate tree."""
    actual = {path: sha256(data).hexdigest() for path, data in files.items()}
    require(actual == policy['PINS'], 'preview source drift')
    base = 'frameworks/base/services/core/java/com/android/server/pm/'
    session = files[base + 'PackageInstallerSession.java']
    require(b'!isInstallerShell || mOriginalInstallerUid != Process.SHELL_UID' in session and
            b'return PackageParsingHooks.DEFAULT;' in files[base + 'ext/PackageHooksRegistry.java'],
            'preview policy changed')
    config = files['packages/apps/GmsCompat/assets/gmscompat_config']
    limits = re.findall(rb'^\[1008\]\n(\d+) (\d+)$', config, re.M)
    require(len(limits) == 1 and tuple(map(int, limits[0])) == policy['CAPS'],
            'preview limits changed')


def assess(observed, previous, preview=None):
    """Match only an exact historical projection. No success path to installation."""
    require(type(observed) is dict and digest(observed) == PROJECTION, 'inventory mismatch')
    check_transition(previous, VERSIONS)
    require(policy['transition'](previous[:2], VERSIONS[:2]) == 'over cap',
            'local version policy changed, re-review')
    server = 'preview source unverified'
    parser = 'preview parser unverified'
    if preview is not None:
        check_preview(preview)
        server = 'preview denies ordinary installers for Core and Store'
        parser = 'preview uses default parser'
    excess = [f'{name} {version} > {cap}' for name, version, cap in
              zip(('Core', 'Store'), VERSIONS[:2], policy['CAPS'], strict=True) if version > cap]
    require(len(excess) == 2, 'expected both versions over cap')
    return '\n'.join((
        'BLOCKED independent catalog delivery: project-wide caps exceeded (' +
        ', '.join(excess) + '), ' + server,
        'BLOCKED Store-origin Core/Store replacements: above Store session ceilings, ' + server,
        'BLOCKED Store delivery of other apps: prior manifest review found no '
        'REQUEST_INSTALL_PACKAGES, ' + parser,
    ))
