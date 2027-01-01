"""Offline single-request lifecycle replay. No APK, user, or AppOps inputs."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import os
import runpy
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / 'request-declaration'
POLICY = 'services/core/java/com/android/server/policy/PermissionPolicyService.java'
POLICY_PIN = '0e10d6154fb93c64efe55b53e973db6fcf46d6277a1f49319638f1401c6330bf'


def pinned(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError('Review source drift in ' + path.name)
    return data


def fixture(frozen, tree, base):
    # Keep the prior fixture's real service fragments and the same denied permissions.
    text = base['fixture'](frozen, tree, False)
    shared = text[:text.index('    static SigningDetails verifyFile(')]
    stock = base['stock']
    sources = stock['read'](frozen, {**base['PINS'], POLICY: POLICY_PIN})

    def lines(key, start, end):
        return '\n'.join(sources[key].splitlines()[start-1:end])

    extra = (HERE / 'Lifecycle.java.in').read_text()
    for tag, source in {
        'FILTER': lines(POLICY, 279, 292),
        'RESET': lines(POLICY, 707, 725),
        'LIBRARIES': lines(stock['ENGINE'], 3875, 3885),
        'TRANSITION': lines(base['STORAGE'], 4989, 5000),
        'UID': lines(base['INSTALL'], 428, 428),
        'FINAL': lines(base['INSTALL'], 429, 429),
    }.items():
        marker = '/* ' + tag + ' */'
        if extra.count(marker) != 1:
            raise ValueError(marker)
        extra = extra.replace(marker, source)
    return shared + extra


def run(args):
    parent = args.scratch
    if (parent.is_symlink() or not parent.is_dir() or parent.stat().st_uid != os.getuid()
            or parent.stat().st_mode & 0o077 or parent.resolve().is_relative_to(HERE.parents[2])):
        raise ValueError('Use a private, external directory (0700)')
    pinned(BASE / 'test.py', '5de6bd009d6e8268a9943753b3b56e41cf8f9ccbe51e5ab00a2e3d810ac762d2')
    pinned(BASE / 'Fixture.java.in', 'ffa2f5ecea414df3ccb7136f90146bd47be908d841471e7260eef9626aada190')
    base = runpy.run_path(str(BASE / 'test.py'))
    text = fixture(args.frozen, args.tree, base)
    java = args.frozen.resolve() / 'prebuilts/jdk/jdk21/linux-x86/bin'
    with TemporaryDirectory(dir=parent.resolve()) as directory:
        tmp = Path(directory)
        (tmp / 'framework.jar').write_bytes(pinned(args.framework, base['JAR']))
        (tmp / 'Fixture.java').write_text(text)
        # Android filesystem initialization on the JVM is unavailable.
        (tmp / 'StorageManager.java').write_text("""
package android.os.storage;
public class StorageManager {
    public static java.util.UUID convert(String uuid) {
        if (uuid != null) throw new IllegalArgumentException();
        return new java.util.UUID(0,0);
    }
}""")
        (tmp / 'Environment.java').write_text("""
package android.os;
public class Environment {
    public static String getDataDirectoryPath(String uuid) {
        if (uuid != null) throw new IllegalArgumentException();
        return "/fixture";
    }
}""")
        opts = ['-XX:ActiveProcessorCount=1', '-XX:+UseSerialGC', '-XX:-UsePerfData',
                '-Djava.io.tmpdir=' + directory, '-Xmx160m']
        cp = ['-cp', '.:framework.jar']
        for cmd in ([java / 'javac', *['-J' + o for o in opts], '-proc:none', *cp,
                     '-d', '.', 'StorageManager.java', 'Environment.java', 'Fixture.java'],
                    [java / 'java', *opts, *cp, 'Fixture']):
            subprocess.run(cmd, cwd=tmp, env={'LANG': 'C.UTF-8', 'TMPDIR': directory},
                           check=True, timeout=90)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    for key in ('frozen', 'tree', 'framework', 'scratch'):
        parser.add_argument(key, type=Path)
    run(parser.parse_args())
