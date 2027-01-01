"""Offline account preflight coherence across the two reviewed Core generations."""
from hashlib import sha256
import os
from pathlib import Path
import re
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
ACCOUNT = ROOT / 'sdk-account-check'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def pin(file, digest):
    require(sha256(file.read_bytes()).hexdigest() == digest, 'review ' + file.name)
    return file


def edit(text, before, after):
    require(text.count(before) == 1, 'source drift')
    return text.replace(before, after)


def declarations(folder, tools, plan, verify, audit, package, edition):
    """Constrain the service to the signed base and one unqualified process/XML definition."""
    core, (version, process) = audit['CORE'], audit['CASES'][edition]
    folder = folder / core / str(version)
    # Reuse the reviewed complete English cluster and its API 36 signing checks.
    audit['audit'](tools, folder, plan, verify, package, edition)

    def dump(*args):
        return verify['output'](tools / 'aapt2', 'dump', *args)

    base = folder / 'base.apk'
    rows = [(apk == base, dump('resources', apk)) for apk in folder.iterdir()]
    ref = audit['resources'](rows, 'string/common_persistent_process', '"' + process + '"')
    meta = audit['resources'](rows, 'xml/auth_authenticator', '(file) res/G21.xml type=XML')
    require(meta == '0x7f19000e', 'review XML id')
    name = core + '.auth.account.authenticator.GoogleAccountAuthenticatorService'
    found = []
    for apk in folder.iterdir():
        xml = dump('xmltree', '--file', 'AndroidManifest.xml', apk)
        short = re.sub(r'http://schemas.android.com/apk/res/android:(\w+)\(0x[0-9a-f]+\)', r'\1', xml)
        for block in re.split(r'(?m)^ {12}E: ', short):
            if not block.startswith('service ') or f'A: name="{name}"' not in block:
                continue
            found.append(apk)
            attrs = re.findall(r'(?m)^ {14}A: (\w+)=([^ \n]+)', block)
            require(attrs == [('name', '"' + name + '"'), ('enabled', 'true'),
                              ('exported', 'false'), ('process', '@' + ref)], 'service declaration')
            auth = 'A: name="android.accounts.AccountAuthenticator"'
            require(block.count(auth) == 2 and re.search(
                r'E: meta-data [^\n]*\n +' + re.escape(auth) + r'[^\n]*\n +A: resource=@' + meta + r'\n',
                block), 'service metadata')
    require(found == [base], 'service count')
    xml = dump('xmltree', '--file', 'res/G21.xml', base)
    require('accountType(0x0101028f)="com.google"' in xml
            and 'customTokens(0x0101033b)=true' in xml, 'authenticator XML')
    return base


def exercise(tmp, sdk, lib, apk, edition, variant):
    android = pin(sdk / '36/public/android.jar',
                  'd9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a')
    signer = pin(sdk / 'tools/linux/lib/apksigner.jar',
                 '9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9')
    src = lib['library']['sources']()
    test = pin(ACCOUNT / 'Test.java.in',
               '8486186b4692bfc0831b4ac03a5170192bbf94742475b0ba9dadf933673f6d0c').read_text()
    legacy = 'CORE + ".persistent"'
    opposite = 'CORE'
    if edition == 1011:
        test = edit(test, '263234035L', '264032035L')
        test = edit(test, 's.processName = ' + legacy, 's.processName = CORE')
        opposite = legacy
        if variant != 'unchanged':
            src['Snapshot.java'] = edit(src['Snapshot.java'], '263234035L', '264032035L')
    candidate = variant == 'paired'
    if candidate:
        app = src['AccountCheck.java']
        if edition == 1011:
            app = edit(app, '(' + legacy + ').equals(s.processName)', 'CORE.equals(s.processName)')
        # Do not compare a service from a different install location to a package snapshot.
        app = edit(app, 'if (!registered(am)', '''String base = first.applicationInfo.sourceDir;
            if (base == null || base.isBlank()) return false;
            if (!registered(am)''')
        app = edit(app, '&& registered(am)', '&& base.equals(last.applicationInfo.sourceDir)\n                    && registered(am)')
        require(app.count('expectedService(pm, uid)') == 2, 'service checks')
        app = app.replace('expectedService(pm, uid)', 'expectedService(pm, uid, base)')
        app = edit(app, 'expectedService(PackageManager pm, int uid)',
                   'expectedService(PackageManager pm, int uid, String base)')
        src['AccountCheck.java'] = edit(app, '&& s.applicationInfo.enabled',
                                       '&& s.applicationInfo.enabled && base.equals(s.applicationInfo.sourceDir)')
    test = edit(test, 's.applicationInfo = p.applicationInfo;', '''p.applicationInfo.sourceDir = "/synthetic/base.apk";
        s.applicationInfo = p.applicationInfo;''')
    test = edit(test, 'deny(c -> c.pm.s.processName = CORE);', f'deny(c -> c.pm.s.processName = {opposite});')
    insert = '        exercise(true, c -> {});'
    if edition == 1011 and not candidate:
        test = test[:test.index(insert)] + '''
        deny(c -> {});
        exercise(''' + str(variant == 'version-only').lower() + ''', c -> c.pm.s.processName = CORE + ".persistent");
    }
}
'''
    else:
        other_version = '264032035L' if edition == 1009 else '263234035L'
        test = edit(test, insert, insert + '''
        deny(c -> c.pm.p.version = OTHER_VERSION);
        deny(c -> c.pm.afterService = () -> {
            c.pm.afterService = () -> c.pm.s.processName = OTHER_PROCESS;
        });
        deny(c -> c.pm.afterService = () -> c.pm.p = otherVersion());
        exercise(OLD, c -> c.pm.s.applicationInfo = moved());
        exercise(OLD, c -> c.pm.afterService = () -> {
            c.pm.p = fresh().pm.p;
            c.pm.p.applicationInfo = c.pm.s.applicationInfo = moved();
        });
        exercise(OLD, c -> c.pm.p.applicationInfo.sourceDir = null);
        exercise(true, c -> c.pm.s.applicationInfo = fresh().pm.p.applicationInfo);
'''.replace('OTHER_VERSION', other_version).replace('OTHER_PROCESS', opposite)
                    .replace('OLD', str(not candidate).lower()))
        test = edit(test, '    private static Context fresh()', '''
    private static PackageInfo otherVersion() {
        PackageInfo p = fresh().pm.p;
        p.version = OTHER_VERSION;
        return p;
    }
    private static ApplicationInfo moved() {
        ApplicationInfo a = fresh().pm.p.applicationInfo;
        a.sourceDir = "/synthetic/new/base.apk";
        return a;
    }
    private static Context fresh()'''.replace('OTHER_VERSION', other_version))

    for name, text in src.items():
        (tmp / name).write_text(text)
    (tmp / 'Test.java').write_text(test)
    fixtures = list(lib['fixtures'](tmp))
    ai = tmp / 'ApplicationInfo.java'
    ai.write_text(edit(ai.read_text(), 'public String packageName;', 'public String packageName, sourceDir;'))
    javac = ['javac', '-J-Xmx160m', '--release', '17', '-proc:none', '-sourcepath', 'none',
             '-implicit:none', '-d', tmp, '-cp']
    cp = f'{tmp}:{signer}'
    print(edition, variant, flush=True)
    for args in ([*javac, android, *src], [*javac, cp, *fixtures, 'Test.java'],
                 ['java', '-Xmx160m', '-cp', cp, 'Test', apk]):
        subprocess.run(args, cwd=tmp, check=True, timeout=45)


