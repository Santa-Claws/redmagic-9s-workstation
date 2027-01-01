"""Historical Store base only. Offline inspection, never a release or installation decision."""
import argparse
from hashlib import file_digest, sha256
from pathlib import Path
import re
import runpy
import subprocess

review = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'play-apks.py'))
index = review['index']
require = review['require']
NAME = 'com.android.vending'
VERSION = 85354840
SIZE = 63_913_374
HASH = '99e272eb43df794fb96c5c60ca5dfc0b7b96b16465e120b00eda374c559ea272'


def pinned(path, digest):
    require(path.is_file() and not path.is_symlink(), 'Expected regular file')
    with path.open('rb') as stream:
        require(file_digest(stream, 'sha256').hexdigest() == digest, 'File hash mismatch')
    return path


def metadata(catalog):
    signed = index['read'](catalog / 'metadata.1.0.sjson', 4 * 1024**2)
    require(sha256(signed).hexdigest() == index['FIRST_SHA256'], 'Different catalog')
    pkg = index['verified'](index['read'](catalog / 'build.gradle.kts', 128 * 1024),
                            signed, index['FIRST_TIME'])[NAME]
    variant = pkg['variants'][str(VERSION)]
    require(index['candidate'](pkg, 1011) == VERSION
            and variant['staticDeps'] == ['app.grapheneos.gmscompat >= 1011']
            and pkg['signatures'] == [review['MAIN']], 'Candidate changed')
    bases = [(size, digest) for name, size, digest in zip(
        variant['apks'], variant['apkSizes'], variant['apkHashes'], strict=True)
        if name == 'base.apk']
    require(bases == [(SIZE, HASH)], 'Unreviewed base')
    return variant


def inspect(frozen, apk, variant):
    require(apk.stat().st_size == SIZE, 'Wrong APK size')
    pinned(apk, HASH)
    tools = frozen / 'prebuilts/sdk/tools/linux'
    aapt = pinned(tools / 'bin/aapt2',
                  '0f4474300b737e9bf68fcb3cbb3338c958e51899e3be93c6f429b3aae0ca48df')
    jar = pinned(tools / 'lib/apksigner.jar',
                 '9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9')
    signer = [frozen / 'prebuilts/jdk/jdk21/linux-x86/bin/java', '-XX:-UsePerfData',
              '-Djava.io.tmpdir=' + str(apk.parent), '-Xmx192m', '-jar', jar]
    output = review['output']
    result = output(*signer, 'verify', '--min-sdk-version', '36', '--max-sdk-version', '36',
                    '--verbose', '--print-certs', apk)
    require('Verified using v3 scheme (APK Signature Scheme v3): true' in result
            and 'Verified for SourceStamp: true' in result
            and re.findall(r'^Signer #\d+ certificate SHA-256 digest: (\w+)$',
                           result, re.M) == [review['MAIN']], 'Signature check failed')
    chain = output(*signer, 'lineage', '--in', apk, '--print-certs')
    require(re.findall(r'^Signer #\d+ in lineage certificate SHA-256 digest: (\w+)$',
                       chain, re.M) == [review['OLD'], review['MAIN']], 'Lineage mismatch')
    tree = output(aapt, 'dump', 'xmltree', '--file', 'AndroidManifest.xml', apk)
    tree = re.sub(r'http://schemas.android.com/apk/res/android:(\w+)\(0x[0-9a-f]+\)', r'\1', tree)
    elements = re.split(r'\n +E: ', tree)
    header = elements[1]
    require(header.startswith('manifest ') and f' A: package="{NAME}"' in header
            and f' A: versionCode={VERSION}\n' in header
            and ' A: versionName="' + variant['versionName'] + '"' in header
            and 'versionCodeMajor=' not in header and ' A: split=' not in header
            and ' A: requiredSplitTypes="base__abi"' in header, 'Base manifest mismatch')
    sdk = [block for block in elements if block.startswith('uses-sdk ')]
    require(len(sdk) == 1 and variant['minSdk'] == 34 and ' A: minSdkVersion=34\n' in sdk[0]
            and sdk[0].endswith(' A: targetSdkVersion=37'), 'SDK mismatch')
    blocks = [block for block in elements if block.startswith('uses-permission')]
    names = [re.findall(r' A: name="([^"]+)"', block) for block in blocks]
    require(len(names) == 145 and all(len(n) == 1 for n in names), 'Unresolved request')
    requests = [n[0] for n in names]
    permissions = output(aapt, 'dump', 'permissions', apk)
    require(requests == re.findall(r"^uses-permission[^:]*: name='([^']+)'", permissions, re.M),
            'Permission dumps disagree')
    for suffix in ('INSTALL_PACKAGES', 'DELETE_PACKAGES'):
        require('android.permission.' + suffix in requests, 'Unexpected declaration change')
    for suffix in ('REQUEST_INSTALL_PACKAGES', 'REQUEST_DELETE_PACKAGES',
                   'UPDATE_PACKAGES_WITHOUT_USER_ACTION'):
        require('android.permission.' + suffix not in tree, 'New declaration requires review')
    print(NAME, VERSION, variant['versionName'], 'min 34 target 37, required ABI split')
    print('API 36 signature and lineage verified. 145 declarations. REQUEST_INSTALL_PACKAGES absent.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frozen', type=Path)
    parser.add_argument('catalog', type=Path)
    parser.add_argument('base', type=Path)
    args = parser.parse_args()
    inspect(args.frozen, args.base.absolute(), metadata(args.catalog))


if __name__ == '__main__':
    main()
