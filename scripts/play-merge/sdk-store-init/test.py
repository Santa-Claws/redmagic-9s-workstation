"""Offline signed Store manifest, Android service/provider and installer selection replay."""
from hashlib import sha256
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
import os
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
STORE = 'com.android.vending'


def check(ok):
    if not ok:
        raise ValueError('Unexpected fixture or decision')


def pin(path, digest):
    check(sha256(path.read_bytes()).hexdigest() == digest)
    return path


def source(frozen, overlay, hooks):
    core = HERE.parent / 'sdk-core-init'
    pin(core / 'Check.java.in', 'c68b5c5bab9d23462f14eb937253189101bc78b62ac4454e069c1c476ea693a4')
    code = run_path(str(pin(core / 'test.py', '405b660015403f557fdf2496402c5b68958a6ca4e5a854c50713b8f23caaf93b')))
    prefix = code['java'](frozen, overlay, hooks).split('    void run(String[] args')[0]
    prefix = prefix.replace('String packageName = PackageId.GMS_CORE_NAME;', 'String packageName = "com.android.vending";')
    base = frozen / 'frameworks/base'
    active = pin(base / 'services/core/java/com/android/server/am/ActiveServices.java',
                 '47f1d84a31b4d873e1d7145678774d8d270ba637056cdb35aa993348c69fed5f').read_text()
    pos = active.index('if (mAm.isSingleton(sInfo.processName')
    guard = active[active.rindex('if (userId > 0) {', 0, pos):active.index('userId = 0;', pos)]
    util = pin(base / 'packages/PackageInstaller/src/com/android/packageinstaller/PackageUtil.java',
               '5c984dce2d7ae2fba494184e751b250db0ba0a61ff8d3f2d7ae11663576a6d40').read_text()
    build = pin(base / 'core/java/android/os/Build.java',
                '98993a155dd1ba6c3ba51bbb39d70266ffff1b7ce522b72ee5b4ef2bcde2d599').read_text()
    method = code['method']
    return prefix + (HERE / 'Tail.java.in').read_text().replace('@SERVICE@', guard).replace(
        '@PARSE@', method(build, 'public static @SdkIntFull int parseFullVersion(')).replace(
        '@VERSION@', method(util, 'public static boolean isVersionTwoEnabled(')).replace(
        '@DEBUG@', method(util, 'private static String getDebugStringForPiaV2('))


def installer(frozen, stock):
    system = stock / 'target/product/tiro/system'
    sdk = re.findall(r'^ro\.build\.version\.sdk_full=(.*)$', (system / 'build.prop').read_text(), re.M)
    check(sdk == ['36.1'])
    apk = pin(system / 'priv-app/PackageInstaller/PackageInstaller.apk',
              '463668445f2803e79af889d1ff43116ffe296fdb59042760a6e8dac2df6f1c8e')
    dump = pin(frozen / 'prebuilts/sdk/tools/linux/bin/dexdump',
               'cccd6b7473b8715672879672838a8e4cf1dfa8a0f008f432c7deb5c79cdce19d')
    dex = subprocess.check_output([dump, '-d', apk], timeout=30).decode(errors='replace')

    def body(name):
        return dex.split('] com.android.packageinstaller.' + name + ':')[1].split('      catches')[0]

    selector = body('PackageUtil.isVersionTwoEnabled')
    check(all(token in selector for token in (
        '0035: sget v0, Landroid/os/Build$VERSION;.SDK_INT_FULL:I', '#0036ee80',
        '003a: if-gt v0, v3, 0042', '004c: const/4 v0, #int 1',
        '0052: const-string v3, "Using Pia V2 due to: aconfig flag USE_PIA_V2"', '0065: return v0')))
    check(not re.search(r': \S+ v0[, ]', selector.split('004c: const/4')[1].split('0065: return')[0]))
    check(all(token in body('InstallStart.onCreate') for token in (
        '0005: invoke-static {v1}, Lcom/android/packageinstaller/PackageUtil;.isVersionTwoEnabled:',
        '000a: if-eqz v0, 0043', '0027: const-class v4, Lcom/android/packageinstaller/v2/ui/InstallLaunch;')))
    return sdk[0]


