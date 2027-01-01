"""Mixed-source Android 16 compile diagnostic. Never run or register the output."""
import argparse
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'services-contract'))
import audit

pins = audit.pinned(HERE / 'pins.sha256', '3268d8b6f2987df072fed0691c1bd3e778823c1699356186d0c9bb6e94036701')
PINS = {path: digest for digest, path in map(str.split, pins.read_text().splitlines())}
APP = 'app/grapheneos/gmscompat/'
FRAME = audit.PKG


def fetch(cache):
    from urllib.request import HTTPRedirectHandler, build_opener

    class Direct(HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None

    cache.mkdir(mode=0o700, exist_ok=True)
    audit.check(not cache.is_symlink() and not any(cache.iterdir()), 'Need empty cache')
    opener = build_opener(Direct)
    for path, digest in PINS.items():
        if '/' not in path:
            continue
        app = not path.startswith('core/')
        repo = 'packages_apps_GmsCompat' if app else 'frameworks_base'
        rev = audit.REVISIONS['1011'][app]
        url = f'https://raw.githubusercontent.com/GrapheneOS/platform_{repo}/{rev}/{path}'
        with opener.open(url, timeout=15) as response:
            audit.check(response.status == 200 and response.url == url, 'Unexpected source URL')
            audit.put(cache / Path(path).name, response.read(65537), digest)


def supplemental(root, joint, omit):
    """Exclude every replaced definition, including nested classes, from the old build."""
    classes = joint / 'classes'
    legacy, = joint.glob('companion.*/companion.jar')
    digest = sha256()

    def include(name):
        return name.split('$')[0].removesuffix('.class') not in omit

    dest = root / 'remaining.jar'
    with ZipFile(dest, 'x') as out:
        for p in sorted(classes.rglob('*')):
            audit.check(not p.is_symlink(), 'Unexpected symlink')
            if p.is_file():
                name = p.relative_to(classes).as_posix()
                data = p.read_bytes()
                digest.update((sha256(data).hexdigest() + '  ' + name + '\n').encode())
                if include(name):
                    out.writestr(name, data)
        audit.check(digest.hexdigest() == PINS['classes'], 'Joint class drift')
        with ZipFile(audit.pinned(legacy, PINS[legacy.name])) as jar:
            for name in jar.namelist():
                if (name.endswith('.class') or name.endswith('.kotlin_module')) and include(name):
                    out.writestr(name, jar.read(name))
    return dest


def compile_check(root, lab, cache):
    work = lab / 'companion-lab'
    frozen, joint = lab / 'frozen', work / 'joint7'
    stock = lab.parent / 'sources/lineage-23.2/out'
    base = stock / 'soong/.intermediates'
    sdk = frozen / 'prebuilts/sdk/36/public/android.jar'
    jdk = frozen / 'prebuilts/jdk/jdk21/linux-x86'
    kotlin = frozen / 'external/kotlinc'
    ax = base / 'prebuilts/sdk/current/androidx/m2repository/androidx/core'
    jars = [ax / f'{a}/1.19.0-alpha01/androidx.core_{a}/android_common/aar/androidx.core_{a}.jar'
            for a in ('core', 'core-ktx')]
    framework = base / 'frameworks/base/framework-minus-apex/android_common/combined/framework.jar'
    config = base / ('packages/modules/ConfigInfrastructure/framework/framework-configinfrastructure.impl/'
                     'android_common_apex34/combined/framework-configinfrastructure.jar')
    aapt = stock / 'host/linux-x86/bin/aapt2'
    kotlinc = kotlin / 'bin/kotlinc'
    stdlib = kotlin / 'lib/kotlin-stdlib.jar'
    for p in [*jars, framework, config, aapt, kotlinc, stdlib, kotlin / 'lib/kotlin-compiler.jar',
              kotlin / 'lib/kotlin-preloader.jar']:
        audit.pinned(p, PINS[p.name])
    with redirect_stdout(StringIO()):
        audit.audit(root, work / 'services-input', frozen, stock, joint)
    print('1009 and 1011 service contract checks passed. Regenerated the Android 16 AIDL classes.')
    src = root / '1011'
    for name, digest in PINS.items():
        if '/' in name:
            audit.put(src / name, (cache / Path(name).name).read_bytes(), digest)

    def invoke(args, expected=()):
        result = subprocess.run(args, cwd=root, capture_output=True, text=True, timeout=75)
        if (result.returncode != int(bool(expected)) or
                any(term not in result.stderr for term in expected)):
            raise RuntimeError(f'{args[0]} unexpected result {result.returncode}\n{result.stderr[:2400]}')
        return result.stderr

    # Only the pinned root manifest element is needed to name the AAPT2 symbols.
    header = (src / 'AndroidManifest.xml').read_text().split('\n>\n', 1)[0]
    audit.check('<service' not in header and '<application' not in header, 'Manifest drift')
    (root / 'AndroidManifest.xml').write_text(header + '\n></manifest>\n')
    invoke([aapt, 'compile', '--dir', src / 'res', '-o', 'res.zip'])
    invoke([aapt, 'link', '--merge-only', '--static-lib', '-I', sdk, '--manifest', 'AndroidManifest.xml',
            '--java', 'java', '-o', 'symbols.zip', 'res.zip'])
    app = src / audit.APP
    fw = src / 'core/java' / FRAME
    entries = sorted(app.glob('*Service.java'))
    kt = sorted(app.glob('*.kt'))
    glue = [app / name for name in ('ConfigUpdateReceiver.java', 'GmsCompatConfigParser.java',
                                     'TempServiceBinding.java')] + [root / 'java' / APP / 'R.java']
    bridge = [fw / name for name in ('GmsCompatApp.java', 'GmcPrivSettingsHooks.java',
                                     'GmcConfigChangeListener.java', 'util/SynchronousServiceBinding.java')]
    audit.check(len(entries) == 2 and len(kt) == 4, 'Unexpected sources')
    omit = {APP + p.stem for p in entries + kt + glue} | {APP + 'NotificationsKt',
            FRAME + 'IGms2Gca', FRAME + 'IClientOfGmsCore2Gca'}
    remainder = supplemental(root, joint, omit)
    aidl = src / 'classes'
    libs = [aidl, remainder, *jars, stdlib]
    platform = [*libs, framework, config, sdk]
    cp = lambda paths: os.pathsep.join(map(str, paths))
    vm = ['-J-XX:-UsePerfData', '-J-XX:ActiveProcessorCount=2', '-J-Djava.io.tmpdir=' + str(root)]
    kotlin_cmd = [kotlinc, *vm, '-J-Xmx560m', '-jvm-target', '17', '-no-stdlib', '-no-jdk', '-no-reflect']
    javac = [jdk / 'bin/javac', *vm, '-J-Xmx350m', '-proc:none', '--release', '17', '-XDstringConcat=inline']
    inputs = [*kt, *glue, *bridge[:2]]
    invoke([*kotlin_cmd, '-cp', cp([*libs, sdk]), '-d', 'negative', *inputs],
           ("unresolved reference 'userId'", "unresolved reference 'getCredentialProviderServices'",
            "unresolved reference 'StringParceledListSlice'"))
    print('Expected failure without hidden platform APIs, even with companion and joint classes.')
    invoke([*kotlin_cmd, '-cp', cp(platform), '-d', 'binders', *inputs])
    invoke([*javac, '-cp', cp(['binders', aidl, sdk]), '-d', 'entries', *entries])
    for kind, files in [('binders', kt), ('entries', entries)]:
        for p in files:
            audit.check((root / kind / APP / (p.stem + '.class')).is_file(), 'Missing class')
    print('Both Kotlin Binders emitted with 1011 source symbols. Both Java service entries compiled.')
    opts = [*javac, '-cp', cp(['binders', *platform])]
    invoke([*opts, '-d', 'binding', bridge[-1]])
    print('SynchronousServiceBinding compiled separately against Android 16 platform classes.')
    for label, sources, symbols in [
            ('existing framework', glue, ['CONFIG_UPDATED_BROADCAST', 'CLIENT_PERMISSION']),
            ('1011 bridge', glue + bridge, ['inMainGmsCoreProcess'] * 4 + ['getBackgroundHandler()'] * 5)]:
        errors = invoke([*opts, '-d', 'check' + str(len(symbols)), *sources], ['cannot find symbol'])
        found = re.findall(r'symbol:\s+(?:static|variable|method) (\S+)', errors)
        audit.check(sorted(found) == sorted(symbols) and errors.count('error:') == len(symbols),
                    'Diagnostic drift\n' + errors[:1800])
        print(label, 'blocked:', len(found), 'errors in', ', '.join(sorted(set(found))))
    hooks = (fw / 'GmsHooks.java').read_text()
    audit.check(all(line in hooks for line in (
        'backgroundThread.start();', 'public static Handler getBackgroundHandler()',
        'return backgroundThread.getThreadHandler();',
        'inMainGmsCoreProcess = processName.equals(mainProcessName);')),
        'Unexpected upstream lifecycle')
    print('No complete companion, no runtime or release result.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('lab', type=Path)
    parser.add_argument('--fetch', action='store_true', help='fetch only 15 pinned supplementary sources')
    args = parser.parse_args()
    lab = args.lab.resolve(strict=True)
    dest = lab / 'companion-lab/services-compile'
    dest.mkdir(mode=0o700, exist_ok=True)
    audit.check(not dest.is_symlink() and not dest.stat().st_mode & 0o077, 'Require private workspace')
    if args.fetch:
        fetch(dest / 'cache')
    else:
        with tempfile.TemporaryDirectory(dir=dest) as tmp:
            os.environ.clear()
            os.environ.update(PATH='/usr/bin:/bin', LANG='C', HOME=tmp, TMPDIR=tmp,
                              JAVA_HOME=str(lab / 'frozen/prebuilts/jdk/jdk21/linux-x86'))
            compile_check(Path(tmp), lab, dest / 'cache')
