"""Replay the stock provider selection and singleton gate before Core startup."""
from hashlib import sha256
import os
from pathlib import Path
import re
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROUTER = 'com.google.android.gms.chimera.container.router.SingletonComponentRouterProvider'


def check(ok):
    if not ok:
        raise ValueError('unexpected source or manifest')


def pin(path, digest):
    check(sha256(path.read_bytes()).hexdigest() == digest)
    return path


def method(source, start):
    index = source.index('    ' + start)
    return source[index:source.index('\n    }', index) + 6]


def java(frozen, overlay, hooks):
    base = frozen / 'frameworks/base'
    server = Path('services/core/java/com/android/server')
    am = server / 'am/ActivityManagerService.java'
    stock = pin(base / am, '9e555d20e0bb3c79f4f654204f53bcc6e70604f06a8028d2eaf260164ac363a6').read_text()
    lab = pin(overlay / 'frameworks/base' / am,
              '952800b2e968f2b9409262ee0b2f9995ea1a7894f74659f0ea6cbbc3a598ae27').read_text()
    single = method(stock, 'boolean isSingleton(')
    preview = method(lab, 'boolean isSingleton(')
    check(single != preview)
    check(preview.replace('                    if (GmsCompat.isEnabledFor(aInfo)) {\n'
                          '                        return false;\n                    }\n\n', '') == single)
    compat = pin(overlay / 'frameworks/base/core/java/android/app/compat/gms/GmsCompat.java',
                 '37a257324d1b8b3c8dc0bf948c3e5af0ff3b9814b0cc2f47333b63c5be0e445f').read_text()
    gates = [method(compat, 'public static boolean isEnabledFor(' + args) for args in
             ('@NonNull ApplicationInfo app)', 'int packageId, String packageName, boolean isPrivileged)')]
    for source in (stock, lab):
        body = method(source, 'private void attachApplicationLocked(')
        check(body.index('mCpHelper.generateApplicationProvidersLocked(app)') <
              body.index('thread.bindApplication('))
    for path, digest in (
        (server / 'am/ContentProviderHelper.java', 'dec65b94d9669541b29b97099fdaaff3cfe59472075ea0ef65c93aa583ad5b2e'),
        (server / 'pm/ComputerEngine.java', 'b6c8a328ed9e40683a92e0641de9961d3080307000ab9475db12cffc843b8147'),
        (server / 'pm/pkg/PackageUserStateUtils.java', '22f91c6efa66fd9624c297c83855bf631884cdfe83b97a612ffb45555018b40d'),
        (server / 'pm/parsing/PackageInfoUtils.java', 'e8deb7e998297b25cbb16b8ddd3c92021187a9e72cd6e24be2a8f8e67ed91f52'),
        (Path('core/java/com/android/internal/pm/pkg/component/ParsedProviderUtils.java'),
         '5f7209a0610e7ca227aa75b93433651db9cd0829e98c27bdc279cce8e678f05b'),
    ):
        pin(base / path, digest)
        extra = overlay / 'frameworks/base' / path
        if extra.exists():
            pin(extra, digest)
    generate = method((base / server / 'am/ContentProviderHelper.java').read_text(),
                      'List<ProviderInfo> generateApplicationProvidersLocked(')
    check(generate.index('queryContentProviders(') < generate.index('boolean singleton = mService.isSingleton(')
          < generate.index('app.userId != UserHandle.USER_SYSTEM'))
    for name in ('ProviderInfo', 'ServiceInfo'):
        check('int FLAG_SINGLE_USER = 0x40000000;' in (base / f'core/java/android/content/pm/{name}.java').read_text())
    check(re.search(r'android:name="android.permission.INTERACT_ACROSS_USERS"\s+'
                    r'android:protectionLevel="signature\|privileged\|development\|role"',
                    (base / 'core/res/AndroidManifest.xml').read_text()))
    state = (base / server / 'pm/pkg/PackageUserStateUtils.java').read_text()
    methods = [single, method((base / server / 'pm/ComputerEngine.java').read_text(), 'private long updateFlags('),
               method(state, 'public static boolean isMatch(@NonNull PackageUserState state, boolean isSystem,\n'
                             '            boolean isPackageEnabled, boolean isComponentEnabled,'),
               method(state, 'public static boolean isAvailable(@NonNull PackageUserState state, long flags)'),
               method(state, 'public static boolean isEnabled(@NonNull PackageUserState state,\n'),
               method(pin(hooks, '98e61bdfe4eacedaa7559e0ef6c38d12a01e789d72947f266720c51c63cbea71').read_text(),
                      'public static String mainGmsCoreProcessName(')]
    pm = pin(base / 'core/java/android/content/pm/PackageManager.java',
             '76a78c84e2e1cfae64a3d6a2d9f44a035e0615aa2c071cb034c007964dcf6d21').read_text()
    template = (HERE / 'Check.java.in').read_text().replace('@METHODS@', '\n'.join(methods))
    template = template.replace('@PREVIEW@', preview).replace('@GATES@', '\n'.join(gates))
    names = set(re.findall(r'PackageManager\.(\w+)', template))
    constants = [line for line in pm.splitlines() if re.match(
        r'    public static final (int|long) (' + '|'.join(sorted(names)) + r')\s*=', line)]
    check(len(constants) == len(names))
    return template.replace('@CONSTANTS@', '\n'.join(constants))


