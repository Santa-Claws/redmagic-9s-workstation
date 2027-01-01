"""Build the in-process review client against SDK 36, then simulate its lifecycle offline."""
from argparse import ArgumentParser
from hashlib import sha256
import os
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "services-sdk/verify_read.py"
if sha256(SOURCE.read_bytes()).hexdigest() != "81e7d555fbebe55d782ad7c187a7af5dcd67708068070c600cfd8bfd84dd1dac":
    raise ValueError("unreviewed SDK reader build")
reader = run_path(str(SOURCE))
wire, receiver = reader["wire"], reader["receiver"]
wire.pinned(SOURCE.parent / "BoundRead.java", "d544d418e3e34d3ead81392e0c405080fa841b66429cde62a7084e988ac61a24")
OWNER = wire.pinned(HERE.parent / "services-owner/OwnerCaller.java",
                    "fc9d4737b56ae4d14d32b8e2e106183cfc3afddbc21480eddf3f8936de5367a4")


def stage(build, delivery, out):
    reader["populate"](build, delivery, out)
    for file in [HERE / "ReviewSession.java", OWNER]:
        wire.write(out / reader["SIDE"] / file.name, file.read_text())


def verify(frozen, work, build, delivery, root):
    stage(build, delivery, root / "src")
    dex = reader["dex_client"](frozen, work, root, 6)
    count = int.from_bytes(dex[96:100], "little")
    digest = sha256(dex).hexdigest()
    print("Review client", count, "classes", digest, flush=True)
    wire.check((count, digest) == (30, "9d1b82abcf05d35c60c517d959aeabe2633ffdfa1558b2ec36ad92310d43ab3d"), "unexpected DEX")
    wire.check(all(x in dex for x in (
        b"hasFileDescriptors", b"enforceNoDataAvail", b"linkToDeath", b"unlinkToDeath",
        b"getInterfaceDescriptor", b"decode", b"bindService", b"unbindService", b"registerReceiver",
        b"unregisterReceiver", b"getSigningCertificateHistory", b"getPackagesForUid",
        b"android.intent.action.PACKAGE_RESTARTED", b"android.intent.action.PACKAGE_UNSTOPPED",
        b"addDataSchemeSpecificPart", b"elapsedRealtime", b"onBindingDied")), "missing guards")
    # Two literal condition names come from the pinned v179 decoder dictionary.
    wire.check(dex.count(b"android.permission.") == 2 and all(
        b"android.permission." + name + b"\0" in dex for name in
        (b"ACCESS_COARSE_LOCATION", b"READ_CONTACTS")), "unexpected dictionary")
    wire.check(all(x not in dex for x in (
        b"SessionTest", b"robolectric", b"Ljava/net/", b"setComponentEnabledSetting",
        b"requestPermissions", b"getInstalledPackages", b"grantRuntimePermission")), "unexpected API")


def replay(frozen, stock, work, donor, prior, deps, catalog, cache, tmp):
    delivery, _ = receiver["prepare"](frozen, stock, prior, catalog, cache, tmp)
    build = tmp / "receiver"
    receiver["make"](frozen, stock, work, donor, delivery, build)
    receiver["inspect"](build)
    verify(frozen, work, build, delivery, tmp)

    def controls(dest):
        stage(build, delivery, dest)
        wire.write(dest / reader["SIDE"] / "SessionTest.java", (HERE / "SessionTest.java.in").read_text())

    reader["host"].run(frozen, deps, tmp, controls, reader["PKG"] + ".SessionTest")


def main():
    os.umask(0o077)
    cli = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "work", "donor", "host", "deps", "catalog", "cache", "scratch"):
        cli.add_argument(name, type=Path)
    *inputs, scratch = [p.resolve(strict=True) for p in vars(cli.parse_args()).values()]
    if (not scratch.is_dir() or scratch.stat().st_uid != os.getuid() or scratch.stat().st_mode & 0o077
            or any(scratch.is_relative_to(p) for p in [*inputs, HERE.parents[2]])):
        cli.error("private external scratch required")
    with TemporaryDirectory(dir=scratch) as temp:
        replay(*inputs, Path(temp))


if __name__ == "__main__":
    main()
