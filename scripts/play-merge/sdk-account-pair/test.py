"""Verify the signed Core inputs, compile the exported SDK library and link a host caller."""
from hashlib import sha256
import os
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

gen = run_path(str(Path(__file__).with_name('sources.py')))
ROOT, ACCOUNT, pin, edit = (gen[k] for k in ('ROOT', 'ACCOUNT', 'pin', 'edit'))


def verified_base(frozen, stock, catalog):
    tools = stock / 'host/linux-x86/bin'
    coherence = run_path(str(pin(ROOT / 'sdk-process-coherence/test.py',
                                '99e41ff9cd5701ee6428c612c3b6447608d4e654346e75af3f573dd17fa5cf49')))
    plan = gen['plan']()
    verify = run_path(str(plan['verify_tools'](frozen, tools)))
    audit = run_path(str(pin(ROOT / 'sdk-core-flags/receivers.py',
                             'e717bca3dd90a834039dfc47ffc2696737b13e792fb180c47abeed0c4a308f1b')))
    index = verify['index']
    metadata = pin(catalog / 'metadata.1.0.sjson', index['FIRST_SHA256']).read_bytes()
    packages = index['verified'](index['read'](catalog / 'build.gradle.kts', 128 * 1024),
                                 metadata, index['FIRST_TIME'])
    return coherence['declarations'](catalog, tools, plan, verify, audit, packages[audit['CORE']], 1011)


def fixtures(tmp, base):
    pin(ROOT / 'sdk-identity/test.py', '18128c07302fc031438fcb8d04a4ac7c4dcf820b33fa0fdd40cc69258a033898')
    lib = run_path(str(pin(ACCOUNT / 'test.py',
                           'f27a6eecb541250123356380c9de727fb513fca256cec08b5c0f27c8f77df99f')))
    inputs = list(lib['fixtures'](tmp))
    ai = tmp / 'ApplicationInfo.java'
    ai.write_text(edit(ai.read_text(), 'public String packageName;', '''public String packageName, processName, sourceDir, publicSourceDir;
    public String[] splitNames, splitSourceDirs, splitPublicSourceDirs;
    public int targetSdkVersion = 37;'''))
    pi = tmp / 'PackageInfo.java'
    pi.write_text(edit(pi.read_text(), 'public long version, lastUpdateTime;', '''public long version, firstInstallTime = 1, lastUpdateTime = 2;
    public String[] splitNames;'''))
    test = pin(ACCOUNT / 'Test.java.in',
               '8486186b4692bfc0831b4ac03a5170192bbf94742475b0ba9dadf933673f6d0c').read_text()
    test = edit(test, '263234035L', '264032035L')
    test = edit(test, 's.processName = CORE + ".persistent";', 's.processName = CORE;')
    test = edit(test, 'deny(c -> c.pm.s.processName = CORE);',
                'deny(c -> c.pm.s.processName = CORE + ".persistent");')
    names = sorted(p.stem[6:] for p in base.parent.glob('split_*.apk'))
    if len(names) != 11 or not all(n.replace('.', '').replace('_', '').isalnum() for n in names):
        raise ValueError('unexpected split filenames')
    test = edit(test, 's.applicationInfo = p.applicationInfo;', '''ApplicationInfo a = s.applicationInfo = p.applicationInfo;
        a.flags |= 4;
        a.processName = CORE;
        p.splitNames = new String[]{@NAMES@};
        a.splitNames = p.splitNames.clone();
        move(a, "/synthetic/");'''.replace('@NAMES@', ','.join(f'"{n}"' for n in names)))
    test = edit(test, '    private static Context fresh()', '''    private static void move(ApplicationInfo a, String dir) {
        a.sourceDir = a.publicSourceDir = dir + "base.apk";
        a.splitSourceDirs = java.util.Arrays.stream(a.splitNames)
                .map(n -> dir + "split_" + n + ".apk").toArray(String[]::new);
        a.splitPublicSourceDirs = a.splitSourceDirs.clone();
    }

    private static Context fresh()''')
    start = '        exercise(true, c -> {});'
    test = edit(test, start, start + '''
        exercise(true, c -> c.pm.s.applicationInfo = fresh().pm.p.applicationInfo);
        deny(c -> c.pm.p.version = 263234035L);
        deny(c -> c.pm.p.splitNames[1] = c.pm.p.splitNames[0]);
        deny(c -> c.pm.p.applicationInfo.splitNames = null);
        deny(c -> c.pm.p.applicationInfo.splitPublicSourceDirs[3] += "other");
        deny(c -> c.pm.p.applicationInfo.splitSourceDirs = new String[0]);
        deny(c -> c.pm.p.applicationInfo.publicSourceDir = "/other/base.apk");
        deny(c -> move(c.pm.p.applicationInfo, "/one/../"));
        deny(c -> c.pm.p.applicationInfo.targetSdkVersion--);
        deny(c -> c.pm.p.applicationInfo.flags |= 1 << 21);
        deny(c -> c.pm.p.applicationInfo.flags &= ~4);
        deny(c -> {
            c.pm.s.applicationInfo = fresh().pm.p.applicationInfo;
            move(c.pm.s.applicationInfo, "/different/");
        });
        deny(c -> {
            ApplicationInfo a = c.pm.s.applicationInfo = fresh().pm.p.applicationInfo;
            a.splitSourceDirs[4] = a.splitPublicSourceDirs[4] = a.splitSourceDirs[0];
        });
        deny(c -> c.pm.afterService = () -> move(c.pm.p.applicationInfo, "/new/"));
        deny(c -> c.pm.afterService = () -> c.pm.p.firstInstallTime++);
        deny(c -> c.pm.afterService = () -> c.pm.afterService = () -> c.pm.p.lastUpdateTime++);
        deny(c -> c.pm.afterService = () -> c.pm.afterService = () -> c.pm.p.version--);
''')
    test = edit(test, 'AccountCheck.matchesReviewedSetup(c)', 'example.caller.Caller.available(c)')
    (tmp / 'Test.java').write_text(test)
    return [*inputs, 'Test.java']


