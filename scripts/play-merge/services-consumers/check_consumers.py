"""Compile-only adaptation. No Android or companion code runs."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

prev = Path(__file__).resolve().parents[1] / 'services-lifecycle'
if sha256((prev / 'test.py').read_bytes()).hexdigest() != '53248db1984a51f5064b57d24aad1b849b9cf7026d95f6089b2e62232f6c7fea':
    raise ValueError('Re-review lifecycle harness')
sys.path.insert(0, str(prev))
from test import base, compile_slice, ordered
from audit import check, pinned, put

REV = 'aac75494497cf4ab8b52615d167ccb4d847b9e14'
PREFIX = 'core/java/com/android/internal/gmscompat/'
PINS = {
    PREFIX + 'GmcBinderDefs.java': 'a182a5d2c5f45dcddb8064066f509951fc164545a7e3b9cb49acbb8458c1a876',
    PREFIX + 'GmcMediaProjectionService.java': '9bd208caa0bc920e3f72c4b5a63d462b3cbda8f5285817737355d57a3fbb7aa0',
    PREFIX + 'PlayStoreHooks.java': 'adbd5bb985150d11a6aa9eb258450e9484a3a64ca308eb1c1aeff0880319b484',
    PREFIX + 'util/GmcActivityUtils.java': 'd1241da50b1b14e19a032ea3d5351e46756274a4afe2dff74f174f9014774275',
    'core/java/android/content/pm/PackageInstaller.java': 'eb6a7306fe80f8ab5a3a34cac91645b806286a11455187379d0508247efeef71',
}


def fetch(cache):
    from urllib.request import HTTPRedirectHandler, build_opener

    class Direct(HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None

    cache.mkdir(mode=0o700, exist_ok=True)
    check(not cache.is_symlink() and not any(cache.iterdir()), 'Need empty cache')
    opener = build_opener(Direct)
    for path, digest in PINS.items():
        url = f'https://raw.githubusercontent.com/GrapheneOS/platform_frameworks_base/{REV}/{path}'
        with opener.open(url, timeout=25) as response:
            check(response.geturl() == url and response.status == 200, 'Unexpected response')
            put(cache / Path(path).name, response.read(300001), digest)


def signature_gate(xml, source):
    manifest = ET.fromstring(xml)
    ns = '{http://schemas.android.com/apk/res/android}'
    pkg = 'app.grapheneos.gmscompat'
    perm = pkg + '.permission.SELF'
    check(manifest.get('package') == pkg and manifest.get(ns + 'versionCode') == '1011', 'Wrong source package')
    declared = [p.get(ns + 'protectionLevel') for p in manifest.findall('permission') if p.get(ns + 'name') == perm]
    check(declared == ['signature'] and any(p.get(ns + 'name') == perm for p in manifest.findall('uses-permission')),
          'SELF sender permission mismatch')
    check(f'String SELF_PERMISSION = "{perm}";' in source, 'Wrong permission name')


def adapt(root, frame, new):
    # compile_slice pins the joint7 PlayStoreHooks source. Keep the 16 method and both
    # ceilings. Stop before consulting either cached ceiling when refresh is impossible.
    old = (frame / 'PlayStoreHooks.java').read_text()
    modern = (new / 'PlayStoreHooks.java').read_text()
    end = '    // Request user action to uninstall'
    refresh = old.index('                String updateRequestReason')
    store = (old[:refresh] +
             '                throw new IllegalStateException("No authenticated session refresh");\n' +
             old[old.index('        }\n\n        switch (pkg)', refresh):old.index('    public static void onActivityResumed')] +
             modern[modern.index('    static class PendingUserActionListener'):modern.index(end)] + old[old.index(end):])
    register = 'InternalBroadcastReceiver.register(ctx);'
    store = store.replace(register, register + '\n        PendingUserActionListener.register(ctx);')
    put(root / 'PlayStoreHooks.java', store.encode(), '1485071f0ddb62f75ff2a7da7560da3c08d54a5c90f00266efb6d6983f73876f')
    ordered(store, 'PendingUserActionListener.register(ctx);', 'Context.RECEIVER_NOT_EXPORTED',
            'intent.setPackage(appContext.getPackageName());', 'getMostRecentVisibleActivity();',
            'if (activity == null)', 'return;', 'GmsCompatApp.call(', 'if (pendingActionIntent == null)',
            'return;', 'activity.startActivity(', 'Context.RECEIVER_NOT_EXPORTED', 'STATUS_PENDING_USER_ACTION',
            'GmsCompatApp.voidCall(', 'PendingUserActionListener.onNewPendingUserAction(context);',
            'return;', 'pendingIntent.cancel();', 'context.unregisterReceiver(this);')
    # Transplant the one callback only, excluding unrelated background launch and Bluetooth changes.
    activity = pinned(frame / 'util/GmcActivityUtils.java',
                      'f07d8d3bff437973f63953026852fb2d6ecdc07efbf9ddb5bf846ed2f92828fd').read_bytes().splitlines(True)
    activity[98:103] = (new / 'GmcActivityUtils.java').read_bytes().splitlines(True)[99:100]
    put(root / 'GmcActivityUtils.java', b''.join(activity), 'eb4c10e7822765dfe2b4966f85474e217e83a439b54a41f7e2c37412ee58c2ab')


def trial(root, lab, cache):
    new = root / 'modern'
    for path, digest in PINS.items():
        name = Path(path).name
        put(new / name, pinned(cache / name, digest).read_bytes(), digest)
    core = lab / 'companion-lab/joint7/overlay/tree/frameworks/base/core/java'
    frame = core / base.FRAME
    app = root / '1011'
    bridge = app / PREFIX
    xml = pinned(app / 'AndroidManifest.xml', '70fd62122cc7cc143d5763f24530280986382d86d27137ae64aa6b105fa35a27').read_text()
    source = (bridge / 'GmsCompatApp.java').read_text()
    signature_gate(xml, source)
    for args in [(xml.replace('"signature"', '"normal"'), source), (xml, source.replace('.SELF"', '.OTHER"'))]:
        try:
            signature_gate(*args)
        except ValueError:
            continue
        raise ValueError('Mutation passed signature gate')
    ordered((new / 'GmcBinderDefs.java').read_text(), 'GmsCompatApp.SELF_PERMISSION;',
            'ctx.registerReceiver(l, filter, permission, null, Context.RECEIVER_EXPORTED)')
    ordered(source, 'gms2GcaServiceBinding.callOrExit(', 'gms2GcaServiceBinding.voidCallOrExit(')
    ordered((bridge / 'util/SynchronousServiceBinding.java').read_text(), 'finally {', 'rcService.release();',
            ' R callOrExit(', 'catch (RemoteException e)', 'throw exit(e);', ' void voidCallOrExit(',
            'catch (RemoteException e)', 'throw exit(e);', 'finally {', 'rcService.release();',
            'RuntimeException exit(Exception e)', 'Process.killProcess(Process.myPid());', 'for (;;)')
    adapt(root, frame, new)
    installer = pinned(core / 'android/content/pm/PackageInstaller.java',
                       '89539174479c3e76eb8ab4abeb05ce8224d05d72337552e7a2ad1b3831f9079b')
    ordered((new / 'PackageInstaller.java').read_text(), 'int createSession(@NonNull SessionParams params)',
            'return mInstaller.createSession(', 'PlayStoreHooks.wrapCommitStatusReceiver(',
            'public SessionParams(int mode)', 'if (GmsCompat.isPlayStore())', 'setRequireUserAction(USER_ACTION_NOT_REQUIRED)')
    check('adjustSessionParams' not in (new / 'PackageInstaller.java').read_text(), 'New session hook')
    frozen = lab / 'frozen'
    out = lab.parent / 'sources/lineage-23.2/out/soong/.intermediates/frameworks/base'
    flags = 'android.content.pm.flags-aconfig-java'
    flags_jar = pinned(out / flags / 'android_common/javac' / (flags + '.jar'),
                       'a7c729662165a723c371c786a19151266e24f7441c19ca422e9bbcdc2f30a307')
    cp = os.pathsep.join(map(str, ['joined', '1011/classes', 'remaining.jar',
                                  out / 'framework-minus-apex/android_common/combined/framework.jar',
                                  frozen / 'prebuilts/sdk/36/public/android.jar', flags_jar]))
    jdk = frozen / 'prebuilts/jdk/jdk21/linux-x86/bin'
    vm = ['-J-XX:-UsePerfData', '-J-XX:ActiveProcessorCount=2', '-J-Xmx350m', '-J-Djava.io.tmpdir=' + str(root)]
    javac = [jdk / 'javac', *vm, '-proc:none', '--release', '17', '-XDstringConcat=inline', '-cp', cp]
    shared = [installer, new / 'GmcBinderDefs.java', new / 'GmcMediaProjectionService.java']

    def run(*args):
        return subprocess.run(args, cwd=root, text=True, capture_output=True, timeout=45)

    neg = run(*javac, '-d', 'raw', *shared, new / 'PlayStoreHooks.java', frame / 'util/GmcActivityUtils.java')
    check(neg.returncode == 1 and neg.stderr.count('error:') == 5 and all(token in neg.stderr for token in
          ('variable mkdirsFailedHook', 'method reference not expected here', 'method adjustSessionParams(SessionParams)',
           'method iGms2Gca()', 'method callFailed(RemoteException)')), neg.stderr[:1500])
    pos = run(*javac, '-d', 'adapted', *shared, 'PlayStoreHooks.java', 'GmcActivityUtils.java')
    check(pos.returncode == 0, pos.stderr[:1500])

    def bytecode(cls):
        result = run(jdk / 'javap', *vm, '-p', '-c', '-classpath', 'adapted', cls)
        check(result.returncode == 0, result.stderr[:1000])
        return result.stdout

    ordered(bytecode('android.content.pm.PackageInstaller'), 'GmsCompat.isEnabled:', 'GmsCompat.isPlayStore:',
            'PlayStoreHooks.adjustSessionParams:', 'IPackageInstaller.createSession:')
    ordered(bytecode('com.android.internal.gmscompat.PlayStoreHooks'), 'adjustSessionParams(',
            'Objects.requireNonNull:', 'String com.google.android.gms\n', 'String com.android.vending\n',
            '0: 96', '1: 96', 'default: 106', '96: new', 'IllegalStateException',
            'No authenticated session refresh', '105: athrow', '106: aload_1',
            'maxGmsCoreVersion:', 'maxPlayStoreVersion:', '215: return')
    print('5 expected integration errors reproduced. 5 adapted sources compiled. '
          'SELF mutations rejected. Both protected session branches throw. Compile only.')


if __name__ == '__main__':
    check(len(sys.argv) == 2 or (len(sys.argv) == 3 and sys.argv[2] == '--fetch'), 'Use LAB [--fetch]')
    lab = Path(sys.argv[1]).resolve(strict=True)
    dest = lab / 'companion-lab/services-consumers'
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
            trial(root, lab, dest / 'cache')
