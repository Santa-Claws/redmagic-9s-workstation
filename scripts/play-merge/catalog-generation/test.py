"""Historical, blocked 1011 plan and simulated first connection. No updater."""
from argparse import ArgumentParser
from contextlib import redirect_stdout
from copy import deepcopy
import fcntl
from io import StringIO
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

from cryptography.exceptions import InvalidSignature

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
p = runpy.run_path(str(BASE / 'catalog-plan/plan.py'))
state = runpy.run_path(str(BASE / 'sdk-bound-state/test.py'))
verify, copy = state['verify'], state['copy_file']
service = runpy.run_path(str(verify(BASE / 'services-identity/prepare.py',
    '7639760bce486e7eeff6980e5d18b17f9f18c16c7d76fd1bffd9b471d860bc0c')))
trial, cp, require = p['trial'], p['cp'], p['require']
index = trial['index']
core, store, holder = trial['NAMES']
stamp = index['FIRST_TIME']
receipt = 'e1ca5cafea8d4f8e6b3274ff8c2d87a6afe4cffa3f41bd27f51f668c1ba75801'


def compare_refresh(frozen, sources, work):
    blocks = []
    for gen, expected in (
        ('1009', 'bec59c31afbda6d7860fc1c395a624149649045797595a580c90b2b9b49778d9'),
        ('1011', 'e4266a9a07274a322e71d7335081f9678c49cce78eadab2bbc34f27f6d835e23'),
    ):
        source = sources / gen / 'src/app/grapheneos/gmscompat/BinderGms2Gca.kt'
        lines = verify(source, expected).read_text().splitlines()
        offset = lines.index('        if (config.version != configHolderInfo(ctx).longVersionCode) {')
        blocks.append('\n'.join(lines[offset:offset + 3]))
    require(blocks[0] == blocks[1], 'different refresh logic')
    src = work / 'Refresh.kt'
    src.write_text((HERE / 'Refresh.kt.in').read_text().replace('@REFRESH@', blocks[0]))
    home = frozen / 'prebuilts/jdk/jdk21/linux-x86'
    kt = frozen / 'external/kotlinc'
    compiler = verify(kt / 'bin/kotlinc', '64d62a197fbec5f32f77c6724cce33ead4034b2ec3f873c056cde19fe00f324e')
    verify(kt / 'lib/kotlin-compiler.jar', 'cb2b7b0b82ad5b6ddc2e8c6c41c73e837a2b42e2abf64af64dda1b6173609790')
    lib = verify(kt / 'lib/kotlin-stdlib.jar', '65d12d85a3b865c160db9147851712a64b10dadd68b22eea22a95bf8a8670dca')
    opts = dict(env=dict(PATH='/usr/bin:/bin', JAVA_HOME=str(home), TMPDIR=str(work),
                HOME=str(work), LC_ALL='C.UTF-8'), cwd=work, timeout=90, check=True)
    subprocess.run([compiler, '-J-Xmx384m', '-J-XX:ActiveProcessorCount=2',
                    '-J-Djava.io.tmpdir=' + str(work), '-d', 'test.jar', src], **opts)
    subprocess.run([home / 'bin/java', '-cp', f'test.jar:{lib}', 'RefreshKt'], **opts)


