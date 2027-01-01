"""Offline only. Omit dormant service classes from the disabled framework and server replay."""
from collections import Counter
import os
import re
from pathlib import Path
from runpy import run_path
from shutil import copytree
from subprocess import run
import sys
from tempfile import mkdtemp
from types import FunctionType
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
bundle = run_path(str(ROOT / 'services-bundle/test.py'))
replay, hidden, pinned = (bundle[k] for k in ('replay', 'hidden', 'pinned'))
audit = bundle['audit']
check, verify = audit.check, hidden['verify']
server = run_path(str(ROOT / 'services-bundle-server/test.py'))
visibility = run_path(str(ROOT / 'services-bundle-api/test.py'))
DROP = ('GmcMediaProjectionService.java', 'client/GmsCompatClientService.java',
        'gcarriersettings/TestCarrierConfigService.java', 'gcarriersettings/ICarrierConfigsLoader.aidl')
FORBID = [Path(i).stem.encode() for i in DROP] + [b'maybeInstantiateService']
REPORTS = ('minimal', 'f6d8df9be51bacc3f70b15c001803aac48ac78d4de4841748c59768b2aac83e2',
           bundle['REPORTS'][2])
FLAGS = '69411bead75e416da5422bcddc09089afa87ce945f3153cc3a67bf91163a4ec3'
DEX = '60f0760fb97174be4f0b705555f4916b604c25e045ffbbeadee226b17bf31c36'


def once(text, key, value=''):
    check(text.count(key) == 1, 'review source anchor')
    return text.replace(key, value)


def trim(tmp, before, ref):
    source = ref / 'src' / server['SERVER']
    verify(before / 'tree', 127, '21a56f023ff10bfc3972936049209277b56cf3d0a81fcca807a2905e47f1c32f')
    verify(before / 'classes', 885, bundle['CLASSES'])
    verify(source, 37, '6e6ef2482f99f2a38db70c13ca102ed9549acba6f79dafcac8e116c5ac025320')
    verify(ref / 'server', 168, 'f47c6940ec55ff099229496b83305ab309ec52caf7cba6eb3463cb2a6e73a2d1')
    core = copytree(before / 'tree', tmp / 'tree') / 'frameworks/base/core/java/com/android/internal/gmscompat'
    ext = copytree(source, tmp / 'src') / 'com/android/server/pm/ext'
    for name in DROP:
        (core / name).unlink()
    for name, file in zip(DROP[1:3], ('GmsCompatPkgParsingHooks.java', 'GCarrierSettingsHooks.java')):
        line = 'import com.android.internal.gmscompat.' + name[:-5].replace('/', '.') + ';\n'
        for target in (core / 'GmsHooks.java', ext / file):
            target.write_text(once(target.read_text(), line))
    carrier = ext / 'GCarrierSettingsHooks.java'
    carrier.write_text(once(once(carrier.read_text(), 'import java.util.Collections;\n'),
                            'ParsedService s = createService(pkg, TestCarrierConfigService.class.getName());\n'
                            '            return Collections.singletonList(s);', 'return null;'))
    hooks = core / 'GmsHooks.java'
    data = once(hooks.read_text(), 'import android.app.Service;\n')
    start = data.index('    @Nullable\n    public static Service maybeInstantiateService(')
    end = data.index('    private static volatile SQLiteOpenHelper phenotypeDb;', start)
    hooks.write_text(data[:start] + data[end:])


