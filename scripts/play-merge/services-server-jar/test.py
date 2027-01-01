"""Replay the disabled system server through JarJar, lock injection and platform R8."""
import json
import os
import shlex
import shutil
import sys
import tempfile
from hashlib import sha256
from pathlib import Path
from runpy import run_path
from zipfile import ZipFile

here = Path(__file__).resolve().parent
if sha256((here / 'compile.py').read_bytes()).hexdigest() != '920c23adbcc1ce0f82b3de452a75d59616ec2b5dc2ff5098ecfc7c735c955381':
    raise ValueError('review compile helper')
compile_stage = run_path(str(here / 'compile.py'))
g = compile_stage['g']
check, pinned, digest, graph, budget = [g[k] for k in ('check', 'pinned', 'digest', 'graph', 'budget')]
CORE = g['SERVICE']
SERVICES = g['BASE'] + 'services/'
FINAL = SERVICES + 'services/android_common/'
BOOST = SERVICES + 'core/services.core.priorityboosted/android_common/'
HEADER = g['BASE'] + 'framework/android_common/'
HOST = 'out/host/linux-x86/'
LOCK = g['BASE'] + 'tools/locked_region_code_injection/lockedregioncodeinjection/linux_glibc_common/combined/lockedregioncodeinjection.jar'
RULES = 'frameworks/base/services/core/services-jarjar-rules.txt'
REPACK = CORE + 'repackaged-jarjar/repackaging.txt'
INJECT = BOOST + 'genrule.sbox.textproto'
BOOSTED = BOOST + 'gen/services.core.priorityboosted.jar'
RAW = [CORE + 'javac/services.core.unboosted.jar' + str(i) for i in range(43)]
STOCK = [CORE + x + '/services.core.unboosted.jar' for x in ('combined', 'jarjar')] + [
    BOOSTED] + [FINAL + x + '/services.jar' for x in ('combined', 'dex', 'aligned')]
CANDIDATE = [
    'fea680c82365305ea0b469a418934b887a8b18795a142ca5c22fdfa3b96366f3',
    '12e5d29b871ecaaefe079e3151c6868c97d15e0ca186b7e43a087a0e87d34d20',
    '90aadeba0740c0635457a6609705c9e9d685d33913874446077c169b2f317b7f',
    '1b28ce39b778ebeb81f8ce8f547ab077f97c94bb0419ed8061a8af0529afe04e',
    '6817ad9e9fe03ac78cdb91b8fd22ba9c63bccb9d309113561fdd1404134e9149',
    '6ab37dc5228d97a87f9e8fa7097476dde1560a1042ad7d8b5143b4dbc8f4bc1f',
]
TOOLS = ['framework/jarjar.jar', 'framework/r8.jar', 'bin/merge_zips', 'bin/soong_zip', 'bin/zipalign']
HEADERS = {
    HEADER + 'repackaged-jarjar/turbine/framework.jar': ('framework-repack.jar',
        'c5841098f4015809484704594263cea09bc23cedd3497b21c4c850d7b4dfc1e5'),
    HEADER + 'turbine-combined/framework.jar': ('framework.jar',
        'f9f0c2fd6a4b310a81fcf791fc19253827c22d0928a678241d65e4ab9e0e205e'),
}


def edges(frozen, out):
    pinned(out, 'host/linux-x86/lib64/libc++.so',
           'aab89aa18f9bec8e01c632b4230f4544fb6128b5d3df7ce6971c52b8c77bb11c')
    ninja = pinned(out, 'soong/build.lineage_tiro.8.ninja',
        '13c126af6021772ab2379ed8a6b53d880a3f7dde7007d05393ea84f2a27f598d')
    with ninja.open() as src:
        lines = [s.strip().removesuffix(' $') for i, s in enumerate(src, 1)
                 if 528710 <= i <= 528894 or 562735 <= i <= 563120]

    def combine(target):
        start = lines.index(target + ':') + 1
        check(lines[start] == 'g.java.combineJar', 'combine rule')
        stop = lines.index('| ${g.android.soong.java.config.MergeZipsCmd}', start)
        return lines[start + 1:stop]

    core, full = map(combine, [STOCK[0], STOCK[3]])
    check(core[:43] == [CORE + f'repackaged-jarjar/javac-{i}/services.core.unboosted.jar'
                       for i in range(43)] and full.count(BOOSTED) == 1, 'shard and priority edge')
    flags, = [s.split()[2:] for s in lines if s.startswith('r8Flags = ')]
    check(flags[:4] == ['-JDcom.android.tools.r8.enableListIterationRewriting=1',
                        '--min-api', '36', '--android-platform-build']
          and flags[-3:] == ['-dontoptimize', '-dontobfuscate', '--store-store-fence-constructor-inlining']
          and flags.count('--lib') == 30 and flags.count('-include') == 9
          and all(flags.count(x) == 1 for x in HEADERS), 'R8 flags')
    names = set(core + full + RAW + STOCK + [LOCK, RULES, REPACK, INJECT]
                + [HOST + t for t in TOOLS] + flags[5:-3:2])
    signature = sha256()
    inputs = {}
    for name in sorted(names):
        path = out / name[4:] if name.startswith('out/') else frozen / name
        check(path.resolve(strict=True) == path and path.is_file(), 'unexpected input ' + name)
        inputs[name] = path
        signature.update(name.encode() + b'\0' + bytes.fromhex(digest(path)))
    print('Stock pinned inputs', len(names), signature.hexdigest())
    check(signature.hexdigest() == 'd720a6236b6c3a2b9a1291d814556536b67109356850c96e21e9b25535ddb6b5', 'stock services input drift')
    cmd, = [shlex.split(json.loads(s.strip()[9:])) for s in inputs[INJECT].read_text().splitlines()
            if s.strip().startswith('command: ')]
    check(cmd[1::2] == ['--targets', '--pre', '--post', '-o', '-i'], 'injection arguments')
    return inputs, core, full, flags, cmd[1:7]


