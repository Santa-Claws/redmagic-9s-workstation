"""Host-only derivative with the original framework-location module and factory."""
from hashlib import sha256
import os
from pathlib import Path
from runpy import run_path
from shutil import copytree, rmtree
import sys
from tempfile import mkdtemp, TemporaryDirectory
from types import FunctionType
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
source = ROOT / 'services-stock-resolver/test.py'
if sha256(source.read_bytes()).hexdigest() != 'df252faf9c0722934086dfc5054245fdeeb94e96a2fab40b8e0a8d658453f70d':
    raise ValueError('review stock resolver profile')
prior = run_path(str(source))
base, replay, verify, pinned, check = (prior[k] for k in ('base', 'replay', 'verify', 'pinned', 'check'))
soong = run_path(str(pinned(ROOT / 'services-soong', 'test.py',
                            '585f057f20a1877106ffbbb9d7e9cd7f348cb16211f1e0199445c8374dcc465b')))
once = base['once']
CORE = Path(soong['CORE'])
LOC = Path(soong['LOC'])
IMPORT = 'import android.location.HookedLocationManager;\n'


def trim(old, tmp, frozen):
    verify(old / 'tree', 123, '563f7d8e58af561685228fe4cc5956bbab5caaf472153080295a86c8aae670ad')
    verify(old / 'src', 37, '8224f5749db0c17936eea7bbd7d4fafe3ac96da2bc2e5633ba2107d5598b5529')
    verify(old / 'classes', 875, prior['RESTORED'])
    verify(old / 'server', 168, prior['SERVER'])
    copytree(old / 'src', tmp / 'src')
    tree = copytree(old / 'tree', tmp / 'tree')
    location = tree / LOC / 'android/location'
    for name in ('HookedLocationManager.java', 'LocationManager.java'):
        (location / name).unlink()
    check(not any(p.is_file() for p in (tree / LOC).rglob('*')), 'unexpected location input')
    hooks = tree / CORE / 'android/app/ActivityThreadHooks.java'
    hooks.write_text(once(once(hooks.read_text(), IMPORT),
                          '        HookedLocationManager.setFlags(flags[AppBindArgs.FLAGS_IDX_HOOKED_LOCATION_MANAGER]);\n\n'))
    name = CORE / 'android/app/SystemServiceRegistry.java'
    stock = pinned(frozen, str(name), 'bcac18fa2dbea89020be2925c2e1bb67b254e00a97f57de257c4e1bb1e31af52')
    registry = tree / name
    def factory(text):
        return text[text.index('        registerService(Context.LOCATION_SERVICE,'):
                    text.index('        registerService(Context.NETWORK_POLICY_SERVICE,')]
    text = once(registry.read_text(), IMPORT)
    registry.write_text(once(text, factory(text), factory(stock.read_text())))
    verify(tree, 121, "900affd20b8a6366275c99157715f1da9530b4e33f2bd9af5fa98a89649a9e6f")


def compile_pair(tmp, frozen, out, work):
    # The stock compilation helper expects 112 Java sources including two location classes.
    def adapt(data, key, replacement=''):
        return once(data, key, replacement.replace('${#core[@]} == 112', '${#core[@]} == 110'))

    def candidate(path, n, pin):
        if path == tmp / 'classes':
            check((n, pin) == (875, prior['ORIGINAL']), 'unexpected compiler baseline')
            return verify(path, 850, CLASSES)
        check((path, n, pin) == (tmp / 'server', 168, prior['SERVER']), 'unexpected server baseline')
        return verify(path, n, pin)
    compiler = base['compile_pair']
    return FunctionType(compiler.__code__, dict(compiler.__globals__, once=adapt, verify=candidate))(
        tmp, frozen, out, work)


CLASSES = '6a914d6359e98e4c7aeac040b000f981977950585f66ade927000d89e32fc51c'
REPORTS = ('stock-location', '508095b2c82429a55176b1156536a7baec3d1af843c4e35bd9b5869b0d2040aa',
           prior['REPORTS'][2])


