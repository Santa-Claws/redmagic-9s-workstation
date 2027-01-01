"""Private replay of services.jar speed-profile against the matching split ARM64 boot image."""
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path
import re
import resource
from runpy import run_path
import shutil
import subprocess
import sys
import tempfile

helper = Path(__file__).resolve().parents[1] / 'services-boot-art/test.py'
if sha256(helper.read_bytes()).hexdigest() != '8b643f49503e3075e3db85ccc1eb41bf8cee7355adc42af4078029105a2d1e47':
    raise ValueError('review ART helper')
art = run_path(str(helper))
audit, graph, pinned, check = [art[k] for k in ('audit', 'graph', 'pinned', 'check')]
BASE = 'soong/.intermediates/frameworks/base/services/'
MODULE = BASE + 'services/android_common/'
DEX = MODULE + 'dexpreopt/services/'
OAT = 'oat/arm64/javalib.'
PROFILE = BASE + 'art-profile-combined/gen/art-profile-combined'
LIB = 'soong/system_server_dexjars/com.android.location.provider.jar'
LOCATION = '/system/framework/services.jar'
PRODUCTS = ['profile.prof'] + [OAT + s for s in ('invocation', 'art', 'vdex', 'odex', 'symbols.odex')]
STOCK = 'a2857a834ad4cf25d6a14248f30e989fc45752b7bd2bdc4e4c85d8cc72869c39'
CANDIDATE = '30a671e9f51069c107e506f215841d60cfb934cf888ed299a64ff32b42732ebc'
REFRESHED = '7574feae8853cd94e1f8acafbeb07b9107727420fdf2c101c6a6ff3f340738c9'
PM = 'Lcom/android/server/pm/'
RENAME = PM + 'AppsFilterImpl;->grantImplicitAccess(IIZ)Z'
USER = (PM + 'PackageSetting;->setUserState(IJJIZZZZILandroid/util/ArrayMap;ZZLjava/lang/String;'
        'Landroid/util/ArraySet;Landroid/util/ArraySet;IILjava/lang/String;Ljava/lang/String;'
        'JILcom/android/server/pm/pkg/ArchiveState;)V')
STALE = Counter(['profman.cc:1058 Could not find proto_id: setUserState',
                 'profman.cc:1064 Could not find method_id: grantImplicitAccess',
                 'profman.cc:1459 Could not find method ' + RENAME,
                 'profman.cc:1459 Could not find method ' + USER])
BOOT = {
    'boot': '29ff1c86f721488404b37d856c13d37f3c6281cf52efbd669b48edf23d7d136d',
    'mainline': '7d97d8e1d9e2a95f107ff61e44431b5e97950a9756721f247e0a33a67c177edc',
}
FRAMEWORK = 'abeba623260c814b849cbaa501829830f3a8c0894890799662d5aae26655e0c6'


def stage(work, out, boot, args, changed):
    files = next(s for s in args if s.startswith('-Xbootclasspath:')).split(':')[1:]
    paths = [s.removeprefix('out/') for s in files]
    check(len(set(paths)) == len(paths) == 48 and audit.aggregate(out, paths) == art['INPUTS'],
          'boot classpath')
    for name in paths:
        src = audit.regular(boot, name)
        expected = FRAMEWORK if changed and name.endswith('/framework.jar') else audit.digest(out / name)
        check(audit.digest(src) == expected, 'wrong DEX input')
        art['install_input'](work / 'out', src, name)
    for kind, pin in [('boot', art['PRIMARY']), ('mainline', art['MAINLINE'])]:
        names = art['artifacts'](out, kind)
        check(audit.aggregate(out, names) == pin and art['artifacts'](boot, kind) == names and
              audit.aggregate(boot, names) == (BOOT[kind] if changed else pin), 'boot artifacts')
        for name in names:
            if '_unstripped/' not in name:
                art['install_input'](work / 'out', boot / name, name)


def read(base, jar):
    return art['status']['read']([base / (OAT + 'odex')], {LOCATION: jar}, art['h']['refs']['dex'])


def invoke(work, dex, args):
    # Preserve stock argv[0] in javalib.invocation while selecting the verified binary.
    argv = ['out/host/linux-x86/bin/dex2oatd', *args]
    with (work / 'dex2oat.log').open('xb') as log:
        subprocess.run(argv, executable=dex, cwd=work, check=True, timeout=480,
                       stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                       preexec_fn=art['limits'],
                       env={'PATH': '/usr/bin:/bin', 'HOME': str(work), 'TMPDIR': str(work),
                            'ANDROID_LOG_TAGS': '*:w'})


