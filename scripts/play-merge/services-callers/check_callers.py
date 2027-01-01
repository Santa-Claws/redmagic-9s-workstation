"""Host-only Android 16 caller closure. All edits target disposable source copies."""
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

prev = Path(__file__).resolve().parents[1] / 'services-consumers'
if sha256((prev / 'check_consumers.py').read_bytes()).hexdigest() != 'd1b6c72d7598c29832e220c10af02213b9ff1801f6480b76327967b6456b4acf':
    raise ValueError('Re-review consumers harness')
sys.path.insert(0, str(prev))
from check_consumers import base, check, compile_slice, ordered, pinned, put, trial, REV

# Android 16 joint7 path, old and upstream hashes, then reviewed 1-based inclusive line
# replacements in reverse order. An empty old range inserts before the start line.
EDITS = {
    'android/app/Activity.java': (
        '1285a965a84290b9479ea5017bca53bdb90df27509c3b738d23130f1dfac42d9',
        'c5a08b9d2015a32aaa2c83cbe39c4935216ef7626c6c7145cc496c902e62b014',
        [(6089, 6093, 6138, 6139)]),
    'android/app/NotificationManager.java': (
        'faa01647595ba8cd37d7878897c9b064720a26c9d6893ccb18f7085d22bb0e73',
        '042ca2273f40fd723c3a0caba22cfee68483d7536450fab9fe354f869dcf6bc0',
        [(831, 835, 880, 880)]),
    'android/app/compat/gms/GmsModuleHooks.java': (
        'c67de84e09c5be7b29a6fbed40cb99ddbfc34d8bafda395df30f13d113cd2690',
        '6443a5f6cd876ae5b837e1419f2452672089d3a64ad4561d8a371fdc29e1aba5',
        [(115, 115, 110, 110), (111, 111, 106, 106), (107, 107, 102, 102), (61, 65, 60, 60), (31, 30, 30, 30)]),
    'android/content/ContentResolver.java': (
        '9b8911cbe04bc74168fda030df756b2a5940b87aa06918ba4dd1a29ae551afe9',
        '62b005fa68ed28c96eaae0fc99b01682134b6c080157804b5a791be86ba3cd6f',
        [(2798, 2800, 2922, 2922), (2771, 2771, 2891, 2891), (77, 77, 88, 88)]),
    'android/provider/Settings.java': (
        '4cafee7bc8cd4752610e8f6be78b08d0b6ed884f0f00a9d67134c3f8e0fe703a',
        'c7fbf3d2cfe879bf1e2f7c3975439aded161502c68bb07c610008106204102d6',
        [(3746, 3746, 3931, 3931), (3664, 3664, 3849, 3849), (3645, 3645, 3830, 3830), (111, 111, 117, 117)]),
    'com/android/internal/gmscompat/sysservice/GmcPackageManager.java': (
        'c228e286965a153c07ab21386af8b38cd1600628e68029dd4cccd8c6caa97db8',
        '15b29853b4050ebaf82dcc3bd8602e8293f7e4afbbc4d74b1ff9dfa877449f36',
        [(541, 541, 606, 606)]),
}
GATE = 'android/app/compat/gms/GmsCompat.java'
FRAME = 'com/android/internal/gmscompat/'
RETIRED = ('IGca2Gms', 'BinderGca2Gms', 'inPersistentGmsCoreProcess', 'iGms2Gca')


