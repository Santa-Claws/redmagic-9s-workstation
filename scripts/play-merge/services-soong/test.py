"""Replay the stock header edge and a disabled framework delta without running Ninja."""
from hashlib import sha256
import os
import json
from pathlib import Path
from runpy import run_path
import shutil
from subprocess import run
import sys
from tempfile import mkdtemp
from zipfile import ZipFile, ZIP_DEFLATED

VERIFY = run_path(str(Path(__file__).resolve().parents[1] / 'sdk-joint/overlay.py'))['verify']
FRAME = 'frameworks/base/'
CORE = FRAME + 'core/java/'
LOC = FRAME + 'location/java/'
HEADER = 'out/soong/.intermediates/' + FRAME + 'framework-minus-apex-headers/android_common/'
LOCATION = 'out/soong/.intermediates/' + FRAME + 'location/framework-location.impl/android_common/'


def check(ok, why):
    if not ok:
        raise ValueError(why)


def pin(path, expected):
    check(path.is_file() and sha256(path.read_bytes()).hexdigest() == expected, path.name)
    return path


def packaging(frozen, out):
    for folder, expected in {
        '': 'f95a59c2547b7683b552e9da967217533ce8073f8f8f46af1a6ffb6057dd6459',
        'core/java': 'b4159c828a0602aa40d4e1d208794b0f684b002e3079329a407af8fa57521963',
        'location': '91aa34e925f67b3c0956495b6a68b1a9358b661af47989f232558aede07d41a9',
        'api': '0150b186f0a10d14e544c9b08e700eec517a9d45d9a0e1afde9066891e1a0c51',
        'services/core': '3539d8cd52add6033d1353537dbeb98b43fdad61629cf3260db03bde3ca71828',
        'services': 'd5c851ce2c471b90b191b05229af44e94da751784b82d2025cbbbb1a00dff86d',
    }.items():
        pin(frozen / FRAME / folder / 'Android.bp', expected)
    pin(frozen / 'build/soong/scripts/check_boot_jars/package_allowed_list.txt',
        'bb71bcb692fd350292accebf3ce11e8416ad573ea52d8efebc868f57e09a1ce4')
    variables = json.loads((out / 'soong/soong.lineage_tiro.variables').read_bytes())
    config = json.loads((out / 'soong/dexpreopt-lineage_tiro.config').read_bytes())
    for d in variables, config:
        check({'platform:framework-minus-apex', 'platform:framework-location'} <= set(d['BootJars']), 'boot jars')
    check('platform:framework-minus-apex:platform:framework' in variables['ConfiguredJarLocationOverrides'],
          'framework stem')
    check('platform:services' in config['SystemServerJars'], 'services')


def headers(tmp, stem, added_count, changed_count):
    with ZipFile(tmp / ('control-' + stem)) as stock, ZipFile(tmp / ('new-' + stem)) as new:
        def classes(jar):
            names = [n for n in jar.namelist() if n.endswith('.class')]
            check(len(names) == len(set(names)), 'duplicate headers')
            return set(names)
        old = classes(stock)
        current = classes(new)
        added = current - old
        check(old <= current and len(added) == added_count, stem + ' header names')
        check(sum(stock.read(n) != new.read(n) for n in old) == changed_count, stem + ' changed headers')
        # Sufficient subset of the two pinned android and com.android package patterns.
        check(all(n.startswith(('android/', 'com/android/')) for n in added), 'boot package')
        if stem == 'framework-location.jar':
            # Transitive metadata contains the private absolute header path.
            n = 'android/location/HookedLocationManager.class'
            check(added == {n} and sha256(new.read(n)).hexdigest() ==
                  '934d54cfbe0c4d8ad7a1d9ec0b35bb29ab843ae3137dbaabd9a38e40a947052c', 'location header')
        else:
            pin(tmp / ('new-' + stem), '726f29e6d2d2a81a4bd0173d311e6f500a7079e4b4e8431f44ff8f2bd4367c55'
                if stem == 'framework.jar' else '8685b0d7198edc503db9ffc51e760b28365de78fb6020459483956eb1cbeb72f')
        print(stem, len(old), 'original headers,', added_count, 'new,', changed_count, 'changed')
        return added


