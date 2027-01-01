"""Targeted Java replay of the Android 16 ConnectivityService pre-jarjar module."""
from hashlib import sha256
from pathlib import Path
import mmap
import os
import runpy
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
MODULE = 'service-connectivity-pre-jarjar'
INTER = Path('soong/.intermediates')
SERVICE = Path('packages/modules/Connectivity/service')
SOURCE = SERVICE / 'src/com/android/server/ConnectivityService.java'
VARIANT = INTER / SERVICE / MODULE / 'android_common_apex31'
SYS = INTER / 'build/soong/java/core-libraries/core-module-lib-stubs-system-modules/android_common/system'
CLASS = 'com/android/server/ConnectivityService'


def require(condition, detail):
    if not condition:
        raise ValueError('Review changed input or result: ' + detail)


def digest(path):
    with path.open('rb') as stream:
        h = sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
        return h.hexdigest()


def fileset(paths, tree, out, expected):
    h, result = sha256(), []
    for name in paths:
        root = out if name.startswith('out/') else tree
        path = root / name.removeprefix('out/')
        require(path.resolve(strict=True) == path and path.is_relative_to(root), 'file location')
        h.update((name + ' ' + digest(path) + '\n').encode())
        result.append(path)
    require(h.hexdigest() == expected, 'ordered file contents')
    return result


def classpath(out):
    # Read one literal javac variable block. Never evaluate build commands.
    prefix = b'    description = ${m.service-connectivity-pre-jarjar_android_common_apex31.moduleDesc}javac$'
    with (out / 'soong/build.lineage_tiro.8.ninja').open('rb') as stream, \
            mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as graph:
        i = graph.find(prefix)
        require(i >= 0 and graph.find(prefix, i + 1) == -1, 'javac description')
        end = graph.find(b'\n\n', i, i + 128 * 1024)
        require(end > i, 'javac variables')
        block = graph[i:end + 1]
    require(sha256(block).hexdigest() ==
            '6eb6a8b9e328779ff70c2525b1bed6999ab7418ea5fb66c819daff3d361e4291', 'javac variables')
    paths = block.decode().splitlines()[5].removeprefix('    classpath = -classpath ').split(':')
    require(len(paths) == 131 and all(p.startswith('out/soong/.intermediates/')
                                    and p.endswith('.jar') for p in paths), 'classpath')
    return fileset(paths, None, out, '355d88ecb843629c36a748f96de467ff019900bdca56a0f4fa44dc1ad89c9d04')


def inputs(tree, out):
    jdk = tree / 'prebuilts/jdk/jdk21/linux-x86'
    jar = out / VARIANT / 'javac' / (MODULE + '.jar')
    rsp = jar.with_suffix('.jar.rsp')
    apt = out / VARIANT / 'turbine-apt/turbine-apt-sources.jar'
    for file, expected in (
        (jdk / 'bin/javac', '18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa'),
        (jdk / 'bin/javap', '1092ec926f284417f617bf7fb1d9b5d7933d778aac5f99f5293341930e128aaf'),
        (jdk / 'lib/modules', '4bddbec43a2fbf497528b9b0227a285e80c015c825921dc7a4181bdb4176ad36'),
        (out / SYS / 'lib/modules', 'dc4181d4f9e15f59e3d8d5a879aab763b11ff226c5c511c6abd64437bfc2b10f'),
        (out / SYS / 'lib/jrt-fs.jar', 'a4be90296718af401080e1a2d83d786b144e170d8d8428be70d3ebf0bbe3c7e3'),
        (out / SYS / 'release', 'b1628ea3dcdf378a655bdc0433c5289ad6a91c16be1976f34e2aaa3920005238'),
        (jar, '6897edd3183b2ce49a284efec02536b091d077c41dbeacd4c88143360d6701ae'),
        (rsp, 'd86cc883bdba7c8fb43f56add19e147bd44511d80765212d73cd59b51af4b3d6'),
        (apt, 'fc503dd74d0add4a88a492388ee56f46e71ecd117dbac8177c0846d2d44f5221'),
    ):
        require(digest(file) == expected, file.name)
    with zipfile.ZipFile(apt) as generated:
        require(not any(n.endswith('.java') for n in generated.namelist()), 'generated sources')
    sources = fileset(rsp.read_text().split(), tree, out,
                      'a3b35ffee9a3254cd09d50a07b93d428c7dbe0e14834cadc56b4d51a4158e7d8')
    require(len(sources) == 65 and sources.count(tree / SOURCE) == 1, 'javac sources')
    return jdk, jar, sources, classpath(out)


