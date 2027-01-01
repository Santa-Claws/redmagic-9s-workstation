"""Offline differential test of four installer-origin guards. No Android sessions."""
from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
policy = runpy.run_path(str(HERE.parent / 'update-policy/audit.py'))
SESSION = 'frameworks/base/services/core/java/com/android/server/pm/PackageInstallerSession.java'


def source(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError('Review changed source ' + path.name)
    return data.decode()


def guard(text):
    start = 'mValidatedTargetSdk = packageLite.getTargetSdk();'
    end = 'return packageLite;'
    shell = 'final boolean isInstallerShell = (mInstallerUid == Process.SHELL_UID);'
    if text.count(start) != 1 or end not in text.split(start)[1]:
        raise ValueError('Unexpected package validation layout')
    prefix, rest = text.split(start)
    if shell not in prefix[-900:]:
        raise ValueError('Unexpected installer UID check')
    return shell + rest.partition(end)[0]


def test(frozen, preview, upstream):
    guards = [
        guard(source(frozen / SESSION, '2ab7e9c17aa9db1475b9e264e8fb5a4f94a770cfd3b4923495cc09c957e68f4c')),
        guard(source(preview / SESSION, policy['PINS'][SESSION])),
        guard(source(upstream / '8209f.java', '1600be4d3ab391ddda7d90feae297329834eaac2667df3d8f3730ee58e761a08')),
        guard(source(upstream / 'aac75.java', 'b9cbbbad07e464be158db184d24c78ad8fb77a9ebb672e4a1d4bd7f30673d9fe')),
    ]
    core = preview / 'frameworks/base/core/java'
    client = source(core / 'com/android/internal/gmscompat/PlayStoreHooks.java',
                    'da9a92289adccc30cddd5896c0cb3975c5e57fd62542744d1345279e38e1c185')
    params = source(core / 'android/content/pm/PackageInstaller.java',
                    '89539174479c3e76eb8ab4abeb05ce8224d05d72337552e7a2ad1b3831f9079b')
    if ('public long maxAllowedVersion = Long.MAX_VALUE;' not in params or
            'dest.writeLong(maxAllowedVersion);' not in params or
            'maxAllowedVersion = source.readLong();' not in params or
            any('params.maxAllowedVersion = GmsHooks.config().' + field + ';' not in client
                for field in ('maxGmsCoreVersion', 'maxPlayStoreVersion'))):
        raise ValueError('Reassess client and server version boundary')
    if policy['transition'](policy['CAPS'], policy['REVIEWED']) != 'over cap':
        raise ValueError('Unexpected local transition')
    java = (HERE / 'Origins.java.in').read_text()
    setter = client.rindex('switch (pkg) {', 0, client.index('params.maxAllowedVersion ='))
    java = java.replace('SET_MAX', client[setter:client.index('\n    }', setter)])
    java = java.replace('MAX_FIELD', next(line for line in params.splitlines()
                                         if 'public long maxAllowedVersion =' in line))
    for i, block in enumerate(guards):
        java = java.replace(f'GUARD_{i}', block)
    with TemporaryDirectory(prefix='origins-') as d:
        path = Path(d) / 'Origins.java'
        path.write_text(java)
        subprocess.run(['javac', '-proc:none', '--release', '17', str(path)], check=True)
        subprocess.run(['java', '-cp', d, 'Origins', *map(str, policy['CAPS'] + policy['REVIEWED'])],
                       check=True)


if __name__ == '__main__':
    test(*map(Path, sys.argv[1:]))
