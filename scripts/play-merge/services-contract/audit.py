"""Regenerate and compare the two pinned Binder transports, offline by default."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
from subprocess import run
from tempfile import TemporaryDirectory
from zipfile import ZipFile

REVISIONS = {
    '1009': ('7d409cf5c025de0731d60aaf20aba19db1da155f', '9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6'),
    '1011': ('aac75494497cf4ab8b52615d167ccb4d847b9e14', 'ec7666502af6011bc3ed0356fa34746bde8e230e'),
    'qpr2': ('8209fe0ab30eaf097c380bb373bc6433b29c3556', None),
}
PKG = 'com/android/internal/gmscompat/'
APP = 'src/app/grapheneos/gmscompat/'
MAIN, CLIENT = 'IGms2Gca', 'IClientOfGmsCore2Gca'
HIDDEN = {
    'android/database/IContentObserver.class': 'f4208fb7601cfba5c068a848a9d6b01711cd220e0fef894059d62b9441eef40f',
    'android/database/IContentObserver$Stub.class': 'b9306da10fd1133f4012a726a9cc6de6e716b1a87f85efed3e3924b3f8718949',
    'android/content/pm/BaseParceledListSlice.class': '631ce2ff0d2c7852a0c45693b4935db65e84b9d6ac13da044f07e510247aeec3',
    'android/content/pm/StringParceledListSlice.class': 'e007e2cb873ce3330435f48bd127843d0f994f7ec936af4bd658335892b71daa',
}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def pinned(path, digest):
    check(not path.is_symlink() and path.is_file(), 'Missing or linked ' + path.name)
    with path.open('rb') as stream:
        from hashlib import file_digest
        check(file_digest(stream, 'sha256').hexdigest() == digest, 'Pin drift ' + path.name)
    return path


def sources():
    pins = pinned(Path(__file__).with_name('sources.sha256'),
                  '07f9580a6dfd62e7689f23872a936eff1f6d0f82c1a45b18918efd2642148585')
    for row in pins.read_text().splitlines():
        digest, name = row.split()
        version, path = name.split('/', 1)
        app = not path.startswith('core/')
        repo = 'packages_apps_GmsCompat' if app else 'frameworks_base'
        rev = REVISIONS[version][app]
        yield name, digest, f'https://raw.githubusercontent.com/GrapheneOS/platform_{repo}/{rev}/{path}'


def put(path, data, digest):
    check(sha256(data).hexdigest() == digest, 'Invalid bytes ' + path.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(data)


def fetch(dest):
    from urllib.request import build_opener, HTTPRedirectHandler

    class Direct(HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None

    check(not any(dest.iterdir()), 'Fetch requires empty private directory')
    opener = build_opener(Direct)
    for name, digest, url in sources():
        with opener.open(url, timeout=15) as reply:
            check(reply.status == 200 and reply.url == url, 'Unexpected response')
            put(dest / name, reply.read(65537), digest)


def parse(aidl, java, descriptor, kt=None):
    """Intentionally restricted to the simple signatures in the pinned AIDL files."""
    check(f'DESCRIPTOR = "{descriptor}";' in java, 'Descriptor drift')
    codes = re.findall(r'int TRANSACTION_(\w+) = \(android.os.IBinder.FIRST_CALL_TRANSACTION \+ (\d+)\);', java)
    body = re.sub('//[^\n]*', '', aidl).split('{', 1)[1].split('}')[0]
    lines = [' '.join(s.split()) for s in body.split(';') if s.strip()]
    check(len(lines) == len(codes) == java.count('mRemote.transact('), 'Incomplete transaction table')
    result = {}
    for code, (decl, (method, offset)) in enumerate(zip(lines, codes), 1):
        prefix, params = decl[:-1].split('(')
        flags = prefix.split()
        check(decl.endswith(')') and flags[-1] == method and int(offset) == code - 1, 'Code drift')
        oneway = 'oneway' in flags
        channel = 'null, android.os.IBinder.FLAG_ONEWAY' if oneway else '_reply, 0'
        check(f'mRemote.transact(Stub.TRANSACTION_{method}, _data, {channel})' in java, 'Reply drift')
        params = params.split(', ') if params else []
        check(not re.search(r'\b(out|inout)\b', decl), 'Unexpected direction')
        if kt is not None:
            def kotlin(tokens):
                t = tokens[-1]
                t = {'void': 'Unit', 'int': 'Int', 'boolean': 'Boolean', 'long': 'Long',
                     'String[]': 'Array<String>'}.get(t, t)
                return t + ('?' if '@nullable' in tokens else '')
            match = re.search(r'^    override fun ' + method + r'\(([^)]*)\)(?:: (\w+\??))?', kt, re.M)
            check(match and (match[2] or 'Unit') == kotlin(flags[:-1]), method + ' result mismatch')
            types = [p.split(': ')[1] for p in match[1].split(',') if p]
            check(types == [kotlin(p.split()[:-1]) for p in params], method + ' parameter mismatch')
        result[method] = (code, oneway, ' '.join(flags[:-1]).removeprefix('oneway '), tuple(params))
    check(len(result) == len(lines), 'Overloaded method')
    return result


def negative_controls(decl, java, descriptor, kt):
    for i, args in enumerate((
        (decl, java, descriptor + 'Other', kt),
        (decl, java.replace('TRANSACTION + 0', 'TRANSACTION + 1', 1), descriptor, kt),
        (decl, java.replace('_reply, 0);', 'null, 1);', 1), descriptor, kt),
        (decl.replace('in Intent', 'out Intent', 1), java, descriptor, kt),
        (decl, java, descriptor, kt.replace('processBinder: IBinder', 'processBinder: String')),
        (decl, java, descriptor, kt.replace('): GmsCompatConfig {', '): GmsCompatConfig? {', 1)),
    )):
        try:
            parse(*args)
        except ValueError:
            continue
        raise ValueError(f'Malformed control {i} passed')
    print('Six malformed contract controls rejected')


def routes(root, version):
    app = root / APP
    fw = (root / 'core/java' / PKG / 'GmsCompatApp.java').read_text()
    manifest = (root / 'AndroidManifest.xml').read_text()
    if version == '1009':
        rpc = (app / 'RpcProvider.kt').read_text()
        for code, name in enumerate((MAIN, CLIENT)):
            check(f'RPC_GET_BINDER_{name} = {code};' in fw and f'wrapBinder(Binder{name[1:]})' in rpc
                  and '".RpcProvider"' in manifest, 'Provider mismatch')
    else:
        for name, component, returned in [(MAIN, 'GmsCompatService', 'BinderGms2Gca.INSTANCE'),
                                          (CLIENT, 'GmsClientCompatService', 'binder')]:
            service = (app / (component + '.java')).read_text()
            check(f'".{component}"' in manifest and f'".{component}"' in fw
                  and f'{name}.Stub.asInterface(binder)' in fw and f'return {returned};' in service
                  and (name != CLIENT or 'new BinderClientOfGmsCore2Gca(' in service), 'Service mismatch')


def build(root, version, tool, javac, sdk):
    src = root / version
    routes(src, version)
    inputs = src / 'core/java'
    out = src / 'gen'
    paths = sorted(inputs.rglob('I*.aidl'))
    run([tool, '--lang=java', '--min_sdk_version=36', '-I' + str(inputs),
         '-I' + str(root / 'includes'), '-p' + str(sdk.parent / 'framework.aidl'),
         '-o' + str(out), *paths], check=True, timeout=30, cwd=root)
    files = sorted(out.rglob('*.java'))
    check(len(files) == len(paths), 'Unexpected generated files')
    opts = [javac, '-J-XX:-UsePerfData', '-J-Xmx256m', '-J-Djava.io.tmpdir=' + str(root),
            '-source', '8', '-target', '8', '-proc:none', '-Xlint:-options', '-bootclasspath', sdk,
            '-d', src / 'classes', *files]
    # No upstream code runs. First ensure the SDK alone still fails on the known hidden types.
    err = run([*opts, '-cp', sdk], cwd=root, capture_output=True, text=True, timeout=30)
    hidden = 'IContentObserver' if version == '1009' else 'StringParceledListSlice'
    check(err.returncode == 1 and set(re.findall(r'symbol:\s+class (\w+)', err.stderr)) ==
          {'BinderDef', 'GmsCompatConfig', hidden}, 'Unexpected SDK-only result')
    run([*opts, '-cp', root / 'extra'], check=True, timeout=30, cwd=root)
    tables = {}
    for path in paths:
        stem = path.relative_to(inputs).with_suffix('')
        descriptor = '.'.join(stem.parts)
        kt = (src / APP / ('Binder' + path.stem[1:] + '.kt')).read_text() if path.stem in (MAIN, CLIENT) else None
        java = (out / stem.with_suffix('.java')).read_text()
        table = parse(path.read_text(), java, descriptor, kt)
        if version == '1011' and path.stem == MAIN:
            negative_controls(path.read_text(), java, descriptor, kt)
        tables[path.stem] = table
        print(version, descriptor)
        for name, (code, oneway, ret, args) in table.items():
            ins = ', '.join('in ' + arg.removeprefix('in ') for arg in args)
            print(f'  {code:2} {"oneway" if oneway else "sync  "} {name}({ins}) -> {ret}')
    return tables


def audit(root, cache, frozen, stock, joint):
    for name, digest, _ in sources():
        put(root / name, pinned(cache / name, digest).read_bytes(), digest)
    igms = 'core/java/' + PKG + 'IGms2Gca.aidl'
    legacy = (root / 'qpr2' / igms).read_text()
    check(legacy.removesuffix('}\n') + '\n    oneway void maybeShowRcsRequirementsNotification(boolean isTs43Verification);\n}\n'
          == (root / '1009' / igms).read_text(), 'Unexpected early QPR2 delta')
    tool = pinned(stock / 'host/linux-x86/bin/aidl',
                  '2f7c4260143406ab7feb9cf7e27fd6746f512b71250d30e76d271a9f0dcf6324')
    jdk = frozen / 'prebuilts/jdk/jdk21/linux-x86'
    javac = pinned(jdk / 'bin/javac', '18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa')
    pinned(jdk / 'lib/modules', '4bddbec43a2fbf497528b9b0227a285e80c015c825921dc7a4181bdb4176ad36')
    sdk = pinned(frozen / 'prebuilts/sdk/36/public/android.jar',
                 'd9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a')
    pinned(sdk.parent / 'framework.aidl', 'd45522596d198f64877be16fef2c8c3384b095e83eafec46976f5c5836619b20')
    for name, digest in [
        ('android/database/IContentObserver.aidl', 'a9640ecf33e7da6235cac63a9b58bed19fe478cad5387ce1a873b9de08c71813'),
        ('android/content/pm/StringParceledListSlice.aidl', '88f697ee11448d3fe0b215a542903613d8f588c05f419b5e120c814d93951568')]:
        put(root / 'includes' / name, (frozen / 'frameworks/base/core/java' / name).read_bytes(), digest)
    for name, digest in [
        ('android/os/BinderDef.class', '1e08ac0ca74baa9580f9beee7063189f8a59b177c7d87f52b5945ce3fa649e27'),
        (PKG + 'GmsCompatConfig.class', '1236fc968dcbd1a9c47d0b69d4c4c35ef88307c7be33c5075e548a234a3908d5')]:
        put(root / 'extra' / name, (joint / 'classes' / name).read_bytes(), digest)
    with ZipFile(stock / 'soong/.intermediates/frameworks/base/framework-minus-apex/android_common/combined/framework.jar') as jar:
        for name, digest in HIDDEN.items():
            with jar.open(name) as f:
                put(root / 'extra' / name, f.read(262144), digest)
    old, new = [build(root, version, tool, javac, sdk) for version in ('1009', '1011')]
    for iface in (MAIN, CLIENT):
        a, b = old[iface], new[iface]
        print(iface, 'unchanged', sorted(k for k in a.keys() & b.keys() if a[k] == b[k]))
        print('  changed', sorted(k for k in a.keys() & b.keys() if a[k] != b[k]))
        print('  removed', sorted(a.keys() - b.keys()), 'added', sorted(b.keys() - a.keys()))
    check(tuple(map(len, (old[MAIN], new[MAIN], old[CLIENT], new[CLIENT]))) == (22, 20, 5, 4),
          'Unexpected transaction counts')
    check(old[MAIN]['connect'][0] == 2 and new[MAIN]['connect'][0] == 1
          and old[MAIN]['onPlayStorePendingUserAction'][1] and not new[MAIN]['onPlayStorePendingUserAction'][1]
          and old[CLIENT]['maybeGetBinderDef'] == new[CLIENT]['maybeGetBinderDef'], 'Transport drift')
    print('Verified both generations. SDK-only compile rejected both. Supplemental javac passed.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('cache', type=Path)
    p.add_argument('--fetch', action='store_true', help='HTTPS source files only, empty cache required')
    for opt in ('frozen', 'stock', 'joint'):
        p.add_argument(opt, type=Path, nargs='?')
    args = p.parse_args()
    cache = args.cache.resolve(strict=True)
    stat = cache.stat()
    check(cache.is_dir() and stat.st_uid == os.getuid() and not stat.st_mode & 0o077,
          'Use a private cache directory')
    if args.fetch:
        check(args.frozen is None, 'Fetch separately')
        fetch(cache)
    else:
        check(args.joint is not None, 'Need frozen source, stock out and joint7')
        for key in ('JDK_JAVAC_OPTIONS', 'JAVA_TOOL_OPTIONS', '_JAVA_OPTIONS', 'CLASSPATH'):
            os.environ.pop(key, None)
        os.environ['LC_ALL'] = 'C'
        with TemporaryDirectory(dir=cache) as tmp:
            os.environ['TMPDIR'] = tmp
            audit(Path(tmp), cache, args.frozen.resolve(), args.stock.resolve(), args.joint.resolve())
