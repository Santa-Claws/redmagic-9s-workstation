"""Replay frozen Android 16 installer decisions in an isolated host JVM."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
PI = 'packages/PackageInstaller/src/com/android/packageinstaller/'
PM = 'services/core/java/com/android/server/pm/'
FILES = {
    'v1': (PI + 'PackageInstallerActivity.java',
           '93ec6a24d5e098da12909bf24c4a90f8fee91b65de357ba16f8d330f7e1a813d'),
    'ui': (PI + 'v2/ui/InstallLaunch.kt',
           'd7cb9da4040aa2a7055f0cafde2a2414a56e14328b061921cb111f76d70c0230'),
    'repo': (PI + 'v2/model/InstallRepository.kt',
             '3dc843ffa959671972395b951fee428c5bcc55dbb6c952d65785e4e4b86bedae'),
    'service': (PM + 'PackageInstallerService.java',
                '75fdcc94a838557c7032a13e30bdb7adca746ff7a08cf4fd2ded238f0d52b007'),
    'session': (PM + 'PackageInstallerSession.java',
                '2ab7e9c17aa9db1475b9e264e8fb5a4f94a770cfd3b4923495cc09c957e68f4c'),
}


def sources(root, tmp):
    pinned = {}
    for name, (path, digest) in FILES.items():
        data = (root / 'frameworks/base' / path).read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError('Review source drift in ' + path)
        pinned[name] = data.decode().splitlines()

    def extract(match):
        name, start, end = match.groups()
        return '\n'.join(pinned[name][int(start)-1:int(end)])

    for file in ('Server.java', 'Legacy.java', 'Replay.kt'):
        template = (HERE / (file + '.in')).read_text()
        (tmp / file).write_text(re.sub(r'/\* (\w+):(\d+)-(\d+) \*/', extract, template))


def run(root):
    java = root / 'prebuilts/jdk/jdk21/linux-x86/bin'
    kotlin = root / 'external/kotlinc'
    with TemporaryDirectory() as work:
        tmp = Path(work)
        sources(root, tmp)
        flags = ['-XX:ActiveProcessorCount=1', '-XX:+UseSerialGC', '-Djava.io.tmpdir=' + work]
        for cmd in (
            [java / 'javac', '-J-Xmx96m', *['-J' + x for x in flags], '-proc:none',
             '-d', 'classes', 'Server.java', 'Legacy.java'],
            [java / 'java', '-Xmx230m', *flags, '-cp', kotlin / 'lib/*',
             'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler', '-kotlin-home', kotlin,
             '-cp', 'classes', '-d', 'ui', 'Replay.kt'],
            [java / 'java', '-Xmx64m', *flags, '-cp',
             'classes:ui:' + str(kotlin / 'lib/kotlin-stdlib.jar'), 'fixture.ReplayKt'],
        ):
            subprocess.run(cmd, cwd=tmp, env={'LANG': 'C.UTF-8', 'HOME': work},
                           check=True, timeout=90)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frozen', type=Path)
    run(parser.parse_args().frozen.resolve())