if __name__ == '__main__':
    if len(sys.argv) != 5:
        sys.exit('test.py FROZEN STOCK_OUT CATALOG PRIVATE_SCRATCH')
    frozen, stock, catalog, scratch = [Path(s).resolve(strict=True) for s in sys.argv[1:]]
    require(scratch.stat().st_uid == os.getuid() and scratch.stat().st_mode & 0o777 == 0o700,
            'scratch must be private')
    os.umask(0o077)
    tools = stock / 'host/linux-x86/bin'
    plan = run_path(str(pin(ROOT / 'sdk-split-plan/test.py',
                            'f8a8fc6c9798b47405edace7948b8a913d527a7d25877b67516b370abbbbe459')))
    verify = run_path(str(plan['verify_tools'](frozen, tools)))
    audit = run_path(str(pin(ROOT / 'sdk-core-flags/receivers.py',
                             'e717bca3dd90a834039dfc47ffc2696737b13e792fb180c47abeed0c4a308f1b')))
    pin(ACCOUNT / 'AccountCheck.java', '1faf12a515819b6b77018c1e5c1aa9a2b3f2b430d99e8389339831c79e6a96d9')
    pin(ACCOUNT / 'sources.py', '077852368aec53e29c01900f0d3c7ae839db5c24588c7434239b18bd232a1ec0')
    pin(ROOT / 'sdk-identity/test.py', '18128c07302fc031438fcb8d04a4ac7c4dcf820b33fa0fdd40cc69258a033898')
    lib = run_path(str(pin(ACCOUNT / 'test.py',
                           'f27a6eecb541250123356380c9de727fb513fca256cec08b5c0f27c8f77df99f')))
    index = verify['index']
    metadata = pin(catalog / 'metadata.1.0.sjson', index['FIRST_SHA256']).read_bytes()
    packages = index['verified'](index['read'](catalog / 'build.gradle.kts', 128 * 1024),
                                 metadata, index['FIRST_TIME'])
    with TemporaryDirectory(dir=scratch) as base:
        os.environ.clear()
        os.environ.update(HOME=base, TMPDIR=base, LC_ALL='C.UTF-8',
                          PATH=str(frozen / 'prebuilts/jdk/jdk21/linux-x86/bin') + ':/usr/bin:/bin')
        for edition in (1009, 1011):
            apk = declarations(catalog, tools, plan, verify, audit, packages[audit['CORE']], edition)
            for variant in ['unchanged', *(['version-only'] if edition == 1011 else []), 'paired']:
                with TemporaryDirectory(dir=base) as temp:
                    exercise(Path(temp), frozen / 'prebuilts/sdk', lib, apk, edition, variant)
        print('PASS advisory only, no accounts or APK execution')
