"""Host-only Android installer source choice and per-install prompt boundary replay."""
import argparse
from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ordinary = runpy.run_path(str(HERE.parent / 'ordinary-path/test.py'))
base, identity = ordinary['base'], ordinary['identity']
PI = ordinary['PI'] + 'PackageInstallerActivity.java'
REPO = ordinary['REPO']
SETTINGS = 'packages/apps/Settings/src/com/android/settings/applications/'
BRIDGE = 'AppStateInstallAppsBridge.java'
FILTER = 'specialaccess/InstallUnknownAppsAppDetailScreen.kt'
INFO = 'PackageInfos.kt'
SETTINGS_PINS = {
    BRIDGE: '1a7e5e149ff87d3aecad1931de8e692d15850effe117dfb0d0879eb9df651c92',
    FILTER: '55f7d073a2e776f2b217a4c175d9f2660de7fb581bdb9af2e449af3a55b16dcb',
    INFO: '4e30ef4802a41e6d616a18b4b23359a06ca4888d761cc8d08d3499f66b4abaeb',
}


def sources(root, tree, tmp):
    ordinary['sources'](root, tree, tmp)
    pinned = base['read'](root, {
        PI: '93ec6a24d5e098da12909bf24c4a90f8fee91b65de357ba16f8d330f7e1a813d',
        **ordinary['PINS'],
    })
    for name, digest in SETTINGS_PINS.items():
        data = (root / SETTINGS / name).read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError('Review Settings source drift in ' + name)
        pinned[name] = data.decode()

    def lines(name, start, end):
        return '\n'.join(pinned[name].splitlines()[start - 1:end])

    def methods(name, *signatures):
        return '\n'.join(base['method'](pinned[name], signature) for signature in signatures)

    blocks = {
        'Legacy.java': {
            'SETTINGS': methods(BRIDGE, 'public static class InstallAppsState {'),
            'CALLBACK': methods(PI, 'private void handleUnknownSources(',
                                'public void onActivityResult(', 'private String getPackageNameForUid('),
        },
        'Consent.kt': {
            'SETTINGS': lines(INFO, 74, 75) + '\n' +
                        methods(FILTER, 'private fun installUnknownAppsFilter('),
            'ORIGIN': lines(REPO, 187, 195),
            'ATTRIBUTION': lines(REPO, 217, 228),
            'RESOLVE': methods(ordinary['V2'], 'fun getPackageNameForUid('),
            'POLICY': methods(REPO, 'private fun getDevicePolicyRestrictions(',
                              'private fun maybeRemoveInvalidInstallerPackageName('),
            'SOURCE': methods(REPO, 'private fun handleUnknownSources(', 'fun reattemptInstall()'),
        },
    }
    for name, replacements in blocks.items():
        source = (HERE / (name + '.in')).read_text()
        for key, value in replacements.items():
            tag = '/* ' + key + ' */'
            if source.count(tag) != 1:
                raise ValueError(key)
            source = source.replace(tag, value)
        (tmp / name).write_text(source)


def run(args):
    if bool(args.catalog) != bool(args.tools):
        raise ValueError('Use --catalog and --tools together')
    if args.catalog:
        splits, projection = identity['verified_inputs'](args.catalog, args.tools)
        if len(splits) != 7 or projection != {identity['INSTALL']} or identity['M']['VERSION'] != 85312740:
            raise ValueError('Store projection drift')
        print('Historical Store release verified', flush=True)
    else:
        print('Synthetic callers only', flush=True)
    java = args.frozen.resolve() / 'prebuilts/jdk/jdk21/linux-x86/bin'
    kotlin = args.frozen.resolve() / 'external/kotlinc'
    with TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        sources(args.frozen, args.tree, tmp)
        opts = ['-XX:ActiveProcessorCount=1', '-XX:+UseSerialGC', '-Djava.io.tmpdir=' + tmpdir]
        for cmd in (
                [java / 'javac', '-J-Xmx96m', *['-J' + x for x in opts], '-proc:none',
                 '-d', 'classes', 'Oracle.java', 'Legacy.java'],
                [java / 'java', '-Xmx230m', *opts, '-cp', kotlin / 'lib/*',
                 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler', '-kotlin-home', kotlin,
                 '-cp', 'classes', '-d', 'replay', 'Replay.kt', 'Consent.kt'],
                [java / 'java', '-Xmx64m', *opts, '-cp',
                 'classes:replay:' + str(kotlin / 'lib/kotlin-stdlib.jar'), 'fixture.Consent']):
            subprocess.run(cmd, cwd=tmp, env={'LANG': 'C.UTF-8', 'HOME': tmpdir},
                           check=True, timeout=90)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('frozen', 'tree', '--catalog', '--tools'):
        parser.add_argument(key, type=Path)
    run(parser.parse_args())