def entries(*jars):
    result = {}
    for jar in jars:
        with ZipFile(jar) as z:
            for f in z.infolist():
                if f.is_dir() or f.filename == 'META-INF/MANIFEST.MF':
                    continue
                check(f.filename not in result, 'duplicate entry ' + f.filename)
                result[f.filename] = sha256(z.read(f)).digest()
    return result


def replay(work, java, env, data, label):
    inputs, core, full, flags, locks = data
    dst = work / label
    if label == 'stock':
        dst.mkdir()
    changed = label == 'candidate'
    jarjar, r8, merge, zipper, align = [inputs[HOST + t] for t in TOOLS]
    budget(work)

    def run(*args):
        g['invoke'](args, dst, env)

    def combine(name, paths):
        result = dst / name
        run(merge, '--ignore-duplicates', '-j', '-stripFile', 'module-info.class',
            '-stripFile', 'META-INF/versions/*/module-info.class', result, *paths)
        return result

    def transform(rule, path, name):
        result = dst / name
        run(java, *g['vm'](dst, 1500), '-DremoveAndroidCompatAnnotations=true', '-jar', jarjar,
            'process', inputs[rule], path, result, '1', '0')
        return result

    def verify(index, path):
        print(label, path.name, digest(path))
        expected = CANDIDATE[index] if changed else digest(inputs[STOCK[index]])
        check(digest(path) == expected, 'mismatch ' + path.name)

    raw = dst / 'raw.jar'
    if changed:
        run(zipper, '-jar', '-o', raw, '-C', dst / 'classes', '-D', dst / 'classes')
    else:
        combine(raw.name, [inputs[n] for n in RAW])
    packed = transform(REPACK, raw, 'packed.jar')
    shard_index = entries(*(inputs[n] for n in core[:43]))
    packed_index = entries(packed)
    if changed:
        added = packed_index.keys() - shard_index.keys()
        lost = shard_index.keys() - packed_index.keys()
        print('Repacked additions', len(added), 'removed', len(lost), 'other changes',
              sum(packed_index[k] != shard_index[k] for k in shard_index.keys() & packed_index.keys()))
        check(len(added) == 30 and len(lost) == 2 and all('ProtoLogImpl_' in k for k in lost), 'delta')
    else:
        check(shard_index == packed_index, 'unsharded repackaging')
    deps = [inputs[n] for n in core[43:]]
    merged = combine('merged.jar', [packed, *deps])
    if not changed:
        check(entries(merged) == entries(inputs[STOCK[0]]), 'unsharded merge')
        merged = combine('sharded.jar', [inputs[n] for n in core])
    verify(0, merged)
    relocated = transform(RULES, merged, 'relocated.jar')
    verify(1, relocated)
    boosted = dst / 'boosted.jar'
    run(java, *g['vm'](dst, 1500), '-jar', inputs[LOCK], *locks, '-o', boosted, '-i', relocated)
    verify(2, boosted)
    before, after = entries(relocated), entries(boosted)
    check(before.keys() == after.keys(), 'lock pass lost entries')
    print('Lock transform changed', sum(before[k] != after[k] for k in after), 'entries')
    combined = combine('services.jar', [boosted if n == BOOSTED else inputs[n] for n in full])
    verify(3, combined)
    budget(work)
    replacements = {k: pinned(dst, *v) for k, v in HEADERS.items()} if changed else {}
    args = [replacements.get(n, inputs.get(n, n)) for n in flags[1:]]
    dex = dst / 'dex'
    dex.mkdir()
    run(java, *g['vm'](dst, 4096), '-Dcom.android.tools.r8.emitRecordAnnotationsInDex',
        '-Dcom.android.tools.r8.emitPermittedSubclassesAnnotationsInDex', '-' + flags[0][2:],
        '-jar', r8, *args, '-injars', combined, '--output', dex, '--no-data-resources',
        '-printmapping', dst / 'mapping', '-printconfiguration', dst / 'configuration',
        '-printusage', dst / 'unused', '--deps-file', dst / 'deps')
    classes = dst / 'classes.dex.jar'
    run(zipper, '--ignore_missing_files', '--quiet', '-L', '0', '-o', classes,
        '-C', dex, '-f', dex / 'classes*.dex')
    result = dst / 'dex.jar'
    run(merge, '-D', '-stripFile', '**/*.class', '-stripFile', 'META-INF/**/*.kotlin_module',
        '-stripFile', '**/*.kotlin_builtins', result, classes, combined)
    verify(4, result)
    aligned = dst / 'aligned.jar'
    run(align, '-f', '-p', '4', result, aligned)
    run(align, '-c', '-p', '4', aligned)
    verify(5, aligned)


