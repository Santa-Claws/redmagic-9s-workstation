"""Compile one disabled 1011 framework and check ART input contracts in private scratch."""
from argparse import ArgumentParser
import os
from pathlib import Path
from runpy import run_path
from subprocess import run
import sys
from tempfile import mkdtemp
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
CLASSES = '852ca5a184f765b73b503653369c2ab9c619cb276458118b9855cabac6dd4989'
REPORTS = ('1011', '24bffb9bde0821d9f426f2196b23f042cfeffcde028b83133f80fd5811894829',
           'babbe02b5c543648b54fe96559364d7f5282068e4797a1cdc659e0723be05c68')
FLAGS = '5bc58ec5b2374b04197d8e8739edca88d7625edd29796821887e3580e08cb8a6'

# Keep the compiler/consumer trials in a child interpreter. Both the old policy
# tools and the new callers use short module names such as test and generate.
replay = run_path(str(HERE.parent / 'sdk-joint-dex/replay.py'))
hidden = replay['hidden']
audit, pinned = replay['audit'], replay['pinned']


def compile_framework(lab, work, root, frozen, out):
    prep = pinned(HERE, 'prepare.py',
                  'd0ea5c065985814cc19367d584d48e6defd0548b94899462aec565913b83fb60')
    folder = HERE.parent / 'sdk-joint'
    overlay = pinned(folder, 'overlay.py',
                     'e8385332537c3c2bfc10bb59cf7d84666333aba313828cfcd30d1600506cf45c')
    compile_sh = pinned(folder, 'compile.sh',
                        '55ee2b9b95b19209b6138bc4ed5a0528a7bfaaddfdbfc6dd417658802f3279f6')
    build = root / 'build'
    env = dict(PATH='/usr/bin:/bin', LC_ALL='C.UTF-8', HOME=str(root), TMPDIR=str(root),
               JAVA_HOME=str(frozen / 'prebuilts/jdk/jdk21/linux-x86'))
    opts = dict(cwd=root, env=env, timeout=600, check=True)
    run([sys.executable, '-IBu', prep, lab], **opts)
    run_path(str(prep))['framework'](root, work, frozen, run_path(str(overlay)))
    run(['/bin/bash', compile_sh, frozen, out, work / 'joint7', build, '--services-1011'], **opts)
    names = hidden['verify'](build / 'classes', 885, CLASSES)
    with ZipFile(build / 'joint.jar', 'x') as jar:
        for name in names:
            audit.check(name.endswith('.class'), 'class output type')
            jar.write(audit.regular(build / 'classes', name), name)
    print('Rebuilt 885 pinned classes from one source tree.')
    return build, names


def members(tmp, frozen, out, java, names):
    _, lists = audit.baseline(out, frozen)
    tool = pinned(out / 'host/linux-x86/framework', 'class2nonsdklist.jar',
                  'ddc655d44dfedd51f940d5d9ca6fa4bec11f99107cf59a504de3c733b96a7bbd')
    cmd = [java, '-Xmx256m', '-XX:-UsePerfData', '-XX:ActiveProcessorCount=2',
           '-Djava.io.tmpdir=' + str(tmp), '-jar', tool]
    opts = dict(cwd=tmp, check=True, timeout=90,
                env=dict(PATH='/usr/bin:/bin', HOME=str(tmp), TMPDIR=str(tmp), LC_ALL='C.UTF-8'))
    with (tmp / 'members.txt').open('xb') as stream:
        run([*cmd, '-m', 'joint.jar'], stdout=stream, **opts)
    run([*cmd, '-s', out / 'soong/hiddenapi/hiddenapi-stub-flags.txt',
         '-w', 'flags.csv', 'joint.jar'], **opts)
    ids = audit.compare(tmp, REPORTS, out, frozen, lists)
    hidden['coverage'](frozen, out, tmp, names, ids, tmp)


def main():
    os.umask(0o077)
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('lab', type=Path)
    parser.add_argument('stock', type=Path)
    parser.add_argument('--classes-only', action='store_true', help='skip the full DEX replay')
    args = parser.parse_args()
    lab, out = (p.resolve(strict=True) for p in (args.lab, args.stock))
    frozen, work = lab / 'frozen', lab / 'companion-lab'
    scratch = work / 'services-bundle'
    audit.check(all(p.resolve(strict=True) == p and p.is_dir() and ':' not in str(p)
                    for p in (scratch, frozen, out))
                and scratch.stat().st_uid == os.getuid() and not scratch.stat().st_mode & 0o077
                and all(not scratch.is_relative_to(p) for p in (frozen, out, HERE.parents[2])),
                'choose private canonical scratch outside the inputs and checkout')
    root = Path(mkdtemp(dir=scratch, prefix='check.'))
    print('Run directory', root.name, flush=True)
    java = pinned(frozen / 'prebuilts/jdk/jdk21/linux-x86/bin', 'java',
                  'cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842')
    tmp, names = compile_framework(lab, work, root, frozen, out)
    members(tmp, frozen, out, java, names)
    if args.classes_only:
        print('DEX checks skipped')
        return
    opts = [java, '-XX:-UsePerfData', '-XX:ActiveProcessorCount=4', '-Djava.io.tmpdir=' + str(tmp)]
    replacements = dict(replay['rebuild'](tmp, out, frozen, opts, target, main_count=860)
                        for target in replay['TARGETS'])
    replay['policy'](tmp, out, frozen, replacements)
    replay['report'](tmp, out, replacements, expected_flags=FLAGS)
    print('Disabled 1011 replay passed. No boot or runtime result.')


if __name__ == '__main__':
    main()
