"""Extract reviewed Java methods into an offline fixture with a 96 MiB heap."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

PM = 'services/core/java/com/android/server/pm/'
ENGINE = PM + 'ComputerEngine.java'
OPS = 'services/core/java/com/android/server/appop/AppOpsService.java'
SESSION = PM + 'PackageInstallerSession.java'
PARSER = 'core/java/com/android/internal/pm/pkg/parsing/ParsingPackageUtils.java'
REGISTRY = PM + 'ext/PackageHooksRegistry.java'
HOOKS = PM + 'ext/PlayStoreHooks.java'
STOCK = {
    ENGINE: 'b6c8a328ed9e40683a92e0641de9961d3080307000ab9475db12cffc843b8147',
    OPS: '81b8e698f6340b6b33b02282cea3b208d165d986c7b519e06309b8452c0d2d3c',
    SESSION: '2ab7e9c17aa9db1475b9e264e8fb5a4f94a770cfd3b4923495cc09c957e68f4c',
}
OVERLAY = {
    PARSER: 'bade193368dfc18c54d48199b0b9e321e7518150b2f39832e7b50de865cd0df6',
    SESSION: '88eb34ce84601b3e16e1c90e0edfec88b049dcc740cc4c6c5a2e80ac31759619',
    REGISTRY: '55fd1bf4c7fa0156cd47af3429303a667553358294d03a44132d2686925b80e4',
    HOOKS: 'b51b278a28695f0dca5bd5104ba9df96f0f5bc7616d5fec73ddaddda90978f77',
}


def read(root, pins):
    sources = {}
    for name, pin in pins.items():
        raw = (root / 'frameworks/base' / name).read_bytes()
        if sha256(raw).hexdigest() != pin:
            raise ValueError('Review source drift in ' + name)
        sources[name] = raw.decode()
    return sources


def method(source, signature):
    if source.count(signature) != 1:
        raise ValueError(signature)
    start = source.index(signature)
    indent = source[source.rindex('\n', 0, start)+1:start]
    if not indent.isspace():
        raise ValueError('Unexpected method indentation')
    end = source.index('\n' + indent + '}\n', start)
    return source[start:end + len(indent) + 2]


def run(frozen, tree):
    stock = read(frozen, STOCK)
    overlay = read(tree, OVERLAY)
    action = 'private int computeUserActionRequirement()'
    if (method(stock[SESSION], action) != method(overlay[SESSION], action)
            or 'return PackageParsingHooks.DEFAULT;' not in overlay[REGISTRY]
            or 'getPackageParsingHooks().addUsesPermissions()' not in overlay[PARSER]
            or 'Manifest.permission.REQUEST_DELETE_PACKAGES' not in overlay[HOOKS]):
        raise ValueError('Review parser or session changes')
    methods = [
        method(stock[ENGINE], 'public boolean canRequestPackageInstalls('),
        method(stock[ENGINE], 'public final boolean isInstallDisabledForPackage('),
        method(stock[OPS], 'public int getPackageTrustedToInstallApps('),
        method(stock[SESSION], action),
    ]
    fixture = Path(__file__).with_name('Fixture.java.in').read_text()
    java = frozen.resolve() / 'prebuilts/jdk/jdk21/linux-x86/bin/java'
    with TemporaryDirectory() as tmp:
        source = Path(tmp) / 'Fixture.java'
        source.write_text(fixture.replace('/* EXTRACT */', '\n'.join(methods)))
        subprocess.run([java, '-Xmx96m', '-XX:ActiveProcessorCount=1', '-XX:+UseSerialGC',
                        '-Djava.io.tmpdir=' + tmp, '-cp', tmp, source],
                       env={'LANG': 'C.UTF-8'}, cwd=tmp, check=True, timeout=45)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('frozen', type=Path)
    parser.add_argument('tree', type=Path)
    args = parser.parse_args()
    run(args.frozen, args.tree)