def test(tmp, frozen, base):
    sdk = frozen / 'prebuilts/sdk'
    android = pin(sdk / '36/public/android.jar',
                  'd9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a')
    signer = pin(sdk / 'tools/linux/lib/apksigner.jar',
                 '9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9')
    r8 = pin(frozen / 'prebuilts/r8/r8.jar',
             'c0bd33d6754d3402a6c4a197c44e3d39de0f6545a9c689d420f2c577e6cc7511')
    def run(*args):
        subprocess.run(args, cwd=tmp, check=True, timeout=60)
    dest = gen['export'](tmp / 'library')
    java = sorted(dest.glob('*.java'))
    text = ''.join(file.read_text() for file in java)
    if len(java) != 3 or any(s in text for s in ('263234035', '85312740', '.persistent', 'com.android.vending')):
        raise ValueError('unexpected source set')
    javac = ['javac', '-J-Xmx160m', '--release', '17', '-proc:none', '-sourcepath', 'none', '-implicit:none']
    run(*javac, '-d', 'classes', '-cp', android, *java)
    root = tmp / 'classes'
    with ZipFile(tmp / 'account.jar', 'w') as jar:
        for file in sorted(root.rglob('*.class')):
            jar.writestr(ZipInfo(str(file.relative_to(root))), file.read_bytes())
    # Android caller links only the public SDK and finished library, before host fixtures exist.
    (tmp / 'Caller.java').write_text('''package example.caller;
public final class Caller {
    public static boolean available(android.content.Context own) {
        return org.redmagicworkstation.accountcheck.AccountCheck.matchesReviewedSetup(own);
    }
}
''')
    run(*javac, '-d', 'caller', '-cp', f'{android}:account.jar', 'Caller.java')
    tool = ['java', '-Xmx384m', '-cp', r8]
    run(*tool, 'com.android.tools.r8.D8', '--min-api', '36', '--release', '--lib', android,
        '--output', 'out.zip', 'account.jar', 'caller/example/caller/Caller.class')
    run(*tool, 'com.android.tools.r8.tracereferences.TraceReferences', '--check', '--lib', android,
        '--source', 'out.zip')
    cp = f'caller:account.jar:{signer}'
    run(*javac, '-d', 'host', '-cp', cp, *fixtures(tmp, base))
    run('java', '-Xmx160m', '-cp', 'host:' + cp, 'Test', base)
    with ZipFile(tmp / 'out.zip') as z:
        print('PASS SDK 36 advisory, D8 and SDK references', sha256(z.read('classes.dex')).hexdigest())


if __name__ == '__main__':
    if len(sys.argv) != 5:
        sys.exit('test.py FROZEN STOCK_OUT CATALOG PRIVATE_SCRATCH')
    frozen, stock, catalog, scratch = [Path(s).resolve(strict=True) for s in sys.argv[1:]]
    if scratch.stat().st_uid != os.getuid() or scratch.stat().st_mode & 0o777 != 0o700:
        sys.exit('scratch must be private')
    os.umask(0o077)
    with TemporaryDirectory(dir=scratch) as tmp:
        os.environ.clear()
        os.environ.update(HOME=tmp, TMPDIR=tmp, LC_ALL='C.UTF-8',
                          PATH=str(frozen / 'prebuilts/jdk/jdk21/linux-x86/bin') + ':/usr/bin:/bin')
        test(Path(tmp), frozen, verified_base(frozen, stock, catalog))
