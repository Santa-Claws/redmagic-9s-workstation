"""Compile only the disabled server slice against verified full 1011 framework bytecode."""
import ast
from hashlib import sha256
import os
from pathlib import Path
import re
import runpy
import shutil
from string import Template
import subprocess
import sys
from tempfile import mkdtemp

ROOT = Path(__file__).resolve().parents[1]
SERVER = Path('frameworks/base/services/core/java')
HOOK = Path('com/android/server/pm/ext/GmsCoreHooks.java')


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(name, pin):
    raw = (ROOT / name).read_bytes()
    check(sha256(raw).hexdigest() == pin, 'review ' + name)
    return raw.decode()


def adapt(file):
    # Keep the same process prediction and unconditional null return as services-server.
    source = read('services-server/test.py', '1de9107d546f157896867fc0ad19e3e990b187d77592ac59c7eae764a102e53a')
    preview, = [ast.literal_eval(n.value) for n in ast.parse(source).body
                if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'PREVIEW']
    src = file.read_text()
    prefix = src[:src.index('            ParsedServiceImpl s = createService(')]
    file.write_text(prefix.replace('import android.content.pm.ServiceInfo;', 'import android.ext.PackageId;')
                    .replace('import com.android.internal.gmscompat.GmcMediaProjectionService;\n', '')
                    .replace('import java.util.Collections;\n', '')
                    + '            return null;\n        }\n\n        ' + preview + '\n    }\n}\n')


def classpath(base, orig):
    # Read only the pinned path assignments. No shell evaluation or old overlay jars.
    script = read('sdk-joint/compile.sh', '55ee2b9b95b19209b6138bc4ed5a0528a7bfaaddfdbfc6dd417658802f3279f6')
    values = dict(base=str(base), orig=str(orig))
    for line in script[script.index('fwbase='):script.index('IFS=: read')].splitlines():
        key, value = line.split('=', 1)
        name = key.rstrip('+')
        values[name] = (values[name] if key.endswith('+') else '') + Template(value).substitute(values)
    jars = (values['framework'] + ':' + values['server']).split(':')
    check(len(jars) == 11 and all(Path(j).is_file() for j in jars), 'missing stock dependency')
    # Resolve Kotlin and R8 enum metadata otherwise missing from the original javac slice.
    for item, pin in (
        ('prebuilts/r8/keepanno-annotations.jar', '85925982c269c0c3a1edc121cfc5cf3dbde86e869bdcaa5f0fb9acd1d84181a9'),
        ('external/kotlinc/lib/kotlin-stdlib.jar', '65d12d85a3b865c160db9147851712a64b10dadd68b22eea22a95bf8a8670dca')):
        check(sha256((orig / item).read_bytes()).hexdigest() == pin, 'review ' + item)
        jars.append(str(orig / item))
    return jars


def inspect(out, classes, jdk, env):
    hook = 'com.android.server.pm.ext.GmsCoreHooks'
    parser = hook + '$ParsingHooks'

    def code(root, name):
        return subprocess.check_output([jdk / 'javap', '-J-XX:-UsePerfData', '-p', '-c', '-cp',
                                        root, name], cwd=out, env=env, text=True, timeout=30)

    server = out / 'server'
    control = out / 'control'
    names = {p.relative_to(server) for p in server.rglob('*.class')}
    check(names == {p.relative_to(control) for p in control.rglob('*.class')}, 'class inventory')
    changed = {p for p in names if (server / p).read_bytes() != (control / p).read_bytes()}
    check(changed == {Path(c.replace('.', '/') + '.class') for c in (hook, parser)}, 'unexpected delta')
    check(code(server, hook) == code(control, hook), 'outer constructor changed')
    for target, count in (('server', 139), ('control', 140)):
        log = (out / (target + '.log')).read_text()
        prefix = '[loading ' + str(classes) + '/'
        loaded = {line[len(prefix):-1] for line in log.splitlines() if line.startswith(prefix)}
        check(len(loaded) == count and {'com/android/internal/gmscompat/GmsHooks.class',
              'com/android/server/pm/pkg/AndroidPackage.class',
              'android/app/compat/gms/GmsCompat.class'} <= loaded, 'framework origin')
        stock = re.findall(r'^\[loading .*\.jar\(/(.*\.class)\)\]$', log, re.M)
        check(stock and all(not (classes / n).exists() and Path(n) not in names for n in stock),
              'unexpected stock class fallback')
    before, after = code(control, parser), code(server, parser)
    for token in ('com.google.android.gms.persistent', 'GmcMediaProjectionService',
                  'createService:', 'setForegroundServiceType:'):
        check(token in before and token not in after, 'unexpected legacy operation')
    check(re.search(r' addServices\(.*\);\s+Code:\s+0: aconst_null\s+1: areturn', after)
          and 'GmsHooks.mainGmsCoreProcessName:(J)Ljava/lang/String;' in after
          and after.count('previewProjectionProcess') == 1, 'service or prediction changed')
    check(sum((server / p).read_bytes().count(b'previewProjectionProcess') for p in names) == 1,
          'unexpected preview reference')
    registry = code(server, 'com.android.server.pm.ext.PackageHooksRegistry')
    for kind in ('PackageParsingHooks', 'PackageHooks'):
        check(re.search(r'0: getstatic .*?/' + kind + r'\.DEFAULT:.*\s+3: areturn', registry),
              'hook registry no longer stock')
    gms = code(classes, 'android.app.compat.gms.GmsCompat')
    for method in ('isEnabledFor(int, java.lang.String, boolean)', 'canBeEnabledFor(java.lang.String)',
                   'isEnabledFor(java.lang.String, int, boolean)'):
        check(re.search(re.escape(method) + r';\s+Code:\s+0: iconst_0\s+1: ireturn', gms),
              'activation guard changed')


