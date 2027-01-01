"""Offline Android 16 session ownership, source declaration and transfer gate replay."""
import argparse
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
identity = runpy.run_path(str(HERE.parent / 'installer-identity/test.py'))
base = identity['STOCK']
PI = 'packages/PackageInstaller/src/com/android/packageinstaller/'
START = identity['START']
UTIL = PI + 'PackageUtil.java'
V2 = PI + 'v2/model/PackageUtil.kt'
REPO = PI + 'v2/model/InstallRepository.kt'
SESSION = base['SESSION']
PINS = {
    START: identity['PINS'][START],
    UTIL: '5c984dce2d7ae2fba494184e751b250db0ba0a61ff8d3f2d7ae11663576a6d40',
    V2: 'fab0ed2ede7540a68d61dc09e6f47905e5570f52dcb77451156a7d9b56b15c33',
    REPO: '3dc843ffa959671972395b951fee428c5bcc55dbb6c952d65785e4e4b86bedae',
    SESSION: base['STOCK'][SESSION],
}


def sources(frozen, tree, tmp):
    stock = base['read'](frozen, PINS)
    preview = base['read'](tree, {SESSION: base['OVERLAY'][SESSION]})[SESSION]
    method = base['method']

    def extract(key, *signatures):
        return '\n'.join(method(stock[key], sig) for sig in signatures)

    def lines(key, start, end):
        value = '\n'.join(stock[key].splitlines()[start - 1:end])
        if key == SESSION and preview.count(value) != 1:
            raise ValueError('Session guard changed')
        return value

    if not all(key in stock[REPO] for key in (
            '!isCallerSessionOwner(packageInstaller, callingUid, sessionId)',
            '!isInstallPermissionGrantedOrRequested(context, originatingUid, isTrustedSource)')):
        raise ValueError('V2 call sites changed')
    items = {
        'Oracle.java': {
            'LEGACY': extract(START, 'private boolean isUidRequestingPermission(',
                              'private boolean isCallerSessionOwner(') + '\n' +
                      extract(UTIL, 'static int getMaxTargetSdkVersionForUid('),
            'ENTRY': lines(START, 172, 190),
            'DESTINATION': lines(SESSION, 2848, 2858),
            'COMMIT': lines(SESSION, 2587, 2596),
            'TARGET': lines(SESSION, 4674, 4681),
        },
        'Replay.kt': {
            'V2': extract(V2, 'fun getMaxTargetSdkVersionForUid(',
                          'fun isInstallPermissionGrantedOrRequested(',
                          'fun isUidRequestingPermission(', 'fun isCallerSessionOwner('),
        },
    }
    for name, replacements in items.items():
        src = (HERE / (name + '.in')).read_text()
        for tag, block in replacements.items():
            marker = '/* ' + tag + ' */'
            if src.count(marker) != 1:
                raise ValueError(marker)
            src = src.replace(marker, block)
        (tmp / name).write_text(src)


def run(args):
    if bool(args.catalog) != bool(args.tools):
        raise ValueError('Use catalog and tools together')
    if args.catalog:
        splits, projection = identity['verified_inputs'](args.catalog, args.tools)
        if (len(splits) != 7 or projection != {identity['INSTALL']}
                or identity['M']['VERSION'] != 85312740):
            raise ValueError('Review manifest projection')
        print('Verified historical release against the two install declarations', flush=True)
    else:
        print('Using the recorded manifest projection without APK verification', flush=True)
    java = args.frozen.resolve() / 'prebuilts/jdk/jdk21/linux-x86/bin'
    kotlin = args.frozen.resolve() / 'external/kotlinc'
    with TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        sources(args.frozen, args.tree, tmp)
        opts = ['-XX:ActiveProcessorCount=1', '-XX:+UseSerialGC', '-Djava.io.tmpdir=' + tmpdir]
        for cmd in (
                [java / 'javac', '-J-Xmx96m', *['-J' + x for x in opts], '-proc:none',
                 '-d', 'classes', 'Oracle.java'],
                [java / 'java', '-Xmx220m', *opts, '-cp', kotlin / 'lib/*',
                 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler', '-kotlin-home', kotlin,
                 '-cp', 'classes', '-d', 'replay', 'Replay.kt'],
                [java / 'java', '-Xmx64m', *opts, '-cp',
                 'classes:replay:' + str(kotlin / 'lib/kotlin-stdlib.jar'), 'fixture.Replay']):
            subprocess.run(cmd, cwd=tmp, env={'LANG': 'C.UTF-8', 'HOME': tmpdir},
                           check=True, timeout=90)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('frozen', 'tree', '--catalog', '--tools'):
        parser.add_argument(key, type=Path)
    run(parser.parse_args())
