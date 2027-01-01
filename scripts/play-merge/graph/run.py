#!/usr/bin/env python3
"""Verify a disabled preview. Only --run starts the offline 'nothing' graph."""
from argparse import ArgumentParser
from hashlib import sha256
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from tempfile import mkdtemp

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import preview

MANIFEST = ".repo/tiro-frozen.xml"
TASK = "vendor/lineage/build/tasks/build-manifest_xml.mk"
PRODUCT = "device/nubia/tiro/lineage_tiro.mk"
KEY = "external/avb/test/data/testkey_rsa4096.pem"
PINS = {
    TASK: "7d8f8cf3e72a264772be5c48f80d8dfb31ebceea929aef0b33af49df0b61db1a",
    PRODUCT: "17c79e4f7f91d27302b5915ee0a19dfb84ac6235182ec0e1fc2f6a331efc1d1f",
    KEY: "6a224754880a57ab9cbd308267cd157d94cf05a1c8cb851aec4090e045d24121",
    "build/make/envsetup.sh": "dd800d65000812d49f83df0db0224bf0f88e17b5927ab1949b58dbcafa1541af",
    "vendor/lineage/build/envsetup.sh": "cdb4cce1614c0a3e5fd8b60901f1d3e1f1db597fe50e77638a44f3379bfef7e1",
    "build/soong/soong_ui.bash": "89ad12d5dbf57a4a201c9081a101a593597e7b1e21d47b3e829c94038530b574",
    "build/make/core/main.mk": "b40aa4b64f96df9f419233bea837e8a4c2384c0b7abc1d10e46f1dfbcb5ac333",
    "build/make/core/config.mk": "99af9aab451fc8e35efdd6efbdcece34b3efab677bf0dba687863e2e7856378e",
    "vendor/lineage/config/common.mk": "04451003d2c2c471d4dfd7ac1bae93ec4b1a284c79ccb1e585ff30d262c82fed",
    "device/nubia/tiro/BoardConfig.mk": "b17a62486d85d948778eef29bac8a4b7edfc2a9664cf3b788004d30566edf58f",
    "device/nubia/sm8650-common/BoardConfigCommon.mk":
        "579d95ecaf9f749a0c2432b7b2994ea164866b5e5e7bc0390b688fd739e5e200",
}
EXTRAS = {
    TASK: "56debca9f0933bfd50f8a6eb7d85a8d223099d77994f75f29a8fdc5a392a0841",
    PRODUCT: "39bbee49802b7d970e2dcbad60e623c442e0cbd3e2246e6e760910be1776190f",
    MANIFEST: "e743b158ecf9dcd2703b5d2a465625a45b7c70cf340be8758d056f5bc93965ca",
}


def require(ok, message):
    if not ok:
        raise SystemExit("Graph refused: " + message)


def path(arg):
    p = Path(arg).absolute()
    require(re.fullmatch(r"/[a-zA-Z0-9_./+-]+", str(p)) and p.resolve(strict=True) == p,
            "use canonical local paths without symlinks or mount separators")
    return p


def private(p):
    st = p.lstat()
    require(st.st_uid == os.getuid() and not st.st_mode & 0o077, "expected private owner-only input")


def snapshot(source, info):
    valid = False
    for entry in info.splitlines():
        fields = entry.split()
        point = Path(fields[4])
        if point == source:
            valid = ("ro" in fields[5].split(",") or fields[fields.index("-") + 1] == "fuse.squashfuse")
        elif point.is_relative_to(source):
            raise SystemExit("Graph refused: nested mount")
    require(valid, "expected dedicated read-only snapshot mount or squashfuse")


def inputs(source, overlay, xml, scratch):
    require(os.getuid() != 0 and os.geteuid() == os.getuid(), "run as an ordinary user")
    for p in (source, overlay, scratch):
        require(p.is_dir(), "expected directory")
    for p in (overlay, scratch, xml):
        private(p)
    paths = (source, overlay, xml, scratch, HERE.parents[2])
    for i, p in enumerate(paths):
        for q in paths[i + 1:]:
            require(not p.is_relative_to(q) and not q.is_relative_to(p), "overlapping inputs")
    snapshot(source, Path("/proc/self/mountinfo").read_text())
    for name in (".repo", ".git", "out"):
        require(not os.path.lexists(source / name), "snapshot contains checkout metadata or output")
    keys = source / "vendor/redmagic-private"
    if os.path.lexists(keys):
        require(keys.resolve() == keys and keys.is_dir() and not any(keys.iterdir()),
                "production key directory must be empty or absent")
    require((source / "build/envsetup.sh").resolve(strict=True) == source / "build/make/envsetup.sh",
            "unexpected envsetup target")
    for name, pin in PINS.items():
        f = source / name
        require(f.resolve(strict=True) == f and f.is_file() and
                sha256(f.read_bytes()).hexdigest() == pin, "unexpected frozen " + name)
        require(not os.path.lexists(overlay / "tree" / name), "shadowed graph input")
    preview.verify(source, overlay)
    return extras(source, xml)