def run(tree, out, tmp):
    jdk, jar, sources, cp = inputs(tree, out)
    candidate = runpy.run_path(str(HERE / 'candidate.py'))['candidate']((tree / SOURCE).read_text())
    require(sha256(candidate.encode()).hexdigest() ==
            'b11ee0e8c42ae377eb72155e935b90982127b8ddce8a0488d10c3937e061469c', 'candidate')
    edited = tmp / SOURCE.name
    edited.write_text(candidate)
    require(all(':' not in str(f) for f in cp), 'classpath separator')
    vm = ['-J-Xmx1536m', '-J-XX:ActiveProcessorCount=2', '-J-XX:+UseSerialGC',
          '-J-XX:-UsePerfData', '-J-Djava.io.tmpdir=' + str(tmp), '-J-Duser.home=' + str(tmp)]

    def invoke(tool, arguments):
        try:
            proc = subprocess.run([jdk / 'bin' / tool, *vm, *arguments], cwd=tmp,
                                  env={'HOME': str(tmp), 'TMPDIR': str(tmp), 'LC_ALL': 'C.UTF-8'},
                                  stdout=subprocess.PIPE, timeout=120)
        except subprocess.TimeoutExpired:
            sys.exit(tool + ' timed out')
        require(proc.returncode == 0, tool)
        return proc.stdout.decode()

    def build(name, group):
        dest = tmp / name
        dest.mkdir()
        invoke('javac', ['-encoding', 'UTF-8', '-sourcepath', '', '-g', '-XDskipDuplicateBridges=true',
                         '-XDstringConcat=inline', '-XDturbine.noMethodParameters', '-proc:none',
                         '-g:source,lines', '-Xlint:-dep-ann', '--system', out / SYS,
                         '-classpath', os.pathsep.join(map(str, cp)), '-source', '21', '-target', '21',
                         '-d', dest, *group])
        return {file.relative_to(dest).as_posix(): file for file in dest.rglob('*.class')}

    stock = build('stock', sources)
    with zipfile.ZipFile(jar) as z:
        require(stock.keys() == {n for n in z.namelist() if n.endswith('.class')}, 'stock inventory')
        require(all(file.read_bytes() == z.read(n) for n, file in stock.items()), 'stock bytecode')
    print(f'PASS {len(stock)} stock classes match Android module byte for byte', flush=True)
    patched = build('candidate', [edited if p == tree / SOURCE else p for p in sources])
    require(stock.keys() == patched.keys(), 'candidate inventory')
    delta = sorted(n for n in stock if digest(stock[n]) != digest(patched[n]))
    require(CLASS + '.class' in delta and all(n == CLASS + '.class' or n.startswith(CLASS + '$')
                                             for n in delta), 'unexpected changed classes')

    def api(classes):
        text = invoke('javap', ['-protected', '-s', *(classes[n] for n in delta)])
        require(text.count('Compiled from "ConnectivityService.java"') == len(delta), 'javap inventory')
        return text

    require(api(stock) == api(patched), 'public/protected signatures')
    print(f'PASS {len(delta)} changed class files in ConnectivityService, same public/protected API')

    # Verify the compiled references, including overloaded method descriptors.
    code = invoke('javap', ['-p', '-c', patched[CLASS + '.class']])
    agent = 'com/android/server/connectivity/NetworkAgentInfo'
    link = 'Landroid/net/LinkProperties;'
    update = f'// Method updateLocalNetworkAddresses:({link}{link}L{agent};)V'
    cleanup = f'// Method removeObsoleteLocalDns:(L{agent};{link}{link})V'
    require(code.count(update) == 2 and code.count(cleanup) == 1, 'update and cleanup calls')
    body = code.split('  private void removeObsoleteLocalDns(', 1)[1].split('\n\n', 1)[0]
    for method in ('isCreated', 'isDestroyed'):
        require(body.count(f'// Method {agent}.{method}:()Z') == 1, 'agent lifecycle')
    require(body.count('// Method com/android/server/BpfNetMaps.removeLocalNetAccess:'
                       '(ILjava/lang/String;Ljava/net/InetAddress;II)V') == 3, 'DNS removals')
    print('PASS both callers, cleanup, agent lifecycle and three BPF removal call sites')


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit('usage: python3 -IB compile.py FROZEN_ANDROID_ROOT STOCK_OUT PRIVATE_SCRATCH')
    tree, out, scratch = (Path(p).resolve(strict=True) for p in sys.argv[1:])
    require(not any(scratch.is_relative_to(root) for root in (tree, out)), 'scratch overlaps inputs')
    require(scratch.stat().st_uid == os.getuid() and scratch.stat().st_mode & 0o022 == 0, 'scratch')
    with tempfile.TemporaryDirectory(dir=scratch) as work:
        require(Path(work).stat().st_mode & 0o077 == 0, 'private temporary directory')
        run(tree, out, Path(work))
