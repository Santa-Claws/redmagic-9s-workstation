"""Read-only audit of the reviewed API 36, English, ARM64 Play snapshot for companion 1009."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest, sha256
from pathlib import Path
import re
import runpy
import subprocess
from zipfile import ZipFile, BadZipFile

from cryptography.exceptions import InvalidSignature

index = runpy.run_path(str(Path(__file__).with_name('play-index.py')))
require = index['require']
# First two certificates from review5 PackageExtInit.mainGmsCerts(), plus
# the current Core signer in the authenticated catalog. Require exact history.
OLD = 'f0fd6c5b410f25cb25c3b53346c8972fae30f8ee7411df910480ad6b2d60db83'
MAIN = '7ce83c1b71f3d572fed04c8d40c5cb10ff75e6d87d9df6fbd53f0468c2905053'
CORE = '5f2391277b1dbd489000467e4c2fa6af802430080457dce2f618992e9dfb5402'
EXPECTED = {
    'com.google.android.gms': (263234035, [OLD, MAIN, CORE], 12),
    'com.android.vending': (85312740, [OLD, MAIN], 7),
}


def output(*command):
    proc = subprocess.run(command, timeout=90, capture_output=True, text=True, check=True)
    return proc.stdout


def inspect(tools, path, name, variant, history, size, digest):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size == size,
            f'Missing or invalid file: {path.name}')
    with path.open('rb') as f:
        require(file_digest(f, 'sha256').hexdigest() == digest, f'Hash mismatch: {path.name}')
    signer = tools / 'apksigner'
    result = output(signer, 'verify', '--min-sdk-version', '36', '--max-sdk-version', '36',
                    '--verbose', '--print-certs', path)
    require('Verified using v3 scheme (APK Signature Scheme v3): true' in result and
            'Verified for SourceStamp: true' in result and
            re.findall(r'^Signer #\d+ certificate SHA-256 digest: (\w+)$', result, re.M)
            == [history[-1]], f'Unexpected signing result: {path.name}')
    chain = output(signer, 'lineage', '--in', path, '--print-certs')
    require(re.findall(r'^Signer #\d+ in lineage certificate SHA-256 digest: (\w+)$', chain,
                       re.M) == history, f'Unexpected lineage: {path.name}')

    tree = output(tools / 'aapt2', 'dump', 'xmltree', '--file', 'AndroidManifest.xml', path)
    tree = re.sub(r'http://schemas.android.com/apk/res/android:(\w+)\(0x[0-9a-f]+\)', r'\1', tree)
    header = tree.split('E: manifest ', 1)[-1].split('E: ', 1)[0]
    attrs = dict(re.findall(r'^\s*A: (\w+)=("[^"]*"|\d+)', header, re.M))
    split = '' if path.name == 'base.apk' else path.stem.removeprefix('split_')
    require(attrs.get('package') == f'"{name}"' and attrs.get('versionCode') ==
            str(variant['versionCode']) and 'versionCodeMajor' not in header and
            attrs.get('split', '""') == f'"{split}"', f'Manifest mismatch: {path.name}')
    if not split:
        require(attrs.get('versionName') == '"' + variant['versionName'] + '"',
                'Base version name mismatch')
    elements = re.split(r'\n +E: ', tree)
    sdk = [e for e in elements if e.startswith('uses-sdk ')]
    require(len(sdk) == 1 and re.findall(r'A: minSdkVersion=(\d+)', sdk[0]) == [str(variant['minSdk'])],
            f'SDK mismatch: {path.name}')
    require('E: uses-split ' not in tree and 'E: uses-static-library ' not in tree and
            'E: uses-sdk-library ' not in tree, 'Additional dependency requires review')
    for element in elements:
        if element.startswith(('uses-library ', 'uses-native-library ')):
            require('A: required=false' in element, 'Required library needs review')
    with ZipFile(path) as apk:
        abis = {p.split('/')[1] for p in apk.namelist() if p.startswith('lib/') and p.endswith('.so')}
    require(not abis or 'arm64-v8a' in abis, f'Missing ARM64 code: {path.name}')
    return attrs, abis


def audit(directory, tools, name, package):
    version, history, count = EXPECTED[name]
    require(index['candidate'](package, 1009) == version and history[-1] in package['signatures'],
            'Candidate or signer mismatch')
    variant = package['variants'][str(version)]
    folder = directory / name / str(version)
    files = {f: (size, digest) for f, size, digest in zip(
        variant['apks'], variant['apkSizes'], variant['apkHashes'], strict=True)
        if f == 'split_config.en.apk' or not re.fullmatch(r'split_config\.[a-z]{2}\.apk', f)}
    require(len(files) == count and set(files) == {p.name for p in folder.iterdir()},
            f'Unexpected file set for {name}')
    required, provided, parents, splits, native = set(), set(), set(), set(), set()
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(inspect, tools, folder / f, name, variant, history, *info)
                for f, info in files.items()]
        for job in jobs:
            attrs, abis = job.result()
            native.update(abis)
            for attr, dest in [('requiredSplitTypes', required), ('splitTypes', provided),
                               ('configForSplit', parents), ('split', splits)]:
                if attrs.get(attr, '""') != '""':
                    dest.update(attrs[attr].strip('"').split(','))
    require(not (required - provided or parents - splits), 'Unresolved split dependency')
    require(native == set(variant['abis']), 'Native ABI mismatch')
    print(name, version, count, 'APKs checked, signer', history[-1])
    print('Required types covered', sorted(required), 'ABIs', sorted(native))
    print('External dependencies', package.get('deps2', package.get('deps')))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory', type=Path, help='Private catalog and APK directory')
    p.add_argument('tools', type=Path, help='Trusted directory containing apksigner and aapt2')
    args = p.parse_args()
    try:
        directory = args.directory.resolve()
        source = index['read'](directory / 'build.gradle.kts', 128 * 1024)
        signed = index['read'](directory / 'metadata.1.0.sjson', 4 * 1024**2)
        require(sha256(signed).hexdigest() == index['FIRST_SHA256'], 'Unreviewed snapshot')
        packages = index['verified'](source, signed, index['FIRST_TIME'])
        for name in EXPECTED:
            audit(directory, args.tools.resolve(), name, packages[name])
        print('Offline subset only. External dependencies and ROM compatibility untested.')
    except (InvalidSignature, ValueError, OSError, subprocess.SubprocessError, BadZipFile) as e:
        p.error(str(e) or type(e).__name__)


if __name__ == '__main__':
    main()
