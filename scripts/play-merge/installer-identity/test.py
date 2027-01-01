"""Host-only Store evidence adapter. The sole terminal review result is blocked."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import runpy
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
STOCK = runpy.run_path(str(HERE.parent / 'installer-request/test.py'))
M = runpy.run_path(str(HERE.parent / 'installer-lifecycle/model.py'))
MUTATOR = STOCK['PM'] + 'pkg/mutate/PackageStateMutator.java'
START = 'packages/PackageInstaller/src/com/android/packageinstaller/InstallStart.java'
PINS = {
    MUTATOR: '07ccf21e1203405bd99ffcba3d4a649ceea62765db6f324ed614e822d8e4ea40',
    START: '9d5ae3852e2dee222ae62b100bea21808493fbd8eb111602ddfb0ae8b00844dc',
}
REQUEST = 'android.permission.REQUEST_INSTALL_PACKAGES'
INSTALL = 'android.permission.INSTALL_PACKAGES'


def verified_inputs(root, tools):
    """Check original signed releases without running APK code. Use a trusted local cache."""
    apk = runpy.run_path(str(HERE.parent / 'play-apks.py'))
    index, require = apk['index'], apk['require']
    name, version = M['STORE'], M['VERSION']
    raw = index['read'](root / 'metadata.1.0.sjson', 4 * 1024**2)
    require(sha256(raw).hexdigest() == index['FIRST_SHA256'], 'Unreviewed snapshot')
    package = index['verified'](index['read'](root / 'build.gradle.kts', 128 * 1024),
                                raw, index['FIRST_TIME'])[name]
    require(package['signatures'] == [M['CURRENT']] and index['candidate'](package, 1009) == version,
            'Unexpected candidate')
    variant = package['variants'][str(version)]
    entries = tuple((n, s, d) for n, s, d in zip(
        variant['apks'], variant['apkSizes'], variant['apkHashes'], strict=True)
        if n == 'split_config.en.apk' or not re.fullmatch(r'split_config\.[a-z]{2}\.apk', n))
    require(M['inventory'](entries) == M['FILE_SET'], 'Unexpected catalog inventory')
    folder = root / name / str(version)
    require(not folder.parent.is_symlink() and not folder.is_symlink() and
            {p.name for p in folder.iterdir()} == {n for n, _, _ in entries}, 'Unexpected directory')
    # Snapshot verified bytes once, outside Android. No paths from the signed file are used until
    # the complete set matches the prior review. The private temp directory is removed on exit.
    with TemporaryDirectory() as tmp:
        private = Path(tmp)
        for filename, size, digest in entries:
            src = folder / filename
            require(not src.is_symlink() and src.is_file(), 'Invalid APK')
            data = index['read'](src, size)
            require(len(data) == size and sha256(data).hexdigest() == digest, 'Source drift')
            (private / filename).write_bytes(data)
            del data
        permissions, splits = set(), {}
        for filename, size, digest in entries:
            path = private / filename
            attrs, _ = apk['inspect'](tools, path, name, variant, [M['OLD'], M['CURRENT']], size, digest)
            split = attrs.get('split', '""').strip('"')
            require(split not in splits and bool(split) == (filename != 'base.apk'), 'Bad split')
            splits[split] = digest
            manifest = apk['output'](tools / 'aapt2', 'dump', 'permissions', path)
            require(manifest.startswith('package: ' + name + '\n') and REQUEST not in manifest,
                    'Installer request requires new review')
            tree = apk['output'](tools / 'aapt2', 'dump', 'xmltree', '--file', 'AndroidManifest.xml', path)
            require(REQUEST not in tree, 'Unexpected request reference')
            if not split:
                require(re.findall(r':targetSdkVersion\(0x[0-9a-f]+\)=(\d+)', tree) == ['37'],
                        'Unexpected Store target')
                require("uses-permission: name='" + INSTALL + "'" in manifest, 'Missing install request')
                permissions.add(INSTALL)
        require(len(splits) == 7 and '' in splits and permissions == {INSTALL}, 'Invalid review')
        return splits, permissions


def run(frozen, inputs):
    src = STOCK['read'](frozen, PINS)
    method = STOCK['method']
    parts = [method(src[MUTATOR], signature) for signature in (
        'public static void onPackageStateChanged()', 'public InitialState initialState(',
        'public Result generateResult(', 'public static class InitialState {', 'public static class Result {')]
    parts.append(method(src[START], 'private boolean isUidRequestingPermission('))
    fixture = (HERE / 'Identity.java.in').read_text().replace('/* SOURCE */', '\n'.join(parts))
    splits, permissions = inputs
    evidence = '\n'.join([M['STORE'], str(M['VERSION']), M['OLD'], M['CURRENT'],
                          ','.join(sorted(permissions)),
                          *(key + '=' + value for key, value in sorted(splits.items()))]) + '\n'
    java = frozen.resolve() / 'prebuilts/jdk/jdk21/linux-x86/bin/java'
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / 'Identity.java'
        path.write_text(fixture)
        subprocess.run([java, '-Xmx96m', '-XX:ActiveProcessorCount=1', '-XX:+UseSerialGC',
                        '-Djava.io.tmpdir=' + tmp, '-cp', tmp, path], input=evidence, text=True,
                       cwd=tmp, check=True, timeout=45, env={'LANG': 'C.UTF-8'})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frozen', type=Path)
    parser.add_argument('--catalog', type=Path)
    parser.add_argument('--tools', type=Path)
    args = parser.parse_args()
    if bool(args.catalog) != bool(args.tools):
        parser.error('Supply both --catalog and --tools, or neither')
    if args.catalog:
        evidence = verified_inputs(args.catalog, args.tools)
        print('Authenticated historical Store 85312740, target 37, seven APKs, ordinary request absent.', flush=True)
    else:
        evidence = ({'' if i == 0 else f'feature{i}': f'{i + 1:064x}' for i in range(7)}, {INSTALL})
        print('Synthetic Store inventory only.', flush=True)
    run(args.frozen, evidence)