def graph(out):
    # Do not execute graph commands. Parse only known argument lists from pinned edges.
    with (out / 'soong/build.lineage_tiro.5.ninja').open() as f:
        flags = set()
        edges = {}
        for line in f:
            if line.startswith('    command = rm -rf ' + HEADER + 'gen/aidl/aidl'):
                flags.add(line.split("FLAGS='")[1].split("'")[0])
            if line.startswith('    turbineFlags = --source_jars @' + HEADER + 'turbine/srcjars.rsp '):
                check(sha256(line.encode()).hexdigest() == '6aa62d63585ab23bacfe73ce122dbda6f6db9d6016f6ca91a9b4c8a622d62ab4', 'framework flags')
                edges[HEADER] = line.split()
            if line.startswith('    turbineFlags = --source_jars ' + LOCATION + 'gen/aidl/') and '--processors' not in line:
                check(sha256((line.strip()+'\n').encode()).hexdigest() == '9390beb090fb09da2243a073718b69a1f1eb6fe8577f2a8ec85beb4da8b2d770', 'location flags')
                edges[LOCATION] = line.split()
    check(len(flags) == 1 and len(edges) == 2, 'missing or different edges')
    s = flags.pop()
    check(sha256((s+'\n').encode()).hexdigest() == '3935bf778d90631bc6eda24be3b2631e1dcfdd742cf99778e1ce6e066da733fb', 'aidl flags')
    return s.split(), edges


def aidl(out, frozen, tree, flags, tmp, env):
    exe = pin(out / 'host/linux-x86/bin/aidl', '2f7c4260143406ab7feb9cf7e27fd6746f512b71250d30e76d271a9f0dcf6324')
    for src in (frozen / CORE).rglob('*.aidl'):
        dest = tree / src.relative_to(frozen)
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
    # Same order as stock, with the merged core source root replacing stock.
    opts = ['-I' + str(frozen / arg[2:]) if arg.startswith('-I') and arg != '-I' + CORE.rstrip('/') else arg for arg in flags]
    generated = {}
    for name in sorted((tmp / 'delta').rglob('*.aidl')):
        rel = name.relative_to(tmp / 'delta')
        java = rel.relative_to(CORE).with_suffix('.java')
        dest = tmp / 'java' / java
        dest.parent.mkdir(parents=True, exist_ok=True)
        run([exe, *opts, rel, dest], cwd=tree, env=env, timeout=30, check=True)
        if dest.is_file() and dest.stat().st_size:
            generated[str(java)] = dest
    check(len(generated) == 6, 'unexpected AIDL interface count')
    return generated


def update_jars(jars, generated, tmp):
    replaced = set()
    for i, path in enumerate(jars):
        if '/gen/aidl/' not in str(path):
            continue
        with ZipFile(path) as src:
            names = set(src.namelist()) & generated.keys()
            if not names:
                continue
            check(not replaced & names, 'duplicate generated source')
            replaced.update(names)
            jars[i] = tmp / path.name
            with ZipFile(jars[i], 'x', ZIP_DEFLATED) as dst:
                for n in src.namelist():
                    dst.writestr(n, generated[n].read_bytes() if n in names else src.read(n))
    check(replaced == {'android/app/IApplicationThread.java', 'android/content/pm/IPackageInstallerSession.java',
                       'android/content/pm/IPackageManager.java'}, 'interface replacements')
    return [p for n,p in generated.items() if n not in replaced]