def refresh(path):
    before = path.read_bytes()
    lines = before.splitlines(keepends=True)
    for index, old, new in [
            (2389, RENAME, RENAME.replace('Access(', 'Access2(')),
            (2717, USER, USER.replace('ZZZZI', 'ZZZZLandroid/content/pm/GosPackageState;I'))]:
        original = lines[index - 1]
        check(original.startswith(('HSP' + old).encode()), 'unexpected profile entry')
        lines[index - 1] = original.replace(old.encode(), new.encode(), 1)
    after = b''.join(lines)
    check(sha256(after).hexdigest() ==
          'e3764b943770308267fda23e6c4be19d83ad300267cf2b2e2b2e6a9bced0cc74', 'hint edits')
    path.write_bytes(after)


def run(work, out, boot, jar, changed, adjusted=False):
    prof = pinned(out, 'host/linux-x86/bin/profman',
                  'ee372e42ed3f8db92f164847c1349487a21ddb9ad7c6d46721d7e9689666988f')
    dex = pinned(out, 'host/linux-x86/bin/dex2oatd64',
                 '8c001a5d3d544722c80623e31bdb236041e2aca41926d0a7392c6a2462230c41')
    invocation = pinned(out, DEX + OAT + 'invocation',
                        'e82a9bfbdf1ddba1d7017454c364693fb4a626e9bc998b0b773a9860fa85d6cf')
    args = invocation.read_text().splitlines()[1:]
    stage(work, out, boot, args, changed)
    (work / 'out/empty').mkdir()
    dest = work / 'out' / DEX
    (dest / 'oat/arm64').mkdir(parents=True)
    for path, pin in [(LIB, 'ca6461ca80efbc8bcdc691ea17535292b63ad912bc1336f9a2abc21fc212c5f8'),
                      (PROFILE, 'b99698188c3f4bc589f39d24eafb36687b5c96bd88d3ce9ea42bf139ca096cec')]:
        art['install_input'](work / 'out', pinned(out, path, pin), path)
    if adjusted:
        check(changed, 'stock must stay unchanged')
        refresh(work / 'out' / PROFILE)
    target = 'out/' + MODULE + 'aligned/services.jar'
    art['install_input'](work, jar, target)
    art['execute'](work, prof, ['--create-profile-from=out/' + PROFILE, '--output-profile-type=app',
                                '--apk=' + target, '--dex-location=' + LOCATION,
                                '--reference-profile-file=out/' + DEX + 'profile.prof'], 'profman')
    invoke(work, dex, args)
    check(sorted(p.relative_to(dest).as_posix() for p in dest.rglob('*') if p.is_file()) == sorted(PRODUCTS),
          'unexpected outputs')
    actual = audit.aggregate(dest, PRODUCTS)
    print('six products', actual)
    states = read(dest, jar)
    if changed:
        try:
            read(dest, out / MODULE / 'aligned/services.jar')
        except ValueError as err:
            check(str(err) == 'OAT/DEX mismatch', 'wrong stale jar failure')
        else:
            raise ValueError('stale jar accepted')
    check(actual == (REFRESHED if adjusted else CANDIDATE if changed else STOCK), 'dexpreopt outputs')
    return states


def preflight(lab, out):
    graph['snapshot'](lab / 'frozen', Path('/proc/self/mountinfo').read_text())
    with audit.regular(out, 'soong/build.lineage_tiro.8.ninja').open('rb') as stream:
        edge = next(line for i, line in enumerate(stream, 1) if i == 528566)
    check(sha256(edge).hexdigest() == 'd812e7711921cbd38050d3c7e4b09a65c4ea14aed7dbdcdfb12470d0d05025d4',
          'Soong profman and ART rule')
    pinned(out, 'soong/dexpreopt/assume_value_flags.txt',
           '311b039d92ad925d3dc9eb485f1a91d097b88cd3dedf56f51ae655d8e8fa8287')
    pinned(out, 'soong/dexpreopt/allow_profile_code_flag.txt', sha256(b'').hexdigest())
    check(audit.aggregate(out / DEX, PRODUCTS) == STOCK, 'stock dexpreopt')
    services = lab / 'frozen/frameworks/base/services'
    profile = (services / 'art-profile').read_bytes() + (services / 'art-profile-extra').read_bytes()
    check(profile == (out / PROFILE).read_bytes(), 'stock source profile')
    layout = ['class_status.h', 'oat/oat.h', 'oat/oat_file.cc']
    texts = ((lab / 'frozen/art/runtime' / name).read_bytes() for name in layout)
    check(sha256(b''.join(texts)).hexdigest() ==
          'bbe72f0bb5ca33c3ef30a1ca1e8a76f16ae8dff7827e17dd1eb329037fb24209', 'ART layout')


