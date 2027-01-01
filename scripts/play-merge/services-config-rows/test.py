"""Offline replay of both companions' byte-identical production parser."""
from hashlib import sha256
from pathlib import Path
from runpy import run_path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

here = Path(__file__).resolve().parent
if len(sys.argv) != 8:
    sys.exit("expected FROZEN BUNDLE_BUILD APP1009 APP1011 CATALOG HOLDER179 SCRATCH")
frozen, build, old, new, catalog, holder, scratch = (Path(p).resolve(strict=True) for p in sys.argv[1:])
jdk = frozen / 'prebuilts/jdk/jdk25/linux-x86/bin'


def pinned(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        sys.exit('unexpected input ' + path.name)
    return data


parser = 'src/app/grapheneos/gmscompat/GmsCompatConfigParser.java'
for app, manifest in [(old, '289d0bc56821efbb7abd6ee86eb74ba13ec84330c8e5c3466589bcc0d46615a4'),
                      (new, '70fd62122cc7cc143d5763f24530280986382d86d27137ae64aa6b105fa35a27')]:
    pinned(app / 'AndroidManifest.xml', manifest)
    pinned(app / parser, '58868d40adfd705913327e82c4be42f129793db5a56b16dee4e6583daf6742f3')
v170 = pinned(old / 'gmscompat_config', 'e848dc308448578a5b5f221cdac6ff5980ee9abe83dde11c9a46eaada0773244')
run_path(str(here.parent / 'sdk-joint/overlay.py'))['verify'](
    build / 'classes', 885, '852ca5a184f765b73b503653369c2ab9c619cb276458118b9855cabac6dd4989')
pinned(build / 'input-framework.jar', '8f5e957e15bbef23ae42b2db19750dffe22eeb973d7b6e656251428c962ad688')
cp = f".:{build}/classes:{build}/input-framework.jar"
with TemporaryDirectory(dir=scratch) as tmp:
    root = Path(tmp)
    run([sys.executable, '-IB', here.parent / 'config-candidate/check.py', catalog, holder,
         frozen / 'prebuilts/sdk/tools/linux', jdk], cwd=root, check=True)
    for name, data in [('170.zip', v170),
                       ('order.zip', b'[[versionMap]]\n[1008]\n11 12\n[1000]\n21 22\n[1012]\n31 32\n')]:
        with ZipFile(root / name, 'x') as z:
            z.writestr('gmscompat_config', data)
    stubs = [here.parent / 'parser' / (n + '.java') for n in ('ArrayMap', 'ArraySet', 'SparseArray', 'Build')]
    run([jdk / 'javac', '-proc:none', '-cp', cp, '-d', '.', old / parser, *stubs,
         *sorted(here.glob('*.java'))], cwd=root, check=True)
    run([jdk / 'java', '-cp', cp, 'app.grapheneos.gmscompat.Rows'], cwd=root, check=True)