def compile_pair(tmp, frozen, out, work):
    script = pinned(ROOT / 'sdk-joint', 'compile.sh',
                    '55ee2b9b95b19209b6138bc4ed5a0528a7bfaaddfdbfc6dd417658802f3279f6')
    data = once(script.read_text(), '${#inputs[@]} == 11', '${#inputs[@]} == 10')
    data = once(data, '${#core[@]} == 115 && ${#generated[@]} == 12',
                '${#core[@]} == 112 && ${#generated[@]} == 11')
    (tmp / 'compile.sh').write_text(data)
    jdk = frozen / 'prebuilts/jdk/jdk21/linux-x86'
    env = dict(PATH='/usr/bin:/bin', LC_ALL='C.UTF-8', HOME=str(tmp), TMPDIR=str(tmp), JAVA_HOME=str(jdk))
    run(['/bin/bash', 'compile.sh', frozen, out, work / 'joint7', tmp, '--services-1011'],
        cwd=tmp, env=env, timeout=600, check=True)
    names = verify(tmp / 'classes', 875, '9811ea8879bb5701989623d308e83a4c30a0d97030e3549cdd96cdfa290664ea')
    base = out / 'soong/.intermediates'
    cp = [str(tmp / 'classes'), *server['classpath'](base, frozen)]
    javac = pinned(jdk / 'bin', 'javac', '18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa')
    run([javac, '-J-Xmx2g', '-J-XX:ActiveProcessorCount=3', '-J-XX:-UsePerfData',
         '-J-Djava.io.tmpdir=' + str(tmp), '-XDstringConcat=inline', '-proc:none', '-source', '17',
         '-target', '17', '-Werror', '--system', base / 'libcore/core-all-system-modules/android_common/system',
         '--patch-module', 'java.base=' + str(tmp / 'base'), '-sourcepath', '', '-cp', ':'.join(cp),
         '-d', tmp / 'server', *sorted((tmp / 'src').rglob('*.java'))],
        cwd=tmp, env=env, timeout=180, check=True)
    verify(tmp / 'server', 168, 'c9f5140f4da0d9b42987bb988c4ea1cbcaaf565c05fa3c52e58b81855779f12f')
    return names


def scan(paths):
    for p in paths:
        if p.is_file():
            data = p.read_bytes()
            check(all(word not in data for word in FORBID), 'retired service reference in ' + p.name)


def guards(tmp, before, ref, frozen, work):
    # The old platform app and auxiliary media preview are deliberately out of scope.
    media = 'frameworks/base/media/java/android/media/projection/MediaProjection.java'
    binding = 'packages/apps/GmsCompat/src/app/grapheneos/gmscompat/TempServiceBinding.java'
    preview = work / 'joint7/overlay/tree'
    scan([pinned(frozen, media, 'fd1d593732dbd547a7caaf7c67d0355e1204ef25bcec42b802fb8293b9edaaf7')])
    for path, pin, removed in (
        (media, '85c90ce64d6dd2841cbfd63d33ccd8a3f2e314c7a259a6167784197cb57d53f0', FORBID[0]),
        (binding, '37199fabdb7c1bbbf2b2e88ffefa5c1670572e85e971040feb685ab59ed6f397', FORBID[1])):
        check(removed in pinned(preview, path, pin).read_bytes(), 'missing negative control')
    for old, folder, files in (
        (before, 'classes', {'GmsHooks.class', 'GmsHooks$RecentBinderPid.class'}),
        (ref, 'server', {'GCarrierSettingsHooks.class', 'GCarrierSettingsHooks$ParsingHooks.class',
                         'GmsCompatPkgParsingHooks.class'})):
        changed = set()
        for path in (tmp / folder).rglob('*.class'):
            if path.read_bytes() != (old / path.relative_to(tmp)).read_bytes():
                changed.add(path.name)
        check(changed == files, 'surviving class delta')
    javap = pinned(frozen / 'prebuilts/jdk/jdk21/linux-x86/bin', 'javap',
                   '1092ec926f284417f617bf7fb1d9b5d7933d778aac5f99f5293341930e128aaf')
    ext = 'server/com/android/server/pm/ext/'
    for owner, method, body in (
        ('classes/android/app/compat/gms/GmsCompat', 'canBeEnabledFor', 'iconst_0'),
        ('classes/android/app/ActivityThreadHooks', 'instantiateService', 'aconst_null'),
        (ext + 'GmsCompatPkgParsingHooks', 'maybeCreateClientService', 'aconst_null'),
        (ext + 'GCarrierSettingsHooks$ParsingHooks', 'addServices', 'aconst_null'),
        (ext + 'GmsCoreHooks$ParsingHooks', 'addServices', 'aconst_null')):
        code = run([javap, '-J-XX:-UsePerfData', '-p', '-c', owner + '.class'], cwd=tmp,
                   env=dict(PATH='/usr/bin:/bin', HOME=str(tmp), TMPDIR=str(tmp), LC_ALL='C.UTF-8'),
                   check=True, timeout=30, text=True, stdout=-1).stdout
        expected = 'ireturn' if body == 'iconst_0' else 'areturn'
        check(re.findall(r' ' + method + r'\(.*\);\s+Code:\s+0: (\w+)\s+1: (\w+)', code)
              == [(body, expected)], 'review disabled method ' + method)
    print('Five disabled bytecode guards and two excluded source controls passed.')


