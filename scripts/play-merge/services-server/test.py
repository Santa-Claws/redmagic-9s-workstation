"""Offline Android 16 server caller adaptation. No service is returned or registered."""
from hashlib import sha256
import os
from pathlib import Path
import json
import subprocess
import sys
from tempfile import TemporaryDirectory

here = Path(__file__).resolve().parent
prev = here.parent / 'services-callers'
if sha256((prev / 'check_callers.py').read_bytes()).hexdigest() != 'c388b6a27e64d6a8f670d1928f73b871c20bb15536289779529369d84a2ae7c9':
    raise ValueError('review caller inputs')
sys.path.insert(0, str(prev))
from check_callers import base, check, compile_slice, ordered, pinned, trial, compile_callers

# This string is a layout prediction only, never an eligibility decision.
PREVIEW = """private static String previewProjectionProcess(
                com.android.internal.pm.pkg.parsing.ParsingPackage pkg) {
            if (!(pkg instanceof com.android.server.pm.pkg.AndroidPackage parsed)
                    || !PackageId.GMS_CORE_NAME.equals(pkg.getPackageName())) return null;
            long version = parsed.getLongVersionCode();
            if (version <= 0) return null;
            return GmsHooks.mainGmsCoreProcessName(version);
        }"""


def inputs(lab, work):
    tree = work / 'joint7/overlay/tree/frameworks/base'
    pm = tree / 'services/core/java/com/android/server/pm/ext'
    frozen = lab / 'frozen/frameworks/base'
    stock = frozen / 'services/core/java/com/android/server'
    donor = pinned(work / 'services-server/cache/GmsCoreHooks.java',
        '8d2db3d4795b1f10ec5a6c64364fb760769aaa995b4da5e8c5c62e08314b92d5').read_text()
    ordered(donor, 'GmsHooks.mainGmsCoreProcessName(pkg.getLongVersionCode())',
            'mp.setProcessName(mainProcessName)', 'mp.setExported(false)',
            'persistent.setDirectBootAware(true)', 'persistent.setPermission(GmsCompatApp.SELF_PERMISSION)',
            'fileProxy.setDirectBootAware(true)', 'fileProxy.setExported(true)')
    defs = pinned(tree / 'core/java/android/ext/PackageId.java',
        'f86b9c151cca818675980dd4d1c942ec67d7ec25320f829d9d69b29833d411b1').read_text()
    check('String GMS_CORE_NAME = "com.google.android.gms";' in defs, 'package identity constant')
    registry = pinned(pm / 'PackageHooksRegistry.java',
        '55fd1bf4c7fa0156cd47af3429303a667553358294d03a44132d2686925b80e4')
    ordered(registry.read_text(), 'return PackageParsingHooks.DEFAULT;', 'return PackageHooks.DEFAULT;')
    parent = pinned(pm / 'GmsCompatPkgParsingHooks.java',
        '81de629d87fa4d146ac300081a8b33626da57a7494c60671e9855241b0d8454d')
    ordered(parent.read_text(), 'if (!GmsCompat.canBeEnabledFor(pkgName))', 'return null;',
            'FOREGROUND_SERVICE_SPECIAL_USE', 'FOREGROUND_SERVICE_TYPE_SYSTEM_EXEMPTED')
    policy = pinned(frozen / 'core/java/android/app/ForegroundServiceTypePolicy.java',
        '9a4c2edb08e6f8c1011d98640589940d1974254e1259e26ab26e2796002181f0')
    ordered(policy.read_text(), 'permission.FOREGROUND_SERVICE_MEDIA_PROJECTION',
            'permission.CAPTURE_VIDEO_OUTPUT', 'OP_PROJECT_MEDIA')
    pinned(stock / 'media/projection/MediaProjectionManagerService.java',
           'a7b4d069c2b96ea9549a10362d14f70320b4755d72c4614889ac878b662efb59')
    client = pinned(tree / 'media/java/android/media/projection/MediaProjection.java',
        '85c90ce64d6dd2841cbfd63d33ccd8a3f2e314c7a259a6167784197cb57d53f0')
    ordered(client.read_text(), 'GmsCompat.isGmsCore()', 'GmcMediaProjectionService.start(',
            'GmsCompat.isGmsCore()', 'GmcMediaProjectionService.stop(')
    service = pinned(work / 'services-consumers/cache/GmcMediaProjectionService.java',
        '9bd208caa0bc920e3f72c4b5a63d462b3cbda8f5285817737355d57a3fbb7aa0')
    ordered(service.read_text(), 'static final ArrayMap<String, CountDownLatch>', 'latches.put(id, latch)',
            'startForegroundService(', 'latch.await();', 'latches.remove(id)', 'latch.countDown()')
    old = pinned(pm / 'GmsCoreHooks.java',
        'db9c6440aa2a072e8db495d1fce875947ce5731d3ee05c71f84b9708edf3fc15')
    return old, parent, registry


