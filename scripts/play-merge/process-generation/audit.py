"""Offline process/transport comparison only. Never makes a release decision."""
import argparse
from hashlib import sha256
from pathlib import Path
import runpy

INDEX = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'play-index.py'))
require, read = INDEX['require'], INDEX['read']
CORE, STORE = INDEX['PACKAGES']
RPC, SERVICES = 'RpcProvider', 'service pair'
BINDING = {1009: RPC, 1011: SERVICES}
CUTOVER = 263331000
# GmsHooks, GmsCompatApp, companion manifest. See pinned links in play-process-generation.md.
SOURCES = {
    RPC: ('65af92ac15ab91bfd73f2c2b5580b56ab54a72f01286bfdba133861d4554c681',
          'f7462c3c7096111965f362fbd15a991fec004bc12d712e87b693708e80452662',
          '289d0bc56821efbb7abd6ee86eb74ba13ec84330c8e5c3466589bcc0d46615a4'),
    SERVICES: ('98e61bdfe4eacedaa7559e0ef6c38d12a01e789d72947f266720c51c63cbea71',
               '9ef8f6e44eb375df3772b1c00da8a7eb1a18d12a8c81072959747f304e8b10b9',
               '70fd62122cc7cc143d5763f24530280986382d86d27137ae64aa6b105fa35a27'),
}


def check_sources(binding, hooks, app, manifest):
    hashes = tuple(sha256(b).hexdigest() for b in (hooks, app, manifest))
    require(hashes == SOURCES[binding], 'Unreviewed source contract')
    if binding == RPC:
        require(b'processName.equals(PERSISTENT_GmsCore_PROCESS)' in hooks
                and b'".persistent"' in hooks and b'".RpcProvider"' in app
                and b'iGms2Gca.connectGmsCore(' in app and b'".RpcProvider"' in manifest
                and b'"1009"' in manifest, 'Unexpected legacy contract')
    else:
        require(f'gmsCoreVersion < {CUTOVER}'.encode() in hooks.replace(b'_', b'')
                and b'i.connect(ctx.getPackageName(), processName, processBinder)' in app
                and b'".RpcProvider"' not in manifest and b'"1011"' in manifest
                and b'android:permission="app.grapheneos.gmscompat.permission.CLIENT"' in manifest
                and all(s in app and s in manifest for s in
                        (b'".GmsCompatService"', b'".GmsClientCompatService"')),
                'Unexpected service contract')


def process(core):
    require(type(core) is int and 0 < core < 2**63, 'Invalid Core version')
    return CORE + '.persistent' if core < CUTOVER else CORE


def compare(core, companion, framework):
    require(type(companion) is int and companion in BINDING and framework in SOURCES,
            'Unknown companion or framework')
    expected = process(core)
    gaps = []
    if framework != BINDING[companion]:
        gaps.append('binding mismatch')
    if framework == RPC and expected == CORE:
        gaps.append('process mismatch')
    return tuple(gaps)


def selection(gradle, signed):
    packages = INDEX['verified'](gradle, signed, INDEX['FIRST_TIME'])
    require(sha256(signed).hexdigest() == INDEX['FIRST_SHA256'], 'Historical snapshot only')
    return {version: tuple(INDEX['candidate'](packages[name], version) for name in (CORE, STORE))
            for version in BINDING}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('catalog', type=Path)
    p.add_argument('--sources', type=Path, help='Optional pinned source triplets, see docs')
    args = p.parse_args()
    try:
        pairs = selection(read(args.catalog / 'build.gradle.kts', 128 * 1024),
                          read(args.catalog / 'metadata.1.0.sjson', 4 * 1024**2))
        for version, (core, store) in pairs.items():
            if args.sources:
                check_sources(BINDING[version], *(read(args.sources / str(version) / path, 262144)
                              for path in ('GmsHooks.java', 'GmsCompatApp.java', 'AndroidManifest.xml')))
            print(f'API 36 ARM64 assuming {version} ({BINDING[version]}), Core {core}, Store {store}')
            print('  Expected Core process', process(core))
            for reference in SOURCES:
                gaps = compare(core, version, reference)
                print(' ', reference, 'framework model —', ', '.join(gaps) or 'no modeled mismatch')
        print('Historical metadata only. No APK, runtime, release or install authorization.')
    except (ValueError, KeyError, OSError, INDEX['InvalidSignature']) as exc:
        p.error(str(exc) or 'Signature rejected')


if __name__ == '__main__':
    main()