def coverage(frozen, out, build, names, members, tmp):
    # The combined replay includes 25 location classes and their synthetic methods.
    # Check the stock framework family coverage separately on this core-only delta.
    hidden = base['hidden']
    cp = hidden['CP']
    jar = next(n for n in cp if n.endswith('/combined/framework.jar'))
    stock = pinned(out / 'soong/.intermediates', jar, cp[jar])
    roots = {n[:-6].partition('$')[0] for n in names}
    with ZipFile(stock) as z:
        scoped = {n for n in z.namelist() if n.endswith('.class') and n[:-6].partition('$')[0] in roots}
    check(len(scoped) == 750 and scoped <= set(names), 'missing class sibling')
    hidden['provider'](frozen, build, members)
    hidden['transactions'](frozen, stock, tmp)


def check_classes(old, tmp, frozen, out, java, names):
    removed = {str(n.relative_to(old / 'classes')) for n in (old / 'classes').rglob('*.class')} - set(names)
    check(len(removed) == 25 and all(n.startswith('android/location/') for n in removed),
          'class loss outside location')
    changed = set()
    with ZipFile(tmp / 'joint.jar', 'x') as jar:
        for name in names:
            path = tmp / 'classes' / name
            if path.read_bytes() != (old / 'classes' / name).read_bytes():
                changed.add(name)
            jar.write(path, name)
    check(len(changed) == 162 and {n[:-6].partition('$')[0] for n in changed} ==
          {'android/app/ActivityThreadHooks', 'android/app/SystemServiceRegistry'}, 'unexpected class delta')
    for directory in ('tree', 'gen', 'src', 'classes', 'server'):
        scan((tmp / directory).rglob('*'))
    func = base['bundle']['members']
    members = FunctionType(func.__code__, dict(func.__globals__, REPORTS=REPORTS, hidden={'coverage': coverage}))
    members(tmp, frozen, out, java, names)


def scan(paths):
    paths = [p for p in paths if p.is_file()]
    base['scan'](paths)
    for path in paths:
        check(b'HookedLocationManager' not in path.read_bytes(), 'stale hook ' + path.name)


def headers(tmp, frozen, out):
    soong['packaging'](frozen, out)
    with TemporaryDirectory(dir=tmp) as directory:
        dst = Path(directory)
        core = copytree(tmp / 'tree' / CORE, dst / 'delta' / CORE)
        (core / 'Android.bp').unlink()
        (core / 'android/content/ContentResolver.java').unlink()
        env = dict(PATH='/usr/bin:/bin', LC_ALL='C.UTF-8', HOME=directory, TMPDIR=directory)
        flags, edges = soong['graph'](out)
        copytree(core, dst / 'aidl' / CORE)
        generated = soong['aidl'](out, frozen, dst / 'aidl', flags, dst, env)
        def body(p):
            return [line for line in p.read_bytes().splitlines() if not line.startswith(b' * Using: ')]
        for name, path in generated.items():
            check(body(path) == body(tmp / 'gen' / name), 'AIDL source drift')
        module = soong['HEADER']
        soong['turbine'](frozen, out, dst, env, module, edges[module], True, generated)
        for name, digest in [('new-framework.jar', '726f29e6d2d2a81a4bd0173d311e6f500a7079e4b4e8431f44ff8f2bd4367c55'),
                             ('new-relocated.jar', '8685b0d7198edc503db9ffc51e760b28365de78fb6020459483956eb1cbeb72f')]:
            with ZipFile(soong['pin'](dst / name, digest)) as jar:
                check(not any(b'HookedLocationManager' in jar.read(n) for n in jar.namelist()), 'header dependency')
        # Repeat the same stock location command against the new relocated core as well.
        def both(cmd, **kwargs):
            output = cmd.index('--output') + 1
            check(str(cmd[-1]) == module + 'jarjar/turbine/framework.jar'
                  and cmd[output] == dst / 'control-framework-location.jar', 'location edge changed')
            soong['run'](cmd, **kwargs)
            second = cmd.copy()
            second[-1] = dst / 'new-relocated.jar'
            second[output] = dst / 'new-framework-location.jar'
            soong['run'](second, **kwargs)
            def classes(path):
                with ZipFile(path) as jar:
                    return {n: jar.read(n) for n in jar.namelist() if n.endswith('.class')}
            original = classes(cmd[output])
            check(len(original) == 332 and original == classes(second[output]), 'location header drift')
            print('Same 332 stock location classes with stock and candidate core headers.')

        f = soong['turbine']
        location = soong['LOCATION']
        FunctionType(f.__code__, dict(f.__globals__, run=both))(
            frozen, out, dst, env, location, edges[location], False, generated)