def extras(source, xml):
    st = xml.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size < 2**20,
            "expected standalone private manifest")
    task = (source / TASK).read_bytes().replace(
        b"$(INSTALLED_BUILD_MANIFEST_XML_TARGET):\n",
        b"$(INSTALLED_BUILD_MANIFEST_XML_TARGET): .repo/tiro-frozen.xml\n").replace(
        b"REPO_TRACE=0 python3 .repo/repo/repo manifest -o - -r", b"cat .repo/tiro-frozen.xml")
    product = b"".join(line for line in (source / PRODUCT).read_bytes().splitlines(True)
                       if not line.lstrip().startswith((b"BuildDesc=", b"BuildFingerprint=")))
    files = {MANIFEST: xml.read_bytes(), TASK: task, PRODUCT: product}
    require({k: sha256(v).hexdigest() for k, v in files.items()} == EXTRAS,
            "manifest or generated graph extras mismatch")
    return files


def stage(work, files):
    for folder in ("extras/out", "tmp", "home", "out", "root", "etc"):
        (work / folder).mkdir(parents=True)
    for name, data in files.items():
        dest = work / "extras" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as f:
            f.write(data)
        dest.chmod(0o400)
    (work / "etc/passwd").write_text("build:x:0:0:Graph:/home/build:/bin/bash\n")
    (work / "etc/group").write_text("build:x:0:\n")


def main():
    parser = ArgumentParser(description=__doc__, allow_abbrev=False)
    for arg in ("source", "overlay", "xml", "scratch"):
        parser.add_argument(arg, type=path)
    parser.add_argument("--run", action="store_true", help="explicitly execute the offline graph")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--joint", type=path, metavar="BUILD", help="check a disabled sdk-joint build")
    group.add_argument("--standalone", action="store_true", help="check the companion-only profile")
    group.add_argument("--restricted", action="store_true", help="also remove optional hooks and validate scope data")
    group.add_argument("--internal", action="store_true", help="keep dormant APIs internal")
    args = parser.parse_args()
    os.umask(0o077)
    files = inputs(args.source, args.overlay, args.xml, args.scratch)
    profile = None
    if args.internal or args.restricted or args.standalone or args.joint:
        sys.path.insert(0, str(HERE.parent / "api-replay"))
        import boundary
        import restricted
        import standalone
        if args.joint:
            from joint import Joint
            profile = Joint(args.joint, args.source, args.overlay, args.xml, args.scratch, HERE.parents[2])
        else:
            profile = standalone if args.standalone else restricted if args.restricted else boundary
        profile.verify(args.source, args.overlay)
        print("Verified internal API candidate", profile.AFTER, flush=True)
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
    script = (HERE / "namespace.bash").read_text()
    subprocess.run(["/usr/bin/bash", "--noprofile", "--norc", "-n", "-c", script],
                   env=env, stdin=subprocess.DEVNULL, check=True)
    print("Verified frozen graph inputs, disabled preview, manifest and both substitutions.", flush=True)
    if not args.run:
        print("Dry run only. No mounts or build processes started.")
        return
    work = Path(mkdtemp(prefix="graph-", dir=args.scratch))
    print("Private output directory under scratch:", work.name, flush=True)
    stage(work, files)
    layer = args.overlay / "tree"
    if profile:
        layer = profile.materialize(args.source, args.overlay, work / "narrow")
    command = [
        "/usr/bin/unshare", "--user", "--map-root-user", "--mount", "--net",
        "--propagation", "private", "/usr/bin/bash", "--noprofile", "--norc",
        "-c", script, "graph", work, args.source, layer, "joint" if args.joint else "preview",
    ]
    with (work / "graph.log").open("xb") as log:
        result = subprocess.run(command, env=env, cwd=work, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT)
    require(result.returncode == 0 and (work / "tmp/graph-completed").is_file(),
            "offline graph failed, inspect private graph.log")
    (work / "profile").write_text((profile.AFTER if profile else preview.EXPECTED) + "\n")
    print("lineage_tiro bp4a userdebug graph completed. No ROM target requested.")


if __name__ == "__main__":
    main()
