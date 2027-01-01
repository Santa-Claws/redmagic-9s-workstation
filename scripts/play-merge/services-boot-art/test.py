"""Rebuild the pinned Android 16 ARM64 primary and mainline boot images privately."""
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path
import resource
from runpy import run_path
import shutil
import subprocess
import sys
import tempfile

helper = Path(__file__).resolve().parents[1] / 'services-boot-hidden/test.py'
if sha256(helper.read_bytes()).hexdigest() != 'd28e5357d154d15558be8ddc95e2e26b972f8deb54ab117cfa880b9711741d97':
    raise ValueError('review hidden API helper')
h = run_path(str(helper))
audit, graph, pinned, check = [h[x] for x in ('audit', 'graph', 'pinned', 'check')]
status = h['helper']('services-boot-art/status.py',
                     '340568e09d31953038f325709679b506ec17df9611095172722da01813b20711')
PREFIX = 'soong/dexpreopt_arm64/dex_'
ARM = 'android/system/framework/arm64'
INPUTS = 'ad28c14211c507af3e2bed834b30b4fe3dccad2a453055b309b1f2a7b16c1ed2'
PROFILE = '79ab7d586b61e5e4a4408d77ee44ea1961ff4d32cedbe49e5a89bf6b9c73157f'
PRIMARY = '75c20a27069dec17a98dd2ec5a27a944b5fe5a14a7992c88ed5a1a26a15131ff'
MAINLINE = '63ab6b952d92b7d7ac7991c8249a5208174938d70fe3eb151175bd982f8e100c'
CHANGED = {
    'inputs': '4294681fd1f9e7d15021e4ea399cf6c926a5b5f34d8ceb2206a09c749e3c04c3',
    'profile': '911bfe49be825097b59cc028cc27c4a36b826ca27690bf2f7bd4df22307d4de1',
    'boot': 'bd89cb25e1df7a5d427c4d8a3e241848ff8f572bd91a29b3da274f2c766be731',
    'mainline': '9773e139de2d7849321152aae98adbf8cb790791a2fb4280bd33160887cfff2e',
}
NEEDS_CHECKS = {'Lcom/android/internal/' + path + ';' for path in (
    'app/StorageScopesAppHooks', 'gmscompat/GmcPrivSettingsHooks',
    'gmscompat/GmsCompatApp', 'gmscompat/util/GmcActivityUtils')}
INVOKE = {'boot': 'b068bf2ec69428581ce6db2c903f80c76ff558ade961cc9c3ed93fc4f1ba70ca',
          'mainline': 'ac43c4f4e46d7c21f531bed1406142ea76fd7b7496d8d9425006567db04b8355'}
SOURCES = ['art/build/boot/boot-image-profile.txt', 'frameworks/base/boot/boot-image-profile.txt',
           'frameworks/base/boot/boot-image-profile-extra.txt', 'frameworks/base/config/dirty-image-objects',
           'frameworks/base/config/preloaded-classes']


def values(args, option):
    return [s.partition('=')[2] for s in args if s.startswith('--' + option + '=')]


def limits():
    for item, limit in [(resource.RLIMIT_CORE, 0), (resource.RLIMIT_FSIZE, 128 << 20),
                        (resource.RLIMIT_AS, 7 << 30)]:
        resource.setrlimit(item, (limit, limit))


def execute(work, tool, args, label):
    log = work / (label + '.log')
    with log.open('xb') as out:
        result = subprocess.run([tool, *args], cwd=work, stdin=subprocess.DEVNULL,
                                stdout=out, stderr=subprocess.STDOUT, preexec_fn=limits,
                                timeout=480, env={'PATH': '/usr/bin:/bin', 'HOME': str(work),
                                                  'TMPDIR': str(work), 'ANDROID_LOG_TAGS': '*:w'})
    check(result.returncode == 0, f'{label} exited {result.returncode}')


def artifacts(base, stage):
    return sorted(path.relative_to(base).as_posix() for suffix in ['', '_unstripped']
                  for path in (base / (PREFIX + stage + 'jars' + suffix) / ARM).glob('boot*')
                  if path.suffix != '.invocation')


def install_input(work, src, name):
    dest = work / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)


