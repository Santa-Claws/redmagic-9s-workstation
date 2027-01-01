"""Offline API 36 tiro English fixture. No Android installation or authorization."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import re
import runpy
import subprocess
import sys

HERE = Path(__file__).resolve().parent
CORE = 'com.google.android.gms'
STORE = 'com.android.vending'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def pin(file, digest):
    require(sha256(file.read_bytes()).hexdigest() == digest, 'Review ' + file.name)


def expected(package, *, companion=1009):
    require(companion in (1009, 1011), 'Unknown companion generation')
    # feature flag, required type, supplied type, parent, ARM64 and ARM32 counts
    rows = {'config.en': (False, '', '', '', 0, 0)}
    if package == CORE:
        rows['base'] = (False, 'base__density', '', '', 39, 10)
        rows['config.xxhdpi'] = (False, '', 'base__density', '', 0, 0)
        for name in ('AdsDynamite CronetDynamite DynamiteLoader DynamiteModulesA '
                     'DynamiteModulesC GoogleCertificates MapsDynamite MeasurementDynamite').split():
            feature = name + '_installtime'
            count = 2 if name == 'CronetDynamite' else 0
            rows[feature] = (True, '', feature + '__module', '', count, count)
        maps = 2 if companion == 1009 else 3
        rows['maps_core_dynamite_ondemand'] = (
            True, '', 'maps_core_dynamite_ondemand__module', '', maps, maps)
    else:
        require(package == STORE, 'Unknown package')
        rows['base'] = (False, 'base__abi', '', '', 0, 0)
        rows['config.arm64_v8a'] = (False, '', 'base__abi', '', 8 if companion == 1009 else 9, 0)
        for name in ('phonesky_data_loader', 'phonesky_webrtc_native_lib'):
            rows[name] = (True, name + '__abi', name + '__module', '', 0, 0)
            rows[name + '.config.arm64_v8a'] = (False, '', name + '__abi', name, 1, 0)
    return rows


def native(path):
    shapes = {'arm64-v8a': (2, 1, 183), 'armeabi-v7a': (1, 1, 40)}
    names = {abi: set() for abi in shapes}
    with ZipFile(path) as z:
        for entry in z.infolist():
            if not entry.filename.startswith('lib/') or not entry.filename.endswith('.so'):
                continue
            _, abi, name = entry.filename.split('/')
            with z.open(entry) as stream:
                h = stream.read(20)
            require(len(h) == 20 and h[:4] == b'\x7fELF' and
                    (h[4], h[5], int.from_bytes(h[18:], 'little')) == shapes.get(abi)
                    and name not in names[abi], 'ELF mismatch')
            names[abi].add(name)
    require(names['armeabi-v7a'] <= names['arm64-v8a'], 'Architecture gap')
    return tuple(map(len, names.values()))


def inspect(aapt, pkg, folder, *, companion=1009):
    rows = {}
    for apk in folder.iterdir():
        def dump(*opts):
            return subprocess.check_output([aapt, 'dump', *opts, apk], text=True, timeout=30)
        tree = dump('xmltree', '--file', 'AndroidManifest.xml')
        tree = re.sub(r'http://schemas.android.com/apk/res/android:(\w+)\(0x[0-9a-f]+\)', r'\1', tree)
        header = tree.split('E: manifest ', 1)[1].split('E: ', 1)[0]
        attrs = {k: v.strip('"') for k, v in re.findall(r'^\s*A: (\w+)=("[^"]*"|true|false)', header, re.M)}
        key = attrs.get('split', 'base')
        require(key not in rows, 'Duplicate split')
        rows[key] = (attrs.get('isFeatureSplit') == 'true', attrs.get('requiredSplitTypes', ''),
                     attrs.get('splitTypes', ''), attrs.get('configForSplit', ''), *native(apk))
        if key == 'base':
            sdk = tree.split('E: uses-sdk ', 1)[1].split('E: ', 1)[0]
            require(re.findall(r'A: targetSdkVersion=([0-9]+)', sdk) == ['37'] and
                    re.findall(r'A: minSdkVersion=([0-9]+)', sdk) == ['35' if pkg == CORE else '34'],
                    'Unexpected base SDK range')
        if key == 'config.en':
            locales = {'en', 'en-rGB'}
            if pkg == STORE:
                locales.update({'en-rAU', 'en-rIN'})
                if companion == 1011:
                    locales.remove('en')
            require(set(dump('configurations').split()) == locales, 'English resources')
        if key == 'config.xxhdpi':
            require(set(dump('configurations').split()) == {
                'hdpi', 'xhdpi', 'xxhdpi', 'night-xxhdpi', 'ldrtl-xxhdpi', 'land-xxhdpi',
                'anydpi', 'nodpi'}, 'Density resources')
    roles = expected(pkg, companion=companion)
    require(rows == roles, 'Unexpected roles: ' + str(set(rows.items()) ^ set(roles.items())))
    return rows


def replay(frozen, tree, plans):
    helpers = HERE.parent / 'installer-request'
    pin(helpers / 'test.py', 'e7abd9a1cb2fd395c71b09d8fe779e564918be966df01f05942651ef80427afb')
    pin(helpers / 'Fixture.java.in', '1cc34296d6052087d8f939f73705be303d5559425389f1a4bff35ca8cb37374f')
    i = runpy.run_path(str(helpers / 'test.py'))
    stock = i['read'](frozen, i['STOCK'])
    s = i['SESSION']
    preview = i['read'](tree, {s: i['OVERLAY'][s]})[s]
    methods = [i['method'](stock[i[key]], sig) for key, sig in (
        ('ENGINE', 'public boolean canRequestPackageInstalls('),
        ('ENGINE', 'public final boolean isInstallDisabledForPackage('),
        ('OPS', 'public int getPackageTrustedToInstallApps('),
        ('SESSION', 'private int computeUserActionRequirement()'))]
    text = (helpers / 'Fixture.java.in').read_text().split('    /* EXTRACT */')[0]
    text = text[:text.index('    record Identity(')] + text[text.index('    // Values stand'):]
    text = text[:text.index('    static final String OLD')] + text[text.index('    static final String REQUEST'):]
    text = text.replace('return 37;', 'return 36;')
    text = text.replace('"com.android.vending"', '"example.ordinary.source"').replace('STORE', 'SOURCE')
    text += '\n'.join(methods) + (HERE / 'Checks.java.in').read_text()
    for marker, lines in [('BASE', stock[s].splitlines()[4690]),
                          ('MISSING', ' '.join(stock[s].splitlines()[4699:4701])),
                          ('LAB', preview.splitlines()[4916])]:
        text = text.replace('@' + marker + '@', lines.strip().removeprefix('if ').removesuffix(' {'))
    java = frozen / 'prebuilts/jdk/jdk21/linux-x86/bin/java'
    args = [pkg + ',' + ','.join('|'.join((key, row[1], row[2])) for key, row in sorted(rows.items()))
            for pkg, rows in plans.items()]
    with TemporaryDirectory() as tmp:
        source = Path(tmp) / 'Fixture.java'
        source.write_text(text)
        subprocess.run([java, '-Xmx96m', '-XX:ActiveProcessorCount=1', '-XX:+UseSerialGC',
                        '-Djava.io.tmpdir=' + tmp, '-cp', tmp, source, *args],
                       env={'LANG': 'C.UTF-8'}, cwd=tmp, check=True, timeout=45)


def verify_tools(frozen, tools):
    boards = frozen / 'device/nubia'
    pin(boards / 'tiro/BoardConfig.mk', 'b17a62486d85d948778eef29bac8a4b7edfc2a9664cf3b788004d30566edf58f')
    pin(boards / 'sm8650-common/BoardConfigCommon.mk', '579d95ecaf9f749a0c2432b7b2994ea164866b5e5e7bc0390b688fd739e5e200')
    pin(tools / 'apksigner', 'b47549e373b895ce6ca620d0c7887e674d9615ffa837a86ac601dcfd04adb0f0')
    pin(tools.parent / 'framework/apksigner.jar', '3eddf6fcaf31c0fcbfab9998cbf75962becd8bc480ea433a0d740a02b20684a7')
    pin(tools / 'aapt2', 'b1780a9109c450912a75cd3b6ff7e8eac9cb02533bd771f0bdc43762c38e9811')
    pin(HERE.parent / 'play-index.py', '27f93f6980dd8e557dc418a2cc27045c0f4984393471865a1b1eb0558698bba1')
    verifier = HERE.parent / 'play-apks.py'
    pin(verifier, 'fcc9d3e862f79f8eff5f79605be1a65ff0ebf2466d47725df7b9a1b1f73870f4')
    return verifier


def main(frozen, tree, catalog, tools):
    verifier = verify_tools(frozen, tools)
    subprocess.run([sys.executable, '-IB', verifier, catalog, tools], check=True)
    plans = {pkg: inspect(tools / 'aapt2', pkg, catalog / pkg / code)
             for pkg, code in [(CORE, '263234035'), (STORE, '85312740')]}
    replay(frozen, tree, plans)
    print('Historical fixture only. No release or install authorization.')


if __name__ == '__main__':
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
