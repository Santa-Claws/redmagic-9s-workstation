"""Read-only C2DM source and APK contract. An audit pass never authorizes activation."""
import argparse
from collections import Counter
from hashlib import file_digest, sha256
from pathlib import Path
import re
import runpy
import subprocess
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

apk = runpy.run_path(str(Path(__file__).with_name("play-apks.py")))
idx = apk["index"]
require = idx["require"]
CORE, STORE = idx["PACKAGES"]
MAIN, CURRENT = apk["MAIN"], apk["CORE"]
SEND = "com.google.android.c2dm.permission.SEND"
RECEIVE = "com.google.android.c2dm.permission.RECEIVE"
READ = "com.google.android.providers.gsf.permission.READ_GSERVICES"
A = "{http://schemas.android.com/apk/res/android}"
PINS = {
    "AndroidManifest.xml": "87173da2349e7eab5c2315d92538e8d9cdbb405b9738c4d9f5099d802028dfdd",
    "res/values/arrays.xml": "0a0bf7e1eca71e5cc007abc26c0d5fa2dc377b3e17b255b9bca2f81dde7258ab",
}


def companion(root):
    def read(name):
        path = root / name
        require(path.is_file() and not path.is_symlink(), "Missing companion input")
        raw = idx["read"](path, 65536)
        require(sha256(raw).hexdigest() == PINS[name], "Review changed " + name)
        return ET.fromstring(raw)

    manifest = read("AndroidManifest.xml")
    signers = read("res/values/arrays.xml")
    names = [e.text for e in signers.findall("./array[@name='gmscore_known_signers']/item")]
    require(names == [MAIN, CURRENT], "Unexpected known signers")
    expected = {
        "app.grapheneos.gmscompat.SHOW_UI": "signature|privileged",
        "app.grapheneos.gmscompat.SIGNATURE_PROTECTED_PERMISSION": "signature",
        SEND: "internal|knownSigner", RECEIVE: "normal", READ: "normal",
    }
    declared = manifest.findall("permission")
    require(len(declared) == len(expected) and
            {e.get(A+"name"): e.get(A+"protectionLevel") for e in declared} == expected,
            "Unexpected permission declaration")
    require(next(e for e in declared if e.get(A+"name") == SEND).get(A+"knownCerts")
            == "@array/gmscore_known_signers", "Unexpected SEND signer resource")
    uses = [e.get(A+"name") for e in manifest if e.tag.startswith("uses-permission")]
    require(Counter(uses) == Counter([
        "android.permission.FOREGROUND_SERVICE", "android.permission.FOREGROUND_SERVICE_SPECIAL_USE",
        "android.permission.POST_NOTIFICATIONS", "android.permission.QUERY_ALL_PACKAGES",
        "app.grapheneos.gmscompat.SIGNATURE_PROTECTED_PERMISSION",
    ]), "Unexpected companion requests")
    return set(names)


def sender_candidate(package, history, known, *, requests=True, singleton=True,
                     platform_granted=True, owner_verified=True, user_eligible=True):
    """Proposed extra rejection predicate for the pinned, single-signer case only."""
    return (platform_granted and owner_verified and user_eligible and singleton and requests
            and package == CORE and history == apk["EXPECTED"][CORE][1]
            and history[-1] == CURRENT and CURRENT in known)


def cases(known):
    core, store = (apk["EXPECTED"][p][1] for p in (CORE, STORE))
    # The knownSigner branch compares any ancestor or self on these single-signer histories.
    require(set(core) & known and set(store) & known, "Unexpected baseline signer scope")
    require(set(core) & {CURRENT} and not set(store) & {CURRENT}, "Narrow pin mismatch")
    require(sender_candidate(CORE, core, {CURRENT}), "Expected positive model case")
    for package, hist, extra in [
        (STORE, store, {}), ("fixture.other", core, {}), (CORE, store, {}),
        (CORE, core + ["unreviewed-rotation"], {}), (CORE, [], {}),
        *((CORE, core, {k: False}) for k in ("singleton", "requests", "platform_granted",
                                            "owner_verified", "user_eligible")),
    ]:
        require(not sender_candidate(package, hist, known, **extra), "Unexpected sender model pass")
    require(not sender_candidate(CORE, core, {MAIN}), "Legacy-only pin accepted")


