"""Two disposable offline test apps, with public API 36 caller and generated service types."""
from argparse import ArgumentParser
from hashlib import sha256
import os
from pathlib import Path
import re
from runpy import run_path
from shutil import copyfile
from subprocess import DEVNULL, PIPE, run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
SDK = HERE.parent / "services-sdk"
OLD = HERE.parent / "services-trial"
sys.path.insert(0, str(SDK))
import wire1011 as wire

check, pin = wire.check, wire.pinned
base = run_path(str(pin(OLD / "build.py",
       "2cec2cfacbe7e49b605b43340b190d7977eb204b9afc1aa7d68171849d44444e")))
peer = base["peer"]
CLIENT = "org.redmagicworkstation.replytrial.client"
SERVER = "org.redmagicworkstation.replytrial.receiver"
RIGHT = SERVER + ".READ_TRIAL"


def change(text, *pairs):
    for key, replacement in pairs:
        check(text.count(key) == 1, "unexpected template")
        text = text.replace(key, replacement)
    return text


SPLITS = {
    "config.en": "f8f09a4fad111cd2028e383fe0842e8f20f8e7c796059510c9ab17b911a31684",
    "reader": "0eadca20958ec029e0fff0c027744e07b419d4106c822367dbf994444e059213",
    "reader.config.arm64_v8a": "65aed3dd24ca8b70ae59893f82cd1c4a5828f69a97c84df2ba3ef7b81a8e983b",
}


def split_manifest(split):
    feature = 'android:isFeatureSplit="true"' if split == 'reader' else (
        'configForSplit="reader"' if split == 'reader.config.arm64_v8a' else '')
    return f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="{CLIENT}"
        split="{split}" android:versionCode="1" android:versionName="1" {feature}>
        <uses-sdk android:minSdkVersion="36" android:targetSdkVersion="37"/>
        <application android:hasCode="false"/>
    </manifest>"""


def split_apks(tmp, invoke, aapt, align, sdk, sig, keys, digest):
    for name, expected in SPLITS.items():
        xml = tmp / "AndroidManifest.xml"
        xml.write_text(split_manifest(name))
        raw, aligned, apk = [tmp / (name + ext) for ext in (".raw", ".aligned", ".apk")]
        invoke(aapt, "link", "-I", sdk, "--manifest", xml, "-o", raw)
        invoke(align, "4", raw, aligned)
        peer.sign(invoke, sig, keys["client"], aligned, apk, tmp / "keys/ancestor.history",
                  keys["ancestor"][1], digest, True)
        invoke(align, "-c", "4", apk)
        tree = invoke(aapt, "dump", "xmltree", "--file", "AndroidManifest.xml", apk)
        check(tree_digest(tree, True, None) == expected and f' split="{name}"' in tree
              and "hasCode(0x0101000c)=false" in tree, "split manifest mismatch")
        with ZipFile(apk) as archive:
            check(sorted(archive.namelist()) == ["AndroidManifest.xml", "resources.arsc"],
                  "unexpected split payload")
        print(name, "passed split controls", flush=True)
        yield apk


def manifest(client, known, target=36, fixture=False):
    extra = f'<package android:name="{CLIENT}.holder"/>' if fixture else ""
    own, other = (CLIENT, SERVER) if client else (SERVER, CLIENT)
    if client:
        right = f'<uses-permission android:name="{RIGHT}"/>'
        activity, service = ".Run", ""
    else:
        check(re.fullmatch("[A-F0-9]{64}", known), "client certificate")
        right = (f'<permission android:name="{RIGHT}" android:knownCerts="{known}"'
                 ' android:protectionLevel="signature|knownSigner"/>')
        activity = ".Prime"
        service = f'<service android:name=".Start" android:exported="true" android:permission="{RIGHT}"/>'
    return f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="{own}"
        android:versionCode="1" android:versionName="1">
        <uses-sdk android:minSdkVersion="36" android:targetSdkVersion="{target}"/>
        {right}
        <queries><package android:name="{other}"/>{extra}</queries>
        <application android:allowBackup="false" android:usesCleartextTraffic="false" android:label="Reply trial">
            <activity android:name="{activity}" android:permission="android.permission.DUMP"
                android:exported="true" android:noHistory="true" android:excludeFromRecents="true"/>
            {service}
        </application>
    </manifest>"""


def session_client(src, own):
    code = pin(HERE.parent / "services-session/ReviewSession.java",
               "aea9ec3a1bfc38ca07bffab6cdb2408c41b35a0c7e813b2e085dee8e78860e5f").read_text()
    wire.write(src / "ReviewSession.java", change(code,
        (wire.SIDE["caller"], own), ("com.google.android.gms", CLIENT),
        ("com.android.vending", CLIENT + ".unused"),
        ("org.redmagicworkstation.inert1011", SERVER),
        ("app.grapheneos.gmscompat.GmsCompatService", SERVER + ".Start"),
        ("app.grapheneos.gmscompat.config", CLIENT + ".holder"),
        ("new Intent().setComponent(TARGET)", "new Intent(((Run) context).getIntent().getAction()).setComponent(TARGET)")))
    copyfile(HERE / "Session.java.in", src / "Run.java")


