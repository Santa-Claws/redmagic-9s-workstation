"""Private, source-only staging of the disabled, stock-location profile."""
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
from runpy import run_path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'services-no-location/test.py'
if sha256(SOURCE.read_bytes()).hexdigest() != 'd4019f4cb987f32f39532948de829d1a1ac47d0f2f95d85efc8b9003c94f6154':
    raise ValueError('review no-location generator')
profile = run_path(str(SOURCE))
check, pinned, verify = (profile[k] for k in ('check', 'pinned', 'verify'))
API = ROOT / 'api-replay'
replay = run_path(str(pinned(API, 'replay.py', '737b52291cda753c28ba58568c9c13808d5a486292a0cf70cf3f984e1afea3b6')))
graph = run_path(str(pinned(ROOT / 'graph', 'run.py', '4f678a956b211e215f9724029a3ad5ac0d4d306bf805f362dba95647acbac5b0')))
g = replay['extract']
CORE = 'frameworks/base/core/java/'
SERVICE = 'frameworks/base/services/core/java/'
TREE = '300fa75f764e643d97e9fc18f87c71b8eb969bd88d3a4dc56e140054ce6cc63b'
INVENTORY = '638aae0333a8d04dfdf6bfe2303ab5ee6be0e566ab85c78b973152fc6b0f6dc7'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def stage(frozen, prior, work):
    core = verify(prior / 'tree', 121, '900affd20b8a6366275c99157715f1da9530b4e33f2bd9af5fa98a89649a9e6f')
    srv = verify(prior / 'src', 37, '8224f5749db0c17936eea7bbd7d4fafe3ac96da2bc2e5633ba2107d5598b5529')
    resolver = CORE + 'android/content/ContentResolver.java'
    check(digest(frozen / resolver) == digest(prior / 'tree' / resolver), 'stock resolver mismatch')
    files = {str(k): prior / 'tree' / k for k in core if str(k) not in (resolver, CORE + 'Android.bp')}
    files.update({SERVICE + str(k): prior / 'src' / k for k in srv})
    inventory = {}
    for k, src in files.items():
        check(k.startswith((CORE, SERVICE)) and k.endswith(('.java', '.aidl')), 'non-source')
        stock = frozen / k
        check(stock.resolve() == stock and stock.is_relative_to(frozen), 'stock alias')
        inventory[k] = [digest(stock) if stock.exists() else None, digest(src)]
    data = (json.dumps(inventory, sort_keys=True, indent=2) + '\n').encode()
    check(sha256(data).hexdigest() == INVENTORY, 'unexpected source or stock preimage')
    (work / 'inventory.json').write_bytes(data)
    for k, src in files.items():
        dest = work / 'tree' / k
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        check(digest(dest) == inventory[k][1], 'staging drift')
    return inventory


def check_layer(folder, manifest, index):
    expected = {k: values[index] for k, values in manifest.items() if values[index]}
    actual = {}
    for path in folder.rglob('*'):
        check(not path.is_symlink() and (path.is_file() or path.is_dir()), 'unexpected entry')
        if path.is_file():
            actual[str(path.relative_to(folder))] = digest(path)
    check(expected == actual, 'unexpected source bytes or membership')


def round_trip(work, frozen, inventory):
    # Exercise rollback only on a disposable copy of the 75 affected stock sources.
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        private = Path(tmp)
        for name, (before, _) in inventory.items():
            if before:
                target = private / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(frozen / name, target)
        check_layer(private, inventory, 0)
        shutil.copytree(work / 'tree', private, dirs_exist_ok=True)
        check_layer(private, inventory, 1)

        def reject():
            try:
                check_layer(private, inventory, 1)
            except ValueError:
                return
            raise ValueError('accepted drifted overlay')

        extra = private / 'Android.bp'
        extra.touch()
        reject()
        extra.unlink()
        victim = private / next(iter(inventory))
        saved = victim.read_bytes()
        victim.write_bytes(b'')
        reject()
        victim.unlink()
        reject()
        victim.symlink_to(work / 'tree' / victim.relative_to(private))
        reject()
        victim.unlink()
        victim.write_bytes(saved)
        check_layer(private, inventory, 1)
        for name, (before, _) in inventory.items():
            if before:
                shutil.copyfile(frozen / name, private / name)
            else:
                (private / name).unlink()
        check_layer(private, inventory, 0)
    print('Round-trip passed for 75 edits and 81 additions. Drift controls rejected.')


