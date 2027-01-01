"""Offline denial-only replay of installer revocation at three asynchronous boundaries."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SERVER = 'frameworks/base/services/core/java/com/android/server/'


def pinned(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError('Review changed source: ' + path.name)
    return data.decode()


def once(src, old, new):
    if src.count(old) != 1:
        raise ValueError('Unexpected source fragment')
    return src.replace(old, new)


def replay(root):
    template = pinned(HERE.parent / 'installer-confirmation/Server.java.in',
                      '80d02f506feed65acd56bbb9e4bf9cead8a348b2c78128596a0888de8b1e4be1')
    lines = {}
    for key, path, pin in [
        ('service', 'pm/PackageInstallerService.java',
         '75fdcc94a838557c7032a13e30bdb7adca746ff7a08cf4fd2ded238f0d52b007'),
        ('session', 'pm/PackageInstallerSession.java',
         '2ab7e9c17aa9db1475b9e264e8fb5a4f94a770cfd3b4923495cc09c957e68f4c'),
        ('storage', 'StorageManagerService.java',
         'daa895d645be257f5a2b7ad97a908768eb214d14c669395a789af1c659326553'),
    ]:
        lines[key] = pinned(root / SERVER / path, pin).splitlines()

    def fragment(key, start, end):
        return '\n'.join(lines[key][start-1:end])

    for key, start, end in [('service', 1743, 1752), ('session', 5463, 5489)]:
        template = once(template, f'/* {key}:{start}-{end} */', fragment(key, start, end))
    # Reuse stock callbacks and the first return from computeUserActionRequirement.
    inner = '''int acceptedBranch() {
        final int USER_ACTION_NOT_NEEDED = 1;
        ''' + fragment('session', 1120, 1123) + '''
        }
        return 0;
    }
    boolean isStaged() { return false; }
    boolean isMultiPackage() { return false; }
    void install() { events.add("dispatch"); }
    void resolveLibraryDependenciesIfNeeded() { throw new AssertionError(); }
    void verified(int error) {
        final int INSTALL_SUCCEEDED = 1;
        String msg = "synthetic";
        ''' + fragment('session', 4007, 4011) + '''
    }
    void onSessionVerificationFailure(int error, String msg, Object extras) { events.add("failed"); }
    void onVerificationComplete() {
    ''' + fragment('session', 4156, 4164)
    template = once(template, 'final class PackageInstallerSession {',
                    'final class PackageInstallerSession {\n' + inner)
    original = fragment('storage', 4573, 4590)
    limited = once(original, 'hasInstall || hasInstallOp',
                   'hasInstall || (hasInstallOp && !containsReserved(packagesForUid))')
    gate = pinned(HERE.parent / 'installer-committed/Gate.java.in',
                  '747c4d36eaaeaf87ea868185532dca9b696cea2a4a7ad45665299653a920002a')
    helper = gate[gate.index('    static String digest('):gate.index('    static String fileHash(')]
    test = (HERE / 'Trial.java.in').read_text()
    for key, value in [('MATCH', helper), ('ORIGINAL', original), ('LIMITED', limited)]:
        test = once(test, '/* ' + key + ' */', value)
    template = once(template, "import java.util.*;", "import java.util.*; import java.security.MessageDigest;")
    return template.rstrip()[:-1] + test + '\n}\n'


def main(root):
    jdk = root / 'prebuilts/jdk/jdk21/linux-x86/bin'
    with TemporaryDirectory() as tmp:
        (Path(tmp) / 'Server.java').write_text(replay(root))
        for tool, args in [('javac', ['-proc:none', '-d', '.', 'Server.java']),
                           ('java', ['-cp', '.', 'fixture.Server'])]:
            flags = ['-Xmx80m', '-XX:+UseSerialGC', '-XX:ActiveProcessorCount=1',
                     '-Djava.io.tmpdir=' + tmp]
            if tool == 'javac':
                flags = ['-J' + x for x in flags]
            subprocess.run([jdk / tool, *flags, *args], check=True, timeout=45,
                           cwd=tmp, env={'LANG': 'C.UTF-8', 'HOME': tmp})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frozen', type=Path)
    main(parser.parse_args().frozen.resolve())