def main(lab, build):
    os.umask(0o077)
    work = lab / 'companion-lab'
    check(build.is_relative_to(work) and ':' not in str(build) and not work.is_relative_to(ROOT.parents[1]),
          'private inputs only')
    read('sdk-joint/overlay.py', 'e8385332537c3c2bfc10bb59cf7d84666333aba313828cfcd30d1600506cf45c')
    overlay = runpy.run_path(str(ROOT / 'sdk-joint/overlay.py'))
    verify = overlay['verify']
    verify(build / 'tree', 127, '21a56f023ff10bfc3972936049209277b56cf3d0a81fcca807a2905e47f1c32f')
    verify(build / 'classes', 885, '852ca5a184f765b73b503653369c2ab9c619cb276458118b9855cabac6dd4989')
    verify(build / 'base', 1, '78717056fb3195790dd9fee90a624be7e09a9d3bcad4d5443b21986f77d2a059')
    old = work / 'joint7/overlay/tree' / SERVER
    verify(old, 37, 'd064ba752685798be42205f766740fa6cbc0aec8550ac2ba26bda32955db461c')
    parent = work / 'services-bundle-server'
    check(not parent.is_relative_to(build), 'separate output required')
    parent.mkdir(exist_ok=True)
    check(parent.resolve() == parent and parent.stat().st_uid == os.getuid()
          and parent.stat().st_mode & 0o777 == 0o700, 'private scratch')
    out = Path(mkdtemp(dir=parent, prefix='run.'))
    print(out.name, flush=True)
    src = out / 'src' / SERVER
    shutil.copytree(old, src)
    adapt(src / HOOK)
    verify(src, 37, '6e6ef2482f99f2a38db70c13ca102ed9549acba6f79dafcac8e116c5ac025320')
    frozen = lab / 'frozen'
    base = lab.parent / 'sources/lineage-23.2/out/soong/.intermediates'
    jdk = frozen / 'prebuilts/jdk/jdk21/linux-x86/bin'
    for tool, pin in (
        ('javac', '18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa'),
        ('javap', '1092ec926f284417f617bf7fb1d9b5d7933d778aac5f99f5293341930e128aaf')):
        check(sha256((jdk / tool).read_bytes()).hexdigest() == pin, 'review ' + tool)
    cp = [str(build / 'classes'), *classpath(base, frozen)]
    env = dict(PATH=str(jdk) + ':/usr/bin:/bin', LANG='C.UTF-8', HOME=str(out), TMPDIR=str(out))
    for folder, target in ((src, 'server'), (old, 'control')):
        cmd = [jdk / 'javac', '-J-Xmx2g', '-J-XX:ActiveProcessorCount=3', '-J-XX:-UsePerfData',
               '-J-Djava.io.tmpdir=' + str(out), '-XDstringConcat=inline', '-proc:none', '-source', '17',
               '-target', '17', '-Werror', '--system', base / 'libcore/core-all-system-modules/android_common/system',
               '--patch-module', 'java.base=' + str(build / 'base'), '-sourcepath', '', '-verbose',
               '-cp', ':'.join(cp), '-d', out / target, *sorted(folder.rglob('*.java'))]
        with (out / (target + '.log')).open('w') as log:
            result = subprocess.run(cmd, env=env, cwd=out, stdout=log, stderr=log, timeout=180)
        check(result.returncode == 0, 'see private ' + target + '.log')
    verify(out / 'server', 168, 'f47c6940ec55ff099229496b83305ab309ec52caf7cba6eb3463cb2a6e73a2d1')
    verify(out / 'control', 168, '140cff03a105120bbcb868c7d5ac7e544a065a7ccf746162eae6462beb54853a')
    inspect(out, build / 'classes', jdk, env)
    print('PASS 37 server sources, 168 classes each, no duplicate stock loads')
    print('PASS legacy control detected, null service, default registry, disabled eligibility')


if __name__ == '__main__':
    main(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))
