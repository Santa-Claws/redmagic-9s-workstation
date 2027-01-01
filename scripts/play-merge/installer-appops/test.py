"""Offline replay of Android 16 install AppOps changes and watcher delivery."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
FILES = {
    'state': ('base/services/permission/java/com/android/server/permission/access/AccessState.kt',
        '7071eb3aaa5f180e87598f1d63cc121c51086eb4a8b8e3177ca435fd3540217f'),
    'backend': ('base/services/permission/java/com/android/server/permission/access/appop/AppOpService.kt',
        'aa4a76196636a4ae91b48e7925228eecc6dea03e0d11e5f7df5471ddd81fb9db'),
    'pkg': ('base/services/permission/java/com/android/server/permission/access/appop/PackageAppOpPolicy.kt',
        'dfe22828869728a684c580f2b89efa994a760894fa54a31d32dccf59a421f2d9'),
    'uid': ('base/services/permission/java/com/android/server/permission/access/appop/AppIdAppOpPolicy.kt',
        '7aae84c4782aceab5ad70a162720525fac97a641b84b20a52332c2f6197b5fb2'),
    'maps': ('base/services/permission/java/com/android/server/permission/access/immutable/IndexedMapExtensions.kt',
        '2f05f690f55341bed4055170838c515414f701ff0f19dec9dad6aa830aece7d9'),
    'policy': ('base/services/permission/java/com/android/server/permission/access/AccessPolicy.kt',
        '22c549989e55ee9e9649f3091d4bd24f78fb15f32f699f7cfeb7111be5f44119'),
    'access': ('base/services/permission/java/com/android/server/permission/access/AccessCheckingService.kt',
        '8a1f9ad99167e326d219489c7008d1f0bab0889098e29c4e9eb6e24c547aa1ff'),
    'system': ('base/services/core/java/com/android/server/appop/AppOpsService.java',
        '81b8e698f6340b6b33b02282cea3b208d165d986c7b519e06309b8452c0d2d3c'),
    'storage': ('base/services/core/java/com/android/server/StorageManagerService.java',
        'daa895d645be257f5a2b7ad97a908768eb214d14c669395a789af1c659326553'),
    'manager': ('base/core/java/android/app/AppOpsManager.java',
        '91450d5a8ea6b332b6a52ee5954b3d51dd49b6f9c8abad5f4af798c1051ac175'),
    'info': ('base/core/java/android/app/AppOpInfo.java',
        'd42b78984e1bd6cea40ab05d29f823c3f3f4f12265aa0285b826444dc9b2cd81'),
    'manifest': ('base/core/res/AndroidManifest.xml',
        'b3b23d8a4308d37f472b923d4bc488be6107737ea595c9a683ea81b7279529e5'),
    'enum': ('proto_logging/stats/enums/app_shared/app_op_enums.proto',
        '5128bbafcd2f47589f2ebe06db5f5fab26514687284641b5b6774f065ce2c739'),
    'launch': ('base/packages/PackageInstaller/src/com/android/packageinstaller/v2/ui/InstallLaunch.kt',
        'd7cb9da4040aa2a7055f0cafde2a2414a56e14328b061921cb111f76d70c0230'),
    'repo': ('base/packages/PackageInstaller/src/com/android/packageinstaller/v2/model/InstallRepository.kt',
        '3dc843ffa959671972395b951fee428c5bcc55dbb6c952d65785e4e4b86bedae'),
}


def sources(root, tmp):
    pinned = {}
    for name, (path, digest) in FILES.items():
        data = (root / 'frameworks' / path).read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError('Review frozen source drift in ' + path)
        pinned[name] = data.decode().splitlines()

    def extract(match):
        name, start, end = match.groups()
        if not 1 <= int(start) <= int(end) <= len(pinned[name]):
            raise ValueError('Invalid source slice ' + name)
        return '\n'.join(pinned[name][int(start)-1:int(end)])

    for file in ('AppOpsService.java', 'Replay.kt'):
        template = (HERE / (file + '.in')).read_text()
        (tmp / file).write_text(re.sub(r'/\* (\w+):(\d+)-(\d+) \*/', extract, template))


def run(root):
    java = root / 'prebuilts/jdk/jdk21/linux-x86/bin'
    kotlin = root / 'external/kotlinc'
    with TemporaryDirectory() as work:
        tmp = Path(work)
        sources(root, tmp)
        flags = ['-XX:ActiveProcessorCount=2', '-XX:+UseSerialGC', '-XX:-UsePerfData',
                 '-Djava.io.tmpdir=' + work, '-Duser.home=' + work]
        for cmd in (
            [java / 'javac', '-J-Xmx96m', *['-J' + x for x in flags], '-proc:none',
             '-d', 'classes', 'AppOpsService.java'],
            [java / 'java', '-Xmx300m', *flags, '-cp', kotlin / 'lib/*',
             'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler', '-kotlin-home', kotlin,
             '-cp', 'classes', '-d', 'backend', 'Replay.kt', HERE / 'Cases.kt'],
            [java / 'java', '-Xmx64m', '-ea', *flags, '-cp',
             'classes:backend:' + str(kotlin / 'lib/kotlin-stdlib.jar'), 'fixture.CasesKt'],
        ):
            subprocess.run(cmd, cwd=tmp, env={'LANG': 'C.UTF-8', 'HOME': work},
                           check=True, timeout=90)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frozen', type=Path)
    run(parser.parse_args().frozen.resolve())