def session_receiver(src):
    code = pin(HERE / "Start.java",
               "695218920a63b5fecbc1d3699b24956f4c7d9f5dfb316944b960077b637f1983").read_text()
    wire.write(src / "Start.java", change(code,
        ("PASS|EXTRA|SHORT|STALE|FAIL|FD|WRONG|UNKNOWN|FIRST",
         "PASS|STALE|PRE|POST|CANCEL|LEAVE|STALL|RESUME|DEATH"),
        ('                return "FIRST".equals(mode) ? SAMPLE ^ 1 : SAMPLE;', """
                if ("CANCEL".equals(mode) || "LEAVE".equals(mode) || "STALL".equals(mode)
                        || "DEATH".equals(mode)) {
                    SystemClock.sleep("STALL".equals(mode) || "DEATH".equals(mode) ? 6300 : 1750);
                    Log.i("REPLY_PEER", mode + "_LATE");
                }
                return SAMPLE;"""),
        ("    @Override public IBinder onBind(Intent intent) {", """    @Override public boolean onUnbind(Intent intent) {
        Log.i("REPLY_PEER", intent.getAction() + "_UNBIND");
        return false;
    }

    @Override public IBinder onBind(Intent intent) {""")))


def sources(main, root, own, pins, session=False):
    client = own == CLIENT
    role = "caller" if client else "receiver"
    src = root / role
    code = peer.source(peer.CLIENT if client else base["PKG"], pins, True)
    wire.write(src / "Peer.java", code.replace(peer.CLIENT, CLIENT).replace(base["PKG"], SERVER))
    name = wire.SIDE[role]
    generated = (main / role / wire.path(name) / "IGms2Gca.java").read_text()
    # Keep the descriptor, interface methods and ordinals intact in each APK.
    generated = generated.replace(name + ".IGms2Gca", own + ".IGms2Gca")
    wire.write(src / "IGms2Gca.java", change(generated, ("package " + name + ";", "package " + own + ";")))
    if client:
        code = pin(SDK / "BoundRead.java",
                   "d544d418e3e34d3ead81392e0c405080fa841b66429cde62a7084e988ac61a24").read_text()
        wire.write(src / "BoundRead.java", change(code, (name, own), ("com.google.android.gms", CLIENT),
                                                 ("com.android.vending", CLIENT + ".unused")))
        # Only the expected word and version. This does not contain any actual Play configuration.
        wire.write(src / "Caps.java", f"""package {own};
final class Caps {{
    final int version = 179;
    static Caps decode(long word) {{
        if (word != 0x696e7fd320000021L) throw new SecurityException();
        return new Caps();
    }}
}}
""")
        if session:
            session_client(src, own)
        else:
            copyfile(HERE / "Run.java", src / "Run.java")
    else:
        code = pin(SDK / "Request.java",
                   "fb46e8070cf4ef864ae81506f8ce1c7ae8df3481eb6522264ed66f94db29e122").read_text()
        head = code[:code.index("    static void process")]
        wire.write(src / "Request.java", change(head, (wire.APP, SERVER)) + "}\n")
        prime = pin(OLD / "Prime.java",
                    "20f2da6bfa78997dd9b05416c90f8cc5e17b02e8c94b872ba9572a5b22b29912").read_text()
        wire.write(src / "Prime.java", change(prime, (base["SERVER"], SERVER), ("SERVICE_PEER", "REPLY_PEER")))
        if session:
            session_receiver(src)
        else:
            copyfile(HERE / "Start.java", src / "Start.java")
    return sorted(src.glob("*.java"))


tree_digest = base["tree_digest"]