def singleton(trees, expected):
    rows = []
    for key, text in trees.items():
        text = re.sub(r'http://schemas.android.com/apk/res/android:(\w+)\(0x[0-9a-f]+\)', r'\1', text)
        if key == 'base.apk':
            check('A: name="android.permission.INTERACT_ACROSS_USERS"' in text)
        for block in re.split(r'(?m)^ {12}E: ', text):
            if block.startswith('provider '):
                attrs = dict(re.findall(r'(?m)^ {14}A: (\w+)=([^ \n]+)', block))
                if 'singleUser' in attrs or ROUTER in block:
                    rows.append((key, attrs))
    check(rows == [('base.apk', {'name': '"' + ROUTER + '"', 'enabled': 'true', 'exported': 'false',
                                  'process': expected, 'authorities': '"com.google.android.chimera.router.singleton"',
                                  'singleUser': 'true'})])


def main(frozen, stock, catalog, overlay, hooks):
    tools = stock / 'host/linux-x86/bin'
    jdk = frozen / 'prebuilts/jdk/jdk25/linux-x86/bin'
    launcher = pin(jdk / 'java', '48880bfbbd7c37c7f89c27eeef9a6d22a8be37e071accf39fafad0f0cec9d968')
    receivers = run_path(str(pin(HERE.parent / 'sdk-core-flags/receivers.py',
                                 'e717bca3dd90a834039dfc47ffc2696737b13e792fb180c47abeed0c4a308f1b')))
    plan = run_path(str(pin(HERE.parent / 'sdk-split-plan/test.py',
                           'f8a8fc6c9798b47405edace7948b8a913d527a7d25877b67516b370abbbbe459')))
    verify = run_path(str(plan['verify_tools'](frozen, tools)))
    index = verify['index']
    data = index['read'](catalog / 'metadata.1.0.sjson', 4 * 1024**2)
    check(sha256(data).hexdigest() == index['FIRST_SHA256'])
    core = receivers['CORE']
    package = index['verified'](index['read'](catalog / 'build.gradle.kts', 128 * 1024), data, index['FIRST_TIME'])[core]
    with TemporaryDirectory() as tmp:
        os.environ.clear()
        os.environ.update(HOME=tmp, TMPDIR=tmp, PATH=str(jdk) + ':/usr/bin:/bin', LC_ALL='C.UTF-8')
        source = Path(tmp) / 'Check.java'
        source.write_text(java(frozen, overlay, hooks))
        args = []
        for companion, (version, process) in receivers['CASES'].items():
            folder = catalog / core / str(version)
            trees, ids = {}, []

            # Inspect exactly the dumps already validated by the signed cluster audit.
            def observe(*cmd):
                result = verify['output'](*cmd)
                if cmd[1:3] == ('dump', 'xmltree'):
                    trees[cmd[-1].name] = result
                if cmd[1:3] == ('dump', 'resources') and cmd[-1].name == 'base.apk':
                    ids.append('@' + receivers['resources']([(True, result)],
                               'string/common_persistent_process', '"' + process + '"'))
                return result

            receivers['audit'](tools, folder, plan, dict(verify, output=observe), package, companion)
            check(len(ids) == 1 and len(trees) == 12)
            singleton(trees, ids[0])
            receivers['rejected'](singleton, trees, '@0x00000000')
            receivers['rejected'](singleton, dict(trees, other=trees['base.apk']), ids[0])
            args.extend((str(version), process, ROUTER))
        print('PASS four rejected manifest controls', flush=True)
        subprocess.run([launcher, '-Xmx96m', '-XX:ActiveProcessorCount=1', '-XX:+UseSerialGC',
                        '-Djava.io.tmpdir=' + tmp, '-cp', tmp, source, *args], cwd=tmp, timeout=30, check=True, stderr=subprocess.PIPE)


if __name__ == '__main__':
    os.umask(0o077)
    if len(sys.argv) != 6:
        sys.exit('test.py FROZEN STOCK_OUT CATALOG PREVIEW_TREE GmsHooks.java')
    try:
        main(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))
    except Exception:
        sys.exit('Provider audit failed. Check the pinned inputs, overlay and frozen toolchain.')
