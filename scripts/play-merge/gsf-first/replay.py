"""Replay selected framework branches using the offline review snapshot. Never runs APK code."""
from hashlib import sha256
from pathlib import Path
import re
import sys
from subprocess import check_output
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent


def check(ok, name):
    if not ok:
        raise ValueError(name)


def pinned(path, digest):
    check(sha256(path.read_bytes()).hexdigest() == digest, path.name)
    return path


def generate(frozen, joint):
    parts, notices = {}, []
    for row in (HERE / 'pins.sha256').read_text().splitlines():
        digest, name = row.split()
        rel = Path('frameworks/base') / name
        path = joint / 'overlay/tree' / rel
        source = pinned(path if path.exists() else frozen / rel, digest).read_text()
        parts[path.stem] = source.splitlines()
        notice = source.partition('\npackage ')[0].strip() if not source.startswith('package ') else ''
        if notice and notice not in notices:
            notices.append(notice)

    # One-based inclusive ranges in the exact reviewed sources. No copy of Android
    # code in the public template. Preserve source notices in the private scratch.
    spans = {
        'IDS': ('PackageId', 13, 17), 'MIGRATION': ('PackageManager', 152, 152),
        'CREATE': ('ContextImpl', 3023, 3033), 'HELPER': ('GmcPackageManager', 605, 641),
        'ENABLED': ('GmsCompat', 55, 57), 'IS_CORE': ('GmsCompat', 65, 67),
        'APP': ('GmsCompat', 96, 98), 'START': ('GmsCompat', 106, 108),
        'PARSE': ('ParsingPackageUtils', 1231, 1235),
        'IGNORE': ('InstallPackageHelper', 4284, 4289), 'INFO': ('PackageInfoUtils', 267, 271),
        'SESSION': ('PackageInstallerSession', 4906, 4911),
        'CONFLICT': ('ComponentResolver', 780, 808), 'QUERY': ('AppsFilterUtils', 51, 56),
    }
    body = (HERE / 'Replay.java.in').read_text()
    for key, (name, start, end) in spans.items():
        token = '@' + key + '@'
        check(body.count(token) == 1, token)
        body = body.replace(token, '\n'.join(parts[name][start - 1:end]))
    return '\n'.join(notices + [body])


def metadata(catalog, tools, run):
    for path, digest in [
        (HERE.parent / 'play-index.py', '27f93f6980dd8e557dc418a2cc27045c0f4984393471865a1b1eb0558698bba1'),
        (HERE.parent / 'play-apks.py', 'fcc9d3e862f79f8eff5f79605be1a65ff0ebf2466d47725df7b9a1b1f73870f4'),
        (tools / 'apksigner', 'b47549e373b895ce6ca620d0c7887e674d9615ffa837a86ac601dcfd04adb0f0'),
        (tools.parent / 'framework/apksigner.jar', '3eddf6fcaf31c0fcbfab9998cbf75962becd8bc480ea433a0d740a02b20684a7'),
        (tools / 'aapt2', 'b1780a9109c450912a75cd3b6ff7e8eac9cb02533bd771f0bdc43762c38e9811'),
    ]:
        pinned(path, digest)
    run(sys.executable, '-IB', HERE.parent / 'play-apks.py', catalog, tools)
    base = catalog / 'com.google.android.gms/263234035/base.apk'
    tree = run(tools / 'aapt2', 'dump', 'xmltree', '--file', 'AndroidManifest.xml', base)
    table = run(tools / 'aapt2', 'dump', 'resources', base)

    refs = set()

    def resource(ref):
        refs.add(ref[1:])
        check(re.fullmatch('@0x[0-9a-f]{8}', ref), 'resource id')
        values, = re.findall(r'^    resource ' + ref[1:] + r' [^\n]+\n((?:      .+\n)+)', table, re.M)
        return [line.strip() for line in values.splitlines()]

    def element(tag, name=None):
        attrs = [dict(re.findall(r'android:(\w+)\(0x[\da-f]+\)=("[^"]+"|\S+)', block))
                 for block in re.split(r'\n +E: ', tree) if block.startswith(tag + ' ')]
        match, = [a for a in attrs if not name or a.get('name') == '"' + name + '"']
        return match

    manifest = element('manifest')
    check(manifest['sharedUserId'] == '"com.google.uid.shared"' and
          manifest['versionCode'] == '263234035', 'Core shared uid')
    element('uses-permission', 'android.permission.QUERY_ALL_PACKAGES')
    sdk = element('uses-sdk')
    check((sdk['minSdkVersion'], sdk['targetSdkVersion']) == ('35', '37'), 'sdk')
    values = resource(manifest['sharedUserMaxSdkVersion'])
    check(values == ['() 0', '(v36) 35'], 'shared UID cutoff')
    args = [v.split()[1] for v in values]
    for component, authority, perm in [
        ('core.providersettings.GoogleSettingsProvider', 'com.google.settings', 'settings.permission.WRITE_GSETTINGS'),
        ('gservices.provider.GservicesProvider', 'com.google.android.gsf.gservices', 'gsf.permission.WRITE_GSERVICES'),
    ]:
        attrs = element('provider', 'com.google.android.gms.' + component)
        check(resource(attrs['authorities']) == ['() "' + authority + '"'], authority)
        for name in ['enabled', 'exported']:
            check(resource(attrs[name]) == ['() true'], name)
        check(attrs['writePermission'] == '"com.google.android.providers.' + perm + '"', 'write')
        if authority.endswith('gservices'):
            check(attrs['readPermission'] == '"com.google.android.providers.gsf.permission.READ_GSERVICES"', 'read')
        args.append(authority)
    splits = sorted(set(base.parent.glob('*.apk')) - {base})
    check(len(splits) == 11, 'split count')
    for split in splits:
        res = run(tools / 'aapt2', 'dump', 'resources', split)
        check(refs.isdisjoint(re.findall(r'^    resource (0x[0-9a-f]+) ', res, re.M)), 'split override')
    return args


if __name__ == '__main__':
    if len(sys.argv) != 6:
        sys.exit('usage: replay.py FROZEN OUT JOINT CATALOG PRIVATE_SCRATCH')
    frozen, out, joint, catalog, scratch = map(lambda s: Path(s).resolve(strict=True), sys.argv[1:])
    body = generate(frozen, joint)
    with TemporaryDirectory(dir=scratch) as tmp:
        jdk = frozen / 'prebuilts/jdk/jdk21/linux-x86/bin'
        env = dict(PATH=f'{jdk}:/usr/bin:/bin', HOME=tmp, TMPDIR=tmp, LANG='C.UTF-8',
                   JAVA_TOOL_OPTIONS=f'-Djava.io.tmpdir={tmp} -Xmx384m -XX:ActiveProcessorCount=2')

        def run(*cmd):
            return check_output(cmd, env=env, cwd=tmp, text=True, timeout=180)

        (Path(tmp) / 'Replay.java').write_text(body)
        run(jdk / 'javac', '-proc:none', '-d', '.', 'Replay.java')
        inputs = metadata(catalog, out / 'host/linux-x86/bin', run)
        print(run(jdk / 'java', '-ea', '-cp', '.', 'trial.Replay', *inputs).strip())
