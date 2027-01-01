"""Compile the disabled helper against API 36 and exercise the same bytecode offline."""
import argparse
from hashlib import file_digest
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
AUDIT = runpy.run_path(str(HERE.parent / 'play-apks.py'))
INDEX = AUDIT['index']
require = AUDIT['require']


def pinned(path, digest):
    with path.open('rb') as f:
        require(file_digest(f, 'sha256').hexdigest() == digest, 'Unexpected ' + path.name)
    return path


def bases(catalog, helper):
    metadata = pinned(catalog / 'metadata.1.0.sjson', INDEX['FIRST_SHA256'])
    packages = INDEX['verified'](INDEX['read'](catalog / 'build.gradle.kts', 128 * 1024),
                                 INDEX['read'](metadata, 4 * 1024**2), INDEX['FIRST_TIME'])
    for name in ('com.google.android.gms', 'com.android.vending'):
        version, history, _ = AUDIT['EXPECTED'][name]
        package = packages[name]
        require(INDEX['candidate'](package, 1009) == version
                and history[-1] in package['signatures']
                and all(pin in helper for pin in history), 'Signer or candidate mismatch')
        variant = package['variants'][str(version)]
        digest = variant['apkHashes'][variant['apks'].index('base.apk')]
        yield pinned(catalog / name / str(version) / 'base.apk', digest)


def stubs(t):
    source = (HERE / 'Stubs.java.in').read_text()
    for block in re.split('^package ', source, flags=re.M)[1:]:
        package, body = block.split(';', 1)
        for declaration in re.split('^public ', body, flags=re.M)[1:]:
            name = re.match(r'(?:class|record) (\w+)', declaration)[1]
            file = t / (name + '.java')
            file.write_text('package ' + package + ';\npublic ' + declaration)
            yield file


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frozen', type=Path)
    parser.add_argument('catalog', type=Path)
    args = parser.parse_args()
    sdk = args.frozen / 'prebuilts/sdk'
    android = pinned(sdk / '36/public/android.jar',
                     'd9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a')
    signer = pinned(sdk / 'tools/linux/lib/apksigner.jar',
                    '9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9')
    engine = (args.frozen / 'frameworks/base/services/core/java/com/android/server/pm/'
              'ComputerEngine.java').read_text()
    require('return sus.name + ":" + sus.mAppId;' in engine.split(
        'public String getNameForUid(int uid) {')[1].split('return ps.getPackageName();')[0],
        'Recheck shared UID handling')
    helper = (HERE / 'SdkIdentity.java.in').read_text()
    files = list(bases(args.catalog, helper))
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        for name in ('SdkIdentity.java', 'Test.java'):
            (t / name).write_bytes((HERE / (name + '.in')).read_bytes())
        javac = ['javac', '-J-Xmx192m', '--release', '17', '-proc:none', '-d', t, '-cp']
        subprocess.run([*javac, android, 'SdkIdentity.java'], cwd=t, check=True)
        cp = f'{t}:{signer}'
        subprocess.run([*javac, cp, '-sourcepath', 'no-sources', '-implicit:none', *stubs(t), 'Test.java'], cwd=t, check=True)
        subprocess.run(['java', '-Xmx192m', '-cp', cp, 'Test', *[f.resolve() for f in files]],
                       cwd=t, check=True)


if __name__ == '__main__':
    main()
