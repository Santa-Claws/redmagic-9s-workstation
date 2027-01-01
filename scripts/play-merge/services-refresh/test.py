# SPDX-License-Identifier: Apache-2.0
"""Offline, fail-closed session diagnostic. Requires the private reviewed host input caches."""
from hashlib import sha256
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
consumers = HERE.parent / 'services-consumers/check_consumers.py'
if sha256(consumers.read_bytes()).hexdigest() != 'd1b6c72d7598c29832e220c10af02213b9ff1801f6480b76327967b6456b4acf':
    raise ValueError('Re-review consumer harness')
h = runpy.run_path(str(consumers))
check, pinned = h['check'], h['pinned']
APK = '4a6d49e99c7b72b4d780780da40aec87a992fcba810b1aa30cb1ab64b61e5ee4'
PLAN = 'e1ca5cafea8d4f8e6b3274ff8c2d87a6afe4cffa3f41bd27f51f668c1ba75801'


def verify_inputs(root, lab):
    script = pinned(HERE.parent / 'catalog-generation/test.py',
                    '5f4485a1fbde5f8a472d7ad64f34250d59ae621266ca79de6df692e0119719b7')
    c = lab / 'companion-lab'
    receipt = subprocess.run([sys.executable, '-IB', script, lab / 'frozen',
                              (lab.parent / 'sources/lineage-23.2/out').resolve(strict=True),
                              c / 'joint7/overlay/tree', lab / 'play-catalog', c / 'new-config',
                              c / 'services-input', root], timeout=200, check=True,
                             stdout=subprocess.PIPE, text=True).stdout.splitlines()
    check('Historical plan ' + PLAN in receipt and
          '20 negative checks passed. Both intact preflights BLOCKED.' in receipt, 'Unexpected generation')
    print('Verified historical generation. Delivery BLOCKED.', flush=True)


def replay(root, lab):
    source = pinned(root / 'PlayStoreHooks.java',
                    '1485071f0ddb62f75ff2a7da7560da3c08d54a5c90f00266efb6d6983f73876f').read_text()
    start = source.index('        String pkg = requireNonNull(params.appPackageName);')
    stop = source.index('                throw new IllegalStateException("No authenticated session refresh");', start)
    end = source.index('    // PackageInstaller.Session#commit', stop)
    out = root / 'review'
    out.mkdir()
    (out / 'PlayStoreHooks.java').write_text(source[:start] + '''        adjustSessionParams(params, null);
    }

    // Host-only overload. No Android authority supplies an event.
    static void adjustSessionParams(PackageInstaller.SessionParams params, SessionReview.Result event) {
''' + source[start:stop] + '''                throw SessionReview.deny(pkg, event);
        }
    }

''' + source[end:])

    parser = pinned(root / '1011/src/app/grapheneos/gmscompat/GmsCompatConfigParser.java',
                    '58868d40adfd705913327e82c4be42f129793db5a56b16dee4e6583daf6742f3')
    select = ''.join(parser.read_text().splitlines(True)[297:301])
    with ZipFile(pinned(lab / 'companion-lab/new-config/base.apk', APK)) as archive:
        data = archive.read('gmscompat_config')
    check(sha256(data).hexdigest() == '696e2af0cfd9ecdbd38266e4e06d182014b1b33b51f1197c8737a9cd1278d2fd',
          'Wrong config payload')
    section = data.decode().split('[[versionMap]]\n')[1].split('[[', 1)[0]
    rows = [s for line in section.splitlines() if (s := line.split('#')[0].strip())]
    check(rows == ['[1000]', '242199999 84459999', '[1008]', '245099999 84459999'], 'Row drift')
    literals = ', '.join(f'"{rows[i][1:-1]} {rows[i + 1]}"' for i in (0, 2))
    code = (HERE / 'Replay.java.in').read_text()
    (out / 'Replay.java').write_text(code.replace('@SELECT@', select).replace('@ROWS@', literals)
                                     .replace('@DIGEST@', APK))

    jdk = lab / 'frozen/prebuilts/jdk/jdk21/linux-x86/bin'
    framework = (lab.parent / 'sources/lineage-23.2/out/soong/.intermediates/frameworks/base/'
                 'framework-minus-apex/android_common/combined/framework.jar')
    cp = 'adapted:joined:1011/classes:remaining.jar:' + str(framework)
    subprocess.run([jdk / 'javac', '-J-Xmx350m', '-J-XX:ActiveProcessorCount=2', '-proc:none',
                    '--release', '17', '-cp', cp, '-d', 'review-classes', out / 'PlayStoreHooks.java',
                    HERE / 'SessionReview.java', out / 'Replay.java'], cwd=root, timeout=45, check=True)
    cp = 'review-classes:' + cp
    package = 'com.android.internal.gmscompat.'
    dump = subprocess.check_output([jdk / 'javap', '-p', '-c', '-cp', cp, package + 'PlayStoreHooks'],
                                   cwd=root, timeout=20, text=True)
    body = dump.split('public static void adjustSessionParams(', 1)[1].split('wrapCommitStatusReceiver(', 1)[0]
    h['ordered'](body, 'aconst_null', 'Method adjustSessionParams:', 'requireNonNull:',
                 'SessionReview.deny:', 'athrow')
    check(all(name not in body for name in ('maxAllowedVersion', 'requestConfigUpdate', 'GmsHooks.config')),
          'Unexpected cached session path')
    subprocess.run([jdk / 'java', '-Xmx200m', '-XX:ActiveProcessorCount=2', '-cp', cp, package + 'Replay'],
                   cwd=root, timeout=20, check=True)


if __name__ == '__main__':
    os.umask(0o077)
    lab = Path(sys.argv[1]).resolve(strict=True)
    c = lab / 'companion-lab'
    scratch = c / 'services-refresh'
    scratch.mkdir(mode=0o700, exist_ok=True)
    check(not scratch.is_symlink() and not scratch.stat().st_mode & 0o077 and
          scratch.stat().st_uid == os.getuid(), 'Need private scratch')
    with TemporaryDirectory(dir=scratch) as folder:
        os.environ.clear()
        os.environ.update(PATH='/usr/bin:/bin', LANG='C', HOME=folder, TMPDIR=folder,
                          JAVA_HOME=str(lab / 'frozen/prebuilts/jdk/jdk21/linux-x86'))
        work = Path(folder)
        verify_inputs(work, lab)
        h['base'].compile_check(work, lab, c / 'services-compile/cache')
        h['compile_slice'](work, lab)
        h['trial'](work, lab, c / 'services-consumers/cache')
        replay(work, lab)