def locks(work, java, env, data):
    inputs, _, _, _, args = data
    reporter = pinned(here, 'LockCalls.java',
        'f46168d484952faa76b08556ffabf7cdcd0827d92b65449758f59664ee5f686e')
    jars = [work / label / name for label in ('stock', 'candidate')
            for name in ('relocated.jar', 'boosted.jar')]
    g['invoke']([java, *g['vm'](work, 512), '--class-path', inputs[LOCK],
                 reporter, args[3], args[5], *jars], work, env)


def inventory(jar):
    descriptors = run_path(str(pinned(here.parent, 'services-boot-dex/test.py',
        '6addf13030895684385be760ce1e7c03c576be4ce0982c9cbb5267b8b5cf15d6')))['descriptors']
    names = set()
    resources = entries(jar)
    with ZipFile(jar) as z:
        check(len(z.namelist()) == len(set(z.namelist())), 'duplicate output entry')
        resources['META-INF/MANIFEST.MF'] = sha256(z.read('META-INF/MANIFEST.MF')).digest()
        ids = [name for name in z.namelist() if name.endswith('.dex')]
        check(ids == ['classes.dex', 'classes2.dex', 'classes3.dex'], 'DEX partition')
        for name in ids:
            classes, sizes = descriptors(z.read(name))
            check(not names.intersection(classes), 'cross-dex duplicate')
            names.update(classes)
            del resources[name]
            print(name, 'type/proto/field/method/class', *sizes)
    print('Class definitions', len(names), 'other payloads', len(resources))
    return names, resources


def main(lab, prior, redacted):
    frozen, out, _, original = g['prepare'](lab, prior)
    base = lab / 'companion-lab'
    check(redacted.parent == base / 'services-privacy', 'privacy stage')
    scratch = base / 'services-server-jar'
    scratch.mkdir(mode=0o700, exist_ok=True)
    for d in (scratch, redacted):
        graph['path'](d)
        graph['private'](d)
    check(not (out.is_relative_to(scratch) or scratch.is_relative_to(out)), 'overlap')
    java = pinned(frozen, g['JDK'] + 'java',
                  'cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842')
    data = edges(frozen, out)
    with tempfile.TemporaryDirectory(dir=scratch, prefix='check.') as tmp:
        work = Path(tmp)
        env = dict(PATH='/usr/bin:/bin', LC_ALL='C.UTF-8', HOME=tmp, TMPDIR=tmp)
        replay(work, java, env, data, 'stock')
        budget(work)
        compile_stage['regenerate'](work, frozen, out, java, env, redacted, original)
        replay(work, java, env, data, 'candidate')
        locks(work, java, env, data)
        before, prior_files = inventory(work / 'stock/aligned.jar')
        result = work / 'candidate/aligned.jar'
        after, files = inventory(result)
        check(prior_files == files and len(after - before) == 15 and len(before - after) == 3,
              'DEX payload delta')
        check(b'Lcom/android/server/pm/GosPackageStatePmHooks;' in after and
              not any(n.startswith((b'Lcom/android/server/pm/ext/GmsCoreHooks',
                                    b'Lcom/android/server/pm/ext/GmsCompatPkgParsingHooks'))
                      for n in after), 'unexpected reachability')
        edges(frozen, out)
        retain = Path(tempfile.mkdtemp(dir=scratch, prefix='passed.'))
        result.chmod(0o600)
        result.rename(retain / 'services.jar')
        print('Verified private artifact', retain.name + '/services.jar')


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit('test.py OWNER_LAB SERVICES_SOURCE_RUN SERVICES_PRIVACY_RUN')
    os.umask(0o077)
    main(*(graph['path'](v) for v in sys.argv[1:]))
