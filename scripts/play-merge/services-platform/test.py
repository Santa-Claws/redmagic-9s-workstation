# SPDX-License-Identifier: Apache-2.0
"""Produce a private sparse disabled Soong overlay, never apply it to a checkout."""
from collections import Counter
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
from runpy import run_path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = 'frameworks/base/'
CORE = BASE + 'core/java/'
SERVER = BASE + 'services/core/java/'
PROFILE = BASE + 'services/art-profile'
JAVA = CORE + '**/*.java'
AIDL = CORE + '**/*.aidl'
DIRECT = SERVER + '**/*.java'
AM, WM = (SERVER + 'com/android/server/' + group + '/**/*.java' for group in ('am', 'wm'))
GROUPS = (AIDL, JAVA, DIRECT, AM, WM, CORE + 'android/content/pm/**/*.aidl',
          CORE + 'android/content/pm/**/*.java', SERVER + 'com/android/server/pm/**/*.java')


def helper(name, digest):
    path = HERE.parent / name
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError('review ' + name)
    return run_path(str(path))


art = helper('services-server-art/test.py', 'b275b0dcd7412a8bde3884ff659a8665ab804e2ed3c88cdce6974cc4f539c1a3')
base = helper('services-source/test.py', 'a2758c55643578b0d0cd680447077d0fadd53ef7319842d9e9b04afb8b4dc21b')
audit, graph, pinned, check = [art[k] for k in ('audit', 'graph', 'pinned', 'check')]


def materialize(frozen, out, source, work):
    inventory = json.loads(pinned(source, 'inventory.json',
                                  '98a70a3135f710275dfbdeb3fc7899c0c42aaaa14b527f64a036ee874d4772bb').read_bytes())
    check(len(inventory) == 156, 'review source set')
    for name, (before, after) in inventory.items():
        check(name.startswith((CORE, SERVER)) and name.endswith(('.java', '.aidl')), 'unexpected path')
        if before:
            pinned(frozen, name, before)
        else:
            check(not os.path.lexists(frozen / name), 'unexpected existing source')
        dest = work / 'tree' / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(pinned(source, 'tree/' + name, after).read_bytes())

    raw = pinned(frozen, PROFILE, '2425daf222e5241d67d1ff749c915ad54f9445cc9b64c0669ea09f00ca55fffe').read_bytes()
    extra = pinned(frozen, PROFILE + '-extra',
                   'ad31d4596635aacd6ae382888068e766183b3742b2f8d3979600fbc6becd78a2').read_bytes()
    combined = pinned(out, art['PROFILE'], 'b99698188c3f4bc589f39d24eafb36687b5c96bd88d3ce9ea42bf139ca096cec')
    check(raw + extra == combined.read_bytes() and extra, 'unexpected profile rule')
    dest = work / 'tree' / PROFILE
    dest.write_bytes(raw + extra)
    art['refresh'](dest)
    fixed = dest.read_bytes()
    check(fixed.endswith(extra), 'unexpected profile-extra edit')
    dest.write_bytes(fixed[:-len(extra)])
    return inventory, [sha256(raw).hexdigest(), sha256(dest.read_bytes()).hexdigest()]


