"""Recompile the disabled minimal profile with the complete stock ContentResolver."""
from hashlib import sha256
import os
from pathlib import Path
from runpy import run_path
from shutil import copytree
import sys
from tempfile import mkdtemp
from types import FunctionType
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
source = ROOT / 'services-minimal/test.py'
if sha256(source.read_bytes()).hexdigest() != 'cedd377502a63982804654b1ae58853ad85b7943c21aa5478bcf60d786824e9e':
    raise ValueError('review minimal profile')
base = run_path(str(source))
replay, verify, pinned, check = (base[k] for k in ('replay', 'verify', 'pinned', 'check'))
SRC = 'frameworks/base/core/java/android/content/ContentResolver.java'
ORIGINAL = '9811ea8879bb5701989623d308e83a4c30a0d97030e3549cdd96cdfa290664ea'
RESTORED = '900db2b67ac66132ae005a1d338f9cdca5cac5ad529489cc13ac66948861f3dc'
SERVER = 'c9f5140f4da0d9b42987bb988c4ea1cbcaaf565c05fa3c52e58b81855779f12f'
REPORTS = ('stock-resolver', '3bcb791b121c526967ec142e15430b3be6e486f584abf88d90ddc9745fee27da',
           base['REPORTS'][2])
FLAGS = '7bf9589013c1d4193b7146cb032021cd16c03979f41513c922050b11d820bcbb'
DEX = '8556f4aefe88f008e2e6774c61537f51fa4a4a8b469d8f0611c46ed66efc3645'
GETTER = 'Landroid/content/ContentResolver;->getContext()Landroid/content/Context;'


def prepare(old, tmp, frozen):
    verify(old / 'tree', 123, '81659391a4ed50336b001d6ac3f44c9fa4dc175ec6fc29aa463819e48f778488')
    verify(old / 'src', 37, '8224f5749db0c17936eea7bbd7d4fafe3ac96da2bc2e5633ba2107d5598b5529')
    verify(old / 'classes', 875, ORIGINAL)
    verify(old / 'server', 168, SERVER)
    pinned(old, 'flags', base['FLAGS'])
    copytree(old / 'tree', tmp / 'tree')
    copytree(old / 'src', tmp / 'src')
    stock = pinned(frozen, SRC, '68cb1833b33ca0098f13f62931c2aa27ff9bb277561dcb716fbec8ae17eaf95e')
    (tmp / 'tree' / SRC).write_bytes(stock.read_bytes())
    verify(tmp / 'tree', 123, '563f7d8e58af561685228fe4cc5956bbab5caaf472153080295a86c8aae670ad')


def compile_profile(old, tmp, frozen, out, work, java):
    # Reuse the exact minimal compiler invocation, with a separate local digest for
    # the changed framework only. Keep the original server digest and input checks.
    def candidate(path, n, pin):
        if path == tmp / 'classes':
            check((n, pin) == (875, ORIGINAL), 'unexpected compiler baseline')
            return verify(path, n, RESTORED)
        check((path, n, pin) == (tmp / 'server', 168, SERVER), 'unexpected server baseline')
        return verify(path, n, pin)

    compiler = base['compile_pair']
    compile_pair = FunctionType(compiler.__code__, dict(compiler.__globals__, verify=candidate))
    names = compile_pair(tmp, frozen, out, work)
    verify(tmp / 'server', 168, SERVER)
    verify(tmp / 'classes', 875, RESTORED)
    changed = set()
    with ZipFile(tmp / 'joint.jar', 'x') as jar:
        for name in names:
            path = tmp / 'classes' / name
            if path.read_bytes() != (old / 'classes' / name).read_bytes():
                changed.add(name)
            jar.write(path, name)
    check(len(changed) == 10 and {n[:-6].split('$')[0] for n in changed} ==
          {'android/content/ContentResolver'}, 'class changes beyond resolver')
    for folder in ('tree', 'gen', 'src', 'classes', 'server'):
        base['scan']((tmp / folder).rglob('*'))
    member_check = base['bundle']['members']
    members = FunctionType(member_check.__code__, dict(member_check.__globals__, REPORTS=REPORTS))
    members(tmp, frozen, out, java, names)
    print('Only the resolver family changed. Server output identical.')


def compare(old, tmp, out, frozen):
    view = base['visibility']
    diff = view['difference']
    stock = out / base['audit'].FLAGS
    before = diff(stock, pinned(old, 'flags', base['FLAGS']))
    after = diff(stock, pinned(tmp, 'flags', FLAGS))
    check(len(before) == 1368 and GETTER not in after and before == {**after, GETTER: 'blocked'},
          'unexpected resolver policy change')
    def inspect(build, flags, dex):
        return view['inspect'](frozen, out, build, flags, dex)
    original, counts = inspect(old, base['FLAGS'], base['DEX'])
    current, updated = inspect(tmp, FLAGS, DEX)
    counts['blocked'] -= 1
    check(current == original and updated == counts, 'changed component or API labels')
    print('PASS stock resolver. One blocked preview getter removed. Same labelled additions and components.')


def main(lab, out, old):
    os.umask(0o077)
    work, frozen = lab / 'companion-lab', lab / 'frozen'
    scratch = work / 'services-stock-resolver'
    check(scratch.resolve(strict=True) == scratch and scratch.stat().st_uid == os.getuid()
          and scratch.stat().st_mode & 0o777 == 0o700 and old.is_relative_to(work / 'services-minimal')
          and all(not scratch.is_relative_to(p) and ':' not in str(p)
                  for p in (out, old, frozen, ROOT.parents[1])), 'private canonical scratch required')
    tmp = Path(mkdtemp(dir=scratch, prefix='run.'))
    print(tmp.name, flush=True)
    java = pinned(frozen / 'prebuilts/jdk/jdk21/linux-x86/bin', 'java',
                  'cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842')
    prepare(old, tmp, frozen)
    compile_profile(old, tmp, frozen, out, work, java)
    opts = [java, '-XX:-UsePerfData', '-XX:ActiveProcessorCount=4', '-Djava.io.tmpdir=' + str(tmp)]
    replacements = dict(replay['rebuild'](tmp, out, frozen, opts, t, main_count=850)
                        for t in replay['TARGETS'])
    base['scan'](tmp.glob('changed-framework*/*.dex'))
    replay['policy'](tmp, out, frozen, replacements)
    replay['report'](tmp, out, replacements, expected_flags=FLAGS)
    compare(old, tmp, out, frozen)


if __name__ == '__main__':
    main(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))