def verify_tree(tree, client, known, target, fixture=False):
    expected = ("fc00af21c38c838e0708e92959bd8eaef2e1e925e2394e1d4866163e155b50f1" if client else
                "2acca694d0b37c4ce5bf7d6119e7246e2f6dbb7e3a271172d8273ab9e8819372")
    if target == 37:
        check(client, "only the split caller targets 37")
        expected = "b4a98d90d6d42ba80ed3ae12af18f8890ea30b1f9689249643a56987cff3ba8e"
    if fixture:
        expected = ("d92ae6ea7f8ce6615dcb753dd01a0baea1fbafc80a97062a706de09f66783d1d" if client else
                    "512cb2fd1ad00c39e71b76d74e7b38f31b08fc06cf65831080fe7d4e4377fa94")
        check(tree.count(CLIENT + ".holder") == 2, "holder query")
    check(tree_digest(tree, client, known) == expected, "signed manifest mismatch")
    changes = [("android.permission.DUMP", "android.permission.INTERNET"),
               (f"targetSdkVersion(0x01010270)={target}", "targetSdkVersion(0x01010270)=35"),
               ("allowBackup(0x01010280)=false", "allowBackup(0x01010280)=true"),
               ("READ_TRIAL", "ANOTHER_PERMISSION")]
    if client:
        changes.append(("E: uses-permission", "E: uses-permission-sdk-23"))
    else:
        changes += [(known, "F" * 64 if known != "F" * 64 else "0" * 64),
                    ("0x08000002", "0x00000000"), (".Start", ".Lookup")]
    if fixture:
        changes.append((CLIENT + ".holder", CLIENT + ".other"))
    for before, after in changes:
        altered = tree.replace(before, after)
        check(altered != tree and tree_digest(altered, client, known) != expected,
              "failed manifest negative control")