def combine(out, frozen, tmp, env, java, target, changed):
    merge = pin(out/'host/linux-x86/bin/merge_zips', 'a56e7f5fa508af92e91da0ce2674f70b4cb73fcf28ba1b3e4e3ba186739300a6')
    jarjar = pin(out/'host/linux-x86/framework/jarjar.jar', 'e66d49ed38d39cb2f0ea74435b4d0250b79a807e68fb1d5960a37c5b3f1a6853')
    rules = pin(frozen / FRAME / 'framework-jarjar-rules.txt', 'f8be63fcaaef0c0677f9121443a942fd6b1509edbe61a71601dbdeae3f5e36b1')
    inputs = []
    with (out/'soong/build.lineage_tiro.5.ninja').open() as f:
        for line in f:
            if line.strip().startswith(HEADER+'turbine-combined/framework.jar:'):
                check(next(f).strip() == 'g.java.combineJar $', 'merge edge')
                for part in f:
                    if part.strip().startswith('|'):
                        break
                    inputs.append(part.split()[0])
                break
    check(sha256(('\n'.join(inputs)+'\n').encode()).hexdigest() ==
          '3ca38d06cfaf19d6e30c4addf1b50f104a98ceb9cb38288e1a798832f6cf4cf1', 'merge inputs')
    result = tmp / 'combined.jar'
    final = tmp / ('new-relocated.jar' if changed else 'control-relocated.jar')
    run([merge, '--ignore-duplicates', '-j', '-stripDir', 'META-INF/TRANSITIVE', '-stripFile',
         'module-info.class', '-stripFile', 'META-INF/versions/*/module-info.class', result,
         target, *(out/n[4:] for n in inputs[1:])], cwd=tmp, env=env, timeout=60, check=True)
    if not changed:
        pin(result, 'c1312f88e9526149f4efa21bb64d10c73d63a1fc534da1c1a7dd354c6e98f08d')
    run([java, '-Xmx1500m', '-XX:ActiveProcessorCount=4', '-XX:-UsePerfData', '-XX:-CreateCoredumpOnCrash', '-XX:ErrorFile='+str(tmp/'jvm-%p.err'), '-Djava.io.tmpdir='+str(tmp),
         '-DremoveAndroidCompatAnnotations=true', '-jar', jarjar, 'process', rules, result, final, '1', '0'],
        cwd=tmp, env=env, timeout=150, check=True)
    result.unlink()
    if not changed:
        pin(final, '641a61c3565f2ed6f325b847ebaf0019c118ad1ff6ebc6537769567416df5d02')
    print(final.name, sha256(final.read_bytes()).hexdigest())


def turbine(frozen, out, tmp, env, module, flags, changed, generated):
    java = pin(frozen / 'prebuilts/jdk/jdk21/linux-x86/bin/java', 'cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842')
    jar = pin(out / 'host/linux-x86/framework/turbine.jar', 'fff445d991d1a116d6436d0fcf7975a9963ae3579bb345bff19904867a87e209')
    def resolve(name):
        return out / name[4:] if name.startswith('out/') else frozen / name

    core = module == HEADER
    name = 'framework.jar' if core else 'framework-location.jar'
    orig = resolve(module + 'turbine/' + name)
    pin(orig, '8adfc3700fe27a8224e0a9b3dc6814ed3ea4f4fe6ea019c89f5cfb3da8c3ed56' if core else '1c458c6a2e37b5e6be144763d23fa1de95046bd752154b89d53647fae22fcbe8')
    rsp = pin(Path(str(orig)+'.rsp'), '5bc38d6c4bf0b9b48715dd02f15418649343a403c684d25f76a32ec9c54979da' if core else '345ae2c0750ab29061f816042a1a4c8364c47000360feb92febdded15b98031d')
    paths = {n:resolve(n) for n in rsp.read_text().split()}
    if core:
        srcs = pin(resolve(flags[3][1:]), '623643ff2524a6a1691059305d7c5eb66e1f3fec6ff1ec8f50c71f7a1979f5dc')
        jars = list(map(resolve, srcs.read_text().split()))
    else:
        jars = list(map(resolve, flags[3:flags.index('--system')]))
    system = resolve(flags[flags.index('--system')+1])
    cp = list(map(resolve, flags[flags.index('--classpath')+1:]))
    extra = []
    if changed:
        for p in sorted((tmp / 'delta' / (CORE if core else LOC)).rglob('*.java')):
            key = str(p.relative_to(tmp / 'delta'))
            check((key in paths) == (frozen/key).exists(), 'unexpected filegroup exclusion ' + key)
            paths[key] = p
        if core:
            extra = update_jars(jars, generated, tmp)
        else:
            check(cp[-1] == resolve(HEADER+'jarjar/turbine/framework.jar'), 'headers')
            cp[-1] = tmp / 'new-relocated.jar'
    prefix = 'new-' if changed else 'control-'
    target = tmp / (prefix+name)
    args = tmp / (prefix+name+'.rsp')
    args.write_text(''.join(str(p)+'\n' for p in [*paths.values(), *extra]))
    print(prefix + name, len(paths), 'sources,', len(jars), 'source jars,', len(cp), 'classpath entries', flush=True)
    cmd = [java, '-Xmx3200m', '-XX:ActiveProcessorCount=4', '-XX:-UsePerfData', '-XX:-CreateCoredumpOnCrash', '-XX:ErrorFile='+str(tmp/'jvm-%p.err'), '-Djava.io.tmpdir='+str(tmp),
         '-jar', jar, '--output', target, '--sources', '@'+str(args), '--javacopts', '-source', '21',
         '-target', '21', '-XDturbine.noMethodParameters', '--', '--source_jars', *jars, '--system', system,
         '--classpath', *(p.relative_to(out.parent) if p.is_relative_to(out) else p for p in cp)]
    if changed and not core:
        # Rebuilding location against an old core would silently invalidate this test.
        stale = cmd.copy()
        stale[stale.index('--output')+1] = tmp / 'stale.jar'
        stale[-1] = tmp / 'control-relocated.jar'
        result = run(stale, cwd=out.parent, env=env, timeout=60, capture_output=True)
        check(result.returncode == 1 and b'error: symbol not found android.content.pm.GosPackageState'
              in result.stderr, 'unexpected stale location result')
        print('stale core rejected at GosPackageState')
    run(cmd, cwd=out.parent, env=env, timeout=240, check=True)
    if core or not changed:
        print(target.name, sha256(target.read_bytes()).hexdigest())
    if not changed:
        check(target.read_bytes() == orig.read_bytes(), 'stock header mismatch')

    if core:
        combine(out, frozen, tmp, env, java, target, changed)


