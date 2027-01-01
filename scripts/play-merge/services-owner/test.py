"""API 36 compile, authenticated offline APK inputs and synthetic process/PM controls."""
from hashlib import file_digest
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def pinned(path, digest):
    with path.open('rb') as f:
        if file_digest(f, 'sha256').hexdigest() != digest:
            raise ValueError('input drift: ' + path.name)
    return path


def candidates(lab, plan, tools):
    catalog = lab / 'play-catalog'
    audit = run_path(str(plan['verify_tools'](lab / 'frozen', tools)))
    index, require = audit['index'], audit['require']
    metadata = pinned(catalog / 'metadata.1.0.sjson', index['FIRST_SHA256'])
    packages = index['verified']((catalog / 'build.gradle.kts').read_bytes(),
                                 metadata.read_bytes(), index['FIRST_TIME'])
    versions = run_path(str(pinned(ROOT / 'services-identity/prepare.py',
        '7639760bce486e7eeff6980e5d18b17f9f18c16c7d76fd1bffd9b471d860bc0c')))['VERSIONS']
    for name, version in versions.items():
        pkg = packages[name]
        old, history, count = audit['EXPECTED'][name]
        require(index['candidate'](pkg, 1009) == old and index['candidate'](pkg, 1011) == version
                and history[-1] in pkg['signatures'], 'candidate mismatch')
        variant = pkg['variants'][str(version)]
        require(variant['staticDeps'] == ['app.grapheneos.gmscompat >= 1011'], 'wrong dependency')
        folder = catalog / name / str(version)
        parts = sorted(set(plan['expected'](name, companion=1011)) - {'base'})
        files = {'base.apk'} | {'split_' + s + '.apk' for s in parts}
        require(len(files) == count and files == {p.name for p in folder.iterdir()}, 'wrong split set')
        for file in sorted(files):
            i = variant['apks'].index(file)
            audit['inspect'](tools, folder / file, name, variant, history,
                             variant['apkSizes'][i], variant['apkHashes'][i])
        plan['inspect'](tools / 'aapt2', name, folder, companion=1011)
        print(name, version, count, 'verified APKs', flush=True)
        yield from (name, str(version), str(old), folder / 'base.apk', ','.join(parts))


def doubles(tmp):
    # Extend the earlier public-API doubles only in the temporary test directory.
    base = ROOT / 'sdk-identity'
    pinned(base / 'Stubs.java.in', '7df15131ea1cdea24fa191fd5773cecfad43017ee8d5a95fba2de0b187b0e79e')
    fixture = run_path(str(pinned(base / 'test.py',
        '18128c07302fc031438fcb8d04a4ac7c4dcf820b33fa0fdd40cc69258a033898')))
    files = list(fixture['stubs'](tmp))
    additions = {
        'Process': """public static boolean isolated, sandbox, narrow;
            public static String name;
            public static String myProcessName() { return name; }
            public static boolean is64Bit() { return !narrow; }
            public static boolean isIsolated() { return isolated; }
            public static boolean isSdkSandbox() { return sandbox; }""",
        'Context': """public String name, op, path;
            public android.content.pm.ApplicationInfo loaded;
            public String getPackageName() { return name; }
            public String getOpPackageName() { return op; }
            public String getPackageCodePath() { return path; }
            public android.content.pm.ApplicationInfo getApplicationInfo() { return loaded; }""",
        'ApplicationInfo': """public int targetSdkVersion;
            public String processName, sourceDir, publicSourceDir;
            public String[] splitNames, splitSourceDirs, splitPublicSourceDirs;""",
        'PackageInfo': 'public String[] splitNames; public long firstInstallTime, lastUpdateTime;',
        'SigningInfo': 'public boolean hasPastSigningCertificates() { return history != null && history.length > 1; }',
    }
    for name, extra in additions.items():
        file = tmp / (name + '.java')
        file.write_text(file.read_text().rstrip()[:-1] + extra + '}')
    app = tmp / 'Application.java'
    app.write_text('package android.app; public class Application { public static String name; '
                   'public static String getProcessName() { return name; } }')
    build = tmp / 'Build.java'
    build.write_text('package android.os; public class Build { '
                     'public static String[] SUPPORTED_64_BIT_ABIS; '
                     'public static class VERSION { public static int SDK_INT; } }')
    return [*files, app, build]


def main(lab, stock, system, scratch):
    frozen = lab / 'frozen'
    pre = frozen / 'prebuilts'
    sdk = pinned(pre / 'sdk/36/public/android.jar',
                 'd9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a')
    signer = pinned(pre / 'sdk/tools/linux/lib/apksigner.jar',
                    '9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9')
    pinned(system / 'lib/modules', '2ada6a6722c34e8061085d402088b907809575dafa36c73ef2e08ca29e37399a')
    pinned(system / 'lib/jrt-fs.jar', 'a4be90296718af401080e1a2d83d786b144e170d8d8428be70d3ebf0bbe3c7e3')
    plan = run_path(str(pinned(ROOT / 'sdk-split-plan/test.py',
        'f8a8fc6c9798b47405edace7948b8a913d527a7d25877b67516b370abbbbe459')))
    engine = (frozen / 'frameworks/base/services/core/java/com/android/server/pm/ComputerEngine.java')
    plan['require']('return sus.name + ":" + sus.mAppId;' in engine.read_text().split(
        'public String getNameForUid(int uid) {')[1].split('return ps.getPackageName();')[0],
        'Recheck shared UID behavior')
    plan['require'](scratch.stat().st_uid == os.getuid() and not scratch.stat().st_mode & 0o077,
                    'expected private scratch')
    with TemporaryDirectory(dir=scratch) as td:
        tmp = Path(td)
        java = pre / 'jdk/jdk21/linux-x86'
        os.environ.clear()
        os.environ.update(PATH=f'{java}/bin:/usr/bin:/bin', HOME=td, JAVA_HOME=str(java),
                          TMPDIR=td, LANG='C.UTF-8',
                          JAVA_TOOL_OPTIONS=f'-XX:-UsePerfData -XX:ActiveProcessorCount=2 -Djava.io.tmpdir={td}')
        compiler = ['javac', '-J-Xmx192m', '-proc:none', '-sourcepath', '', '-implicit:none', '-d', tmp]
        subprocess.run([*compiler, '-source', '17', '-target', '17', '-XDstringConcat=inline',
                        '--system', system, '-cp', sdk, HERE / 'OwnerCaller.java'], check=True, cwd=td)
        inputs = list(candidates(lab, plan, stock / 'host/linux-x86/bin'))
        target = tmp / 'Controls.java'
        target.write_bytes((HERE / 'Controls.java.in').read_bytes())
        cp = f'{tmp}:{signer}'
        subprocess.run([*compiler, '--release', '17', '-cp', cp, *doubles(tmp), target], check=True, cwd=td)
        subprocess.run(['java', '-Xmx192m', '-cp', cp,
                        'com.android.internal.gmscompat.review.Controls', *inputs], check=True, cwd=td)


if __name__ == '__main__':
    main(*(Path(x).resolve(strict=True) for x in sys.argv[1:]))
