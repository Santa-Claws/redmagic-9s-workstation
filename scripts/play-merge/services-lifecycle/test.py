"""Offline compile-only lifecycle experiment. No patched files survive the run."""
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

previous = Path(__file__).resolve().parents[1] / 'services-compile'
if sha256((previous / 'check.py').read_bytes()).hexdigest() != 'bd7782516d84a0716dc4a45c10f34d2c64141030d1fb01b7fd6a7b4974d4d34a':
    raise ValueError('Re-review services-compile inputs')
sys.path.insert(0, str(previous))
import check as base
from audit import check, pinned


def integrate(original, upstream):
    # Use only the named declarations and statements from the hash-pinned source.
    def lines(first, last):
        return ''.join(upstream.splitlines(True)[first-1:last])

    def insert(anchor, addition):
        nonlocal original
        check(original.count(anchor) == 1, anchor)
        original = original.replace(anchor, addition + anchor)

    insert('import android.os.IBinder;', lines(45, 46))
    insert('    public static boolean inPersistent', lines(87, 87) + lines(771, 775) + lines(149, 153))
    insert('        if (!packageName.equals(processName)) {', lines(95, 96))
    insert('            inPersistentGmsCoreProcess =', lines(105, 106))
    # Preserve legacy .persistent ABI and assignment for untouched external callers.
    result = original.replace('if (inPersistentGmsCoreProcess)', 'if (inMainGmsCoreProcess)')
    check(sha256(result.encode()).hexdigest() == '6c42062f029709592bb11e9a6741d04c58140440d03f0207b1efb2c62b1f9bf3',
          'Unexpected adaptation')
    return result


def ordered(text, *tokens):
    for token in tokens:
        _, sep, text = text.partition(token)
        check(sep, 'Missing or out of order ' + token)


def structure(hooks):
    ordered(hooks, 'void init(Context', 'new HandlerThread("gmscompat")', 'backgroundThread.start();',
            'if (!packageName.equals(processName))', 'if (GmsCompat.isGmsCore()) {',
            'mainGmsCoreProcessName(ctx.getApplicationInfo().longVersionCode)',
            'inMainGmsCoreProcess = processName.equals(mainProcessName);',
            'synchronized (configUpdateLock)', 'GmsCompatApp.connect(ctx, processName)',
            'if (inMainGmsCoreProcess)', 'GmsFlagOverrides.init(ctx)', 'GmcPackageManager.init(ctx)')
    check(hooks.count('backgroundThread.start();') == 1 and 'backgroundThread.quit' not in hooks
          and 'return backgroundThread.getThreadHandler();' in hooks
          and 'gmsCoreVersion < 26_33_31_000 ?' in hooks, 'Lifecycle drift')


def verify_sources(root, old, core, frozen):
    gate = pinned(core / 'android/app/compat/gms/GmsCompat.java',
                  'deb6a9b13b86d2a845ce15344477503495eb139cba75b4bd9b0082e06a8c5e79').read_text()
    check('GmsHooks.init(' not in gate and '// Disabled host profile.' in gate, 'Entry gate changed')
    handler = pinned(frozen / 'frameworks/base/core/java/android/os/HandlerThread.java',
                     '4ed7cac46eda61edddee85fafffae5490c357b5152e388502844d96f34402227').read_text()
    ordered(handler, 'Looper getLooper()', 'if (!isAlive())', 'while (isAlive() && mLooper == null)',
            'wait();', 'Handler getThreadHandler()', 'mHandler = new Handler(getLooper())')
    src = root / '1011/core/java' / base.FRAME
    upstream = (src / 'GmsHooks.java').read_text()
    structure(upstream)
    ordered(upstream, 'GmsCompatLib.init(ctx, processName)', 'GmsCompatApp.connect(ctx, processName)',
            'Thread.setUncaughtExceptionPreHandler(', 'GmsFlagOverrides.init(ctx)',
            'BackgroundThread.getHandler().post(')
    ordered((src / 'GmsCompatApp.java').read_text(), 'setPermanent();', 'GmsCompatConfig connect(',
            'new Gms2GcaBinding(ctx)', 'GmcPrivSettingsHooks.init(ctx)', 'if (inMainGmsCoreProcess)',
            'GmsHooks.getBackgroundHandler().postDelayed(', 'GmcConfigChangeListener.register(ctx)',
            'processBinder = new Binder()', 'i.connect(ctx.getPackageName(), processName, processBinder)')
    result = integrate(pinned(old / 'GmsHooks.java',
                       '75cf72a41ae2a6ec06dd3b85567b7e8954b65119c47f6e2d543aa4e190feb51d').read_text(), upstream)
    structure(result)
    for before, after in [('backgroundThread.start();', ''), ('< 26_33_', '<= 26_33_'),
                          ('getThreadHandler()', 'getMainThreadHandler()'),
                          ('if (GmsCompat.isGmsCore()) {', 'if (true) {')]:
        try:
            structure(result.replace(before, after, 1))
        except ValueError:
            continue
        raise ValueError('Mutation escaped: ' + before)
    (root / 'GmsHooks.java').write_text(result)


