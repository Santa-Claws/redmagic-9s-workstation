"""Compare the original stock policy with a disabled, host-only OBB restriction."""
import argparse
from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
storage = runpy.run_path(str(HERE.parent / 'installer-storage/test.py'))
PL = storage['SERVER'] + 'am/ProcessList.java'
JNI = 'core/jni/com_android_internal_os_Zygote.cpp'
PINS = {
    PL: '93d5210ae9a4b72e1ea4e82ecc48d369de74bab481bed18cf3ba227e2defa699',
    JNI: '9d830cb551fa6dec9254c5874d12f08626bec6e6326b707cbf9c098655c3487f',
}


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Unexpected fixture or source')
    return text.replace(old, new)


def replay(root, donor):
    stock = storage['stock']
    files = stock['read'](root, PINS)
    if ('BindMount(installer_source, "/storage", fail_fn)' not in files[JNI]
            or 'BindMount(user_source, "/storage", fail_fn)' not in files[JNI]):
        raise ValueError('Review native mount selection')
    methods = storage['extract'](root, donor)
    method = stock['method']
    # The first method in the storage extraction is unindented, so extract
    # the independent pinned original before inserting the comparison branch.
    source = stock['read'](root, storage['PINS'])[storage['SMS']]
    original = method(source, 'private int getMountModeInternal(')
    option = once(original, 'getMountModeInternal(', 'restrictedMount(')
    option = once(option, 'if (hasInstall || hasInstallOp) {',
                  'if (hasInstall || (hasInstallOp && !restrictObb(uid, packagesForUid))) {')
    extra = [option, method(files[PL], 'private int[] computeGidsForProcess('),
             method(files[PL], 'private boolean needsStorageDataIsolation(')]
    template = (HERE.parent / 'installer-storage/Replay.java.in').read_bytes()
    if sha256(template).hexdigest() != 'fc5e58e217f222ee67d1ecd1cc1570f079410fb1cd8c6a3f52d09aaa2f972616':
        raise ValueError('Review storage fixture changes')
    value = template.decode()
    # Extend only the synthetic service doubles. Keep the original 144 checks.
    for old, new in [
        ('"test.store"', '"com.android.vending"'),
        ('/data/test.store/', '/data/com.android.vending/'),
        ('/obb/test.store/', '/obb/com.android.vending/'),
        ('getUserId(int uid) { return 0;', 'getUserId(int uid) { return uid / 100000;'),
        ('getAppId(int uid) { return uid;', 'getAppId(int uid) { return uid % 100000;'),
        ('static class Process {', 'static class Process {\n' + PROCESS),
        ('static class UserHandle {', 'static class UserHandle {\n' + USER),
        ('int getCallingUidOrSelf() { return 11345;', 'int getCallingUidOrSelf() { return caller;'),
        ('return APP;', 'return name;'),
        ('new String[]{APP};', 'new String[]{name};'),
        ('return -1;', 'return privileged && perm == INSTALL_PACKAGES ? PERMISSION_GRANTED : -1;'),
        ('return donor ?', 'if (trial) return restrictedMount(uid, pkg);\n        return donor ?'),
        ('new Replay().run();', 'new Replay().run(); new Replay().review();'),
    ]:
        value = once(value, old, new)
    policy = (HERE / 'Restriction.java.in').read_text()
    review = storage['identity']['M']
    for key in ['CURRENT', 'VERSION', 'FILE_SET']:
        policy = once(policy, '@' + key + '@', str(review[key]))
    return once(value, '// EXTRACT', '\n'.join([methods, *extra, policy]))


PROCESS = """
        static final int SDCARD_RW_GID=30, EXT_DATA_RW_GID=31, EXT_OBB_RW_GID=32,
            MEDIA_RW_GID=33, EXTERNAL_STORAGE_GID=34;
"""
USER = """
        static final int ERR_GID = -1;
        static int getCacheAppGid(int app) { return 25; }
        static int getSharedAppGid(int app) { return 26; }
        static int getUserGid(int user) { return 27; }
        static int getUid(int user, int app) { return 100000 * user + app; }
        static boolean isApp(int uid) { return uid % 100000 >= 10000 && uid % 100000 <= 19999; }
"""


def run(args):
    java = args.frozen.resolve() / 'prebuilts/jdk/jdk21/linux-x86/bin/java'
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / 'Replay.java'
        if args.catalog:
            storage['manifest'](args.catalog, args.tools, path.parent)
        path.write_text(replay(args.frozen, args.donor))
        subprocess.run([java, '-XX:ActiveProcessorCount=1', '-XX:+UseSerialGC',
                        '-Xmx96m', '-Djava.io.tmpdir=' + tmp, '-cp', tmp, path],
                       check=True, cwd=tmp)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('frozen', type=Path)
    p.add_argument('donor', type=Path)
    p.add_argument('--catalog', type=Path)
    p.add_argument('--tools', type=Path)
    args = p.parse_args()
    if bool(args.catalog) != bool(args.tools):
        p.error('Use --catalog and --tools together')
    run(args)