def main(lab, out, candidate):
    os.umask(0o077)
    frozen = lab/'frozen'
    root = lab/'companion-lab/services-soong'
    check(root.resolve(strict=True)==root and root.stat().st_uid == os.getuid()
          and root.stat().st_mode & 0o777 == 0o700, 'private scratch required')
    tmp = Path(mkdtemp(dir=root, prefix='run.'))
    env = dict(PATH='/usr/bin:/bin', LC_ALL='C.UTF-8', TMPDIR=str(tmp), HOME=str(tmp))
    print(tmp.name, flush=True)
    VERIFY(candidate/'tree', 123, '563f7d8e58af561685228fe4cc5956bbab5caaf472153080295a86c8aae670ad')
    VERIFY(candidate/'src', 37, '8224f5749db0c17936eea7bbd7d4fafe3ac96da2bc2e5633ba2107d5598b5529')
    packaging(frozen, out)
    delta = shutil.copytree(candidate/'tree', tmp/'delta')
    (delta / CORE / 'Android.bp').unlink()
    shutil.copytree(candidate/'src', delta / FRAME / 'services/core/java')
    resolver = Path(CORE) / 'android/content/ContentResolver.java'
    check((delta / resolver).read_bytes() == (frozen / resolver).read_bytes(), 'resolver differs')
    (delta / resolver).unlink()
    VERIFY(delta, 158, 'da3cd8f3565516fc6d94f46c06d579ef71aaf59e57b02a310538b51fe312cb00')
    flags, edges = graph(out)
    generated = aidl(out, frozen, shutil.copytree(delta / 'frameworks', tmp/'aidl/frameworks').parent, flags, tmp, env)
    def generated_body(path):
        return [line for line in path.read_bytes().splitlines(keepends=True) if not line.startswith(b' * Using: ')]
    for n, path in generated.items():
        check(generated_body(path) == generated_body(candidate / 'gen' / n), 'different AIDL output ' + n)
    for module in HEADER, LOCATION:
        for changed in False, True:
            turbine(frozen, out, tmp, env, module, edges[module], changed, generated)
    core = headers(tmp, 'framework.jar', 91, 43)
    check(core == headers(tmp, 'relocated.jar', 91, 43), 'relocation drift')
    check(not core & headers(tmp, 'framework-location.jar', 1, 0), 'overlapping additions')


if __name__ == '__main__':
    main(*(Path(p).resolve(strict=True) for p in sys.argv[1:]))