def fetch(cache):
    from urllib.request import HTTPRedirectHandler, build_opener

    class Direct(HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None

    cache.mkdir(mode=0o700, exist_ok=True)
    check(not cache.is_symlink() and not any(cache.iterdir()), 'Need empty cache')
    opener = build_opener(Direct)
    for path, (_, digest, _) in EDITS.items():
        url = f'https://raw.githubusercontent.com/GrapheneOS/platform_frameworks_base/{REV}/core/java/{path}'
        with opener.open(url, timeout=30) as response:
            check(response.geturl() == url and response.status == 200, 'Unexpected response')
            put(cache / Path(path).name, response.read(2000001), digest)


def stage(root, core, cache):
    dst = root / 'callers'
    dst.mkdir()
    for path, (original, donor, edits) in EDITS.items():
        name = Path(path).name
        old = pinned(core / path, original).read_bytes().splitlines(True)
        new = pinned(cache / name, donor).read_bytes().splitlines(True)
        for start, end, left, right in edits:
            old[start-1:end] = new[left-1:right]
        (dst / name).write_bytes(b''.join(old))
    hooks = pinned(root / 'GmsHooks.java', '6c42062f029709592bb11e9a6741d04c58140440d03f0207b1efb2c62b1f9bf3')
    lines = hooks.read_text().splitlines(True)
    # Drop the legacy field and assignment, plus obsolete reverse-callback comments.
    (dst / 'GmsHooks.java').write_text(''.join(line for n, line in enumerate(lines, 1)
                                               if n not in (86, 106, 120, 121, 122, 138, 139)))
    return dst


def classpath(root):
    # Replace complete top-level classes including their stale nested classes.
    classes = {}
    drop = {p[:-5] for p in (*EDITS, GATE)}
    drop.update(FRAME + name for name in ('GmsHooks', *RETIRED[:2]))
    for group in ('joined', 'adapted', '1011/classes'):
        for f in (root / group).rglob('*.class'):
            name = f.relative_to(root / group).as_posix()
            top = name[:-6].split('$')[0]
            if top == FRAME + 'GmsHooks':
                continue
            check(name not in classes, name)
            classes[name] = f.read_bytes()
            drop.add(top)
    with ZipFile(root / 'remaining.jar') as old:
        for name in old.namelist():
            if not name.endswith('.class') or name.startswith('app/grapheneos/gmscompat/'):
                continue
            if name[:-6].split('$')[0] not in drop:
                classes[name] = old.read(name)
    with ZipFile(root / 'clean.jar', 'x') as out:
        for name, data in classes.items():
            check(all(token.encode() not in data for token in RETIRED), name)
            out.writestr(name, data)


def controls(dst, bridge):
    ordered((dst / 'Activity.java').read_text(), 'ACTION_APPLICATION_DETAILS_SETTINGS', '"package".equals',
            'case "com.google.android.tts":', 'if (GmsCompat.isClientOfGmsCore())', 'getApplicationInfo(pkg, 0, getUserId())',
            'throw e.rethrowFromSystemServer();', 'if (!installed)', 'iClientOfGmsCore2Gca().voidCallOrExit(',
            'i.showMissingAppNotification(pkg)', 'execStartActivity(')
    ordered((dst / 'NotificationManager.java').read_text(), 'if (GmsCompat.isEnabled())',
            'if (!GmsCompat.hasPermission(Manifest.permission.POST_NOTIFICATIONS))',
            'GmsCompatApp.voidCall(i -> i.showMissingPostNotifsPermissionNotification(pkg))', 'if (discardNotify(')
    ordered((dst / 'GmsModuleHooks.java').read_text(), 'if (!GmsCompat.isGmsCore())', 'return null;',
            'if (activity != null)', 'BLUETOOTH_CONNECT', 'ACTION_REQUEST_ENABLE', '} else {',
            'GmsCompatApp.voidCall(i -> i.showGmsCoreMissingNearbyDevicesPermissionGeneric())', 'return Boolean.TRUE;')
    ordered((dst / 'Settings.java').read_text(), 'String maybeGetGmsCompatNamespace()', 'Global.CONTENT_URI',
            'Secure.CONTENT_URI', 'return null;', 'if (GmsCompat.isEnabled())', 'ns != null && !mAllFields.contains(name)',
            'return GmcPrivSettingsHooks.putString(', 'return false;', 'if (GmsCompat.isEnabled())',
            '!mAllFields.contains(name) && !name.startsWith("gmscompat")', 'return GmcPrivSettingsHooks.getString(')
    ordered((bridge / 'GmcConfigChangeListener.java').read_text(), 'GmsCompatApp.SELF_PERMISSION,',
            'GmsHooks.getBackgroundHandler(), Context.RECEIVER_EXPORTED', 'i.getConfig()', 'GmsHooks.setConfig(',
            'if (!inMainGmsCoreProcess)', 'return;')
    ordered((bridge / 'GmcPrivSettingsHooks.java').read_text(), 'maybeRegisterObserver(', 'if (!s.startsWith(prefix))',
            'return false;', 'Settings.Global.isKnownKey(key)', 'return false;', 'Settings.Secure.isKnownKey(key)',
            'return false;', 'default:', 'return false;', 'keyObservers.add(observer);', 'return true;',
            'void unregisterObserver(', 'observers.remove(observer);')
    ordered((dst / 'GmcPackageManager.java').read_text(), 'if (forcedCes == null)', 'return;', 'boolean shouldUpdate;',
            'shouldUpdate = GmsHooks.inMainGmsCoreProcess;', 'if (shouldUpdate)', '.setComponentEnabledSettings(')


def compile_callers(root, lab, cache):
    joint = lab / 'companion-lab/joint7'
    core = joint / 'overlay/tree/frameworks/base/core/java'
    dst = stage(root, core, cache)
    controls(dst, root / '1011/core/java' / FRAME)
    gate = pinned(core / GATE, 'deb6a9b13b86d2a845ce15344477503495eb139cba75b4bd9b0082e06a8c5e79')
    binder = pinned(core / FRAME / 'BinderGca2Gms.java', '11e13e3688b16b0580bf8783e50c241b9bd3804751f04c5517f705f844b14527')
    pinned(core / FRAME / 'IGca2Gms.aidl', 'dae05d745ad414bcc3a1d603888e7c888714c3c4773f8249730ad43811370b03')
    classpath(root)
    out = lab.parent / 'sources/lineage-23.2/out/soong/.intermediates'
    frozen = lab / 'frozen/prebuilts'
    jdk = frozen / 'jdk/jdk21/linux-x86/bin'
    libs = [out / 'frameworks/base/framework-minus-apex/android_common/combined/framework.jar',
            pinned(out / 'frameworks/base/framework/android_common/turbine-combined/framework.jar',
                   '85616c4dfa395a52199a7353a2f5f6e7a7111eee5d7643de0cd210ed5845cc28'),
            frozen / 'sdk/36/public/android.jar', joint / 'base',
            pinned(out / 'libcore/core-all/android_common/turbine-combined/core-all.jar',
                   '7b0f07f097415f7503068f4c01d3f8002045b65a05129b5c6ee169fa45092efb')]
    vm = ['-J-XX:-UsePerfData', '-J-XX:ActiveProcessorCount=2', '-J-Xmx420m', '-J-Djava.io.tmpdir=' + str(root)]
    javac = [jdk / 'javac', *vm, '--release', '17', '-proc:none', '-XDstringConcat=inline']

    def run(*args):
        return subprocess.run(args, cwd=root, text=True, capture_output=True, timeout=60)

    def compile_to(target, cp, *files):
        return run(*javac, '-d', target, '-cp', os.pathsep.join(map(str, [*cp, *libs])), *files)

    legacy = compile_to('legacy', ['adapted', 'joined', '1011/classes', 'remaining.jar'], gate, *(core / p for p in EDITS))
    expected = Counter(['showMissingAppNotification', 'putString', 'getString', 'registerObserver', 'unregisterObserver',
                        'setProperties'] + 2 * ['iGms2Gca', 'deviceConfigNamespace'] + 3 * ['callFailed'])
    check(legacy.returncode == 1 and legacy.stderr.count('error:') == 13 and
          Counter(re.findall(r'symbol:\s+method (\w+)\(', legacy.stderr)) == expected, legacy.stderr[:1400])
    ok = compile_to('updated', ['clean.jar'], gate, *sorted(dst.glob('*.java')))
    check(ok.returncode == 0, ok.stderr[:1800])
    for file in (root / 'updated').rglob('*.class'):
        data = file.read_bytes()
        check(all(token.encode() not in data for token in RETIRED), file.name)
    stale = compile_to('stale', ['updated', 'clean.jar'], binder, core / FRAME / 'sysservice/GmcPackageManager.java')
    check(stale.returncode == 1 and 'package IGca2Gms does not exist' in stale.stderr and
          'variable inPersistentGmsCoreProcess' in stale.stderr, stale.stderr[:1200])
    code = run(jdk / 'javap', *vm, '-p', '-c', '-classpath', 'updated', 'android.app.compat.gms.GmsCompat',
               'android.content.ContentResolver', 'com.android.internal.gmscompat.sysservice.GmcPackageManager')
    check(code.returncode == 0, code.stderr[:500])
    ordered(code.stdout, 'void maybeEnable(android.content.Context);', '0: return',
            'boolean isEnabledFor(int, java.lang.String, boolean);', '0: iconst_0', '1: ireturn',
            'boolean canBeEnabledFor(java.lang.String);', '0: iconst_0', '1: ireturn',
            'GmcPrivSettingsHooks.maybeRegisterObserver:', 'ifeq', 'return', 'IContentService.registerContentObserver:',
            'GmcPrivSettingsHooks.unregisterObserver:', 'ContentObserver.releaseContentObserver:',
            'IContentService.unregisterContentObserver:', 'GmsHooks.inMainGmsCoreProcess:', 'GmsCompat.isPlayStore:',
            'IPackageManager.setComponentEnabledSettings:')
    decision_tests(dst, root / '1011/core/java' / FRAME, javac, jdk, run)
    print('13 old call errors reproduced. 8 joined sources compile. Reverse Binder and stale process caller rejected. '
          '9 process decisions and mixed observers passed. Activation remains disabled.')


def decision_tests(dst, bridge, javac, jdk, run):
    # Compile and run only the two pure decision fragments on synthetic roles and names.
    hooks = (dst / 'GmsHooks.java').read_text()
    selector = hooks[hooks.index('public static String mainGmsCoreProcessName'):hooks.index('    public static final String UI_')]
    pm = (dst / 'GmcPackageManager.java').read_text()
    branch = pm[pm.index('boolean shouldUpdate;'):pm.index('if (shouldUpdate)')]
    host = """
class Decisions {
    static class PackageId { static final String GMS_CORE_NAME = "com.google.android.gms"; }
    static class GmsInfo { static final String PACKAGE_PLAY_STORE = "com.android.vending"; }
    static class Application { static String getProcessName() { return process; } }
    static class GmsHooks { static boolean inMainGmsCoreProcess; }
    static class GmsCompat {
        static boolean isGmsCore() { return role == 1; }
        static boolean isPlayStore() { return role == 2; }
    }
    static String process;
    static int role;
    """ + selector + """
    static void test(int r, long version, String name, boolean expected) {
        role = r;
        process = name;
        GmsHooks.inMainGmsCoreProcess = r == 1 && name.equals(mainGmsCoreProcessName(version));
        """ + branch + """
        if (shouldUpdate != expected) throw new AssertionError(name);
    }
    public static void main(String[] args) {
        String core = PackageId.GMS_CORE_NAME;
        String store = GmsInfo.PACKAGE_PLAY_STORE;
        for (int v : new int[]{263330999, 263331000}) {
            test(1, v, core, v == 263331000);
            test(1, v, core + ".persistent", v == 263330999);
            test(1, v, core + ".ui", false);
        }
        test(2, 0, store, true);
        test(2, 0, store + ":other", false);
        test(0, 0, "other", true);
    }
}
"""
    (dst / 'Decisions.java').write_text(host)
    # Both resolver methods and the private map implementation, with synthetic platform types.
    obs = Path(__file__).with_name('Observers.java.in').read_text()
    private = (bridge / 'GmcPrivSettingsHooks.java').read_text()
    obs = obs.replace('/* private observer methods */',
                      private[private.index('public static boolean maybeRegisterObserver('):private.rindex('}')])
    resolver = (dst / 'ContentResolver.java').read_text()
    for marker, signature in [('register', 'ContentObserver observer, @CanBeALL @CanBeCURRENT @UserIdInt int userHandle)'),
                              ('unregister', 'void unregisterContentObserver(@NonNull ContentObserver observer)')]:
        start = resolver.index(signature + ' {') + len(signature) + 2
        obs = obs.replace('/* resolver ' + marker + ' */', resolver[start:resolver.index('\n    }', start)])
    (dst / 'Observers.java').write_text(obs)
    compiled = run(*javac, '-d', 'decisions', dst / 'Decisions.java', dst / 'Observers.java')
    check(compiled.returncode == 0, compiled.stderr[:600])
    for cls in ('Decisions', 'Observers'):
        result = run(jdk / 'java', '-XX:-UsePerfData', '-XX:ActiveProcessorCount=2', '-Xmx40m', '-cp', 'decisions', cls)
        check(result.returncode == 0, result.stderr[:600])


if __name__ == '__main__':
    check(len(sys.argv) == 2 or (len(sys.argv) == 3 and sys.argv[2] == '--fetch'), 'Use LAB [--fetch]')
    lab = Path(sys.argv[1]).resolve(strict=True)
    dest = lab / 'companion-lab/services-callers'
    dest.mkdir(mode=0o700, exist_ok=True)
    check(not dest.is_symlink() and not dest.stat().st_mode & 0o077, 'Need private directory')
    if len(sys.argv) == 3:
        fetch(dest / 'cache')
    else:
        with TemporaryDirectory(dir=dest) as tmp:
            os.environ.clear()
            os.environ.update(PATH='/usr/bin:/bin', LANG='C', HOME=tmp, TMPDIR=tmp,
                              JAVA_HOME=str(lab / 'frozen/prebuilts/jdk/jdk21/linux-x86'))
            root = Path(tmp)
            base.compile_check(root, lab, dest.parent / 'services-compile/cache')
            compile_slice(root, lab)
            trial(root, lab, dest.parent / 'services-consumers/cache')
            compile_callers(root, lab, dest / 'cache')
