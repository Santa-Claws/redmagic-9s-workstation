"""Compile the unmodified provider as a negative control and replay isolated lifecycle methods."""
from hashlib import sha256
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
APP = HERE.parent / 'services-bundle-app'


def check(ok, why):
    if not ok:
        raise SystemExit(why)


def read(path, pin):
    data = path.read_bytes()
    check(sha256(data).hexdigest() == pin, 'unexpected ' + path.name)
    return data


def method(src, signature):
    check(src.count('    ' + signature) == 1, signature)
    start = src.index('    ' + signature)
    return src[start:src.index('\n    }', start)+6]


def replay(lab, bundle, candidate=None):
    jdk = lab/'frozen/prebuilts/jdk/jdk21/linux-x86/bin'
    android = Path('frameworks/base/core/java/android')
    stock = lab/'frozen'/android
    joined = bundle/'tree'/android
    out = lab.parent/'sources/lineage-23.2/out'
    base = out/'soong/.intermediates'
    app = lab/'companion-lab/services-bundle-app'
    verify = HERE.parent/'sdk-joint/overlay.py'
    read(verify, 'e8385332537c3c2bfc10bb59cf7d84666333aba313828cfcd30d1600506cf45c')
    check_tree = runpy.run_path(str(verify))['verify']
    check_tree(bundle/'classes', 885, '852ca5a184f765b73b503653369c2ab9c619cb276458118b9855cabac6dd4989')
    check_tree(bundle/'tree', 127, '21a56f023ff10bfc3972936049209277b56cf3d0a81fcca807a2905e47f1c32f')
    check_tree(bundle/'base', 1, '78717056fb3195790dd9fee90a624be7e09a9d3bcad4d5443b21986f77d2a059')
    tools = read(APP/'tools.sha256', 'd1de52e2529d2fef539df80b2321be8d13ab8b24bfd7d3926624ee39067fdf1b')
    items = {}
    for row in tools.decode().splitlines():
        pin, name = row.split('  ')
        path = lab/name if name.startswith('frozen/') else out/name[4:]
        if path.name in ('javac', 'modules', 'ContentProvider.java', 'framework.jar') and 'turbine' not in name:
            read(path, pin)
            items[path.name] = path
    read(jdk/'java', 'cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842')
    annotation = base/('prebuilts/sdk/current/androidx/m2repository/androidx/annotation/annotation-jvm/'
                       '1.11.0-alpha01/androidx.annotation_annotation/android_common/local-combined/'
                       'androidx.annotation_annotation.jar')
    read(annotation, '8ab5803e3419721a3ada26f54cbd6e924a8ad3e1f21e01f5aa206063bfecf41d')
    g = app/'cache/src/app/grapheneos/gmscompat/GservicesProvider.java'
    r = app/'RedirectedContentProvider.java'
    donor = read(g, '48be1e37bb3bf6dbc081f7ded1f1feeb303e95a4953c3df8682b0bca7ee6fffa').decode()
    redirect = read(r, 'e2e5f4e639971025b7e3f6bb1d8eb8d77fa4729d157cc5e178bfc41bdb3df3a8').decode()
    manifest = ElementTree.fromstring(read(app/'cache/AndroidManifest.xml',
        '70fd62122cc7cc143d5763f24530280986382d86d27137ae64aa6b105fa35a27'))
    a = '{http://schemas.android.com/apk/res/android}'
    info, = manifest.findall('application/provider')
    check(info.get(a+'name') == '.GservicesProvider' and info.get(a+'exported') == 'true'
          and info.get(a+'permission') == 'com.google.android.providers.gsf.permission.READ_GSERVICES'
          and info.get(a+'authorities') == 'app.grapheneos.gmscompat.gservices', 'manifest mismatch')

    def run(*args, expected=0):
        res = subprocess.run(args, env=dict(HOME=os.getcwd(), LANG='C.UTF-8', TMPDIR=os.getcwd()),
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=45)
        check(res.returncode == expected, res.stdout[:1000])
        return res.stdout

    javac = (items['javac'], '-J-XX:-UsePerfData', '-J-XX:ActiveProcessorCount=2', '-J-Xmx512m',
             '-source', '17', '-target', '17', '-proc:none', '-sourcepath', '')
    err = run(*javac, '--system', items['modules'].parents[1], '--patch-module', 'java.base='+str(bundle/'base'),
              '-cp', ':'.join(map(str, (bundle/'classes', items['framework.jar'], annotation))),
              '-d', 'negative', g, r, expected=1)
    check(err.count('error:') == 1 and 'RedirectedContentProvider.java:103: error: method does not override'
          in err, err[:1000])
    print('Stock framework rejected the 1011 superclass override as expected.', flush=True)

    stock_provider = items['ContentProvider.java'].read_text()
    before = read(stock/'content/ContentResolver.java',
                  '68cb1833b33ca0098f13f62931c2aa27ff9bb277561dcb716fbec8ae17eaf95e').decode()
    after = (joined/'content/ContentResolver.java').read_text()
    check(not (joined/'content/ContentProvider.java').exists(), 'stock provider changed')
    check(stock_provider.index('setAuthorities(info.authority);') < stock_provider.index('ContentProvider.this.onCreate();')
          and stock_provider.index('uri = validateIncomingUri(uri);')
          < stock_provider.index('if (enforceReadPermission(attributionSource, uri)'), 'lifecycle order')
    check('getContentResolver().getType(uri)' in method(redirect, 'public final String getType(')
          and donor.index('enforceCallerAllowed();') < donor.index('flags = getFlags();'), 'forwarding or caller gate')
    # Isolate the actual method bodies. No subclass with a replacement authority validator.
    signature = 'public final void registerContentObserver(Uri uri, boolean notifyForDescendants,'
    def observer(src):
        return method(src, signature).replace('@CanBeALL @CanBeCURRENT @UserIdInt ', '')

    if candidate is not None:
        # Never compile caller-supplied code. The pinned stock method below is an exact witness.
        check(candidate.name == 'ContentResolver.java' and
              method(candidate.read_text(), signature) == method(before, signature),
              'candidate observer differs from stock')
        print('Candidate four-argument observer method equals the stock control.')

    parts = {
        'STOCK': '\n'.join(method(stock_provider, sig) for sig in (
            'protected final void setAuthorities(', 'protected final boolean matchesOurAuthorities(',
            'private void validateIncomingAuthority(', 'public Uri validateIncomingUri(',
            'public static int getUserIdFromAuthority(String auth, int defaultUserId)',
            'public static String getAuthorityWithoutUserId(')),
        'REDIRECT': method(redirect, 'public boolean onCreate(') + '\n' +
                    method(redirect, 'public Uri validateIncomingUri('),
        'DONOR': donor[donor.index('    private static final String LOG_TAG'):
                       donor.index('    private static final File FLAGS_DIR')] +
                 '\n'.join(method(donor, sig) for sig in ('public boolean onCreate(',
                     'private void enforceCallerAllowed(', 'private static boolean hasPackageId(')),
        'BEFORE': observer(before), 'AFTER': observer(after),
    }
    fixture = (HERE/'Fixture.java.in').read_text()
    for marker, code in parts.items():
        check(fixture.count('/*'+marker+'*/') == 1, marker)
        fixture = fixture.replace('/*'+marker+'*/', code)
    Path('Fixture.java').write_text(fixture)
    run(*javac, '-d', 'host', 'Fixture.java', joined/'ext/PackageId.java')
    print(run(jdk/'java', '-XX:-UsePerfData', '-XX:ActiveProcessorCount=2', '-Xmx48m',
              '-cp', 'host', 'Fixture'), end='')


if __name__ == '__main__':
    if len(sys.argv) not in (3, 4):
        sys.exit('usage: python3 -IB test.py OWNER_LAB SERVICES_BUNDLE_BUILD [ContentResolver.java]')
    lab, bundle, *extra = (Path(x).resolve(strict=True) for x in sys.argv[1:])
    os.umask(0o077)
    scratch = lab/'companion-lab/services-provider'
    scratch.mkdir(mode=0o700, exist_ok=True)
    check(not scratch.is_symlink() and scratch.stat().st_mode & 0o777 == 0o700, 'expected private scratch')
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        os.chdir(tmp)
        try:
            replay(lab, bundle, *extra)
        finally:
            os.chdir(scratch)
