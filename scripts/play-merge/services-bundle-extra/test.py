"""Offline 1011 framework consumer verification. No candidate code is executed."""
from argparse import ArgumentParser
from hashlib import sha256
import os
from pathlib import Path
import re
from runpy import run_path
from subprocess import run
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
TREE = '21a56f023ff10bfc3972936049209277b56cf3d0a81fcca807a2905e47f1c32f'
CLASSES = '852ca5a184f765b73b503653369c2ab9c619cb276458118b9855cabac6dd4989'
BASE = '78717056fb3195790dd9fee90a624be7e09a9d3bcad4d5443b21986f77d2a059'
ORIGINAL = '1acff9f2be40dc17573c05f0bb2a850e1eec7042c613a8da2ca0c6927e093aee'


def check(ok, label):
    if not ok:
        raise ValueError(label)


def pinned(path, digest):
    check(path.is_file() and sha256(path.read_bytes()).hexdigest() == digest, 'review ' + path.name)
    return path


old = run_path(str(pinned(HERE.parent / 'sdk-joint-extra/run.py',
                          'cf71a7a1b665af4305a8faf7e62aea7b1300b1b1e340a28bd624ca037e0d216d')))
verify = old['verify']


def cross(code, targets, expected):
    # Resolve direct calls and field instructions against the actual output of
    # the other javac pass. Fail closed even on a new inherited-only reference.
    refs = set()
    for op, owner, member in re.findall(
            r'^ +\d+: (\w+) +#.*?// (?:InterfaceMethod|Method|Field) ([\w/$]+)\.(\S+)$',
            code, re.M):
        if owner in targets:
            refs.add((owner, member, op in ('invokestatic', 'getstatic', 'putstatic')))
    for owner, member, static in sorted(refs):
        decls = targets[owner]
        name, desc = member.split(':')
        if owner == 'android/os/Bundle' and member in (
                'containsKey:(Ljava/lang/String;)Z', 'getInt:(Ljava/lang/String;)I'):
            check(' extends android.os.BaseBundle ' in decls, 'Bundle hierarchy')
            decls = targets['android/os/BaseBundle']
        if name == '"<init>"':
            name = owner.replace('/', '.')
        check(any((decl.split('(')[0].rstrip(';').split()[-1], typ, 'static' in decl.split()) ==
                  (name, desc, static) and 'private' not in decl.split()
                  for decl, typ in re.findall(r'^  (\S.*);\n    descriptor: (\S+)$', decls, re.M)),
              'unresolved ' + owner + '.' + member)
    check(len(refs) == expected, f'review {len(refs)} direct references')
    return refs


