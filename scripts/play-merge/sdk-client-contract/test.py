"""Exercise the reduced client contract on Android 16 host classes, entirely offline."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "android-lab")]
import contract
import host
from artifacts import private, require

st = contract.st


def deny(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError("mutation accepted")


def populate(root, target):
    for folder, pkg in (("src", st.G), ("contracts", st.LOCAL)):
        aidl = (root / folder / pkg / (contract.CLIENT + ".aidl")).read_bytes()
        original = (root / "baseline" / folder / pkg / (contract.CLIENT + ".aidl")).read_bytes()
        deny(contract.version, original + b" ", pkg)
        deny(contract.version, aidl, pkg)
        deny(contract.version, original, st.LOCAL if pkg == st.G else st.G)

    for folder, pkg in (("gen", st.G), ("caller", st.G), ("app", st.LOCAL)):
        for name in (contract.CLIENT, "fileservice/IFileProxyService"):
            rel = Path(folder) / pkg / (name + ".java")
            old, new = [(p / rel).read_text() for p in (root / "baseline", root)]
            if name == contract.CLIENT:
                deny(contract.compare, old, old, name)
                deny(contract.compare, old, new.replace(contract.DESCRIPTOR, contract.DESCRIPTOR + "0"), name)
            deny(contract.compare, old, new + "// changed body", name)
            if folder != "gen":
                st.write(target / rel, new)
            if folder != "gen" and name == contract.CLIENT:
                # Only relocate the Java type for coexistence. Preserve the old literal on the wire.
                package = str(pkg).replace("/", ".")
                alias = "trial.old." + folder
                legacy = st.replace(st.body(old), "package " + package + ";", "package " + alias + ";")
                legacy = legacy.replace(package + "." + name, alias + "." + name)
                if folder == "caller":
                    legacy = st.replace(legacy, '"' + alias + "." + name + '"', '"' + contract.LEGACY + '"')
                require(legacy.count('"' + contract.LEGACY + '"') == 1, "legacy wire identity")
                st.write(target / "legacy" / folder / (name + ".java"), legacy)
    print("PASS six input and twelve generated contract mutations refused.")
    discovery = st.foundation["require"](HERE.parent / "sdk-discovery/OrdinaryDiscovery.java",
                                        "344efa3da6bb088b03c0d0747db7245f7084368ccced86b80c05e631f01fa13a")
    for file in (discovery, HERE / "ContractTest.java"):
        (target / file.name).write_bytes(file.read_bytes())


def main():
    if len(sys.argv) != 6:
        sys.exit("test.py FROZEN OUT JOINT HOST_DEPS SCRATCH")
    os.umask(0o077)
    frozen, stock, joint, deps, scratch = [Path(p).resolve(strict=True) for p in sys.argv[1:]]
    require(not any(scratch.is_relative_to(p) for p in (frozen, stock, joint, deps)), "separate scratch")
    with TemporaryDirectory(dir=private(scratch)) as work:
        root = Path(work)
        contract.prepare(frozen, stock, joint, root)
        host.run(frozen, deps, scratch, lambda target: populate(root, target),
                 "org.redmagicworkstation.discovery.ContractTest")


if __name__ == "__main__":
    main()