def compile_slice(root, lab):
    joint = lab / 'companion-lab/joint7'
    frozen = lab / 'frozen'
    core = joint / 'overlay/tree/frameworks/base/core/java'
    old = core / base.FRAME
    verify_sources(root, old, core, frozen)
    pinned(joint / 'base/android/annotation/SuppressLint.class',
           '7b295101f7eab24efd47816ff95da3ebd9da9694114dd2c6b7d0df01fe7a3cce')
    jdk = frozen / 'prebuilts/jdk/jdk21/linux-x86/bin'
    soong = lab.parent / 'sources/lineage-23.2/out/soong/.intermediates'
    # These inputs were pinned and used by base.compile_check in this same temporary directory.
    libs = ['binders', '1011/classes', 'remaining.jar', frozen / 'external/kotlinc/lib/kotlin-stdlib.jar',
            soong / 'frameworks/base/framework-minus-apex/android_common/combined/framework.jar',
            soong / ('packages/modules/ConfigInfrastructure/framework/framework-configinfrastructure.impl/'
                     'android_common_apex34/combined/framework-configinfrastructure.jar'),
            frozen / 'prebuilts/sdk/36/public/android.jar', joint / 'base']
    for name in ('core', 'core-ktx'):
        libs.append(soong / 'prebuilts/sdk/current/androidx/m2repository/androidx/core' / name /
                    f'1.19.0-alpha01/androidx.core_{name}/android_common/aar/androidx.core_{name}.jar')
    vm = ['-J-XX:-UsePerfData', '-J-XX:ActiveProcessorCount=2', '-J-Xmx350m', '-J-Djava.io.tmpdir=' + str(root)]
    javac = [jdk / 'javac', *vm, '-proc:none', '--release', '17', '-XDstringConcat=inline']
    src = root / '1011/core/java' / base.FRAME
    app = root / '1011' / base.audit.APP
    sources = [src / name for name in ('GmsCompatApp.java', 'GmcPrivSettingsHooks.java',
               'GmcConfigChangeListener.java', 'util/SynchronousServiceBinding.java')]
    sources += sorted(app.glob('*.java')) + [root / 'java' / base.APP / 'R.java', root / 'GmsHooks.java']

    def run(args, **kwargs):
        return subprocess.run(args, cwd=root, timeout=45, text=True, capture_output=True, **kwargs)

    cp = os.pathsep.join(map(str, libs))
    result = run([*javac, '-cp', cp, '-d', 'joined', *sources])
    check(result.returncode == 0, result.stderr[:1800])
    javap = pinned(jdk / 'javap', '1092ec926f284417f617bf7fb1d9b5d7933d778aac5f99f5293341930e128aaf')
    code = run([javap, *vm, '-p', '-c', '-classpath', 'joined', 'com.android.internal.gmscompat.GmsHooks'],
               check=True).stdout
    ordered(code, 'HandlerThread.getThreadHandler:', 'mainGmsCoreProcessName(long);', 'long 263331000l',
            'lcmp', 'ifge          13', 'String com.google.android.gms.persistent\n',
            '13: ldc', 'String com.google.android.gms\n', 'areturn', 'public static void init(',
            'HandlerThread.start:', 'GmsCompat.isGmsCore:', 'ApplicationInfo.longVersionCode:J',
            'Method mainGmsCoreProcessName:', 'Field inMainGmsCoreProcess:Z', 'monitorenter',
            'GmsCompatApp.connect:', 'Method setConfig:', 'monitorexit', 'Field inMainGmsCoreProcess:Z',
            'GmsFlagOverrides.init:', 'GmcPackageManager.init:')
    print('Joined lifecycle, 1011 bridge and Java app slice compiled. Bytecode order and 4 mutations passed.')

    consumers = [pinned(old / name, pin) for name, pin in (
        ('GmcBinderDefs.java', 'd61c96db185729236dfea92d80a43f379b6b356c85ee03b6ceaef8e2b08b24f7'),
        ('GmcMediaProjectionService.java', 'dcf0b688936f2661fd7c7e4d4d6517771939ef2c2b2f6bbc75399d986466a206'),
        ('PlayStoreHooks.java', 'da9a92289adccc30cddd5896c0cb3975c5e57fd62542744d1345279e38e1c185'))]
    prior = cp.replace('1011/classes', '1009/classes')
    comparison = run([*javac, '-cp', prior, '-d', 'previous', *consumers])
    check(comparison.returncode == 0, comparison.stderr[:1800])
    failure = run([*javac, '-cp', 'joined:' + cp, '-d', 'negative-api', *consumers])
    symbols = re.findall(r'symbol:\s+(?:method|variable) (\S+)', failure.stderr)
    check(failure.returncode == 1 and failure.stderr.count('error:') == 12 and Counter(symbols) == {
        'iGms2Gca()': 5, 'callFailed(RemoteException)': 5, 'SIGNATURE_PROTECTED_PERMISSION': 1,
        'maybeGetBinderDef(String,int,String)': 1}, 'Legacy API drift\n' + failure.stderr[:1800])
    print('3 callers compile on 1009 and fail with 12 errors on 1011. Startup disabled. No Android code executed.')


if __name__ == '__main__':
    lab = Path(sys.argv[1]).resolve(strict=True)
    dest = lab / 'companion-lab/services-lifecycle'
    dest.mkdir(mode=0o700, exist_ok=True)
    check(not dest.is_symlink() and not dest.stat().st_mode & 0o077, 'Need private directory')
    with TemporaryDirectory(dir=dest) as tmp:
        os.environ.clear()
        os.environ.update(PATH='/usr/bin:/bin', LANG='C', HOME=tmp, TMPDIR=tmp,
                          JAVA_HOME=str(lab / 'frozen/prebuilts/jdk/jdk21/linux-x86'))
        base.compile_check(Path(tmp), lab, dest.parent / 'services-compile/cache')
        compile_slice(Path(tmp), lab)
