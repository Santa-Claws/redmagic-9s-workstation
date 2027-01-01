"""Private host-only SDK 36 compile and Android 16 remote identity checks."""
from hashlib import sha256
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
import os
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SESSION = HERE.parent / "services-session"
if sha256((SESSION / "test.py").read_bytes()).hexdigest() != "d70318169daf44dd5960ba1d4e3fbe89a181a9ec461e90783e14e1370cc456bd":
    raise ValueError("review session staging drift")
session = run_path(str(SESSION / "test.py"))
wire, reader = session["wire"], session["reader"]
wire.pinned(SESSION / "ReviewSession.java", "aea9ec3a1bfc38ca07bffab6cdb2408c41b35a0c7e813b2e085dee8e78860e5f")
HOLDER = "app.grapheneos.gmscompat.config"
SERVICE = "org.redmagicworkstation.inert1011"


def replay(frozen, work, build, delivery, cache, deps, tmp):
    source = (HERE / "ReviewPeer.java").read_text()
    wire.check(all(s in source for s in ['SERVER_SIGNER = "";', 'SERVER_APK = "";', 'SERVER_SIZE = 0;']),
               "server must stay unpinned")
    pre = frozen / "prebuilts"
    j = pre / "jdk/jdk21/linux-x86/bin"
    wire.pinned(j / "java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    wire.pinned(j / "javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    modules = work / "sdk-java-base/system/lib"
    wire.pinned(modules / "modules", "2ada6a6722c34e8061085d402088b907809575dafa36c73ef2e08ca29e37399a")
    wire.pinned(modules / "jrt-fs.jar", "a4be90296718af401080e1a2d83d786b144e170d8d8428be70d3ebf0bbe3c7e3")
    caller = build / "caller" / reader["SIDE"]
    wire.pinned(caller / "IClientOfGmsCore2Gca.java", "a0387944cd5984bf2e9b38a87160b20c4c6aa25590d02ccf9d076c8863e30601")
    wire.pinned(caller / "IGms2Gca.java", "26e409df6a268a6e8757465cee93579bec7fd5b5d6b2b706d5d17050ffb4e38c")
    original = wire.pinned(HERE.parent / "sdk-holder/PinnedHolder.java",
            "bf3bfe9966869f305c49d4adedd1070deaea44eb0817681b4a3b5f6b64ec7c42").read_text()
    for key in ("HOLDER_SIGNER", "HOLDER_APK", "HOLDER_SIZE"):
        marker = "APK_SIZE" if key.endswith("SIZE") else key.removeprefix("HOLDER_")
        value = original.split(" " + marker + " =", 1)[1].split(";", 1)[0].strip()
        wire.check(source.split(" " + key + " =", 1)[1].split(";", 1)[0].strip() == value,
                   "holder pin drift")

    def stage(out):
        session["stage"](build, delivery, out)
        wire.write(out / reader["SIDE"] / "ReviewPeer.java", source)

    stage(tmp / "src")
    dex = reader["dex_client"](frozen, work, tmp, 7)
    print("SDK client", int.from_bytes(dex[96:100], "little"), "classes", sha256(dex).hexdigest(), flush=True)
    wire.check(sha256(dex).hexdigest() == "3adcc0e6c54f88be9d64f2a2504febcd441a5340ca6f7dcb4146c17a8a865423",
               "unexpected disabled client DEX")
    wire.check(b"isPackageStopped" in dex and b"android.intent.action.PACKAGE_UNSTOPPED" in dex,
               "missing stopped-state guard")
    holder = wire.pinned(cache / "base.apk", "4a6d49e99c7b72b4d780780da40aec87a992fcba810b1aa30cb1ab64b61e5ee4")
    dummy = b"synthetic placeholder only"
    for name, data in [(HOLDER, holder.read_bytes()), (SERVICE, dummy)]:
        (tmp / name).mkdir(mode=0o700)
        (tmp / name / "base.apk").write_bytes(data)
        (tmp / name / "base.apk").chmod(0o600)

    # Use the pinned SDK verifier. The host lacks Android's incremental file descriptor support.
    jar = wire.pinned(pre / "sdk/tools/linux/lib/apksigner.jar",
                      "9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9")
    report = subprocess.check_output([j / "java", "-XX:-UsePerfData", f"-Djava.io.tmpdir={tmp}",
            "-jar", jar, "verify", "--verbose", "--print-certs-pem", tmp / HOLDER / "base.apk"],
            cwd=tmp, text=True, timeout=30, env=dict(PATH="/usr/bin:/bin", HOME=str(tmp), LANG="C"))
    cert, = re.findall(r"-----BEGIN CERTIFICATE-----(.*?)-----END CERTIFICATE-----", report, re.S)
    wire.check("Verified using v2 scheme (APK Signature Scheme v2): true" in report, "holder scheme")
    cert = "".join(cert.split())
    wire.check(re.fullmatch(r"[A-Za-z0-9+/=]+", cert), "bad PEM")

    def controls(out):
        stage(out)
        peer = source.replace("ReviewPeer", "SyntheticPeer")
        for key, value in [("SERVER_APK", dummy), ("SERVER_SIGNER", b"marker")]:
            peer = peer.replace(key + ' = ""', key + ' = "' + sha256(value).hexdigest() + '"')
        peer = peer.replace("SERVER_SIZE = 0;", f"SERVER_SIZE = {len(dummy)};")
        peer = peer.replace("OwnerCaller.snapshot(ctx, process)", '"synthetic-local"')
        peer = peer.replace("PackageManager pm", "PeerTest.Fake pm").replace(
            "ctx.getPackageManager()", "PeerTest.pm")
        wire.write(out / reader["SIDE"] / "SyntheticPeer.java", peer)
        wire.write(out / reader["SIDE"] / "PeerTest.java", (HERE / "PeerTest.java.in").read_text().replace("@CERT@", cert))

    reader["host"].run(frozen, deps, tmp, controls, reader["PKG"] + ".PeerTest",
                       apk_clusters={name: tmp / name for name in [HOLDER, SERVICE]})


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 8:
        sys.exit("test.py FROZEN JOINT_WORK BUILD DELIVERY CACHE HOST_DEPS SCRATCH")
    *inputs, scratch = [Path(arg).resolve(strict=True) for arg in sys.argv[1:]]
    reader["host"].private(scratch)
    wire.check(not any(scratch.is_relative_to(p) for p in [*inputs, HERE.parents[2]]),
               "use dedicated private scratch")
    with TemporaryDirectory(dir=scratch) as temp:
        replay(*inputs, Path(temp))
