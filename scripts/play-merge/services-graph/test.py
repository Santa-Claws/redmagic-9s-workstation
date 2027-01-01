"""Replay services.core.unboosted against independently rebuilt framework headers."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1] / 'services-source'
if sha256((ROOT / 'test.py').read_bytes()).hexdigest() != 'a2758c55643578b0d0cd680447077d0fadd53ef7319842d9e9b04afb8b4dc21b':
    raise ValueError('review services-source')
source = runpy.run_path(str(ROOT / 'test.py'))
check, pinned, graph, digest = (source[k] for k in ['check', 'pinned', 'graph', 'digest'])
soong = source['profile']['soong']
transform = runpy.run_path(str(pinned(ROOT, 'inputs.py',
    '4aa168a3ca8eba234b6a51b43428a46472add9cc2af994095206adfc119d2a20')))['transform']
BASE = 'out/soong/.intermediates/frameworks/base/'
FRAME = BASE + 'framework/android_common/'
SERVICE = BASE + 'services/core/services.core.unboosted/android_common/'
HEADER = SERVICE + 'turbine/services.core.unboosted.jar'
JDK = 'prebuilts/jdk/jdk21/linux-x86/bin/'


def budget(work):
    check(shutil.disk_usage(work).free > 7 * 1024**3, 'insufficient disk reserve')
    check(int(re.search(r'MemAvailable:\s+(\d+)', Path('/proc/meminfo').read_text())[1]) > 12 * 1024**2,
          'insufficient available memory')


def prepare(lab, prior):
    frozen = lab / 'frozen'
    out = (lab.parent / 'sources/lineage-23.2/out').resolve(strict=True)
    scratch = lab / 'companion-lab/services-graph'
    check(os.getuid() == os.geteuid() != 0 and prior.parent == scratch.parent / 'services-source', 'lab inputs')
    graph['snapshot'](frozen, Path('/proc/self/mountinfo').read_text())
    for k in ['.git', '.repo', 'out']:
        check(not os.path.lexists(frozen / k), 'unexpected snapshot data')
    keys = frozen / 'vendor/redmagic-private'
    if os.path.lexists(keys):
        check(keys.resolve() == keys and keys.is_dir() and not any(keys.iterdir()), 'private keys')
    check(not (out.is_relative_to(scratch) or scratch.is_relative_to(out)), 'overlap')
    scratch.mkdir(mode=0o700, exist_ok=True)
    for d in [scratch, prior]:
        graph['path'](d)
        graph['private'](d)
    source['verify'](prior / 'tree', 156, source['TREE'])
    inventory = json.loads(pinned(prior, 'inventory.json', source['INVENTORY']).read_text())
    for k, (before, after) in inventory.items():
        path = frozen / k
        check(path.resolve() == path and (digest(path) if path.exists() else None) == before and
              digest(prior / 'tree' / k) == after, 'unexpected input')
    budget(scratch)
    soong['packaging'](frozen, out)
    return frozen, out, scratch, inventory


def candidate(frozen, out, tree, inventory, work, env):
    j = out / BASE[4:]
    factory = j / 'services/core/services.core.protologsrc/android_common'
    proto = pinned(factory, 'genrule.sbox.textproto',
                   'faf23a5f947d918d12746469b4bfecd4c802b76f87b410ed9aee85bfdfa0c1ea').read_text()
    entries = re.findall(r' from: "(frameworks/[^"]+\.java)"', proto)
    check(source['g'].fingerprint_files(frozen, entries, '') ==
          'a880d15bd87561c38008e2a65afdd3de550e7fe8e3a4facd79a28d149488d69a', 'AM/WM')
    am = {k for k in inventory if k.startswith(source['SERVICE'] + 'com/android/server/am/')}
    transform(frozen, j, factory, tree, entries, am, work, pinned, check)
    core = source['CORE']
    for d in ('delta', 'aidl'):
        shutil.copytree(tree / core, work / d / core)
    flags, edges = soong['graph'](out)
    generated = soong['aidl'](out, frozen, work / 'aidl', flags, work, env)
    module = soong['HEADER']
    soong['turbine'](frozen, out, work, env, module, edges[module], True, generated)
    pinned(work, 'new-relocated.jar', '8685b0d7198edc503db9ffc51e760b28365de78fb6020459483956eb1cbeb72f')


def inputs(frozen, out):
    def resolve(name):
        return out / name[4:] if name.startswith('out/') else frozen / name

    def pinset(names, expected):
        m = sha256()
        for n in sorted(names):
            p = resolve(n)
            check(p.resolve(strict=True) == p and p.is_relative_to(out if n.startswith('out/') else frozen),
                  'aliased input')
            m.update(n.encode() + b'\n' + sha256(p.read_bytes()).digest())
        check(m.hexdigest() == expected, 'module input set')

    # Never evaluate Ninja commands. Authenticate the two relevant shards before parsing fields.
    five = pinned(out, 'soong/build.lineage_tiro.5.ninja',
                  'c69aef3872177261da2d74d22e9cb3d2c711b3a4154c71d68993a37f27416699')
    eight = pinned(out, 'soong/build.lineage_tiro.8.ninja',
                   '13c126af6021772ab2379ed8a6b53d880a3f7dde7007d05393ea84f2a27f598d')
    merge = []
    with five.open() as fp:
        for line in fp:
            if line.strip().startswith(FRAME + 'turbine-combined/framework.jar:'):
                check(next(fp).strip() == 'g.java.combineJar $', 'framework header merge')
                for part in fp:
                    if part.strip().startswith('|'):
                        break
                    merge.append(part.split()[0])
                break
    pinset(merge, 'f4490192eabf0bf866a12e65a28744b6dbe9b4f250b2e895098d7f401078d65b')
    shards = []
    with eight.open() as fp:
        for line in fp:
            if line.startswith('    turbineFlags = --source_jars ' + BASE + 'services/core/services.core.protologsrc'):
                t = line.split()
            if line.startswith('m.services.core.unboosted_android_common.javacFlags'):
                flags = line.split()[2:]
            if line.startswith('    annoDir = ' + SERVICE + 'javac/shard'):
                shards.append(dict(next(fp).strip().partition(' =')[::2] for _ in range(11)))
    srcjars, system, cp = t[3:11], t[12], t[14:]
    check(len(shards) == 43 and len(cp) == 153 and t[11:14:2] == ['--system', '--classpath'], 'edge shape')
    for i, shard in enumerate(shards):
        check(shard['classpath'].split()[1].split(':') == [HEADER, *cp] and
              shard['bootClasspath'].strip() == '--system=' + system and shard['javaVersion'].strip() == '21'
              and not shard['genAnnoSrcJars'].strip() and shard['srcJars'].split() == (srcjars if i == 42 else [])
              and shard['processor'] == shards[0]['processor'] and
              shard['processorpath'] == shards[0]['processorpath'], 'shard disagreement')
    processors = shard['processor'].split()
    procpath = shard['processorpath'].split()[1].split(':')
    pinset(srcjars + cp + procpath, '56983b5d0f2e738871216d224d89e17c27f09056e1831a38f64684f919fd3a91')
    pinset([str(k.relative_to(out.parent)) for k in resolve(system).rglob('*') if k.is_file()],
           'e3b483514ee0d04137b7121caabb76a94edb9ecd9036d9ba3df717a943b3d6a2')
    rsp = pinned(out, HEADER[4:] + '.rsp', '67118d0b4e5fa0ad8365da23f462cd6e6b6e6655aee18fac5c0e089dd9962687')
    sources = rsp.read_text().split()
    pinset(sources, '0f73e4462e3a96cbc5abca6cc0c21be52223632253803b0f20839e7146f2ac21')
    check(len(set(sources)) == len(sources) == 2062, 'ordinary source count')
    return (list(map(resolve, merge)), list(map(resolve, cp)), resolve(system), flags, processors,
            list(map(resolve, procpath)), list(map(resolve, srcjars)), {k: resolve(k) for k in sources})


def invoke(args, cwd, env, **kwargs):
    subprocess.run(args, cwd=cwd, env=env, check=True, timeout=300, stdin=subprocess.DEVNULL, **kwargs)


def vm(work, heap):
    return [f'-Xmx{heap}m', '-XX:ActiveProcessorCount=4', '-XX:-UsePerfData', '-XX:-CreateCoredumpOnCrash',
            '-XX:ErrorFile=' + str(work / 'jvm-%p.err'), '-Djava.io.tmpdir=' + str(work)]


def framework(frozen, out, work, env, java, merge, cp, changed):
    merge = merge.copy()
    tool = pinned(out, 'host/linux-x86/framework/jarjar.jar',
                  'e66d49ed38d39cb2f0ea74435b4d0250b79a807e68fb1d5960a37c5b3f1a6853')
    zipper = pinned(out, 'host/linux-x86/bin/merge_zips',
                    'a56e7f5fa508af92e91da0ce2674f70b4cb73fcf28ba1b3e4e3ba186739300a6')
    rules = pinned(frozen, 'frameworks/base/framework-jarjar-rules.txt',
                   'f8be63fcaaef0c0677f9121443a942fd6b1509edbe61a71601dbdeae3f5e36b1')
    repack, last = [pinned(out, BASE[4:] + m + '/android_common/repackaged-jarjar/repackaging.txt',
                           '2c4e5cf5370de3e9e53bd51860ae4584ea635e8a4d178505a25287768edc9da1')
                    for m in ('framework-minus-apex', 'framework')]

    def compare(path, original):
        check((digest(path) != digest(original)) == changed, 'unexpected framework merge ' + path.name)
        return path

    def rewrite(src, rule, name, original):
        dst = work / name
        invoke([java, *vm(work, 1500), '-DremoveAndroidCompatAnnotations=true', '-jar', tool, 'process',
                rule, src, dst, '1', '0'], work, env)
        return compare(dst, original)

    src = work.parent / 'new-relocated.jar' if changed else pinned(
        out, soong['HEADER'][4:] + 'jarjar/turbine/framework.jar',
        '641a61c3565f2ed6f325b847ebaf0019c118ad1ff6ebc6537769567416df5d02')
    merge[2] = rewrite(src, rules, 'core.jar', merge[2])
    merge[3] = rewrite(merge[2], repack, 'core-repack.jar', merge[3])
    result = work / 'framework.jar'
    invoke([zipper, '--ignore-duplicates', '-j', '-stripDir', 'META-INF/TRANSITIVE', '-stripFile',
            'module-info.class', '-stripFile', 'META-INF/versions/*/module-info.class', result, *merge], work, env)
    compare(result, cp[3])
    repacked = rewrite(result, last, 'framework-repack.jar', cp[4])
    print(work.name, 'all four framework header controls passed')
    if changed:
        cp[3:5] = [result, repacked]


def compile_module(frozen, out, tree, work, env, java, cp, system, flags, processors, procpath,
                   srcjars, sources, changed):
    srcjars, sources = srcjars.copy(), sources.copy()
    if changed:
        srcjars[0] = work.parent / 'result.srcjar'
        for p in sorted((tree / source['SERVICE']).rglob('*.java')):
            k = str(p.relative_to(tree))
            if not k.startswith(source['SERVICE'] + 'com/android/server/am/'):
                check((k in sources) == (frozen / k).exists(), 'unexpected exclusions ' + k)
                sources[k] = p
    args = work / 'sources.rsp'
    args.write_text(''.join(str(p) + '\n' for p in sources.values()))
    turbine = pinned(out, 'host/linux-x86/framework/turbine.jar',
                     'fff445d991d1a116d6436d0fcf7975a9963ae3579bb345bff19904867a87e209')
    header = work / 'services.jar'
    # Turbine records relative dependency names for transitive entries.
    relative = [p.relative_to(out.parent) if p.is_relative_to(out) else p for p in cp]
    cmd = [java, *vm(work, 3200), '-jar', turbine, '--output', header, '--sources', '@' + str(args),
            '--javacopts', '-source', '21', '-target', '21', '-XDturbine.noMethodParameters', '--',
            '--source_jars', *srcjars, '--system', system, '--classpath', *relative]
    if changed:
        stale = cmd.copy()
        stale[stale.index('--output') + 1] = work / 'stale.jar'
        stale[stale.index('--classpath') + 4:stale.index('--classpath') + 6] = [
            FRAME + 'turbine-combined/framework.jar', FRAME + 'repackaged-jarjar/turbine/framework.jar']
        result = subprocess.run(stale, cwd=out.parent, env=env, timeout=120, stdin=subprocess.DEVNULL,
                                capture_output=True)
        check(result.returncode == 1 and b'error: could not resolve GosPackageState' in result.stderr and
              not (work / 'stale.jar').exists(), 'stale framework unexpectedly accepted or wrong error')
        print('Stale framework headers rejected at GosPackageState')
    invoke(cmd, out.parent, env)
    print(work.name, len(sources), 'ordinary sources. Turbine', digest(header))
    if changed:
        # TurbineTransitiveJar embeds the random scratch path in .turbine dependency
        # records. Pin each emitted .class below, and use this actual jar for javac.
        check(digest(header) != digest(out / HEADER[4:]), 'unchanged candidate header')
    else:
        pinned(work, header.name, '59760b2ed5b82dbddfb44cc6c1c1f6bac3484f7120e6de254a86c67c427175f9')
    additional = []
    for jar in srcjars:
        with ZipFile(jar) as archive:
            for name in archive.namelist():
                if name.endswith('.java'):
                    dst = work / 'gen' / name
                    check(re.fullmatch(r'[a-zA-Z0-9_$/.-]+', name) and not name.startswith('/') and
                          '..' not in name and dst.resolve() == dst and not dst.exists(), 'source jar path')
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(archive.read(name))
                    additional.append(dst)
    with args.open('a') as fp:
        fp.writelines(str(k) + '\n' for k in additional)
    print(work.name, len(additional), 'generated sources. Compiling with both stock processors')
    javac = pinned(frozen, JDK + 'javac', '18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa')
    classes = work / 'classes'
    classes.mkdir()
    cmd = [javac, *('-J' + k for k in vm(work, 5800)), '-encoding', 'UTF-8', '-sourcepath', '', '-g',
           '-XDskipDuplicateBridges=true', '-XDstringConcat=inline', '-XDturbine.noMethodParameters',
           '-processorpath', os.pathsep.join(map(str, procpath)), *processors, *flags,
           '--system', system, '-classpath', os.pathsep.join(map(str, [header, *cp])),
           '-source', '21', '-target', '21', '-d', classes, '-s', work / 'anno', '@' + str(args)]
    invoke(cmd, work, env)
    print(work.name, len(list(classes.rglob('*.class'))), 'implementation classes')


def compare_classes(work, out):
    def inventory(paths):
        result = {}
        for jar in paths:
            with ZipFile(jar) as z:
                for k in z.namelist():
                    if k.endswith('.class'):
                        check(k not in result, 'duplicate class ' + k)
                        result[k] = sha256(z.read(k)).hexdigest()
        return result

    def compiled(directory):
        root = directory / 'classes'
        return {str(p.relative_to(root)): digest(p) for p in root.rglob('*.class')}

    def signature(table):
        return sha256(''.join(k + '=' + v + '\n' for k, v in sorted(table.items())).encode()).hexdigest()

    def compare(old, now, expected):
        missing = old.keys() - now.keys()
        added = now.keys() - old.keys()
        check(missing == {'com/android/internal/protolog/ProtoLogImpl_626280708' + suffix + '.class'
                          for suffix in ['', '$Cache']}, 'unexplained removal')
        count = sum(old[k] != now[k] for k in old.keys() & now.keys())
        check(count == expected and len(added) == 30, 'unexpected class changes')
        return added

    baseline = compiled(work / 'stock')
    new = compiled(work / 'candidate')
    shards = out / SERVICE[4:] / 'javac'
    check(len(baseline) == 7172 and signature(baseline) ==
          'ff923e1f7ad0cdb0d0a8075c25cdd2d74ce30056dbafcb770c379531a7431d85'
          and baseline == inventory(shards / f'services.core.unboosted.jar{i}' for i in range(43)),
          'implementation differs from the 43 stock shards')
    check(len(new) == 7200 and signature(new) ==
          '870b097e49dbd6d7cc8bae03962dffbeb1223eabed54a8ee2427789bc448b16a', 'candidate bytecode drift')
    headers = [inventory([work / d / 'services.jar']) for d in ('stock', 'candidate')]
    check(signature(headers[1]) == 'c9cad811b5793b9563598ebb1ff0a41e39457a965318f03fa25bc8f410283ee3',
          'candidate header class drift')
    check(compare(*headers, 15) == compare(baseline, new, 216), 'inconsistent new classes')
    print('Stock matches all 7,172 classes in 43 shards. Added 28 classes plus 2 ProtoLog name changes.')


def main(lab, prior):
    frozen, out, scratch, inventory = prepare(lab, prior)
    java = pinned(frozen, JDK + 'java', 'cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842')
    merge, cp, *other = inputs(frozen, out)
    tree = prior / 'tree'
    with tempfile.TemporaryDirectory(dir=scratch, prefix='check.') as folder:
        work = Path(folder)
        env = dict(PATH='/usr/bin:/bin', LC_ALL='C.UTF-8', HOME=folder, TMPDIR=folder)
        candidate(frozen, out, tree, inventory, work, env)
        for changed in (False, True):
            budget(work)
            dst = work / ('candidate' if changed else 'stock')
            dst.mkdir()
            framework(frozen, out, dst, env, java, merge, cp, changed)
            compile_module(frozen, out, tree, dst, env, java, cp, *other, changed)
        compare_classes(work, out)
        source['verify'](tree, 156, source['TREE'])


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('test.py OWNER_LAB SERVICES_SOURCE_RUN')
    os.umask(0o077)
    main(*(graph['path'](v) for v in sys.argv[1:]))