def observations(tree):
    # Restricted to the reviewed aapt2 format and the three messaging permissions.
    tree = re.sub(r"http://schemas.android.com/apk/res/android:(\w+)\(0x[0-9a-f]+\)", r"\1", tree)
    for entry in re.split(r"\n +E: ", tree):
        if not any(p in entry for p in (SEND, RECEIVE, READ)):
            continue
        attrs = dict(re.findall(r'A: (\w+)=("[^"]*"|\w+)', entry))
        tag = entry.split()[0]
        name = attrs["name"].strip('"')
        if tag == "uses-permission":
            require("maxSdkVersion" not in attrs, "Conditional request")
            yield (tag, name)
        elif tag == "permission":
            yield (tag, name, int(attrs["protectionLevel"], 0))
        elif tag == "receiver":
            yield (tag, name, attrs["permission"].strip('"'), attrs["exported"])
        elif tag == "provider":
            yield (tag, name, attrs["readPermission"].strip('"'))
        else:
            raise ValueError("Unexpected messaging reference")


def verified_apks(directory, tools):
    source = idx["read"](directory / "build.gradle.kts", 128 * 1024)
    signed = idx["read"](directory / "metadata.1.0.sjson", 4 * 1024**2)
    require(sha256(signed).hexdigest() == idx["FIRST_SHA256"], "Unreviewed catalog")
    packages = idx["verified"](source, signed, idx["FIRST_TIME"])
    common = [("uses-permission", READ), ("uses-permission", RECEIVE)]
    expected = {
        STORE: common + [
            ("receiver", "com.google.firebase.iid.FirebaseInstanceIdReceiver", SEND, "true")],
        CORE: common + [
            ("uses-permission", SEND), ("permission", SEND, 3), ("permission", RECEIVE, 0),
            ("permission", READ, 0),
            ("receiver", "com.google.android.gms.location.copresence.GcmBroadcastReceiver",
             SEND, "false"),
            ("provider", "com.google.android.gms.gservices.provider.GservicesProvider", READ)],
    }
    for name in (CORE, STORE):
        apk["audit"](directory, tools, name, packages[name])
        version = str(apk["EXPECTED"][name][0])
        variant = packages[name]["variants"][version]
        hashes = dict(zip(variant["apks"], variant["apkHashes"], strict=True))
        paths = sorted((directory / name / version).iterdir())
        require(len(paths) == apk["EXPECTED"][name][2], "Changed split count")
        for path in paths:
            require(path.is_file() and not path.is_symlink(), "Missing APK")
            with path.open("rb") as source_apk:
                require(file_digest(source_apk, "sha256").hexdigest() == hashes[path.name],
                        "Changed APK")
            tree = apk["output"](tools / "aapt2", "dump", "xmltree", "--file",
                                 "AndroidManifest.xml", path)
            wanted = expected[name] if path.name == "base.apk" else []
            require(Counter(observations(tree)) == Counter(wanted), "Messaging manifest mismatch")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("companion", type=Path, help="Transformed GmsCompat source directory")
    p.add_argument("--catalog", type=Path)
    p.add_argument("--tools", type=Path, help="Trusted host directory with aapt2 and apksigner")
    p.add_argument("--require-active", action="store_true", help="Refuse the reviewed broad policy")
    args = p.parse_args()
    if bool(args.catalog) != bool(args.tools):
        p.error("Supply both --catalog and --tools")
    try:
        cases(companion(args.companion))
        print("Pinned source contract and synthetic policy cases passed.")
        if args.catalog:
            verified_apks(args.catalog.resolve(), args.tools.resolve())
            print("Verified Core requests SEND. Store protects its receiver and does not request SEND.")
        else:
            print("APK verification skipped.")
        print("ACTIVE BLOCKED. Both signer histories qualify. Package and UID isolation unproven.")
        if args.require_active:
            p.error("No reviewed active sender policy")
    except (ValueError, KeyError, OSError, apk["InvalidSignature"], BadZipFile,
            subprocess.SubprocessError, ET.ParseError) as exc:
        p.error(str(exc) or type(exc).__name__)


if __name__ == "__main__":
    main()