def main(lab, out, build, server, tmp):
    frozen, work = lab / 'frozen', lab / 'companion-lab'
    tree = work / 'joint7/overlay/tree'
    verify(tree, 312, ORIGINAL)
    verify(build / 'tree', 127, TREE)
    classes = build / 'classes'
    verify(classes, 885, CLASSES)
    verify(build / 'base', 1, BASE)
    root = tree / 'frameworks/base'
    shipped = sorted(p.relative_to(tree) for sub in ('apex', 'media', 'telephony')
                     for p in (root / sub).rglob('*.java'))
    tests = {p.stem: p for p in (root / 'services/tests').rglob('*') if p.is_file()}
    check(len(shipped) == 6 and len(tests) == 3, 'unexpected source set')
    stock = sorted(shipped + [p.relative_to(tree) for p in tests.values()])
    hashes = ''.join(sha256((frozen / p).read_bytes()).hexdigest() + '\n' for p in stock)
    check(sha256(hashes.encode()).hexdigest() == old['STOCK'], 'stock source drift')
    location, = [p for p in shipped if p.stem == 'LocationAccessPolicy']

    base = out / 'soong/.intermediates'
    system = base / 'build/soong/java/core-libraries/legacy-core-platform-api-stubs-system-modules/android_common/system'
    pinned(system / 'lib/modules', old['MODULES'])
    fw = base / 'frameworks/base'
    jars = [
        pinned(fw / 'framework-minus-apex/android_common/combined/framework.jar',
               '91ae1932bcec845c8d2548c41a7ff56282acb1560b5406dcc81d50e551fdc1f4'),
        pinned(fw / 'framework/android_common/turbine-combined/framework.jar',
               '85616c4dfa395a52199a7353a2f5f6e7a7111eee5d7643de0cd210ed5845cc28'),
        pinned(frozen / 'prebuilts/sdk/current/androidx/m2repository/androidx/annotation/annotation-jvm'
               / '1.11.0-alpha01/annotation-jvm-1.11.0-alpha01.jar',
               '0ede7cf06eb15210786f0dedd2a436906ec70f320749ccc12ffdbdfd342852b8'),
        pinned(frozen / 'external/kotlinc/lib/kotlin-stdlib.jar',
               '65d12d85a3b865c160db9147851712a64b10dadd68b22eea22a95bf8a8670dca')]
    jdk = frozen / 'prebuilts/jdk/jdk21/linux-x86/bin'

    def tool(name, *args):
        proc = run([jdk / name, '-J-Xmx512m', '-J-XX:ActiveProcessorCount=3', '-J-XX:-UsePerfData',
                    '-J-Djava.io.tmpdir=' + str(tmp), *args], cwd=tmp, timeout=90,
                   capture_output=True, text=True,
                   env=dict(PATH='/usr/bin:/bin', LC_ALL='C.UTF-8', TMPDIR=str(tmp), HOME=str(tmp)))
        check(proc.returncode == 0, name + ' failed ' + proc.stderr[:1200])
        return proc.stdout

    def compile_to(dest, sources, *extra):
        tool('javac', '-XDstringConcat=inline', '-proc:none', '-source', '17', '-target', '17',
             '--system', system, '--patch-module', 'java.base=' + str(build / 'base'),
             '-sourcepath', '', '-cp', os.pathsep.join(map(str, [*extra, *jars])), '-d', dest, *sources)

    def disassemble(folder):
        files = sorted(folder.rglob('*.class'))
        code = tool('javap', '-private', '-s', '-c', *files)
        parts = code.split('Compiled from "')
        check(not parts[0] and len(parts) == len(files) + 1, 'class boundary')
        names = [str(p.relative_to(folder).with_suffix('')) for p in files]
        return code, dict(zip(names, parts[1:], strict=True))

    gate = tool('javap', '-private', '-c', classes / 'android/app/compat/gms/GmsCompat.class')
    for field in ('isGmsCompatEnabled:Z', 'curPackageId:I'):
        check('Field ' + field in gate and not re.search('putstatic.*Field ' + field, gate),
              'compatibility gate changed')
    check('static {};' not in gate, 'initializer added')

    def surface(folder):
        files = sorted(folder.rglob('*.class'))
        api = tool('javap', '-package', '-s', *files)
        code = tool('javap', '-private', '-c', *files)
        blocks = re.findall(r'^  static \{\};\n.*?(?=^  \S|^})', code, re.M | re.S)
        check(len(blocks) == code.count('static {};') == 6 and len(files) == 122, 'inventory')
        return [p.relative_to(folder) for p in files], api, re.sub(r'#\d+', '#', str(blocks))

    # Retain stock location behavior and compile the rejected source separately as a control.
    current = tmp / 'current'
    compile_to(tmp / 'stock', [frozen / p for p in shipped])
    compile_to(current, [(frozen if p == location else tree) / p for p in shipped], classes)
    compile_to(tmp / 'prior', [tree / location], classes)
    check(surface(tmp / 'stock') == surface(current), 'inventory, API or initializer mismatch')
    print('Stock and 1011 consumers match across 122 classes, nonprivate signatures and six initializers.')
    prior = tool('javap', '-private', '-c', *sorted((tmp / 'prior').rglob('*.class')))
    extra, external = disassemble(current)
    code, core = disassemble(classes)
    check('PackageUtils.filterNonSystemPackages' in prior and
          'PackageUtils.filterNonSystemPackages' not in extra, 'location filter drift')
    check(core.keys().isdisjoint(external), 'duplicate class')
    cross(extra, core, 69)
    cross(code, external, 8)
    projection = 'android/media/projection/MediaProjection'
    damaged = dict(external)
    damaged[projection] = external[projection].replace(' getProjection(', ' missing(')
    try:
        cross(code, damaged, 8)
    except ValueError as err:
        check(str(err).startswith('unresolved ' + projection + '.getProjection:'), 'negative control')
    else:
        raise ValueError('missed removed projection getter')
    print('Resolved 69 direct member references into the candidate and 8 back. Stock location retained.')

    pkg = tool('javap', '-private', classes / 'com/android/internal/pm/parsing/pkg/PackageImpl.class')
    kotlin = tests['AndroidPackageTest'].read_text()
    for name in ('initPackageParsingHooks', 'getPackageParsingHooks', 'setPackageExt', 'ext'):
        check('"' + name + '"' in kotlin and ' ' + name + '(' in pkg, 'stale exclusion')
    print('Four Kotlin exclusions matched.')
    verify(server, 168, 'f47c6940ec55ff099229496b83305ab309ec52caf7cba6eb3463cb2a6e73a2d1')
    services = pinned(fw / 'services/core/services.core.unboosted/android_common/combined/services.core.unboosted.jar',
                      '577fda2f1d2f8872530f86f67641cbd08f2d558d5b3f362783b8e6fda41098b7')
    compile_to(tmp / 'calls', [old['contract'](tests, tmp)], server, classes, current, services)
    print('Both Java test call-site contracts compiled.')


if __name__ == '__main__':
    os.umask(0o077)
    parser = ArgumentParser(description=__doc__)
    for name in ('lab', 'stock', 'build', 'server'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    lab, out, build, server = [p.resolve(strict=True) for p in vars(args).values()]
    scratch = lab / 'companion-lab/services-bundle-extra'
    check(scratch.resolve(strict=True) == scratch and scratch.is_dir()
          and scratch.stat().st_uid == os.getuid() and not scratch.stat().st_mode & 0o077
          and all(':' not in str(p) and not scratch.is_relative_to(p)
                  for p in (lab / 'frozen', out, build, server, HERE.parents[2])), 'private scratch')
    with TemporaryDirectory(dir=scratch) as directory:
        main(lab, out, build, server, Path(directory))
