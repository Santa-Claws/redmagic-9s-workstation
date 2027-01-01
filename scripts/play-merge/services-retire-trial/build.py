# SPDX-License-Identifier: Apache-2.0
"""Offline Android 16 bound-service retirement pair. Defaults to unsigned controls."""
from argparse import ArgumentParser
from hashlib import sha256
import os
from pathlib import Path
from runpy import run_path
from shutil import copyfile
from subprocess import DEVNULL, PIPE, run
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
SDK = BASE / "services-sdk"


def require(path, digest):
    if path.is_symlink() or sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("review " + path.name)
    return path


require(SDK / "wire1011.py", "e2314919bd9747a5bb1702de4c900552b0c9916829387150f1ab6402415cdf9a")
require(BASE / "sdk-foundation/peer.py", "3e5c0f1e0370900811710af1c29b319237aa11268bbe8cc66b28d2c14437f0bf")
require(BASE / "sdk-foundation/fixture/Peer.java.in",
        "9b5a54d6644287e9df2ca30635a4ec9237e0b22fd34e5674d098a63616856840")
read = run_path(str(require(BASE / "services-read-trial/build.py",
                "2a1cbd02dc93e5ebc944129ac893a7281f0771e4694db0f57ddfafacbb94a269")))
wire, check, change, peer = (read[k] for k in ("wire", "check", "change", "peer"))
CLIENT, SERVER = (read[k].replace("replytrial", "retiretrial") for k in ("CLIENT", "SERVER"))
RIGHT = SERVER + ".READ_TRIAL"


def manifest(client, known):
    xml = read["manifest"](client, known).replace("replytrial", "retiretrial").replace("Reply trial", "Retire trial")
    if not client:
        service = f'<service android:name=".Start" android:exported="true" android:permission="{RIGHT}"/>'
        xml = change(xml, (service, service + "\n        " + service.replace(".Start", ".Status")))
    return xml


def service():
    adapt = run_path(str(require(BASE / "services-lifecycle/receiver.py",
                     "82895e2b81fa54011309b0e67039e3aefbb144d0c7d09d3d489251737845947a")))["adapt"]
    body = adapt((SDK / "GmsCompatService.java").read_bytes())
    check(sha256(body).hexdigest() == "6c43c1c7ebf2b31587ad4b54eb7aae70a272761d5c6f06fbfe05c5028dd037a4",
          "review retirement changes")
    # Only instrument around the real lifecycle. The second action has no usable endpoint.
    text = change(body.decode(),
        ("package " + wire.APP + ";", "package " + SERVER + ";"),
        ("import " + wire.SIDE["receiver"] + ".IGms2Gca;", ""),
        ("Disabled, unexported service.", "Synthetic lifecycle test."),
        ("class GmsCompatService", "class Start"),
        ("        if (destroyed || bound != null)", """        String action = intent.getAction();
        if ("HOLD".equals(action) && !destroyed) return new android.os.Binder();
        if (!"A".equals(action) && !"B".equals(action)) return null;
        if (destroyed || bound != null)"""),
        ("        retire();\n        return false;", """        retire();
        if (!"HOLD".equals(intent.getAction())) Status.unbound();
        return false;"""),
        ("        super.onDestroy();", "        super.onDestroy();\n        Status.destroyed();"))
    marker = "    static final class Receiver"
    check(text.split(marker)[1] == body.decode().split(marker)[1], "receiver drift")
    return text


def sources(tmp, client, pins):
    role = "caller" if client else "receiver"
    # Reuse exact code generation, peer identities and launcher from the original trial.
    old = read["CLIENT" if client else "SERVER"]
    files = read["sources"](tmp / "gen", tmp / "src", old, pins)
    out = tmp / role
    keep = ["Peer.java", "IGms2Gca.java"] + ([] if client else ["Prime.java"])
    for path in files:
        if path.name in keep:
            wire.write(out / path.name, path.read_text().replace("replytrial", "retiretrial")
                       .replace("REPLY_PEER", "RETIRE_PEER"))
    if client:
        copyfile(HERE / "Run.java", out / "Run.java")
    else:
        wire.write(out / "Start.java", service())
        raw = require(SDK / "Request.java",
                      "fb46e8070cf4ef864ae81506f8ce1c7ae8df3481eb6522264ed66f94db29e122").read_text()
        wire.write(out / "Request.java", change(raw, (wire.APP, SERVER), ("No active endpoint.", "Synthetic trial."),
            ('!("com.google.android.gms".equals(owner) || "com.android.vending".equals(owner))',
             f'!"{CLIENT}".equals(owner)')))
        copyfile(HERE / "Status.java", out / "Status.java")
    check(all((out / name).is_file() for name in keep), "missing generated file")
    return sorted(out.glob("*.java"))