def delta(before, tmp, out):
    # Compare only additions over the same stock, retaining the known synthetic deletion gate.
    diff = visibility['difference']
    old = diff(out / audit.FLAGS, pinned(before, 'flags', bundle['FLAGS']))
    new = diff(out / audit.FLAGS, pinned(tmp, 'flags', FLAGS))
    check(len(old) == 1438 and len(new) == 1368 and new.items() <= old.items(), 'unexpected policy change')
    lost = old.keys() - new.keys()
    check(all(any(word in key.encode() for word in FORBID) for key in lost)
          and Counter(old[k] for k in lost) == {'blocked': 53, 'public-api,sdk,system-api,test-api': 17},
          'unexpected boot member loss')
    print('1011 delta verified. Removed 70 members from retired services and their factory only.')


def main(lab, out, before, ref):
    os.umask(0o077)
    work, frozen = lab / 'companion-lab', lab / 'frozen'
    scratch = work / 'services-minimal'
    check(scratch.resolve(strict=True) == scratch and scratch.stat().st_uid == os.getuid()
          and scratch.stat().st_mode & 0o777 == 0o700 and before.is_relative_to(work)
          and ref.is_relative_to(work) and all(not scratch.is_relative_to(p) and ':' not in str(p)
                                              for p in (out, before, ref, frozen, ROOT.parents[1])),
          'private scratch outside inputs required')
    tmp = Path(mkdtemp(dir=scratch, prefix='run.'))
    print(tmp.name, flush=True)
    java = pinned(frozen / 'prebuilts/jdk/jdk21/linux-x86/bin', 'java',
                  'cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842')
    trim(tmp, before, ref)
    names = compile_pair(tmp, frozen, out, work)
    guards(tmp, before, ref, frozen, work)
    for folder in ('tree', 'src', 'gen', 'classes', 'server'):
        scan((tmp / folder).rglob('*'))
    with ZipFile(tmp / 'joint.jar', 'x') as jar:
        for name in names:
            jar.write(tmp / 'classes' / name, name)
    # Reuse the baseline compiler checks with local pins, without mutating its module.
    base = bundle['members']
    members = FunctionType(base.__code__, dict(base.__globals__, REPORTS=REPORTS))
    members(tmp, frozen, out, java, names)
    opts = [java, '-XX:-UsePerfData', '-XX:ActiveProcessorCount=4', '-Djava.io.tmpdir=' + str(tmp)]
    replacements = dict(replay['rebuild'](tmp, out, frozen, opts, target, main_count=850)
                        for target in replay['TARGETS'])
    scan(tmp.glob('changed-framework*/*.dex'))
    replay['policy'](tmp, out, frozen, replacements)
    replay['report'](tmp, out, replacements, expected_flags=FLAGS)
    components, counts = visibility['inspect'](frozen, out, tmp, FLAGS, DEX)
    check(components == {'Lcom/android/internal/gmscompat/GmcBinderDefs$BinderDefStateListener;',
                         'Lcom/android/internal/gmscompat/PlayStoreHooks$InternalBroadcastReceiver;'},
          'component inventory')
    delta(before, tmp, out)
    print('PASS offline profile', counts.total(), 'additional boot members')


if __name__ == '__main__':
    main(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))