def trial(work, frozen, out, candidate, changed=CHANGED):
    dex = pinned(out, 'host/linux-x86/bin/dex2oatd64',
                 '8c001a5d3d544722c80623e31bdb236041e2aca41926d0a7392c6a2462230c41')
    prof = pinned(out, 'host/linux-x86/bin/profman',
                  'ee372e42ed3f8db92f164847c1349487a21ddb9ad7c6d46721d7e9689666988f')
    commands = {}
    for stage, pin in INVOKE.items():
        base = PREFIX + stage + 'jars'
        invocation = pinned(out, base + '/' + ARM + '/boot.invocation', pin)
        commands[stage] = invocation.read_text().splitlines()[1:]
        for suffix in ['', '_unstripped']:
            (work / 'out' / (base + suffix) / ARM).mkdir(parents=True)
    (work / 'out/empty').mkdir()
    first, last = commands.values()
    files = values(first + last, 'dex-file')
    locations = values(first + last, 'dex-location')
    check(len(set(files)) == len(set(locations)) == 48 and
          '-Xbootclasspath:' + ':'.join(files) in last and
          '-Xbootclasspath-locations:' + ':'.join(locations) in last, 'bootclasspath')
    check(audit.aggregate(out, [s[4:] for s in files]) == INPUTS, 'stock boot jars')
    change = files[locations.index('/system/framework/framework.jar')]
    for name in files:
        source = out / name[4:]
        if name == change:
            check(audit.digest(source) == h['FINAL'], 'stock framework')
            if candidate:
                source = candidate
        install_input(work, source, name)
    check(audit.aggregate(work / 'out', [s[4:] for s in files]) ==
          (changed['inputs'] if candidate else INPUTS), 'staged boot jars')
    check(audit.aggregate(frozen, SOURCES) == 'eed465e3b74ac38aea6272e31e606260ff6f90f35fa7e33698d329dd58c64981',
          'profile sources and image lists')
    for name in SOURCES[3:]:
        install_input(work, frozen / name, name)
    profile, art_profile = values(first, 'profile-file')
    pinned(out, profile[4:], PROFILE)
    install_input(work, pinned(out, art_profile[4:],
                  '96514e818da86a406391425e15721e755526f163f3cb6cabb8d8a7940919bbc8'), art_profile)
    text = Path(profile).with_name('boot-image-profile.txt')
    (work / text).parent.mkdir(parents=True)
    (work / text).write_bytes(b''.join((frozen / src).read_bytes() for src in SOURCES[:3]))
    check((work / text).read_bytes() == (out / str(text)[4:]).read_bytes(), 'profile text drift')
    execute(work, prof, ['--output-profile-type=boot', '--create-profile-from=' + str(text),
                         *['--apk=' + name for name in values(first, 'dex-file')],
                         *['--dex-location=' + name for name in values(first, 'dex-location')],
                         '--reference-profile-file=' + profile], 'profile')
    check(audit.digest(work / profile) == (changed['profile'] if candidate else PROFILE),
          'regenerated profile')
    for stage, args in commands.items():
        names = artifacts(out, stage)
        pin = PRIMARY if stage == 'boot' else MAINLINE
        check(audit.aggregate(out, names) == pin, 'stock ' + stage)
        execute(work, dex, args, stage)
        check(artifacts(work / 'out', stage) == names, stage + ' artifact names')
        actual = audit.aggregate(work / 'out', names)
        check(actual == (changed[stage] if candidate else pin), stage + ' output')
        print(stage, len(names), actual)

    jars = {k: work / v for k, v in zip(locations, files, strict=True)}
    oats = sorted((work / 'out/soong/dexpreopt_arm64').glob('dex_*jars/' + ARM + '/*.oat'))
    check(len(oats) == 17, 'split OAT count')
    read = status['read']
    parser = h['refs']['dex']
    split = read(oats, jars, parser)
    if candidate:
        # Check that a stale framework in an otherwise correct set fails.
        try:
            read(oats, {**jars, '/system/framework/framework.jar': out / change[4:]}, parser)
        except ValueError as e:
            check(str(e) == 'OAT/DEX mismatch', 'wrong negative control error')
        else:
            raise ValueError('accepted stale framework')

    # Diagnostic only. Give the verifier all 48 DEX archives at once,
    # retaining the original checks, instruction set and multi-image layout.
    (work / 'full').mkdir()
    omit = ('--oat-', '--image=', '--profile-file=', '--compiler-filter=', '--write-invocation-to=')
    full_args = [s for s in first if not s.startswith(omit)]
    full_args += [s for s in last if s.startswith(('--dex-file=', '--dex-location='))]
    full_args += ['--image=full/boot.art', '--oat-file=full/boot.oat', '--compiler-filter=verify']
    execute(work, dex, full_args, 'full')
    merged = sorted((work / 'full').glob('*.oat'))
    check(len(merged) == 48, 'joint OAT count')
    together = read(merged, jars, parser)
    check(split.keys() == together.keys(), 'split/joint classes differ')
    warnings = Counter()
    for log in work.glob('*.log'):
        for line in log.read_text(errors='replace').splitlines():
            for tag in ('profman.cc:', 'image_writer.cc:', 'elf_debug_loc_writer.h:'):
                if tag in line and 'profman took ' not in line:
                    warnings[(log.stem, tag, line.partition(tag)[2])] += 1
    return split, together, warnings