def components(tree, singles):
    check('"android.permission.REQUEST_INSTALL_PACKAGES"' not in tree and '"android.permission.INSTALL_PACKAGES"' in tree)
    header, *blocks = re.split(r'(?m)^ {10}E: ', tree.split('      E: application ', 1)[1])
    check(not re.search(r'A: (process|enabled|directBootAware)=', header))
    check('name="com.google.android.finsky.application.classic.ClassicApplication"' in header)
    check('appComponentFactory="com.google.android.finsky.appcomponentfactory.PhoneskyAppComponentFactory"' in header)
    args, providers, libraries = [], [], set()
    alias = main = 0
    for block in blocks:
        kind = block.split()[0]
        attrs = dict(re.findall(r'(?m)^ {12}A: (\w+)=([^ \n]+)', block))
        name = attrs.get('name', '').strip('"')
        if kind == 'uses-library':
            check(attrs['required'] == 'false')
            libraries.add(name)
        if kind == 'activity-alias' and name == STORE + '.AssetBrowserActivity':
            check(attrs['enabled'] == attrs['exported'] == 'true')
            check(attrs['targetActivity'] == '"com.google.android.finsky.activities.MainActivity"')
            check('"android.intent.action.MAIN"' in block and '"android.intent.category.LAUNCHER"' in block)
            alias += 1
        if kind == 'activity' and name == 'com.google.android.finsky.activities.MainActivity':
            check(attrs['exported'] == 'true' and 'process' not in attrs)
            main += 1
        if 'singleUser' in attrs:
            check(kind == 'service' and attrs['singleUser'] == 'true' and attrs['exported'] == 'false')
            check('systemUserOnly' not in attrs)
        elif kind == 'provider':
            check(not {'enabled', 'directBootAware', 'multiprocess'} & attrs.keys())
            providers.append(attrs.get('process'))
        else:
            continue
        check(name and attrs.get('process') in (None, '":background"'))
        args.extend([kind, name, STORE + (':background' if 'process' in attrs else '')])
    check(alias == main == 1 and libraries == {
        'org.apache.http.legacy', 'vendor.google.libraries.desktop.serviceability',
        'android.ext.adservices', 'androidx.window.extensions', 'androidx.window.sidecar'})
    check(providers.count(None) == 6 and len(providers) == 7 and len(args) == (7 + singles) * 3)
    return args


def clusters(frozen, stock, catalog):
    plan = run_path(str(pin(HERE.parent / 'sdk-split-plan/test.py',
                            'f8a8fc6c9798b47405edace7948b8a913d527a7d25877b67516b370abbbbe459')))
    tools = stock / 'host/linux-x86/bin'
    verify = run_path(str(plan['verify_tools'](frozen, tools)))
    index = verify['index']
    data = index['read'](catalog / 'metadata.1.0.sjson', 4 * 1024**2)
    check(sha256(data).hexdigest() == index['FIRST_SHA256'])
    package = index['verified'](index['read'](catalog / 'build.gradle.kts', 128 * 1024), data, index['FIRST_TIME'])[STORE]
    _, history, count = verify['EXPECTED'][STORE]
    for companion, version, singles in [(1009, 85312740, 10), (1011, 85354840, 11)]:
        check(index['candidate'](package, companion) == version and history[-1] in package['signatures'])
        variant = package['variants'][str(version)]
        folder = catalog / STORE / str(version)
        files = {key: (size, digest) for key, size, digest in zip(
            variant['apks'], variant['apkSizes'], variant['apkHashes'], strict=True)
            if key == 'split_config.en.apk' or not re.fullmatch(r'split_config\.[a-z]{2}\.apk', key)}
        check(len(files) == count == 7 and set(files) == {p.name for p in folder.iterdir()})
        native = set()
        for key, info in files.items():
            native.update(verify['inspect'](tools, folder / key, STORE, variant, history, *info)[1])
        check(native == set(variant['abis']))
        plan['inspect'](tools / 'aapt2', STORE, folder, companion=companion)
        check('base.apk' in files)
        for key in files:
            raw = verify['output'](tools / 'aapt2', 'dump', 'xmltree', '--file', 'AndroidManifest.xml', folder / key)
            tree = re.sub(r'http://schemas.android.com/apk/res/android:(\w+)\(0x[0-9a-f]+\)', r'\1', raw)
            if key == 'base.apk':
                args = components(tree, singles)
                for bad in (tree.replace('singleUser=true', 'singleUser=false'),
                            tree.replace('required=false', 'required=true')):
                    try:
                        components(bad, singles)
                    except ValueError:
                        continue
                    raise AssertionError()
            else:
                check(not re.search(r'E: (provider|service|activity|uses-library)|REQUEST_INSTALL_PACKAGES', tree))
        print(f'PASS {version} signed Store, 7 providers, {singles} private singleton services', flush=True)
        yield from args


def main(frozen, stock, catalog, overlay, hooks):
    launcher = pin(frozen / 'prebuilts/jdk/jdk25/linux-x86/bin/java',
                   '48880bfbbd7c37c7f89c27eeef9a6d22a8be37e071accf39fafad0f0cec9d968')
    with TemporaryDirectory() as tmp:
        os.environ.clear()
        os.environ.update(HOME=tmp, TMPDIR=tmp, PATH=str(launcher.parent) + ':/usr/bin:/bin', LC_ALL='C.UTF-8')
        program = Path(tmp) / 'Check.java'
        program.write_text(source(frozen, overlay, hooks))
        args = [installer(frozen, stock), *clusters(frozen, stock, catalog)]
        subprocess.run([launcher, '-Xmx96m', '-XX:ActiveProcessorCount=1', '-XX:+UseSerialGC',
                        '-Djava.io.tmpdir=' + tmp, '-cp', tmp, program, *args], cwd=tmp, timeout=30, check=True)


if __name__ == '__main__':
    os.umask(0o077)
    if len(sys.argv) != 6:
        sys.exit('test.py FROZEN STOCK_OUT CATALOG PREVIEW_TREE GmsHooks.java')
    try:
        main(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))
    except Exception:
        sys.exit('Store audit failed. Check signed inputs, toolchain, staged sources and installer build.')