def diagnostics(work):
    notes = Counter()
    for name in ('dex2oat', 'profman'):
        for line in (work / (name + '.log')).read_text().splitlines():
            _, marker, message = line.partition('dex2oatd: ' if name == 'dex2oat' else 'profman : ')
            check(marker and message, 'unexpected diagnostic')
            if message == 'thread.cc:5027 Using default priority map due to SDK version':
                continue
            if name == 'profman' and 'profman took ' in message:
                continue
            if message.startswith('profman.cc:1486 Could not find class:'):
                message = re.sub(r'in dex-file 0x[0-9a-f]+\. Ignoring IC group:',
                                 'in dex-file PTR. Ignoring IC group:', message)
            notes[message] += 1
    return notes


def compare(old, new, control, notes, adjusted):
    removed = old.keys() - new.keys()
    added = new.keys() - old.keys()
    common = old.keys() & new.keys()
    check(len(old) == 15636 and len(new) == 15648 and len(removed) == 3 and len(added) == 15,
          'definition set drift')
    for keys, digest in [(added, '3f8ac36df104634c162bec59b20597aeee8c2368dd7b4ff4300ba04455453910'),
                         (removed, 'a5f84b8d6502a5a6014c5957640cc004b95d98ab4efb90a71690cf85ff90fec5')]:
        check(sha256('\n'.join(sorted(keys)).encode()).hexdigest() == digest, 'descriptor drift')
    check(all(old[k] == new[k] for k in common), 'changed status for retained descriptor')
    extra = Counter(new[k] for k in added)
    check(extra == {12: 5, 15: 10}, 'unexpected status for added descriptor')
    expected = {'profman.cc': 1078, 'elf_debug_loc_writer.h': 67, 'runtime.cc': 1}
    check(Counter(k.partition(':')[0] for k in control.elements()) == expected,
          'stock diagnostics drift')
    check(notes == (control if adjusted else control + STALE), 'candidate diagnostics differ')
    print(len(common), 'retained statuses unchanged, added states', sorted(extra.items()))
    print('additional profman diagnostics', sum((notes - control).values()))


def main(lab, services, images):
    out = (lab.parent / 'sources/lineage-23.2/out').resolve(strict=True)
    scratch = lab / 'companion-lab/services-server-art'
    scratch.mkdir(mode=0o700, exist_ok=True)
    for root in (scratch, services, images):
        graph['private'](graph['path'](root))
    preflight(lab, out)
    stock = pinned(out, MODULE + 'aligned/services.jar',
                   '5952505346b3048ef79e0745448cfd54fabcf7df6584964f5bc5b7c2331f60e2')
    candidate = pinned(services, 'services.jar',
                       '6ab37dc5228d97a87f9e8fa7097476dde1560a1042ad7d8b5143b4dbc8f4bc1f')
    for changed, adjusted in [(False, False), (True, False), (True, True)]:
        boot, jar = (images / 'out', candidate) if changed else (out, stock)
        available = int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])
        check(shutil.disk_usage(scratch).free > 6 * 1024**3 and available > 8 * 1024**2, 'resources')
        print('experimental refreshed hints' if adjusted else 'disabled candidate' if changed else 'stock control')
        with tempfile.TemporaryDirectory(dir=scratch, prefix='check.') as tmp:
            work = Path(tmp)
            states = run(work, out, boot, jar, changed, adjusted)
            notes = diagnostics(work)
            if not changed:
                baseline, control = states, notes
                continue
            compare(baseline, states, control, notes, adjusted)
            if adjusted:
                check(states == original, 'profile changed class status')
            else:
                original = states
    print('max child RSS KiB', resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit('test.py OWNER_LAB SERVICES_SERVER_JAR_RUN REDACTED_BOOT_ART_RUN')
    os.umask(0o077)
    main(*(graph['path'](v) for v in sys.argv[1:]))