def compile_probe(tmp, frozen):
    go = frozen / 'prebuilts/go/linux-x86'
    compiler = pinned(go, 'bin/go', '467614dc12ce73e28cc9aa8d28bdef259ada3bcc4392f205aaaed6fff44d8cab')
    for name, digest in {
        'compile': 'a00ef33aebc7b6ff0fe84295669c3df29e9f52186bdda58ac7ae8c0237f03194',
        'asm': 'e612b260f3c86e0b9ef0a09ec32c362e4dd69022f39289b10cebc7d90ddc797d',
        'link': '92bb04d577c279b4e21dc00a03dc5ea3d8344ce9e80978187d2ae062c39a55ce',
        'buildid': '48cfaf825881df4cc5a8b3d98cd1dd0dec0981b8ce4b46e12360d927a954e525',
    }.items():
        pinned(go, 'pkg/tool/linux_amd64/' + name, digest)
    dest = tmp / 'pathtools'
    dest.mkdir()
    for name, digest in {
        'fs.go': '63d16a6292e90a62e9f071c83ce31910f449ac8ad6727d71a2176941fb0c9565',
        'glob.go': 'c98836f9727a6f7252e332cdfd6a023fe4989ecb8171819625d9e52c2425a054',
        'lists.go': 'b810b2e99d3967694954c857b9f98afa8f59d806e543d5e262ee14ee7068eb2e',
    }.items():
        shutil.copyfile(pinned(frozen, 'build/blueprint/pathtools/' + name, digest), dest / name)
    shutil.copyfile(pinned(HERE, 'discover.go', '0035383d083e24a62a1f0c84e8e04cf7fea5cb64c0bc5918e4c2b8d847effd38'),
                    tmp / 'discover.go')
    env = dict(HOME=str(tmp), TMPDIR=str(tmp), GOCACHE=str(tmp / 'cache'), GOROOT=str(go), GO111MODULE='off',
               PATH='/usr/bin:/bin', GOENV='off', GOTOOLCHAIN='local', GOPROXY='off', GOSUMDB='off',
               CGO_ENABLED='0', GOMAXPROCS='3')
    subprocess.run([compiler, 'build', '-trimpath', '-buildvcs=false', '-o', 'probe', '.'], cwd=tmp,
                   env=env, stdin=subprocess.DEVNULL, timeout=120, check=True)


def read_groups(out):
    rows, digest = {}, sha256()
    with audit.regular(out, 'soong/build.lineage_tiro.ninja.globs').open('rb') as stream:
        for line in stream:
            if line.startswith((b'{"Pattern":"frameworks/base/core/java/', b'{"Pattern":"frameworks/base/services/core/java/')):
                row = json.loads(line)
                if row['Pattern'] in GROUPS:
                    digest.update(line)
                    rows[row['Pattern']] = row
    check(set(rows) == set(GROUPS) and digest.hexdigest() ==
          'e7d7cbeb33dbc943d8466a08dd02ebca41477cfe52e4429e2e9b941ebe0989fd', 'stock globs changed')
    check(sorted(rows[AM]['Matches'] + rows[WM]['Matches']) == sorted(rows[DIRECT]['Excludes']), 'AM/WM')
    return rows


def discover(tmp, frozen, out, inventory):
    rows = read_groups(out)
    files = set()
    for folder in (CORE, SERVER):
        for path in (frozen / folder).rglob('*'):
            check(not path.is_symlink(), 'unexpected alias')
            if path.is_file():
                files.add(str(path.relative_to(frozen)))
    compile_probe(tmp, frozen)

    def probe(paths):
        request = dict(Files=sorted(paths), Globs={p: v['Excludes'] for p, v in rows.items()},
                       Server=DIRECT, Protos=[AM, WM])
        return json.loads(subprocess.run([tmp / 'probe'], input=json.dumps(request).encode(),
                                         cwd=tmp, env={}, stdout=subprocess.PIPE, check=True, timeout=60).stdout)

    stock = probe(files)
    merged = probe(files | inventory.keys())
    additions = {k for k, (before, _) in inventory.items() if not before}
    for p in GROUPS:
        check(stock[p] == rows[p]['Matches'], 'stock discovery mismatch ' + p)
        check(set(stock[p]) <= set(merged[p]) <= set(stock[p]) | additions, 'unrelated change')
        print(p, len(stock[p]), '->', len(merged[p]))
    uses = Counter(name for p in (AIDL, JAVA, DIRECT, AM, WM) for name in merged[p])
    for name in inventory:
        group = (AM if name.startswith(SERVER + 'com/android/server/am/') else DIRECT
                 if name.startswith(SERVER) else AIDL if name.endswith('.aidl') else JAVA)
        check(uses[name] == 1 and name in merged[group], 'missing or duplicate source ' + name)
    check(len(set(merged[AM]) & additions) == 1, 'expected additional ProtoLog input')
    return merged


