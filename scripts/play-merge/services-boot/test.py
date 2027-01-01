"""Offline javac replay of the framework-minus-apex implementation, before jarjar."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

helper = Path(__file__).resolve().parents[1] / 'services-graph/test.py'
if sha256(helper.read_bytes()).hexdigest() != '9f7344ce01788490e24e1f5a6c11913335b2e394aecff2fe55ce53dcd387721c':
    raise ValueError('review services-graph')
g = runpy.run_path(str(helper))
check, pinned, source, soong, graph = (g[k] for k in ['check', 'pinned', 'source', 'soong', 'graph'])
BASE = g['BASE'] + 'framework-minus-apex/android_common/javac/'


def inputs(frozen, out, work):
    def resolve(n):
        return out / n[4:] if n.startswith('out/') else frozen / n

    def pinset(names, expected):
        m = sha256()
        for n in sorted(names):
            p = resolve(n)
            check(p.resolve(strict=True) == p and p.is_relative_to(out if n.startswith('out/') else frozen),
                  'aliased input')
            m.update(n.encode() + b'\n' + sha256(p.read_bytes()).digest())
        check(m.hexdigest() == expected, 'module input set')

    ninja = pinned(out, 'soong/build.lineage_tiro.5.ninja',
                   'c69aef3872177261da2d74d22e9cb3d2c711b3a4154c71d68993a37f27416699')
    rows = []
    with ninja.open() as fp:
        for line in fp:
            if line.startswith('m.framework-minus-apex_android_common.javacFlags = '):
                flags = line.split()[2:]
            if line.startswith('    annoDir = ' + BASE + 'shard'):
                rows.append(dict(next(fp).strip().partition(' =')[::2] for _ in range(11)))
    first = rows[0]
    check(len(rows) == 60 and first['javaVersion'].strip() == '21', 'shards')
    for i, row in enumerate(rows):
        check(all(row[k] == first[k] for k in ('bootClasspath', 'classpath', 'processorpath', 'processor',
                  'javaVersion', 'javacFlags')), 'different javac options')
        check(row['outDir'].strip() == BASE + f'shard{i}/classes' and
              row['srcJars'].strip() == (BASE + f'srcjars{i}.jar' if i >= 45 else ''), 'shard order')
    cp = first['classpath'].split()[1].split(':')
    proc = first['processorpath'].split()[1].split(':')
    system = resolve(first['bootClasspath'].split('=')[1])
    check(cp[0] == soong['HEADER'] + 'turbine-combined/framework.jar', 'wrong header')
    pinset(cp, '7aa4f93d1da15040198cae9f3541aa3e995afcc35b58d8bd825cdd08ddac6bf2')
    pinset(proc, '7256f158b4a7553b5cc19ccf794f8002c612c16680aaa926d1b5911e967dde48')
    pinset([str(k.relative_to(out.parent)) for k in system.rglob('*') if k.is_file()],
           'e3b483514ee0d04137b7121caabb76a94edb9ecd9036d9ba3df717a943b3d6a2')
    rsp = [BASE + f'framework.jar{i}.rsp' for i in range(60)]
    pinset(rsp, '0bb0a1e007ffbf139e106467be6c3643da0eb0184db8bedb4c0ada2eae20405b')
    ordinary = [resolve(k).read_text().split() for k in rsp]
    pinset(sum(ordinary, []), '22b0ff5af2fa5a0cb8007accd5d25bbdb1983a2611debe9429efae7942d3332f')
    groups = [{k: resolve(k) for k in group} for group in ordinary]
    jars = [row['srcJars'].strip() for row in rows[45:]]
    pinset(jars, 'c3cd7aa7a281f555f30451733683091b72197cbdf29fef155fd1dbc1e082db7f')
    for i, name in enumerate(jars, 45):
        with ZipFile(resolve(name)) as z:
            for n in z.namelist():
                if n.endswith('.java'):
                    dst = work / 'generated' / n
                    check(dst.is_relative_to(work / 'generated') and dst.resolve() == dst and
                          '..' not in n and not dst.exists(), 'source path')
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(z.read(n))
                    groups[i][n] = dst
    check(len(set().union(*groups)) == sum(map(len, groups)) == 9197, 'source count')
    options = ['-processorpath', ':'.join(str(resolve(n)) for n in proc), *first['processor'].split(),
               *flags, '--system', system]
    return ninja, list(map(resolve, cp)), options, groups


def compile_shard(javac, env, dst, paths, cp, options, stale=False):
    dst.mkdir()
    args = dst / 'sources'
    args.write_text(''.join(str(k) + '\n' for k in paths))
    classes = dst / 'classes'
    classes.mkdir()
    cmd = [javac, *('-J' + k for k in g['vm'](dst, 2500)), '-J-XX:TieredStopAtLevel=1',
           '-encoding', 'UTF-8', '-sourcepath', '', '-g',
           '-XDskipDuplicateBridges=true', '-XDstringConcat=inline', '-XDturbine.noMethodParameters',
           *options, '-classpath', os.pathsep.join(map(str, cp)),
           '-source', '21', '-target', '21', '-d', classes, '-s', dst / 'anno', '@' + str(args)]
    result = subprocess.run(cmd, cwd=dst.parent, env=env, timeout=180, capture_output=True, stdin=subprocess.DEVNULL)
    if stale:
        check(result.returncode == 1 and b'error: package android.app.compat.gms does not exist' in result.stderr
              and b'class GosPackageState' in result.stderr, 'stale header control')
        print('Stock headers reject candidate ActivityThread at GmsCompat and GosPackageState')
    elif result.returncode:
        print('javac errors', result.stderr.count(b'error:'))
        raise ValueError('javac failed in shard ' + dst.name)


def build(javac, env, dst, cp, options, groups):
    dst.mkdir()

    def run(i):
        # StaleDataclassProcessor resolves project-relative source names from the working directory.
        names = []
        for k, path in groups[i].items():
            name = k if k.startswith(('frameworks/', 'out/')) else BASE + f'shard{i}/srcjars/' + k
            target = dst / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            names.append(name)
        compile_shard(javac, env, dst / str(i), names, cp, options)

    with ThreadPoolExecutor(max_workers=3) as pool:
        for i, _ in enumerate(pool.map(run, range(len(groups)))):
            if i % 10 == 9 or i == len(groups) - 1:
                print(dst.name, i + 1, 'shards compiled', flush=True)


def candidate(frozen, out, tree, work, env, ninja, groups):
    core = source['CORE']
    for d in ('delta', 'aidl'):
        shutil.copytree(tree / core, work / d / core)
    flags, edges = soong['graph'](out)
    generated = soong['aidl'](out, frozen, work / 'aidl', flags, work, env)
    module = soong['HEADER']
    soong['turbine'](frozen, out, work, env, module, edges[module], True, generated)
    changed = pinned(work, 'new-framework.jar', '726f29e6d2d2a81a4bd0173d311e6f500a7079e4b4e8431f44ff8f2bd4367c55')
    pinned(work, 'new-relocated.jar', '8685b0d7198edc503db9ffc51e760b28365de78fb6020459483956eb1cbeb72f')
    # The javac shards resolve one another against the combined *unrelocated* header.
    merge = pinned(out, 'host/linux-x86/bin/merge_zips',
                   'a56e7f5fa508af92e91da0ce2674f70b4cb73fcf28ba1b3e4e3ba186739300a6')
    parts = []
    with ninja.open() as fp:
        for line in fp:
            if line.strip().startswith(module + 'turbine-combined/framework.jar:'):
                check(next(fp).strip() == 'g.java.combineJar $', 'merge rule')
                for row in fp:
                    if row.strip().startswith('|'):
                        break
                    parts.append(row.split()[0])
                break
    check(sha256(('\n'.join(parts) + '\n').encode()).hexdigest() ==
          '3ca38d06cfaf19d6e30c4addf1b50f104a98ceb9cb38288e1a798832f6cf4cf1', 'header inputs')
    for name, jar in [('control', out / parts[0][4:]), ('candidate', changed)]:
        combined = work / (name + '-combined.jar')
        g['invoke']([merge, '--ignore-duplicates', '-j', '-stripDir', 'META-INF/TRANSITIVE', '-stripFile',
                     'module-info.class', '-stripFile', 'META-INF/versions/*/module-info.class', combined,
                     jar, *(out / n[4:] for n in parts[1:])], work, env)
    pinned(work, 'control-combined.jar', 'c1312f88e9526149f4efa21bb64d10c73d63a1fc534da1c1a7dd354c6e98f08d')
    pinned(work, 'candidate-combined.jar', '1806bad4891cbc379a4c3c631ba86aee25648186bc3a52b87e1f6d6c3a2b5b9d')
    changes = {str(p.relative_to(tree)): p for p in sorted((tree / core).rglob('*.java'))}
    old = set().union(*groups)
    check(len(changes.keys() - old) == 54 and len(changes.keys() & old) == 55, 'source replacements')
    check(generated.keys() & old == {'android/app/IApplicationThread.java',
          'android/content/pm/IPackageInstallerSession.java', 'android/content/pm/IPackageManager.java'}, 'AIDL')
    changes.update(generated)
    groups = [{n: changes.pop(n, p) for n, p in group.items()} for group in groups]
    check(len(changes) == 57, 'additional sources')
    return combined, [*groups, changes]


def summary(root, count):
    data = {}
    for i in range(count):
        for name in ['classes', 'anno']:
            folder = root / str(i) / name
            for path in folder.rglob('*'):
                if path.is_file():
                    key = str(path.relative_to(folder))
                    check(key not in data, 'duplicate class or annotation output')
                    data[key] = g['digest'](path)
    return data


def signature(data, suffix):
    return sha256(''.join(k + '=' + v + '\n' for k, v in sorted(data.items())
                          if k.endswith(suffix)).encode()).hexdigest()


def jar_contents(path):
    with ZipFile(path) as z:
        names = [n for n in z.namelist() if not n.endswith('/') and n != 'META-INF/MANIFEST.MF']
        check(len(names) == len(set(names)), 'duplicate JAR entry')
        return {k: sha256(z.read(k)).hexdigest() for k in names}


def package(frozen, out, work, ninja, env, dst, count, profile=None):
    # Batch the two relocation passes, checking all resulting entries against stock.
    java = pinned(frozen, g['JDK'] + 'java', 'cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842')
    tool = pinned(out, 'host/linux-x86/framework/jarjar.jar',
                  'e66d49ed38d39cb2f0ea74435b4d0250b79a807e68fb1d5960a37c5b3f1a6853')
    merge = pinned(out, 'host/linux-x86/bin/merge_zips',
                   'a56e7f5fa508af92e91da0ce2674f70b4cb73fcf28ba1b3e4e3ba186739300a6')
    prefix = BASE.removesuffix('javac/')
    base = out / prefix[4:]
    repack = pinned(base, 'repackaged-jarjar/repackaging.txt',
                    '2c4e5cf5370de3e9e53bd51860ae4584ea635e8a4d178505a25287768edc9da1')
    rules = pinned(frozen, 'frameworks/base/framework-jarjar-rules.txt',
                   'f8be63fcaaef0c0677f9121443a942fd6b1509edbe61a71601dbdeae3f5e36b1')
    parts = []
    with ninja.open() as fp:
        for line in fp:
            if line.strip().startswith(prefix + 'combined/framework.jar:'):
                check(next(fp).strip() == 'g.java.combineJar $', 'implementation merge')
                for row in fp:
                    if row.strip().startswith('|'):
                        break
                    parts.append(row.split()[0])
                break
    check(parts[:60] == [prefix + f'repackaged-jarjar/javac-{i}/framework.jar' for i in range(60)], 'merge shards')
    deps = [out / n[4:] for n in parts[60:]]
    check(len(deps) == 115 and all(p.resolve() == p and p.is_relative_to(out) for p in deps)
          and sha256(''.join(g['digest'](p) for p in deps).encode()).hexdigest() ==
          'd95176c1ce08398c5697704d405b4849211bf59036cbf848cb503cff149c049f', 'implementation dependencies')

    def relocate(src, rule, target):
        g['invoke']([java, *g['vm'](work, 2700), '-DremoveAndroidCompatAnnotations=true', '-jar', tool, 'process',
                     rule, src, target, '1', '0'], work, env)

    local, relocated, combined, result = [dst / (s + '.jar') for s in ('local', 'repacked', 'combined', 'framework')]
    with ZipFile(local, 'x') as z:
        for i in range(count):
            root = dst / str(i) / 'classes'
            for path in sorted(root.rglob('*')):
                if path.is_file():
                    z.write(path, str(path.relative_to(root)))
    relocate(local, repack, relocated)
    local.unlink()
    g['invoke']([merge, '--ignore-duplicates', '-j', '-stripFile', 'module-info.class',
                 '-stripFile', 'META-INF/versions/*/module-info.class', combined, relocated, *deps], work, env)
    relocated.unlink()
    relocate(combined, rules, result)
    for path, orig, expected in [
            (combined, 'combined/framework.jar', '91ae1932bcec845c8d2548c41a7ff56282acb1560b5406dcc81d50e551fdc1f4'),
            (result, 'jarjar/framework.jar', '39e7c9da0e99f48a1dbf9596e431d6747e9530c76cd85d586ed8ffff1b8cf00e')]:
        actual = jar_contents(path)
        old = jar_contents(pinned(base, orig, expected))
        if count == 60:
            check(actual == old, 'stock packaging mismatch ' + orig)
        else:
            digest = ('fcc32b857a88e9118edb64bc1a554e034df6823604fac01e96e1377a3f4664d6' if path == combined else
                      '2a3b62901a04779126c3aa23f249d8b1a7d2afb9c659933b5935eb353f3773ce')
            if profile is not None:
                digest = profile[orig]
            check(signature(actual, '') == digest, 'unexpected packaged implementation ' + orig)
            compare(old, actual)
        print(dst.name, path.name, len(actual), 'payloads validated')
    combined.unlink()
    return result


def compare(old, new):
    check(old.keys() <= new.keys(), 'payload removed')
    added = new.keys() - old.keys()
    changed = {n for n in old if old[n] != new[n]}
    check(len(added) == 100 and len(changed) == 529 and all(n.endswith('.class') for n in added | changed),
          'class or processor metadata drift')


def verify_javac(out, dst, count, baseline, profile=None):
    data = summary(dst, count)
    if count == 60:
        expected = {}
        for i in range(count):
            for name in (f'framework.jar{i}', f'anno-{i}.srcjar'):
                contents = jar_contents(out / BASE[4:] / name)
                if name.endswith('.srcjar'):
                    check(contents.pop('list') == sha256(b'').hexdigest(), 'stock annotation source marker')
                check(not expected.keys() & contents.keys(), 'duplicate stock entries')
                expected.update(contents)
        check(data == expected and signature(data, '.class') ==
              '8868f914cb0be38e3b73eb900cc5223510a73291ae18195a0056fdcf171044ed', 'stock javac bytes')
    else:
        compare(baseline, data)
        pin = 'e9aa147c459841edbccbe19f5006edacb315c48d9a1d98eac7b9113291442c74'
        check(signature(data, '.class') == (profile['javac'] if profile is not None else pin), 'candidate javac bytes')
    print(dst.name, sum(k.endswith('.class') for k in data), 'javac classes validated')
    return data


def main(lab, prior, profile=None):
    check((lab / 'companion-lab/services-graph').is_dir(), 'prepare services-graph first')
    frozen, out, existing, _ = g['prepare'](lab, prior)
    scratch = existing.parent / 'services-boot'
    scratch.mkdir(mode=0o700, exist_ok=True)
    graph['path'](scratch)
    graph['private'](scratch)
    javac = pinned(frozen, g['JDK'] + 'javac', '18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa')
    tree = prior / 'tree'
    with tempfile.TemporaryDirectory(dir=scratch, prefix='check.') as folder:
        env = dict(PATH='/usr/bin:/bin', LC_ALL='C.UTF-8', HOME=folder, TMPDIR=folder)
        work = Path(folder)
        if profile is not None:
            profile['source']['stage'](tree, work / 'redacted')
            tree = work / 'redacted/tree'
        ninja, cp, options, groups = inputs(frozen, out, work)
        baseline = None
        for changed in (False, True):
            if changed:
                header, groups = candidate(frozen, out, tree, work, env, ninja, groups)
                compile_shard(javac, env, work / 'stale', [tree / source['CORE'] / 'android/app/ActivityThread.java'],
                              cp, options, stale=True)
                cp[0] = header
            dst = work / ('candidate' if changed else 'stock')
            build(javac, env, dst, cp, options, groups)
            baseline = verify_javac(out, dst, len(groups), baseline, profile)
            result = package(frozen, out, work, ninja, env, dst, len(groups), profile)
            if not changed:
                shutil.rmtree(dst)
        source['verify'](prior / 'tree', 156, source['TREE'])
        if profile is not None:
            manifest, files = profile['source']['transform'](prior / 'tree')
            check((tree.parent / 'inventory.json').read_bytes() == manifest and
                  {str(p.relative_to(tree)): p.read_bytes() for p in tree.rglob('*') if p.is_file()} == files,
                  'redacted tree changed during build')
        target = Path(tempfile.mkdtemp(dir=scratch, prefix='passed.'))
        result.rename(target / 'framework.jar')
        print('Validated disabled implementation in', target.name, 'before DEX and hidden-API processing')
        return target


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('test.py OWNER_LAB SERVICES_SOURCE_RUN')
    os.umask(0o077)
    main(*(graph['path'](v) for v in sys.argv[1:]))
