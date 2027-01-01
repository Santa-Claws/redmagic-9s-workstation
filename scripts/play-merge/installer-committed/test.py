"""Build a disposable host-only committed Store observation fixture. No product edits."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
identity = runpy.run_path(str(HERE.parent / 'installer-identity/test.py'))
base = identity['STOCK']
PKG = 'core/java/com/android/internal/pm/parsing/pkg/PackageImpl.java'
PM = 'core/java/android/content/pm/'
INFO, SIGN, DETAILS = (PM + k + '.java' for k in ('PackageInfo', 'Signature', 'SigningDetails'))
MUTATOR = identity['MUTATOR']
PINS = {
    **base['STOCK'],
    MUTATOR: identity['PINS'][MUTATOR],
    PKG: 'a07d839ec6a66a98128ea0331722b6b40d63fe5cb9e5d55779c76c42253dde4a',
    INFO: '6e0c608d55cf7c10ef6359d374c9e77e4452db8f03d4aae3087d330ef2276d8c',
    SIGN: '0949e2f7f41360539f6b4b43987fea4fbd84bab19f53d8849213dfc0fbea658e',
    DETAILS: '71e30f37b25963134b2f49ae6c7565b5a95030ee84ce031fdf3e16864c895374',
}


def veto(method):
    # Only add a veto after every stock condition. The name and expression are host-only.
    key = 'return !isInstallDisabledForPackage(packageName, uid, userId);'
    if method.count(key) != 1:
        raise ValueError('Source decision drift')
    return method.replace(key, key[:-1] + '''
                && (!STORE.equals(packageName) ||
                    (userId == 0 && uid == callingUid && mExternalSourcesPolicy != null
                        && stillCommitted(pkg)));''')


def fixture(frozen, authenticated):
    src = base['read'](frozen, PINS)

    def methods(key, *signatures):
        return '\n'.join(base['method'](src[key], signature) for signature in signatures)

    text = (HERE.parent / 'installer-request/Fixture.java.in').read_bytes()
    if sha256(text).hexdigest() != '1cc34296d6052087d8f939f73705be303d5559425389f1a4bff35ca8cb37374f':
        raise ValueError('Host doubles changed')
    text = text.decode().split('    /* EXTRACT */')[0]
    text = text[:text.index('    record Identity(')] + text[text.index('    // Values stand'):]
    text = text[:text.index('    record AndroidPackage(')] + text[text.index('    final Map<String, AndroidPackage>'):]
    request = methods(base['ENGINE'], 'public boolean canRequestPackageInstalls(')
    items = {
        '/* PACKAGE */': methods(PKG, 'public List<AndroidPackageSplit> getSplits()',
            'public String getBaseApkPath()', 'public String getPackageName()',
            'public int getTargetSdkVersion()', 'public long getLongVersionCode()',
            'public Set<String> getRequestedPermissions()', 'public SigningDetails getSigningDetails()'),
        '/* SIGNATURE */': methods(SIGN, 'public byte[] toByteArray()'),
        '/* DETAILS */': methods(DETAILS, 'public @Nullable Signature[] getSignatures()',
            'public @Nullable Signature[] getPastSigningCertificates()'),
        '/* VERSION */': methods(INFO, 'public static long composeLongVersionCode('),
        '/* MUTATOR */': methods(MUTATOR, 'public static void onPackageStateChanged()',
            'public InitialState initialState(', 'public Result generateResult(',
            'public static class InitialState {', 'public static class Result {'),
        '/* STOCK */': '\n'.join([request.replace('canRequestPackageInstalls(', 'stockRequest('),
            veto(request), methods(base['ENGINE'], 'public final boolean isInstallDisabledForPackage('),
            methods(base['OPS'], 'public int getPackageTrustedToInstallApps('),
            methods(base['SESSION'], 'private int computeUserActionRequirement()')]),
        '/* CERTS */': (HERE / 'Verify.java.in').read_text() if authenticated else
                        'throw new IllegalStateException("No catalog in synthetic mode");',
    }
    text = ('import java.nio.file.*;\nimport java.security.MessageDigest;\n'
            'import java.util.concurrent.atomic.AtomicLong;\n' + text + (HERE / 'Gate.java.in').read_text())
    for tag, value in items.items():
        if text.count(tag) != 1:
            raise ValueError(tag)
        text = text.replace(tag, value)
    return text


def run(frozen, catalog, tools, jar):
    source = fixture(frozen, catalog is not None)
    with TemporaryDirectory() as directory:
        tmp = Path(directory)
        cp = directory
        if catalog is not None:
            jar = jar.resolve()
            if not jar.is_file():
                raise ValueError('Missing trusted apksigner.jar')
            cp = str(jar)
            splits, permissions = identity['verified_inputs'](catalog, tools)
            if permissions != {identity['INSTALL']}:
                raise ValueError('Unexpected Store manifest')
            folder = catalog / identity['M']['STORE'] / str(identity['M']['VERSION'])
            # Name files independently of manifest IDs, like installed code paths.
            lines = []
            for n, (key, digest) in enumerate(sorted(splits.items())):
                name = 'split_' + key + '.apk' if key else 'base.apk'
                path = folder / name
                if path.is_symlink() or not path.is_file():
                    raise ValueError('Invalid source')
                with path.open('rb') as stream:
                    data = stream.read(80 * 1024**2)
                    if stream.read(1) or sha256(data).hexdigest() != digest:
                        raise ValueError('Changed source')
                (tmp / f'content-{n}.apk').write_bytes(data)
                del data
                lines.append(key + '=' + digest)
            (tmp / 'review').write_text('\n'.join(lines) + '\n')
        path = tmp / 'Fixture.java'
        path.write_text(source)
        java = frozen.resolve() / 'prebuilts/jdk/jdk21/linux-x86/bin/java'
        subprocess.run([java, '-Xmx128m', '-XX:ActiveProcessorCount=1', '-XX:+UseSerialGC',
                        '-Djava.io.tmpdir=' + directory, '-cp', cp, path, 'catalog' if catalog else 'synthetic'], cwd=tmp,
                       env={'LANG': 'C.UTF-8'}, check=True, timeout=90)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('frozen', type=Path)
    parser.add_argument('--catalog', type=Path)
    parser.add_argument('--tools', type=Path)
    parser.add_argument('--jar', type=Path)
    args = parser.parse_args()
    if len({bool(args.catalog), bool(args.tools), bool(args.jar)}) != 1:
        parser.error('Supply all three private inputs or none')
    run(args.frozen, args.catalog, args.tools, args.jar)
