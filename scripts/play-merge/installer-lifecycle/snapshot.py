"""Replay the frozen PackageManager publication path in the offline Android 16 lab."""
import os
from pathlib import Path
from hashlib import sha256
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'android-lab'))
import host

PINS = {
    'PackageManagerService': '0863ab42cfbdb4fecd45bf3f2a1a1a647b1f8936ffe723c9fda68e63e64bc981',
    'ComputerEngine': 'b6c8a328ed9e40683a92e0641de9961d3080307000ab9475db12cffc843b8147',
    'InstallPackageHelper': '8864d3426513fa5656599feb11b1cf063eab7c2b82f132395c1966633783c592',
    'RemovePackageHelper': '45fe464c3b7652ec41340cfbdf10a1b7b2873c68ac4c88cf49e3f38d9da6c7bf',
    'OwnerInstallReview': '08e4f23a5b2928e930c97131246c4dcd4bb17b6d7103137ff2dc67d114a2662a',
}
UTILS = {
    'WatchedArrayMap': '563630a1fed8a39fc6b28a03faafeab700c174c033f9e10a6f2b7b385ffa0056',
    'SnapshotCache': 'e363c2ee24a069e219f5b0d87760c1dc193dd6bdd93e82cbb8a734a2b643ac26',
    'WatchableImpl': '2110e711886f9de814cac00786c2d828d7b5c59a93839106524b0028a849bbf8',
    'Watchable': '614daf2cbe8d4dce32d7c11ee44ecc31835a6fe773fbb0b0a93af67614758ab0',
    'Watcher': '19b2f4c423566a186b8501c8340ead6274f788ef4ce30123dbb5f6b135d4389d',
    'Snappable': '2cee6196850a8efcfc86f1267b04d56d9531ec28c6e8f2acf9190d85f33f383c',
    'Snapshots': 'b9e5ef37afda14d191110112c5df11b47296a7b8a2eb584cf92d09df2d915572',
    'Watched': '7766eb0d0407d052c181f06a465c15702e1af565de87856954800975db417dad',
}


def source(folder, name, digest):
    data = (folder / (name + '.java')).read_bytes()
    host.require(sha256(data).hexdigest() == digest, 'review ' + name)
    return data.decode()


def stage(frozen, out):
    base = frozen / 'frameworks/base/services/core/java/com/android/server'
    methods = {}
    for name, digest in PINS.items():
        folder = HERE.parent / 'installer-source' if name == 'OwnerInstallReview' else base / 'pm'
        methods[name] = source(folder, name, digest).splitlines()
    for name, digest in UTILS.items():
        data = source(base / 'utils', name, digest)
        # Keep these distinct from jarjar or android-all copies on the test classpath.
        (out / (name + '.java')).write_text(data.replace('com.android.server.utils', 'fixture.utils'))

    def extract(match):
        name, start, end = match.groups()
        return '\n'.join(methods[name][int(start)-1:int(end)])

    template = (HERE / 'SnapshotTest.java.in').read_text()
    (out / 'SnapshotTest.java').write_text(re.sub(r'/\* (\w+):(\d+)-(\d+) \*/', extract, template))


if __name__ == '__main__':
    os.umask(0o077)
    if len(sys.argv) != 4:
        sys.exit('snapshot.py FROZEN ANDROID_LAB_CACHE SCRATCH')
    frozen, cache, scratch = (Path(p).resolve(strict=True) for p in sys.argv[1:])
    host.require(not scratch.is_relative_to(frozen), 'use separate scratch')
    host.run(frozen, cache, scratch, lambda out: stage(frozen, out), 'fixture.pm.SnapshotTest')