def projection(packages, checkpoint):
    # Retain the package-level signers and dependencies from this same checkpoint.
    # Both application versions and split inventories must change together.
    old = trial['project'](packages)
    require(trial['digest'](old) == trial['PROJECTION'], 'old generation drift')
    versions = (service['VERSIONS'][core], service['VERSIONS'][store], 179)
    trial['check_transition'](trial['VERSIONS'], versions)
    caps = trial['policy']['CAPS']
    require(trial['policy']['transition'](trial['VERSIONS'][:2], versions[:2]) == 'over cap'
            and all(x > y for x, y in zip(versions[:2], caps, strict=True)), 'expected cap denials')
    new = deepcopy(old)
    new['companion'] = 1011
    for name, version in zip(trial['NAMES'], versions, strict=True):
        package = packages[name]
        require(index['candidate'](package, 1011) == version, 'wrong variant')
        if name == holder:
            continue
        variant = package['variants'][str(version)]
        require(variant['staticDeps'] == ['app.grapheneos.gmscompat >= 1011'] and
                variant['channel'] == 'stable' and new['packages'][name]['signer'] in package['signatures'],
                'generation requirements changed')
        files = {f: [size, digest] for f, size, digest in zip(
            variant['apks'], variant['apkSizes'], variant['apkHashes'], strict=True)}
        selected = p['split']['expected'](name, companion=1011)
        names = ['base.apk', *sorted(f'split_{k}.apk' for k in selected if k != 'base')]
        new['packages'][name].update(version=version, files={f: files[f] for f in names})
    return dict(selection=new, checkpoint=checkpoint, caps=caps, preview=trial['policy']['PINS'],
                fullChildren=(core, store), external=holder, userAction='required', blocked=True)


def measure(plan, root, config):
    # Re-read the exact verified bytes from the private stand-in for installed state.
    row = plan['selection']
    p['cache']['layout'](root, config, row)
    for name, package in row['packages'].items():
        folder = config if name == holder else root / name / str(package['version'])
        for filename, spec in package['files'].items():
            p['consume'](folder / filename, spec)
    p['cache']['layout'](root, config, row)


def first(plan, root, config, history, frozen, preview, now):
    require(trial['digest'](plan) == receipt, 'unreviewed plan')
    with cp['directory'](history) as fd:
        fcntl.flock(fd, fcntl.LOCK_SH)
        source = index['read'](root / 'build.gradle.kts', 128 * 1024)
        data = cp['previous'](fd)
        checkpoint = cp['authenticated'](source, data, stamp)
        require(checkpoint == plan['checkpoint'] and type(now) is int and 0 <= now - stamp <= 1,
                'unexpected checkpoint or time')
        require(index['read'](root / 'metadata.1.0.sjson', cp['LIMIT']) == data, 'snapshot changed')
        trial['check_preview'](trial['preview_inputs'](preview))
        measure(plan, root, config)
        checker = verify(BASE / 'config-candidate/check.py',
                         'b6263f5236b35b619f77b67f6d68ed1fd707bb803f137a52ec9ee56fe1a896c8')
        tools = frozen / 'prebuilts/sdk/tools/linux'
        verify(tools / 'bin/aapt2', '0f4474300b737e9bf68fcb3cbb3338c958e51899e3be93c6f429b3aae0ca48df')
        verify(tools / 'lib/apksigner.jar', '9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9')
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, '-IB', checker, root, config, tools,
                            frozen / 'prebuilts/jdk/jdk25/linux-x86/bin'], cwd=tmp, check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
        measure(plan, root, config)
        require(cp['previous'](fd) == data, 'checkpoint changed')
    return 'BLOCKED'


def run(frozen, stock, preview, catalog, config, sources, scratch):
    workdir = state['host'].private(scratch)
    with tempfile.TemporaryDirectory(dir=workdir) as td:
        work = Path(td)
        tempfile.tempdir = td
        os.environ.update(TMPDIR=td, HOME=td, PATH=str(frozen / 'prebuilts/jdk/jdk21/linux-x86/bin') + ':/usr/bin:/bin',
                          JAVA_TOOL_OPTIONS='-Xmx384m -XX:ActiveProcessorCount=2 -Djava.io.tmpdir=' + td)
        root, copied, history = work / 'packages', work / 'holder', work / 'checkpoint'
        root.mkdir()
        copied.mkdir()
        for name, size in (('base.apk', 24755), ('gmscompat_config', 13869)):
            copy(config / name, copied / name, size)
        tools = stock / 'host/linux-x86/bin'
        clusters, _ = service['prepare'](frozen, preview, catalog, root, tools, verify, copy, require)
        for apk in clusters[store].iterdir():
            permissions = subprocess.check_output([tools / 'aapt2', 'dump', 'permissions', apk],
                                                  timeout=30, text=True)
            require(permissions.startswith('package: ' + store + '\n')
                    and 'REQUEST_INSTALL_PACKAGES' not in permissions, 'Store request changed')
            if apk.name == 'base.apk':
                require("uses-permission: name='android.permission.INSTALL_PACKAGES'" in permissions,
                        'unexpected base manifest')
        source = index['read'](root / 'build.gradle.kts', 128 * 1024)
        data = index['read'](root / 'metadata.1.0.sjson', cp['LIMIT'])
        checkpoint = cp['record'](history, source, data, now=stamp, max_age=1, bootstrap=True)
        with redirect_stdout(StringIO()):
            packages = index['verified'](source, data, stamp)
        plan = projection(packages, checkpoint)
        print('Historical plan', trial['digest'](plan), flush=True)
        tests(plan, root, copied, history, frozen, preview)
        compare_refresh(frozen, sources, work)


