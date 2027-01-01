"""Offline GrapheneOS AppStore catalog audit for API 36 ARM64 Tiro candidates."""
import argparse
from base64 import b64decode
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

# AppStore afd5ea746be3311dbb6fca940cb87ccf532dd279, app/build.gradle.kts
GRADLE_SHA256 = 'e71778af2bfadb26f26acb2bc1c162f828144769845e5f8d2e2a0c4854c1da10'
FIRST_TIME = 1797878545
FIRST_SHA256 = 'd0f09f5231386d36875411de4fce7b70cbaa33259d9ececc64e3737e94bd1b38'
COMPANION = 'app.grapheneos.gmscompat'
PACKAGES = ('com.google.android.gms', 'com.android.vending')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path, limit):
    with path.open('rb') as f:
        data = f.read(limit + 1)
    require(len(data) <= limit, 'Input too large')
    return data


def verified(source, index, floor):
    require(sha256(source).hexdigest() == GRADLE_SHA256, 'AppStore source pin mismatch')
    match = re.search(rb'getenv\("REPO_PUBLIC_KEY"\) \?: "([^"]+)"', source)
    require(match, 'Missing key declaration')
    key = b64decode(match[1], validate=True)
    require(index.count(b'\n') == 2 and index.endswith(b'\n'), 'Unexpected sjson framing')
    message, signature, _ = index.split(b'\n')
    sig = b64decode(signature, validate=True)
    require(len(sig) == 74 and len(key) == 42 and key[:2] == b'Ed'
            and sig[:10] == key[:10], 'Unexpected signature format or key identifier')
    Ed25519PublicKey.from_public_bytes(key[10:]).verify(sig[10:], message)
    catalog = json.loads(message.decode('utf-8'))
    timestamp = catalog['time']
    require(type(timestamp) is int and max(floor, FIRST_TIME) <= timestamp <= time.time() + 300,
            'Catalog timestamp outside accepted interval')
    digest = sha256(index).hexdigest()
    require(timestamp != FIRST_TIME or digest == FIRST_SHA256, 'Snapshot mismatch')
    print('Verified catalog', timestamp, datetime.fromtimestamp(timestamp, timezone.utc).isoformat())
    print('Signed file SHA-256', digest)
    return catalog['packages']


def eligible(entry, companion):
    # Deliberately model only known constraints. Never assume a new dependency is present.
    require(not entry.get('supportedDevices') and not entry.get('requiredSystemFeatures'),
            'Device constraints require review')
    for dep in entry.get('staticDeps', []):
        m = re.fullmatch(re.escape(COMPANION) + r'(?: (>=|==|<) ([0-9]+))?', dep)
        require(m, 'Unmodeled static dependency')
        minimum = int(m[2] or 0)
        if not {'>=': companion >= minimum, '==': companion == minimum,
                '<': companion < minimum}[m[1] or '>=']:
            return False
    return True


def candidate(package, companion):
    require(eligible(package, companion), 'Unsatisfied package requirement')
    choices = []
    for version, item in package['variants'].items():
        if item.get('channel', 'stable') != 'stable':
            continue
        if not item.get('minSdk', 0) <= 36 <= item.get('maxSdk', 2**31 - 1):
            continue
        if 'abis' in item and 'arm64-v8a' not in item['abis']:
            continue
        if eligible(item, companion):
            require(str(item['versionCode']) == version and version.isdecimal(), 'Version mismatch')
            choices.append(int(version))
    require(choices, 'No eligible stable variant')
    return max(choices)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('gradle', type=Path, help='Pinned upstream app/build.gradle.kts')
    p.add_argument('catalog', type=Path, help='Local metadata.1.0.sjson')
    p.add_argument('--min-time', type=int, default=FIRST_TIME, help='Previously verified Unix timestamp')
    args = p.parse_args()
    try:
        packages = verified(read(args.gradle, 128 * 1024), read(args.catalog, 4 * 1024**2),
                            args.min_time)
        print('API 36 arm64-v8a stable candidates assuming an enabled system companion')
        for companion in (1009, 1011):
            core, store = (candidate(packages[name], companion) for name in PACKAGES)
            print(f'Companion {companion}  Core {core}  Store {store}')
        print('Metadata only. Dynamic dependencies, APK signers and ROM compatibility remain unchecked.')
    except InvalidSignature:
        p.error('Catalog signature rejected')
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError) as e:
        p.error(str(e))


if __name__ == '__main__':
    main()