FLAGS = 'fe181fe55a6554e1a4d402dc4182cdf36fff63645ddb5f081ad2a6b62960bbe0'
DEX = '1fd774d11730cc0bcdec93ba291f6dc90f479b916e7afee5c0ef803140663687'


def check_api(old, tmp, out, frozen, replacements):
    view = base['visibility']
    original = out / base['audit'].FLAGS
    before = view['difference'](original, pinned(old, 'flags', prior['FLAGS']))
    after = view['difference'](original, pinned(tmp, 'flags', FLAGS))
    lost = before.keys() - after.keys()
    check(len(before) == 1367 and len(lost) == 16 and after.items() <= before.items()
          and sum(k.startswith('Landroid/location/HookedLocationManager;->') for k in lost) == 15
          and any(k.startswith('Landroid/location/LocationManager$LocationListenerTransport$1;->')
                  for k in lost), 'unexpected API changes')
    components, _ = view['inspect'](frozen, out, tmp, FLAGS, DEX)
    check(components == {'Lcom/android/internal/gmscompat/GmcBinderDefs$BinderDefStateListener;',
                         'Lcom/android/internal/gmscompat/PlayStoreHooks$InternalBroadcastReceiver;'},
          'unexpected component change')
    boot, _ = base['audit'].graph(out)
    replay['compare']({n: out / n[4:] for n in boot}, replacements,
                      dict(view['rows'](original)), dict(view['rows'](tmp / 'flags')))


def main(lab, out, old):
    os.umask(0o077)
    work, frozen = lab / 'companion-lab', lab / 'frozen'
    scratch = work / 'services-no-location'
    check(scratch.resolve(strict=True) == scratch and scratch.stat().st_uid == os.getuid()
          and scratch.stat().st_mode & 0o777 == 0o700 and old.is_relative_to(work / 'services-stock-resolver')
          and all(not scratch.is_relative_to(p) and ':' not in str(p)
                  for p in (out, old, frozen, ROOT.parents[1])), 'private canonical scratch required')
    tmp = Path(mkdtemp(dir=scratch, prefix='run.'))
    print(tmp.name, flush=True)
    java = pinned(frozen / 'prebuilts/jdk/jdk21/linux-x86/bin', 'java',
                  'cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842')
    trim(old, tmp, frozen)
    names = compile_pair(tmp, frozen, out, work)
    check_classes(old, tmp, frozen, out, java, names)
    rmtree(tmp / 'includes')
    headers(tmp, frozen, out)
    opts = [java, '-XX:-UsePerfData', '-XX:ActiveProcessorCount=4', '-Djava.io.tmpdir=' + str(tmp)]
    target, location = replay['TARGETS']
    check(target[0] == replay['MAIN'] and location[0] == replay['LOCATION'], 'unexpected split')
    replacements = dict([replay['rebuild'](tmp, out, frozen, opts, target, main_count=850)])
    rmtree(tmp / 'original-framework')
    for name in ('raw-framework.jar', 'input-framework.jar', '0framework.jar', '1framework.jar',
                 'patch-framework.jar'):
        (tmp / name).unlink()
    scan(tmp.glob('changed-framework/*.dex'))
    replay['policy'](tmp, out, frozen, replacements)
    (tmp / 'stubs').unlink()
    check_api(old, tmp, out, frozen, replacements)
    (tmp / 'framework.jar').unlink()
    print('PASS stock location, 850 core and 168 server classes, 16 fewer added boot members.')


if __name__ == '__main__':
    main(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))