def tests(plan, root, config, history, frozen, preview):
    # All mutations are confined to this run's private temporary copies.
    rejected = 0

    def attempt(row=plan, now=stamp):
        return first(row, root, config, history, frozen, preview, now)

    def refuse(reason, **kwargs):
        nonlocal rejected
        try:
            attempt(**kwargs)
        except ValueError as error:
            require(str(error) == reason, 'wrong denial')
        except (FileNotFoundError, subprocess.CalledProcessError, InvalidSignature) as error:
            require(type(error) is reason, 'wrong failure')
        else:
            raise AssertionError('missed drift')
        rejected += 1

    require(attempt() == 'BLOCKED', 'unexpected decision')
    for time in (stamp - 1, stamp + 2):
        refuse('unexpected checkpoint or time', now=time)
    for path, value in (
            (('selection', 'user'), 10), (('selection', 'companion'), 1009),
            (('selection', 'packages', store, 'version'), trial['VERSIONS'][1]),
            (('selection', 'packages', core, 'signer'), '0' * 64),
            (('selection', 'packages', holder, 'version'), 170),
            (('fullChildren',), (core,)), (('userAction',), 'silent'), (('blocked',), False)):
        altered = deepcopy(plan)
        field = altered
        for key in path[:-1]:
            field = field[key]
        field[path[-1]] = value
        refuse('unreviewed plan', row=altered)

    cluster = root / store / str(service['VERSIONS'][store])
    split = cluster / 'split_config.en.apk'
    for file, reason in ((history / cp['FILE'], FileNotFoundError),
                         (split, 'unexpected contents'), (config / 'base.apk', 'unexpected contents')):
        saved = file.rename(root.parent / 'saved')
        try:
            refuse(reason)
            if file == split:
                file.symlink_to(saved)
                refuse('bad file')
                file.unlink()
        finally:
            saved.replace(file)
    extra = cluster / 'extra.apk'
    extra.touch()
    refuse('unexpected contents')
    extra.unlink()
    for file, reason in ((history / cp['FILE'], InvalidSignature),
                         (root / 'metadata.1.0.sjson', 'snapshot changed'),
                         (split, 'Changed bytes'), (config / 'base.apk', 'Changed bytes'),
                         (config / 'gmscompat_config', subprocess.CalledProcessError)):
        with file.open('r+b', buffering=0) as stream:
            byte = stream.read(1)
            stream.seek(0)
            stream.write(bytes([byte[0] ^ 1]))
            try:
                refuse(reason)
            finally:
                stream.seek(0)
                stream.write(byte)
    require(attempt(now=stamp + 1) == 'BLOCKED', 'unexpected decision after restoration')
    print(rejected, 'negative checks passed. Both intact preflights BLOCKED.', flush=True)
    print('Release caps exceeded. Preview rejects ordinary delivery. Store lacks the request.', flush=True)


if __name__ == '__main__':
    os.umask(0o077)
    cli = ArgumentParser(description=__doc__)
    for name in ('frozen', 'stock', 'preview', 'catalog', 'config', 'sources', 'scratch'):
        cli.add_argument(name, type=Path)
    run(*(path.resolve(strict=True) for path in vars(cli.parse_args()).values()))
