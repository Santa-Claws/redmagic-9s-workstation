"""Extract and replay package visibility and storage checks. No Android execution."""
import argparse
from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
identity = runpy.run_path(str(HERE.parent / 'installer-identity/test.py'))
stock = identity['STOCK']
SERVER = 'services/core/java/com/android/server/'
SMS = SERVER + 'StorageManagerService.java'
UTIL = SERVER + 'pm/AppsFilterUtils.java'
BASE = SERVER + 'pm/AppsFilterBase.java'
HOOK = SERVER + 'pm/ext/PlayStoreHooks.java'
MEDIA = 'packages/providers/MediaProvider/src/com/android/providers/media/'
PINS = {
    SMS: 'daa895d645be257f5a2b7ad97a908768eb214d14c669395a789af1c659326553',
    UTIL: '10d1112948a187865ca7b740aead39dc266d52bf70cb64789257d9b3ecf737e1',
    BASE: '0b1b799409681fce4ec874efcaa278e9083896d3096310a23b666c2b7104b036',
}
DONOR = {
    SMS: 'c1478a7f7d65dfca5122b530ed13e0c515166a17fab75dd6311682ed8cd17d3f',
    HOOK: 'd7fa2c23345c34e26b564b637b901e3732ab096b83eb3ab13e372de2236bc65a',
}


def manifest(root, tools, tmp):
    splits, _ = identity['verified_inputs'](root, tools)
    model = identity['M']
    apk = root / model['STORE'] / str(model['VERSION']) / 'base.apk'
    data = apk.read_bytes()
    if sha256(data).hexdigest() != splits['']:
        raise ValueError('Store bytes changed')
    private = tmp / 'base.apk'
    private.write_bytes(data)
    report = subprocess.check_output([tools.resolve() / 'aapt2', 'dump', 'permissions', private],
                                     text=True)
    for name in ['INSTALL_PACKAGES', 'QUERY_ALL_PACKAGES']:
        if "uses-permission: name='android.permission." + name + "'" not in report.splitlines():
            raise ValueError('Store permission drift')
    print('Verified historical Store split set, base requests INSTALL_PACKAGES and QUERY_ALL_PACKAGES')


def extract(root, donor):
    frozen = stock['read'](root, PINS)
    reviewed = stock['read'](donor, DONOR)
    method = stock['method']
    for request in ('REQUEST_INSTALL_PACKAGES', 'REQUEST_DELETE_PACKAGES',
                    'UPDATE_PACKAGES_WITHOUT_USER_ACTION'):
        if 'Manifest.permission.' + request not in reviewed[HOOK]:
            raise ValueError('Unexpected donor permission list')
    if '&& requestsQueryAllPackages(callingPkgSetting.getPkg())) {\n                        return false;' not in frozen[BASE]:
        raise ValueError('Visibility branch changed')

    def media(path, digest):
        raw = (root / MEDIA / path).read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError('Media source drift in ' + path)
        return raw.decode()

    mp = media('MediaProvider.java', 'a3e8736f0e12a66b7e7f557872f78f16ed5141bffb8b4e79e9367ace26c260ca')
    fu = media('util/FileUtils.java', '849b361f7fde8cff4582aaa7d73779b78baefc6ae8525fd413b89770d6f68386')
    signature = 'private int getMountModeInternal('
    parts = [method(frozen[SMS], signature),
             # Only rename the donor method so it can share the same service doubles.
             method(reviewed[SMS], signature).replace('getMountModeInternal(', 'donorMount(', 1),
             method(frozen[UTIL], 'public static boolean requestsQueryAllPackages('),
             method(mp, 'private boolean isCallingIdentityAllowedAccessToDataOrObbPath('),
             method(mp, 'private boolean isCallingIdentityAllowedSpecialPrivatePathAccess('),
             method(mp, 'private boolean isMountModeAllowedPrivatePathAccess('),
             method(fu, 'public static boolean isObbOrChildRelativePath('),
             method(fu, 'public static @Nullable String extractOwnerPackageNameFromRelativePath(')]
    for pattern in ['OWNED', 'OBB_OR_CHILD']:
        start = fu.index('private static final Pattern PATTERN_' + pattern + '_RELATIVE_PATH =')
        parts.append(fu[start:fu.index(';', start) + 1])
    return '\n'.join(parts)


def run(args):
    java = args.frozen.resolve() / 'prebuilts/jdk/jdk21/linux-x86/bin/java'
    source = (HERE / 'Replay.java.in').read_text().replace('// EXTRACT', extract(args.frozen, args.donor))
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        if args.catalog:
            manifest(args.catalog, args.tools, directory)
        else:
            print('Synthetic declarations only')
        path = directory / 'Replay.java'
        path.write_text(source)
        subprocess.run([java, '-XX:ActiveProcessorCount=1', '-XX:+UseSerialGC', '-Xmx96m',
                        '-Djava.io.tmpdir=' + tmp, '-cp', tmp, path], cwd=tmp, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('frozen', type=Path)
    parser.add_argument('donor', type=Path)
    parser.add_argument('--catalog', type=Path)
    parser.add_argument('--tools', type=Path)
    args = parser.parse_args()
    if bool(args.catalog) != bool(args.tools):
        parser.error('Use --catalog and --tools together')
    run(args)
