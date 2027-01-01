"""Read-only snapshot and version audit. Never authorizes an install."""
import argparse
from hashlib import sha256
from pathlib import Path
import runpy

COMPANION = 1009
CAPS = (245099999, 84459999)
REVIEWED = (263234035, 85312740)
PINS = {
    'packages/apps/GmsCompat/AndroidManifest.xml':
        '87173da2349e7eab5c2315d92538e8d9cdbb405b9738c4d9f5099d802028dfdd',
    'packages/apps/GmsCompat/assets/gmscompat_config':
        'e848dc308448578a5b5f221cdac6ff5980ee9abe83dde11c9a46eaada0773244',
    'frameworks/base/services/core/java/com/android/server/pm/PackageInstallerSession.java':
        '88eb34ce84601b3e16e1c90e0edfec88b049dcc740cc4c6c5a2e80ac31759619',
    'frameworks/base/services/core/java/com/android/server/pm/ext/PackageHooksRegistry.java':
        '55fd1bf4c7fa0156cd47af3429303a667553358294d03a44132d2686925b80e4',
}


def transition(installed, proposed):
    """Version preflight for two already installed packages ordered Core, Store."""
    for pair in (installed, proposed):
        if (type(pair) is not tuple or len(pair) != 2 or
                any(type(v) is not int or not 0 < v <= 2**63 - 1 for v in pair)):
            return 'invalid or missing version'
    if any(v > limit for v, limit in zip(proposed, CAPS)):
        return 'over cap'
    if any(v < old for v, old in zip(proposed, installed)):
        return 'downgrade'
    if proposed == installed:
        return 'no update'
    return 'needs independent review'


def audit(tree, catalog):
    index = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'play-index.py'))
    for path, pin in PINS.items():
        if sha256(index['read'](tree / path, 1024**2)).hexdigest() != pin:
            raise ValueError('Review source change in ' + path)
    gradle = index['read'](catalog / 'build.gradle.kts', 128 * 1024)
    raw = index['read'](catalog / 'metadata.1.0.sjson', 4 * 1024**2)
    if sha256(raw).hexdigest() != index['FIRST_SHA256']:
        raise ValueError('Only the reviewed catalog snapshot is modeled')
    packages = index['verified'](gradle, raw, index['FIRST_TIME'])
    for name, limit, reviewed, expected in zip(
            index['PACKAGES'], CAPS, REVIEWED, ([], [84251530]), strict=True):
        pkg = packages[name]
        if index['candidate'](pkg, COMPANION) != reviewed:
            raise ValueError('Unexpected catalog selection')
        # Ask the existing SDK/ABI/static selector about each variant in isolation.
        choices = []
        for key, item in pkg['variants'].items():
            try:
                code = index['candidate'](dict(pkg, variants={key: item}), COMPANION)
            except ValueError as exc:
                if str(exc) != 'No eligible stable variant':
                    raise
                continue
            if type(item['versionCode']) is not int or not 0 < code <= 2**63 - 1:
                raise ValueError('Invalid version code')
            if code <= limit:
                choices.append(code)
        if sorted(choices) != expected:
            raise ValueError('Unexpected capped selection')
        print(name, 'reviewed', reviewed, 'cap', limit, 'under or at cap', sorted(choices))
    print('BLOCKED. Preview has no ordinary update channel. No APKs read or installed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tree', type=Path)
    parser.add_argument('catalog', type=Path)
    args = parser.parse_args()
    audit(args.tree, args.catalog)