def build(frozen, stock, donor, tmp, sign):
    pre = frozen / "prebuilts"
    pins = run_path(str(require(BASE / "sdk-identity-trial/build.py",
                    "1592aa4899486039b3995246ad281f863f021ad540c75d7194c29db3114c345e")))["PINS"]
    sdk, aapt, align, r8 = [require(pre / "sdk" / name, digest) for name, digest in pins.items()]
    aidl = require(stock / "host/linux-x86/bin/aidl", "2f7c4260143406ab7feb9cf7e27fd6746f512b71250d30e76d271a9f0dcf6324")
    java = pre / "jdk/jdk21/linux-x86/bin"
    require(java / "java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    require(java / "javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    vm = [java / "java", "-cp", r8]
    env = dict(PATH="/usr/bin:/bin", TMPDIR=str(tmp), HOME=str(tmp), LC_ALL="C.UTF-8",
               JAVA_TOOL_OPTIONS="-Xmx384m -XX:ActiveProcessorCount=2")

    def invoke(*args):
        return run(args, cwd=tmp, stdin=DEVNULL, stdout=PIPE, env=env, check=True, timeout=120).stdout.decode()

    wire.prepare(donor, tmp / "gen", invoke, aidl)
    digests = {k: sha256(("unsigned:" + k).encode()).hexdigest() for k in ("ancestor", "client", "receiver")}
    if sign:
        sig = [java / "java", "-jar", require(pre / "sdk/tools/linux/lib/apksigner.jar",
                "9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9")]
        stage = tmp / "keys"
        stage.mkdir()
        trial = read["base"]["trial"].trial_builder()
        keys = peer.keys(trial, stage, tmp, True, invoke, sig)
        digests = {k: trial["digest"](keys[k][1]) for k in digests}
    known = digests["client"].upper()
    for label in ("receiver", "client"):
        client = label == "client"
        signers = [digests[k] for k in (["receiver"] if client else ["ancestor", "client"])]
        classes = tmp / ("classes-" + label)
        invoke(java / "javac", "--release", "17", "-proc:none", "-sourcepath", "", "-d", classes,
               "-cp", sdk, *sources(tmp, client, signers))
        output = tmp / (label + ".zip")
        invoke(*vm, "com.android.tools.r8.D8", "--release", "--min-api", "36", "--lib", sdk,
               "--output", output, *sorted(classes.rglob("*.class")))
        invoke(*vm, "com.android.tools.r8.tracereferences.TraceReferences", "--check", "--lib", sdk, "--source", output)
        with ZipFile(output) as z:
            check(z.namelist() == ["classes.dex"], "DEX inventory")
            dex = z.read("classes.dex")
        markers = (["CACHED_DENIED", "pingBinder", "unbindService", "RECREATED_OK"] if client else
                   ["onUnbind", "onDestroy", "getCallingUidOrThrow", "retire", "enforceNoDataAvail"])
        check(all(s.encode() in dex for s in [CLIENT, SERVER, RIGHT, *signers, *markers,
                  wire.descriptor(wire.MAIN), "getSigningCertificateHistory", "getConfig", "connect"])
              and not any(s.encode() in dex for s in ["com.google.", "com.android.vending", "replytrial", "Ljava/net/",
                  "Ljava/lang/reflect/", "startForeground", "startService", "startActivity", "android.permission.",
                  "linkToDeath", "killProcess", "Ljava/lang/Runtime;", "ClassLoader"]), "DEX controls")
        xml = tmp / "AndroidManifest.xml"
        xml.write_text(manifest(client, known))
        raw, aligned, apk = [tmp / (label + ext) for ext in (".raw", ".aligned", ".apk")]
        invoke(aapt, "link", "-I", sdk, "--manifest", xml, "-o", raw)
        with ZipFile(raw, "a") as archive:
            archive.writestr(ZipInfo("classes.dex"), dex)
        invoke(align, "4", raw, aligned)
        if sign:
            peer.sign(invoke, sig, keys[label], aligned, apk, stage / "ancestor.history" if client else None,
                      keys["ancestor"][1] if client else None, trial["digest"], True)
        else:
            copyfile(aligned, apk)
        invoke(align, "-c", "4", apk)
        tree = invoke(aapt, "dump", "xmltree", "--file", "AndroidManifest.xml", apk)
        expected = ("b3a40b4b31151eda22ca7129f1fe8ee7db6a43fc55dc49a3428ed4e646769352" if client else
                    "bdc01d244e15bef42109affc46e3d905e65b737bb1e0c8dcc9b40a4ac97905b0")
        digest = read["tree_digest"]
        check(digest(tree, client, known) == expected, "manifest drift")
        controls = [("android.permission.DUMP", "android.permission.INTERNET"),
                    ("READ_TRIAL", "UNKNOWN"), ("targetSdkVersion(0x01010270)=36", "targetSdkVersion(0x01010270)=35")]
        if not client:
            controls += [(".Status", ".Other"), (".Start", ".Other"), ("0x08000002", "0x00000000"),
                         (known, "0" * 64 if known != "0" * 64 else "F" * 64)]
        for before, after in controls:
            check(digest(tree.replace(before, after), client, known) != expected, "manifest mutation accepted")
        print(label, "SDK, DEX, manifest and", len(controls), "negative controls passed")
        with ZipFile(apk) as z:
            check(sorted(z.namelist()) == ["AndroidManifest.xml", "classes.dex", "resources.arsc"]
                  and z.read("classes.dex") == dex, "unexpected APK")
        yield apk


def main():
    os.umask(0o077)
    cli = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "donor", "output"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--sign-trial", action="store_true", help="use disposable signing identities once")
    *inputs, output, sign = vars(cli.parse_args()).values()
    inputs = [p.resolve(strict=True) for p in inputs]
    parent = output.parent.resolve(strict=True)
    check(parent.stat().st_uid == os.getuid() and not parent.stat().st_mode & 0o077
          and not any(parent.is_relative_to(p) for p in [*inputs, HERE.parents[2]])
          and output.name not in ("", ".", "..") and not output.exists() and not output.is_symlink(),
          "use fresh output under private external scratch")
    with TemporaryDirectory(dir=parent) as root:
        apks = list(build(*inputs, Path(root), sign))
        output.mkdir(mode=0o700)
        for apk in apks:
            copyfile(apk, output / apk.name)
        (output / "SHA256SUMS").write_text("".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in apks))
        for item in output.iterdir():
            item.chmod(0o600)
    print("disposable signed pair" if sign else "unsigned build check only")


if __name__ == "__main__":
    main()
