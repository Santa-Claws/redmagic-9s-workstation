"""Offline Store receiver, first resume and first RPC policy replay."""
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent


def check(ok):
    if not ok:
        raise ValueError('Unexpected input or call sequence')


def read(path, digest):
    raw = path.read_bytes()
    check(sha256(raw).hexdigest() == digest)
    return raw.decode()


def section(text, start, stop):
    pos = text.index(start)
    return text[pos:text.index(stop, pos)]


def method(text, start):
    return section(text, start, '\n    }') + '\n    }'


def generate(frozen, tree):
    base = frozen / 'frameworks/base'
    preview = tree / 'frameworks/base'
    app = preview / 'core/java/android/app'
    hooks = preview / 'core/java/com/android/internal/gmscompat'
    am = Path('services/core/java/com/android/server/am')
    for name in ('BroadcastController', 'BroadcastSkipPolicy', 'ProcessReceiverRecord'):
        check(not (preview / am / (name + '.java')).exists())
    check(not (preview / 'core/java/android/content/Context.java').exists())
    flags = read(base / 'core/java/android/content/Context.java',
                 '248066782192a7e88e30d6d72c50445b78a41954f41bb3078312992fa20b997f')
    for name, value in [('VISIBLE_TO_INSTANT_APPS', 1), ('EXPORTED', 2), ('NOT_EXPORTED', 4)]:
        check(f'public static final int RECEIVER_{name} = 0x{value};' in flags)
    gate = read(app / 'compat/gms/GmsCompat.java', '37a257324d1b8b3c8dc0bf948c3e5af0ff3b9814b0cc2f47333b63c5be0e445f')
    check('// Disabled host profile.' in method(gate, 'public static void maybeEnable('))
    check('isGmsCompatEnabled =' not in gate)
    bc = read(base / am / 'BroadcastController.java', '0cadffd17ff007554932858bf3935aee635ddefa4b9ef0ddf2956dd80dc6e1ed')
    skip = read(base / am / 'BroadcastSkipPolicy.java', 'cd1eb80720d399e2b960e43ef829b703a060d27bf38c3af4b658ef9502756c30')
    rr = read(base / am / 'ProcessReceiverRecord.java', '4c4c54654c1819515c8e7fcdb912852701cc212701f0c4662feea779f02f9c26')
    ams = read(preview / am / 'ActivityManagerService.java', '952800b2e968f2b9409262ee0b2f9995ea1a7894f74659f0ea6cbbc3a598ae27')
    manager = read(app / 'ActivityManager.java', 'dbb30b5d4c8e1f193076482418318451aaf3c6adbb9f30344f9b5f310750d800')
    context = read(app / 'ContextImpl.java', '217737c33d91f0ab206227a5e8b2803eb0bf058db8ea692418e051b62722edc0')
    apk = read(app / 'LoadedApk.java', '9ba59cc76566bbe8706558172bd4d9e40a21a6c23f40a8155ecb86d5ee3841f9')
    application = read(app / 'Application.java', '254bbb05ae85d65bbb119397c7048dd5af247ff898391275e8e267e2864ef0c5')
    activity = read(app / 'Activity.java', '0ceeef6dce273f8bf734583a01307ca061fe1f3ff199857332d66e9a0b844df3')
    store = read(hooks / 'PlayStoreHooks.java', 'db204f9ed9a24724dc6a5e4728fbc770248f11ceda52037e61068da10927c6a7')
    entry = read(hooks / 'GmsHooks.java', 'ea6ccc291c13ccc4d9bac79bace4d674bf80237d0ad8ba0de1bfff04ec9a4376')
    util = read(hooks / 'util/GmcActivityUtils.java', 'eb4c10e7822765dfe2b4966f85474e217e83a439b54a41f7e2c37412ee58c2ab')
    bind = read(hooks / 'util/SynchronousServiceBinding.java', '1c619d50526bc66da080d37966d59f5df02bd8ad20b173f264e4ccce4b860fe1')
    rpc = read(hooks / 'GmsCompatApp.java', 'c8c45122160e49649e5e3d5d0032350d56e89694113ab002034a1eecc3feb211')
    aidl = read(hooks / 'IGms2Gca.aidl', '53a247117d5b5c2d297b8de0f1c6c314abbcd1b51d876e416d9f52e1c6b2ce74')
    sdk = HERE.parent / 'services-sdk'
    request = read(sdk / 'Request.java', 'fb46e8070cf4ef864ae81506f8ce1c7ae8df3481eb6522264ed66f94db29e122')
    endpoint = read(sdk / 'GmsCompatService.java', 'ace1fd7d61904b09eb1acf0067f4b969a5f9aafcb67cc9afe3a5021e539e20a1')

    check('Request.shape(code, in, out, flags, true);' in endpoint)
    names = re.findall(r'(\w+)\([^)]*\);', aidl.split('interface IGms2Gca {')[1])
    check(names[3] == 'maybeGetPlayStorePendingUserActionIntent' and names[13] == 'getConfig')
    check('getApplication().dispatchActivityResumed(this);' in method(activity, 'private void dispatchActivityResumed()'))
    ctor = method(application, 'public Application()').replace('com.android.internal.gmscompat.util\n                    .', '')
    callbacks = [method(application, mark) for mark in (
        'public void registerActivityLifecycleCallbacks(', 'void dispatchActivityResumed(',
        'void dispatchActivityPaused(', 'private Object[] collectActivityLifecycleCallbacks(')]
    check(entry.index('PlayStoreHooks.init();') < entry.index('GmsCompatApp.connect(ctx, processName)'))
    check('mPackageInfo.getReceiverDispatcher(' in section(context, 'private Intent registerReceiverInternal(',
                                                         'ActivityManager.getService().registerReceiverWithFeature('))
    check('if (!filter.exported && checkComponentPermission(null, r.callingPid,' in skip)
    check('return ActivityManager.checkComponentPermission(permission, uid, deviceId,' in ams)

    pieces = {
        'APPLICATION': '\n'.join([ctor, *callbacks]),
        'ENTRY': section(entry, 'if (GmsCompat.isPlayStore())', 'if (GmsCompat.isGCarrierSettings())'),
        'INIT': method(store, 'public static void init()'),
        'INTERNAL': section(store, 'public static class InternalBroadcastReceiver', 'public static void sendManualBroadcasts'),
        'PENDING': section(store, 'static class PendingUserActionListener', 'static class PackageInstallerStatusForwarder'),
        'UTIL': section(util, 'public static final GmcActivityUtils INSTANCE', '@Override public void onActivityCreated'),
        'CALL': method(rpc, 'public static <R> R call('),
        'SYNC': section(bind, 'public <R> R call(BinderCall', 'public void voidCallOrExit('),
        'SHAPE': section(request, 'private static final int ACCEPT_FDS', 'static void process('),
        'DISPATCH': method(apk, 'public IIntentReceiver getReceiverDispatcher('),
        'CLEAN': method(rr, 'void onCleanupApplicationRecordLocked()'),
        'EXPORT': section(bc, 'final boolean explicitExportStateDefined =', 'ArrayList<StickyBroadcast> allSticky'),
        'PERMISSION': method(manager, 'public static int checkComponentPermission(String permission, int uid, int deviceId,'),
    }
    text = (HERE / 'Harness.java.in').read_text()
    for key, value in pieces.items():
        check(text.count('@' + key + '@') == 1)
        text = text.replace('@' + key + '@', value)
    return text


def main(frozen, tree):
    java = frozen / 'prebuilts/jdk/jdk25/linux-x86/bin/java'
    check(sha256(java.read_bytes()).hexdigest() == '48880bfbbd7c37c7f89c27eeef9a6d22a8be37e071accf39fafad0f0cec9d968')
    with TemporaryDirectory() as tmp:
        src = Path(tmp) / 'com/android/internal/gmscompat/PlayStoreHooks.java'
        src.parent.mkdir(parents=True)
        src.write_text(generate(frozen, tree))
        env = dict(PATH='/usr/bin:/bin', HOME=tmp, TMPDIR=tmp, LC_ALL='C.UTF-8')
        subprocess.run([java, '-Xmx96m', '-XX:ActiveProcessorCount=1', '-XX:+UseSerialGC',
                        '-Djava.io.tmpdir=' + tmp, '-cp', tmp, src], check=True, timeout=30, cwd=tmp, env=env)


if __name__ == '__main__':
    os.umask(0o077)
    if len(sys.argv) != 3:
        sys.exit('test.py FROZEN PREVIEW_TREE')
    try:
        main(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))
    except Exception:
        sys.exit('Store lifecycle audit failed. Check the preview, SDK gate and frozen inputs.')
