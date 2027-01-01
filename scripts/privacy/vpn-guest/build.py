"""Build two test-only API 36 fixtures with a new disposable certificate. No ADB."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import secrets
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent


def pin(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unexpected build input {path.name}")
    return path


def build(frozen, stock, work, out):
    sdk = frozen / "prebuilts/sdk/36/public"
    android = pin(sdk / "android.jar", "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    core = pin(sdk / "core-for-system-modules.jar", "4afd3df39082ca1ca32a1effeaff7971d878e75bd01a68a4205c105deec4c559")
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86"
    pin(jdk / "lib/modules", "4bddbec43a2fbf497528b9b0227a285e80c015c825921dc7a4181bdb4176ad36")
    java = pin(jdk / "bin/java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    javac = pin(jdk / "bin/javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    keytool = pin(jdk / "bin/keytool", "800b6e5b5532d957166dd0cd6877c217dc16dc4e1b612e1f7545334dec45e63a")
    host = stock / "host/linux-x86"
    aapt = pin(host / "bin/aapt2", "b1780a9109c450912a75cd3b6ff7e8eac9cb02533bd771f0bdc43762c38e9811")
    align = pin(host / "bin/zipalign", "5bd0a7ac65cb4901058d9aaa49e88b905010338964c4e2ae00afdb39e5d8f2f8")
    d8 = pin(host / "framework/d8.jar", "a57e21de93a986056f4f3cfa185b4e0afe82e2ee5f57ef7737d7cf3bbc299dfc")
    signer = pin(host / "framework/apksigner.jar", "3eddf6fcaf31c0fcbfab9998cbf75962becd8bc480ea433a0d740a02b20684a7")

    environment = {"PATH": "/usr/bin:/bin", "HOME": str(work), "TMPDIR": str(work),
                   "LC_ALL": "C.UTF-8", "TRIAL_PASS": secrets.token_hex(24)}
    opts = ["-XX:-UsePerfData", "-XX:ActiveProcessorCount=2", "-Xmx384m", "-Djava.io.tmpdir=" + str(work)]
    jopts = ["-J" + item for item in opts]

    def run(*cmd):
        subprocess.run(cmd, check=True, cwd=work, env=environment, timeout=60)

    key = work / "trial.p12"
    run(keytool, *jopts, "-genkeypair", "-alias", "guest", "-keystore", key, "-keyalg", "EC",
        "-groupname", "secp256r1", "-validity", "1", "-dname", "CN=Offline guest",
        "-storepass:env", "TRIAL_PASS", "-noprompt")
    for app in ("client", "vpn"):
        src = HERE / app
        dest = work / app
        dest.mkdir()
        run(javac, *jopts, "-proc:none", "-source", "8", "-target", "8", "-bootclasspath",
            f"{android}:{core}", "-cp", android, "-d", dest, HERE / "Guest.java", *sorted(src.glob("*.java")))
        dex = dest / "dex.zip"
        run(java, *opts, "-cp", d8, "com.android.tools.r8.D8", "--release", "--min-api", "36",
            "--lib", android, "--output", dex, *sorted(dest.rglob("*.class")))
        archive = dest / "app.apk"
        run(aapt, "link", "-I", android, "--manifest", src / "AndroidManifest.xml", "-o", archive)
        with ZipFile(archive, "a") as apk, ZipFile(dex) as classes:
            apk.writestr(ZipInfo("classes.dex"), classes.read("classes.dex"))
        aligned = dest / "aligned.apk"
        run(align, "4", archive, aligned)
        signed = out / (app + ".apk")
        run(java, *opts, "-jar", signer, "sign", "--ks", key, "--ks-pass", "env:TRIAL_PASS",
            "--v4-signing-enabled", "false", "--out", signed, aligned)
        run(java, *opts, "-jar", signer, "verify", signed)
        run(align, "-c", "4", signed)
        print(sha256(signed.read_bytes()).hexdigest(), signed.name, sep="  ")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frozen", type=Path)
    parser.add_argument("stock_out", type=Path)
    parser.add_argument("output", type=Path, help="New private directory outside the checkout")
    args = parser.parse_args()
    out = args.output.resolve()
    if out.is_relative_to(HERE.parents[2]) or args.output.is_symlink():
        parser.error("Use a fresh private path outside the checkout")
    os.umask(0o077)
    out.mkdir(mode=0o700)
    with TemporaryDirectory(dir=out) as tmp:
        build(args.frozen.resolve(), args.stock_out.resolve(), Path(tmp), out)