def compare(stock, new):
    check(stock[2] and stock[2] == new[2], 'profile, image or debug diagnostics differ')
    for i, expected in enumerate([{10: 4, 12: 53, 15: 85}, {12: 9, 15: 133}]):
        old, current = stock[i], new[i]
        check(len(old) == 62840 and old.items() <= current.items(), 'stock status regression')
        added = {key: current[key] for key in current.keys() - old.keys()}
        check(Counter(added.values()) == expected, 'new class states')
        required = {key for key, state in added.items() if state == 10}
        check(required == (NEEDS_CHECKS if i == 0 else set()), 'access checks drift')
        print(('split', 'together')[i], 'stock statuses unchanged, additions', expected)


def main(lab, prior, profile=None):
    frozen = lab / 'frozen'
    graph['snapshot'](frozen, Path('/proc/self/mountinfo').read_text())
    out = (lab.parent / 'sources/lineage-23.2/out').resolve(strict=True)
    root = lab / 'companion-lab'
    scratch = root / 'services-boot-art'
    check(os.getuid() == os.geteuid() != 0 and prior.parent == root / 'services-boot-hidden', 'lab inputs')
    check(not (out.is_relative_to(scratch) or scratch.is_relative_to(out)), 'overlap')
    scratch.mkdir(mode=0o700, exist_ok=True)
    for d in (scratch, prior):
        graph['path'](d)
        graph['private'](d)
    pin = '4e4c66686ab1efdfdec93bbc973daa5e5d4f2a9f87bbc5989eff9872583618f0'
    new = pinned(prior, 'framework.jar', profile['final'] if profile is not None else pin)
    art = frozen / 'art/runtime'
    layout = ['class_status.h', 'oat/oat.h', 'oat/oat_file.cc']
    check(sha256(b''.join((art / name).read_bytes() for name in layout)).hexdigest() ==
          'bbe72f0bb5ca33c3ef30a1ca1e8a76f16ae8dff7827e17dd1eb329037fb24209', 'ART layout')
    for candidate in (None, new):
        available = int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])
        check(shutil.disk_usage(scratch).free > 6 * 1024**3 and available > 8 * 1024**2, 'resources')
        print('disabled candidate' if candidate else 'stock control')
        with tempfile.TemporaryDirectory(dir=scratch, prefix='check.') as tmp:
            work = Path(tmp)
            states = trial(work, frozen, out, candidate, profile if profile is not None else CHANGED)
            if not candidate:
                stock = states
                continue
            compare(stock, states)
            saved = Path(tempfile.mkdtemp(dir=scratch, prefix='passed.'))
            (work / 'out').rename(saved / 'out')
            print('private candidate retained in', saved.name)
    print('max child RSS KiB', resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    return saved


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('test.py OWNER_LAB SERVICES_BOOT_HIDDEN_RUN')
    os.umask(0o077)
    main(*(graph['path'](v) for v in sys.argv[1:]))