def prepare_api(frozen, stock, work, inventory):
    additions = sorted(k for k, (old, _) in inventory.items() if old is None and k.startswith(CORE))
    aidl = tuple(k for k in additions if k.endswith('.aidl'))
    java = tuple(k for k in additions if k.startswith(CORE + 'android/') and k.endswith('.java'))
    check((len(additions), len(aidl), len(java)) == (60, 6, 25), 'new core inputs')
    copies = ''.join(f' copy_before: {{\n  from: "{k}"\n  to: "{k}"\n }}\n' for k in additions)
    original, generated, surfaces = set(), set(), {}
    for kind in g.PROFILES:
        edge = g.parse(stock, kind, stock=True)
        base = stock / 'soong/.intermediates/frameworks/base/api' / edge.module / 'android_common'
        check((base / 'everything.metalava.rsp').read_bytes() == ' '.join(edge.rsp).encode(), 'rsp')
        raw = edge.manifest.read_text()
        check((base / 'metalava.sbox.textproto').read_text() == raw and raw.startswith('commands: {\n'), 'sbox')
        manifest = work / (kind + '.sbox')
        manifest.write_text(raw.replace('commands: {\n', 'commands: {\n' + copies, 1))
        groups = edge.aidl_groups
        check(len(groups) == 47, 'shard count')
        sources = set(sum(groups, ()))
        responses, deps = set(edge.rsp), set(edge.dependencies)
        for k, (before, _) in inventory.items():
            if k.startswith(CORE):
                check((k in deps) == bool(before), 'sandbox membership ' + k)
                check((k in sources) == (bool(before) and k.endswith('.aidl')), 'Binder input ' + k)
                check((k in responses) == (bool(before) and k.startswith(CORE + 'android/')
                                           and k.endswith('.java')), 'API input ' + k)
        generated.update(edge.outputs + edge.generated)
        original.update(sources | responses | deps)
        surfaces[kind] = replace(edge, manifest=manifest, rsp=edge.rsp + java,
                                 aidl_groups=groups[:-1] + (groups[-1] + aidl,),
                                 dependencies=edge.dependencies + tuple(additions))
    inputs = {k for k in original if not k.startswith('out/')}
    check(g.fingerprint_files(frozen, inputs, '') == g.SOURCE, 'stock source inputs')
    g.verify_generated(stock, generated)
    for name, pin in replay['EXTRA'].items():
        pinned(stock / 'host/linux-x86', name, pin)
    replay['prepare'](work, stock, surfaces)
    return surfaces


def run_api(frozen, stock, work, inventory):
    surfaces = prepare_api(frozen, stock, work, inventory)
    # sbox renames outputs, so its scratch and outputs must share one filesystem.
    namespace = pinned(API, 'namespace.bash', 'd8ba6b6e822f0e1bfecc3548104518fb4e21163e94f305cee8c259878a959430')
    inside = pinned(API, 'inside.py', 'd2c08d572b16e60eb7bc045e726c0145f00ceae377ec49227b3ca8c2ae4e4bfd')
    (work / 'result').mkdir()
    (work / 'namespace.bash').write_text(namespace.read_text().replace(
        '--bind "$d/out" /src/out', '--ro-bind "$d/out" /inputs --tmpfs /src/out --bind "$d/result" /result'))
    (work / 'inside.py').write_text(inside.read_text().replace(
        '    Path("out/soong/.temp").mkdir()',
        '    from shutil import copytree\n    copytree("/inputs", "out", dirs_exist_ok=True)\n'
        '    Path("out/soong/.temp").mkdir()').replace(
        '    sys.exit(bool(failed))',
        '    for module in config["modules"]:\n'
        '        dest = BASE / module / "android_common/everything"\n'
        '        copytree(dest, Path("/result") / dest)\n    sys.exit(bool(failed))'))
    cmd = ['/usr/bin/unshare', '--user', '--map-root-user', '--mount', '--net',
           '--propagation', 'private', '/usr/bin/bash', '--noprofile', '--norc',
           work / 'namespace.bash', work, frozen, work.parent / 'tree', work / 'inside.py']
    with (work.parent / 'api.log').open('xb') as log:
        status = subprocess.run(cmd, env=replay['ENV'], cwd=work, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT, timeout=1800)
    differences = replay['compare'](stock, work / 'result', frozen, surfaces, work.parent / 'tree')
    check(status.returncode == 0 and differences == 0, 'inspect private api.log')


def main(lab, prior, metalava):
    os.umask(0o077)
    frozen = lab / 'frozen'
    stock = (lab.parent / 'sources/lineage-23.2/out').resolve(strict=True)
    scratch = lab / 'companion-lab/services-source'
    check(os.getuid() == os.geteuid() != 0 and prior.parent == lab / 'companion-lab/services-no-location',
          'expected private lab and no-location profile')
    graph['snapshot'](frozen, Path('/proc/self/mountinfo').read_text())
    keys = frozen / 'vendor/redmagic-private'
    if os.path.lexists(keys):
        check(keys.resolve() == keys and keys.is_dir() and not any(keys.iterdir()), 'nonempty keys directory')
    for name in ['.git', '.repo', 'out']:
        check(not os.path.lexists(frozen / name), 'unexpected snapshot content ' + name)
    graph['path'](scratch.parent)
    check(not (stock.is_relative_to(scratch) or scratch.is_relative_to(stock)), 'overlapping stock outputs')
    scratch.mkdir(exist_ok=True, mode=0o700)
    for path in [scratch, prior]:
        check(path.resolve(strict=True) == path and path.is_dir(), 'unsafe lab directory')
        graph['private'](path)
    profile['soong']['packaging'](frozen, stock)
    work = Path(tempfile.mkdtemp(dir=scratch, prefix='run.'))
    print('Private stage', work.name, flush=True)
    inventory = stage(frozen, prior, work)
    round_trip(work, frozen, inventory)
    run_path(str(ROOT / 'services-source/inputs.py'))['routes'](frozen, stock, work, inventory, g, pinned, check)
    if metalava:
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            run_api(frozen, stock, Path(tmp), inventory)
    verify(work / 'tree', 156, TREE)
    check(digest(work / "inventory.json") == INVENTORY, "manifest drift")


if __name__ == '__main__':
    if len(sys.argv) not in (3, 4) or sys.argv[3:] not in ([], ['--metalava']):
        sys.exit('test.py OWNER_LAB NO_LOCATION_RUN [--metalava]')
    main(*(graph['path'](v) for v in sys.argv[1:3]), bool(sys.argv[3:]))