def build(frozen, stock, donor, tmp, session=False, admission=False, splits=False, configuration=None):
    splits = splits or bool(configuration)
    admission = admission or splits
    session = session or admission
    pre = frozen / "prebuilts"
    pins = run_path(str(pin(HERE.parent / "sdk-identity-trial/build.py",
                    "1592aa4899486039b3995246ad281f863f021ad540c75d7194c29db3114c345e")))["PINS"]
    sdk, aapt, align, r8 = [pin(pre / "sdk" / name, digest) for name, digest in pins.items()]
    aidl = pin(stock / "host/linux-x86/bin/aidl",
               "2f7c4260143406ab7feb9cf7e27fd6746f512b71250d30e76d271a9f0dcf6324")
    signer = pin(pre / "sdk/tools/linux/lib/apksigner.jar",
                 "9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9")
    java = pre / "jdk/jdk21/linux-x86/bin"
    pin(java / "java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    pin(java / "javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    vm = [java / "java", "-cp", r8]
    sig = [java / "java", "-jar", signer]
    env = dict(PATH="/usr/bin:/bin", TMPDIR=str(tmp), HOME=str(tmp), LC_ALL="C.UTF-8",
               JAVA_TOOL_OPTIONS="-Xmx384m -XX:ActiveProcessorCount=2")

    def invoke(*cmd):
        return run(cmd, cwd=tmp, stdin=DEVNULL, stdout=PIPE, env=env, check=True, timeout=120).stdout.decode()

    stage = tmp / "keys"
    stage.mkdir()
    trial = base["trial"].trial_builder()
    digest = trial["digest"]
    keys = peer.keys(trial, stage, tmp, True, invoke, sig)
    known = digest(keys["client"][1]).upper()
    wire.prepare(donor, tmp / "gen", invoke, aidl)
    apks, holder = [], None
    if configuration:
        config = run_path(str(HERE / "configuration.py"))
        apks, holder = config["fixture"](configuration, tmp, invoke, aapt, align, sdk, sig, digest,
                                         [keys[k][1] for k in ["receiver", "client", "ancestor"]])
    # The admission check pins the entire signed receiver in the caller.
    for label in (("receiver", "client") if admission else ("client", "receiver")):
        client = label == "client"
        own, other = (CLIENT, SERVER) if client else (SERVER, CLIENT)
        signers = [digest(keys[k][1]) for k in (["receiver"] if client else ["ancestor", "client"])]
        files = sources(tmp / "gen", tmp / "src", own, signers, session)
        check(len(files) == 5 + int(session and client), "unexpected trial sources")
        if admission:
            extras = run_path(str(HERE / "admission.py"))
            lineage = [digest(keys[k][1]) for k in ["ancestor", "client"]]
            src = files[0].parent
            extras["extend"](src, client, CLIENT, SERVER, lineage, digest(keys["receiver"][1]),
                             tmp / "receiver.apk", change, SPLITS if splits else (), holder)
            files = sorted(src.glob("*.java"))
            check(len(files) == (8 if client else 6), "unexpected admission sources")
        if configuration:
            config["extend"](src, own, configuration, holder, change)
            files = sorted(src.glob("*.java"))
            check(len(files) == 9, "unexpected configuration sources")
        classes = tmp / ("classes-" + label)
        invoke(java / "javac", "--release", "17", "-proc:none", "-sourcepath", "", "-d", classes,
               "-cp", sdk, *files)
        output = tmp / (label + ".zip")
        invoke(*vm, "com.android.tools.r8.D8", "--release", "--min-api", "36", "--lib", sdk,
               "--output", output, *sorted(classes.rglob("*.class")))
        invoke(*vm, "com.android.tools.r8.tracereferences.TraceReferences", "--check", "--lib", sdk,
               "--source", output)
        with ZipFile(output) as z:
            check(z.namelist() == ["classes.dex"], "DEX inventory")
            dex = z.read("classes.dex")
        check(all(s.encode() in dex for s in [own, other, RIGHT, *signers, wire.descriptor(wire.MAIN),
                                              "getSigningCertificateHistory", "enforceNoDataAvail"])
              and ((configuration and client) or b"com.google." not in dex)
              and not any(s in dex for s in (b"com.android.vending", b"Ljava/net/",
                    b"Ljava/lang/reflect/", b"execShell", b"Ljava/lang/Runtime;", b"startForeground",
                    b"startService", b"startActivity", b"setComponentEnabledSetting", b"ClassLoader"))
              and (b"linkToDeath" in dex) == client and (b"FD_ADDED" in dex) != client, "unexpected DEX")
        if session:
            required = ([b"onBindingDied", b"unregisterReceiver", b"onPause", b"ReviewSession",
                         b"TIMED_OUT", b"unbindService", b"CANCELLED"] if client else
                        [b"onUnbind", b"_LATE", b"_UNBIND", b"STALL"])
            check(all(s in dex for s in required) and (configuration or b"android.permission." not in dex)
                  and b"killProcess" not in dex and b"org.redmagicworkstation.inert" not in dex,
                  "session controls missing")
        if admission:
            markers = ([b"ReviewPeer", b"OwnerCaller", b"isPackageStopped", b"NOFOLLOW_LINKS",
                        digest(tmp / "receiver.apk").encode(), b"STOPPED", b"READY"] if client else
                       [b"CallerPeer", b"getCallingUidOrThrow", b"recheck"])
            check(all(s in dex for s in [*markers, *(pin.encode() for pin in lineage)]) and
                  b"app.grapheneos.gmscompat.config" not in dex, "missing trial checks")
        if configuration:
            config["inspect"](dex, client, holder)
        xml = tmp / "AndroidManifest.xml"
        target = 37 if client and splits else 36
        if splits:
            check(all(name.encode() in dex for name in [*SPLITS, "split_"]), "split checks missing")
        xml.write_text(manifest(client, known, target, bool(configuration)))
        raw, aligned, apk = [tmp / (label + ext) for ext in (".raw", ".aligned", ".apk")]
        invoke(aapt, "link", "-I", sdk, "--manifest", xml, "-o", raw)
        with ZipFile(raw, "a") as archive:
            archive.writestr(ZipInfo("classes.dex"), dex)
        invoke(align, "4", raw, aligned)
        peer.sign(invoke, sig, keys[label], aligned, apk, stage / "ancestor.history" if client else None,
                  keys["ancestor"][1] if client else None, digest, True)
        invoke(align, "-c", "4", apk)
        tree = invoke(aapt, "dump", "xmltree", "--file", "AndroidManifest.xml", apk)
        verify_tree(tree, client, known, target, bool(configuration))
        print(label, "passed signed manifest and DEX controls", flush=True)
        with ZipFile(apk) as z:
            check(sorted(z.namelist()) == ["AndroidManifest.xml", "classes.dex", "resources.arsc"]
                  and z.read("classes.dex") == dex, "unexpected signed payload")
        apks.append(apk)
    if splits:
        apks.extend(split_apks(tmp, invoke, aapt, align, sdk, sig, keys, digest))
    return apks, digest


def main():
    os.umask(0o077)
    cli = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "donor", "output"):
        cli.add_argument(name, type=Path)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--session", action="store_true", help="build the lifecycle trial pair")
    mode.add_argument("--admission", action="store_true", help="bind only a launched, verified test peer")
    mode.add_argument("--splits", action="store_true", help="admission with a target-37 multi-APK caller")
    mode.add_argument("--configuration", type=Path, help="read the pinned v179 SDK delivery directory")
    *inputs, output, session, admission, splits, configuration = vars(cli.parse_args()).values()
    if configuration:
        configuration = configuration.resolve(strict=True)
    inputs = [p.resolve(strict=True) for p in inputs]
    parent = output.parent.resolve(strict=True)
    check(parent.stat().st_uid == os.getuid() and not parent.stat().st_mode & 0o077
          and not any(parent.is_relative_to(p) for p in [*inputs, HERE.parents[2], configuration] if p)
          and output.name not in ("", ".", "..") and not output.exists() and not output.is_symlink(),
          "use fresh output under private external scratch")
    with TemporaryDirectory(dir=parent) as root:
        apks, digest = build(*inputs, Path(root), session, admission, splits, configuration)
        output.mkdir(mode=0o700)
        for apk in apks:
            copyfile(apk, output / apk.name)
        (output / "SHA256SUMS").write_text("".join(f"{digest(p)}  {p.name}\n" for p in apks))
        for item in output.iterdir():
            item.chmod(0o600)


if __name__ == "__main__":
    main()