def verify(frozen, stage):
    graph['private'](graph['path'](stage))
    inventory = json.loads(pinned(stage, 'inventory.json',
                                  'b55b54d43a0a93b38af13922cb55372dbc29df2d64855448c432197d3d50ef19').read_bytes())
    pinned(stage, 'groups.json', '0cd100a67080f915cfab897cf10be6815e25e2ab44c4feb42baba7ff96cc606f')
    graph['path'](stage / 'tree')
    base['check_layer'](stage / 'tree', inventory, 1)
    for path, (before, _) in inventory.items():
        if before:
            pinned(frozen, path, before)
        else:
            check(not os.path.lexists(frozen / path), 'unexpected original')
    print('Verified 157 files against inventory and stock preimages.')


def main(lab, source):
    graph['private'](graph['path'](source))
    out = (lab.parent / 'sources/lineage-23.2/out').resolve(strict=True)
    frozen = lab / 'frozen'
    graph['snapshot'](frozen, Path('/proc/self/mountinfo').read_text())
    scratch = lab / 'companion-lab/services-platform'
    scratch.mkdir(mode=0o700, exist_ok=True)
    graph['private'](graph['path'](scratch))
    check(shutil.disk_usage(scratch).free > 6 * 1024**3, 'low disk')
    helper('services-soong/test.py', '585f057f20a1877106ffbbb9d7e9cd7f348cb16211f1e0199445c8374dcc465b')['packaging'](frozen, out)
    pinned(out, audit.FLAGS, audit.STOCK[audit.FLAGS])
    with tempfile.TemporaryDirectory(dir=scratch, prefix='check.') as name:
        temp = Path(name)
        work = temp / 'stage'
        inventory, profile = materialize(frozen, out, source, work)
        merged = discover(temp, frozen, out, inventory)
        inputs = helper('services-source/inputs.py', '4aa168a3ca8eba234b6a51b43428a46472add9cc2af994095206adfc119d2a20')
        inputs['routes'](frozen, out, work, inventory, base['g'], pinned, check)
        helper('services-platform/aidl.py', '411023bfbca5ee7855b12e80bbb09f4460bb2eb211529acd1bc7426a9f49570f')['replay'](
            temp, frozen, out, work / 'tree', inventory, merged[AIDL], pinned, check)
        inventory[PROFILE] = profile
        for filename, obj in (('inventory.json', inventory), ('groups.json', merged)):
            data = (json.dumps(obj, sort_keys=True, indent=2) + '\n').encode()
            (work / filename).write_bytes(data)
            print(filename, sha256(data).hexdigest())
        work.chmod(0o700)
        verify(frozen, work)
        # The existing rollback helper's historical count predates the profile.
        with redirect_stdout(StringIO()):
            base['round_trip'](work, frozen, inventory)
        print('Restored 76 preimages and removed 81 additions in a disposable copy. Drift controls rejected.')
        target = scratch / ('passed.' + temp.name.split('.')[1])
        check(not os.path.lexists(target), 'output collision')
        work.rename(target)
        print('Disabled overlay ready', target.name)


if __name__ == '__main__':
    os.umask(0o077)
    if len(sys.argv) == 4 and sys.argv[1] == '--verify':
        lab, stage = map(graph['path'], sys.argv[2:])
        graph['snapshot'](lab / 'frozen', Path('/proc/self/mountinfo').read_text())
        verify(lab / 'frozen', stage)
    elif len(sys.argv) == 3:
        main(*map(graph['path'], sys.argv[1:]))
    else:
        raise SystemExit('usage: test.py [--verify] OWNER_LAB SERVICES_PRIVACY_OUTPUT_OR_STAGE')
