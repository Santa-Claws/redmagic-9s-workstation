"""Run the reviewed framework's compiled package model on an isolated host JDK."""
import argparse
from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
prior = runpy.run_path(str(HERE.parent / 'installer-committed/test.py'))
stock = prior['base']
identity = prior['identity']
PM = stock['PM']
INSTALL = PM + 'InstallPackageHelper.java'
ARCHIVE = PM + 'PackageArchiver.java'
STORAGE = 'services/core/java/com/android/server/StorageManagerService.java'
PINS = {
    **stock['STOCK'],
    prior['PKG']: prior['PINS'][prior['PKG']],
    INSTALL: '8864d3426513fa5656599feb11b1cf063eab7c2b82f132395c1966633783c592',
    ARCHIVE: 'f981fd56b6f695d8caeddf050c15fd52b9980c3bd73b9e04c62314d7bb63565c',
    STORAGE: 'daa895d645be257f5a2b7ad97a908768eb214d14c669395a789af1c659326553',
    PM + 'ScanPackageUtils.java': '8cbcb8242cbeaabebde17b6811703a3903e42f238530bc386fefeba0af8840ba',
    'core/res/AndroidManifest.xml': 'b3b23d8a4308d37f472b923d4bc488be6107737ea595c9a683ea81b7279529e5',
    'core/java/com/android/internal/pm/parsing/pkg/ParsedPackage.java':
        'ed817e1a9eb9e419106bdeef7f83f8c14eb0d65fba337765a73a07d7919119c8',
}
JAR = '39e7c9da0e99f48a1dbf9596e431d6747e9530c76cd85d586ed8ffff1b8cf00e'


def fixture(frozen, tree, real):
    src = stock['read'](frozen, PINS)
    hooks, registry = stock['HOOKS'], stock['REGISTRY']
    donor = stock['read'](tree, {k: stock['OVERLAY'][k] for k in (hooks, registry)})
    if ('return PackageParsingHooks.DEFAULT;' not in donor[registry] or
            any('Manifest.permission.REQUEST_' + k + '_PACKAGES' not in donor[hooks]
                for k in ('INSTALL', 'DELETE'))):
        raise ValueError('Parser assumptions changed')

    def lines(key, first, last):
        return '\n'.join(src[key].splitlines()[first - 1:last])

    method = stock['method']
    engine = src[stock['ENGINE']]
    verify = 'throw new UnsupportedOperationException();'
    if real:
        raw = (HERE.parent / 'installer-committed/Verify.java.in').read_bytes()
        if sha256(raw).hexdigest() != '9b25b580bf6cd88c4ea2e9422684dc11426ea3b4b3f3fa3e81496915c6b40b7e':
            raise ValueError('Review verifier')
        # Android SigningDetails also takes the verified signature scheme.
        verify = raw.decode().replace('new Signature[]{current}, new Signature[]{',
                                      'new Signature[]{current}, SigningDetails.SignatureSchemeVersion.SIGNING_BLOCK_V3, new Signature[]{')
    text = (HERE / 'Fixture.java.in').read_text()
    for key, value in {
        'SOURCE': '\n'.join([method(engine, 'public boolean canRequestPackageInstalls('),
                             method(engine, 'public final boolean isInstallDisabledForPackage('),
                             method(src[stock['OPS']], 'public int getPackageTrustedToInstallApps(')]),
        'FINALIZE': lines(INSTALL, 428, 429),
        'ARCHIVE': lines(ARCHIVE, 827, 844),
        'STORAGE': lines(STORAGE, 4573, 4590),
        'OLD': identity['M']['OLD'], 'CURRENT': identity['M']['CURRENT'], 'VERIFY': verify,
    }.items():
        tag = '/* ' + key + ' */'
        if text.count(tag) != 1:
            raise ValueError(key)
        text = text.replace(tag, value)
    return text


def snapshot(root, tools, tmp):
    splits, permissions = identity['verified_inputs'](root, tools)
    if permissions != {identity['INSTALL']} or len(splits) != 7:
        raise ValueError('Review declaration evidence')
    folder = root / identity['M']['STORE'] / str(identity['M']['VERSION'])
    inventory = []
    for n, (key, expected) in enumerate(sorted(splits.items())):
        f = folder / ('split_' + key + '.apk' if key else 'base.apk')
        if f.is_symlink() or not f.is_file():
            raise ValueError('Missing original')
        with f.open('rb') as stream:
            data = stream.read(80 * 1024**2)
            if stream.read(1) or sha256(data).hexdigest() != expected:
                raise ValueError('Catalog changed')
        (tmp / f'artifact{n}.apk').write_bytes(data)
        del data
        inventory.append(key + '=' + expected)
    (tmp / 'inventory').write_text('\n'.join(inventory) + '\n')


def run(args):
    real = args.catalog is not None
    java = args.frozen.resolve() / 'prebuilts/jdk/jdk21/linux-x86/bin'
    source = fixture(args.frozen, args.tree, real)
    with TemporaryDirectory() as directory:
        tmp = Path(directory)
        jar = args.framework.read_bytes()
        if sha256(jar).hexdigest() != JAR:
            raise ValueError('Unreviewed framework jar')
        (tmp / 'framework.jar').write_bytes(jar)
        del jar
        cp = '.:framework.jar'
        if real:
            snapshot(args.catalog, args.tools, tmp)
            cp += ':' + str(args.jar.resolve(strict=True))
        (tmp / 'Fixture.java').write_text(source)
        # Avoid native Android filesystem initialization on the host.
        (tmp / 'StorageManager.java').write_text("""
package android.os.storage;
public class StorageManager {
    public static java.util.UUID convert(String uuid) {
        if (uuid != null) throw new IllegalArgumentException();
        return new java.util.UUID(0,0);
    }
}""")
        (tmp / 'Environment.java').write_text("""
package android.os;
public class Environment {
    public static String getDataDirectoryPath(String uuid) {
        if (uuid != null) throw new IllegalArgumentException();
        return "/fixture";
    }
}""")
        opts = ['-XX:ActiveProcessorCount=1', '-XX:+UseSerialGC', '-Djava.io.tmpdir=' + directory]
        for cmd in ([java / 'javac', '-J-Xmx96m', *['-J' + o for o in opts], '-proc:none', '-cp', cp,
                     '-d', '.', 'StorageManager.java', 'Environment.java', 'Fixture.java'],
                    [java / 'java', '-Xmx192m', *opts, '-cp', cp, 'Fixture', 'catalog' if real else 'control']):
            subprocess.run(cmd, cwd=tmp, env={'LANG': 'C.UTF-8'}, check=True, timeout=90)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('frozen', 'tree', 'framework', '--catalog', '--tools', '--jar'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    if len({bool(args.catalog), bool(args.tools), bool(args.jar)}) != 1:
        parser.error('Supply the catalog, tools and apksigner.jar together')
    run(args)
