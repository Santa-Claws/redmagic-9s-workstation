"""Private source preparation for the 1011 framework replay. Invoked by test.py."""
from hashlib import sha256
import os
from pathlib import Path
import re
import runpy
import shutil
import sys

HERE = Path(__file__).resolve().parent
TREE = '21a56f023ff10bfc3972936049209277b56cf3d0a81fcca807a2905e47f1c32f'


def requirement(condition, label):
    if not condition:
        raise ValueError(label)


def isolate_notification(core):
    # Keep the new capture in the bridge. Emitting it in Activity renumbers
    # stock D8 synthetic method owners even when JVM member checks pass.
    activity = core / 'android/app/Activity.java'
    bridge = core / 'com/android/internal/gmscompat/GmsCompatApp.java'
    call = '''GmsCompatApp.iClientOfGmsCore2Gca().voidCallOrExit(i ->
                                        i.showMissingAppNotification(pkg));'''
    before = '    public static SynchronousServiceBinding<IClientOfGmsCore2Gca> iClientOfGmsCore2Gca() {'
    helper = '''    public static void showMissingAppNotification(String pkg) {
        iClientOfGmsCore2Gca().voidCallOrExit(i -> i.showMissingAppNotification(pkg));
    }

'''
    a, b = activity.read_text(), bridge.read_text()
    requirement(a.count(call) == 1 and b.count(before) == 1, 'notification call')
    activity.write_text(a.replace(call, 'GmsCompatApp.showMissingAppNotification(pkg);'))
    bridge.write_text(b.replace(before, helper + before))


def framework(root, work, orig, overlay):
    tree = root / 'build/tree'
    fw = Path('frameworks/base')
    core = fw / 'core/java'
    original = work / 'joint7/overlay/tree'
    overlay['verify'](original, 312, overlay['BASE'])
    for folder in (core, fw / 'location/java'):
        shutil.copytree(original / folder, tree / folder)

    # The original inserted new calls ahead of existing methods in two interfaces.
    # Reuse the append-only rewrite and regenerate every proxy, stub and nested class.
    overlay['append_transactions'](tree / core, orig)
    g = tree / core / 'com/android/internal/gmscompat'
    for name in ('BinderGca2Gms.java', 'IGca2Gms.aidl'):
        (g / name).unlink()
    src = root / '1011/core/java'
    for aidl in src.rglob('*.aidl'):
        target = tree / core / aidl.relative_to(src)
        changed = aidl.name in ('IClientOfGmsCore2Gca.aidl', 'IGms2Gca.aidl')
        requirement((target.read_bytes() != aidl.read_bytes()) == changed, 'unexpected AIDL delta')
        shutil.copyfile(aidl, target)

    # Do not merge diagnostic classpaths. They include app code and generated R
    # classes, and can hide a reference to a deleted class or resource.
    sources = [x for x in src.rglob('*.java') if x.name != 'GmsHooks.java']
    sources += [root / 'modern/GmcBinderDefs.java', root / 'modern/GmcMediaProjectionService.java',
                root / 'PlayStoreHooks.java', root / 'GmcActivityUtils.java']
    sources += [x for x in (root / 'callers').glob('*.java')
                if x.name not in ('Decisions.java', 'Observers.java')]
    requirement(len(sources) == len({x.name for x in sources}) == 15, 'caller source set')
    for source in sources:
        package = re.search(r'^package ([\w.]+);', source.read_text(), re.M).group(1)
        requirement(package.startswith(('android.', 'com.android.internal.gmscompat')), 'package')
        target = tree / core / package.replace('.', '/') / source.name
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(source, target)

    # Only the guarded NameValueCache adapters and lookups are needed. Do not
    # import unrelated hardening preferences or the protected settings namespace.
    for path in ('android/ext/settings', 'android/ext/SettingsIntents.java', 'android/ext/LogViewerApp.java'):
        target = tree / core / path
        for file in (target.rglob('*.java') if target.is_dir() else [target]):
            file.unlink()
    settings = tree / core / 'android/provider/Settings.java'
    overlay['settings'](orig, settings)
    full = (root / 'callers/Settings.java').read_text()
    method = '''        /** @hide */
        public static boolean isKnownKey(String key) {
            return sNameValueCache.mAllFields.contains(key);
        }
'''
    text = settings.read_text()
    for line in ('                Secure.class);\n', '                    Global.class);\n'):
        requirement(text.count(line) == full.count(line + '\n' + method) == 1, 'lookup changed')
        text = text.replace(line, line + '\n' + method)
    settings.write_text(text)
    isolate_notification(tree / core)
    overlay['verify'](tree, 127, TREE)


def main():
    os.umask(0o077)
    lab = Path(sys.argv[1]).resolve(strict=True)
    root, work = Path.cwd(), lab / 'companion-lab'
    requirement(root.parent == work / 'services-bundle' and not any(root.iterdir())
                and root.stat().st_uid == os.getuid() and not root.stat().st_mode & 0o077,
                'run through test.py')
    callers = HERE.parent / 'services-callers/check_callers.py'
    requirement(sha256(callers.read_bytes()).hexdigest() ==
                'c388b6a27e64d6a8f670d1928f73b871c20bb15536289779529369d84a2ae7c9', 'caller harness')
    prior = runpy.run_path(str(callers))
    prior['base'].compile_check(root, lab, work / 'services-compile/cache')
    prior['compile_slice'](root, lab)
    prior['trial'](root, lab, work / 'services-consumers/cache')
    prior['compile_callers'](root, lab, work / 'services-callers/cache')


if __name__ == '__main__':
    main()