def build(root, lab, work):
    old, parent, registry = inputs(lab, work)
    dst = root / 'preview'
    dst.mkdir()
    hooks = (root / 'callers/GmsHooks.java').read_text()
    retired = '    public static final String PERSISTENT_GmsCore_PROCESS = PACKAGE_GMS_CORE + ".persistent";'
    check(hooks.count(retired) == 1, 'persistent constant')
    client = dst / 'GmsHooks.java'
    client.write_text(hooks.replace(retired, ''))
    server = dst / old.name
    src = old.read_text()
    prefix = src[:src.index('            ParsedServiceImpl s = createService(')]
    server.write_text(prefix.replace('import android.content.pm.ServiceInfo;', 'import android.ext.PackageId;')
                      .replace('import com.android.internal.gmscompat.GmcMediaProjectionService;\n', '')
                      .replace('import java.util.Collections;\n', '')
                      + '            return null;\n        }\n\n        ' + PREVIEW + '\n    }\n}\n')
    jdk = Path(os.environ['JAVA_HOME']) / 'bin'
    out = lab.parent / 'sources/lineage-23.2/out/soong/.intermediates'
    joint = work / 'joint7'
    cp = ['updated', 'clean.jar', joint / 'server',
          out / 'frameworks/base/framework-minus-apex/android_common/combined/framework.jar',
          out / 'frameworks/base/framework/android_common/turbine-combined/framework.jar',
          lab / 'frozen/prebuilts/sdk/36/public/android.jar', joint / 'base',
          out / 'libcore/core-all/android_common/turbine-combined/core-all.jar']
    vm = ['-J-XX:-UsePerfData', '-J-XX:ActiveProcessorCount=2', '-J-Xmx420m', '-J-Djava.io.tmpdir=' + str(root)]

    def run(*args):
        return subprocess.run(args, cwd=root, text=True, capture_output=True, timeout=60)

    def compile_to(name, *files):
        return run(jdk / 'javac', *vm, '--release', '17', '-proc:none', '-XDstringConcat=inline',
                   '-cp', os.pathsep.join(map(str, ['server', *cp])), '-d', name, *files)

    result = compile_to('server', client, server, parent, registry)
    check(result.returncode == 0, result.stderr[:1200])
    naive = root / old.name
    naive.write_text(src.replace('GmsHooks.PERSISTENT_GmsCore_PROCESS',
                                 'GmsHooks.mainGmsCoreProcessName(pkg.getLongVersionCode())'))
    for source, symbol in ((old, 'variable PERSISTENT_GmsCore_PROCESS'), (naive, 'method getLongVersionCode()')):
        result = compile_to('negative', source)
        check(result.returncode == 1 and result.stderr.count('error:') == 1 and symbol in result.stderr,
              result.stderr[:900])
    code = run(jdk / 'javap', *vm, '-p', '-c', '-cp', 'server',
               'com.android.server.pm.ext.GmsCoreHooks$ParsingHooks')
    check(code.returncode == 0 and 'createService:' not in code.stdout, 'unexpected service creation')
    ordered(code.stdout, 'addServices(', '0: aconst_null', '1: areturn', 'previewProjectionProcess(',
            'AndroidPackage.getLongVersionCode:', 'GmsHooks.mainGmsCoreProcessName:')
    print('PASS server compile, two rejected transplants, null service result')
    return hooks[hooks.index('public static String mainGmsCoreProcessName'):hooks.index('    public static final String UI_')]


if __name__ == '__main__':
    os.umask(0o077)
    check(len(sys.argv) == 2, 'use test.py LAB')
    lab = Path(sys.argv[1]).resolve(strict=True)
    work = lab / 'companion-lab'
    dest = work / 'services-server'
    check(dest.resolve(strict=True) == dest and not dest.stat().st_mode & 0o077, 'use private scratch')
    with TemporaryDirectory(dir=dest) as tmp:
        os.environ.clear()
        os.environ.update(PATH='/usr/bin:/bin', LANG='C', HOME=tmp, TMPDIR=tmp,
                          JAVA_HOME=str(lab / 'frozen/prebuilts/jdk/jdk21/linux-x86'))
        root = Path(tmp)
        base.compile_check(root, lab, work / 'services-compile/cache')
        compile_slice(root, lab)
        trial(root, lab, work / 'services-consumers/cache')
        compile_callers(root, lab, work / 'services-callers/cache')
        selector = build(root, lab, work)
        subprocess.run([sys.executable, '-IB', here / 'signed.py', lab], check=True,
                       input=json.dumps([PREVIEW, selector]), text=True, timeout=600)
