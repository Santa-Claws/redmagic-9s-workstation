"""Pin a minimal code-free synthetic holder and read v179 twice across a real Binder."""
from hashlib import sha256
from pathlib import Path
import re
import struct
from runpy import run_path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
CLIENT = "org.redmagicworkstation.replytrial.client"
SERVER = "org.redmagicworkstation.replytrial.receiver"
HOLDER = CLIENT + ".holder"
PREFIX = "org.redmagicworkstation.holderparser"
CONTENT = "696e2af0cfd9ecdbd38266e4e06d182014b1b33b51f1197c8737a9cd1278d2fd"
PINS = {
    "Caps.java": "9bea3eb53b9803b41334606109a30c74d44cd3f7eb132c465f249ddc11fabc46",
    "PinnedHolder.java": "272b85aeefe514d61141b78f981227a8a190526525ee14ae7314697d1ba9783c",
    "Snapshot.java": "c2f5291eb58ae6cd0a766c1e6341b2186d338b01df4d1d2c4fbc614abc1eed4f",
    "GmsCompatConfigParser.java": "fbd5d586bec67cbbbec9c69f9cfdc71bb2a6d29f2dabbf506f764b6391909821",
    "StartupFlags.java": "64911712fb63004ff9fee5ef4ac4b87ae850ee299fb6afa0fabe5f21fa8f399e",
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def trusted(file, expected):
    check(file.is_file() and not file.is_symlink() and file.stat().st_size < 128 * 1024, file.name)
    data = file.read_bytes()
    check(sha256(data).hexdigest() == expected, "unexpected pinned input " + file.name)
    return data


def fixture(directory, tmp, invoke, aapt, align, sdk, sig, digest, existing):
    payload = trusted(directory / "179", CONTENT)
    source = ROOT / "sdk-delivery-trial/build.py"
    trusted(source, "cae5ff5844f72dffe9a1e95f3deb5169219384635173948186a6a9ce64fec5c4")
    disposable = run_path(str(source))["disposable"]
    key, cert = disposable(tmp, "fixture")
    other, other_cert = disposable(tmp, "wrong")
    fingerprints = [digest(p) for p in (cert, other_cert, *existing)]
    check(len(set(fingerprints)) == len(fingerprints), "fixture signer separation")
    xml = tmp / "AndroidManifest.xml"
    xml.write_text(f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android"
        package="{HOLDER}" android:versionCode="179" android:versionName="179">
        <uses-sdk android:minSdkVersion="32" android:targetSdkVersion="37"/>
        <application android:hasCode="false" android:allowBackup="false" android:label="Read trial data"/>
    </manifest>""")
    blank = tmp / "code-free"
    invoke(aapt, "link", "-I", sdk, "--manifest", xml, "-o", blank)

    def signed(label, k, c, data):
        unsigned, aligned, final = [tmp / (label + suffix) for suffix in (".raw", ".aligned", ".apk")]
        unsigned.write_bytes(blank.read_bytes())
        with ZipFile(unsigned, "a") as z:
            z.writestr(ZipInfo("gmscompat_config"), data)
        invoke(align, "4", unsigned, aligned)
        invoke(*sig, "sign", "--key", k, "--cert", c, "--v1-signing-enabled", "false",
               "--v2-signing-enabled", "true", "--v3-signing-enabled", "false", "--v4-signing-enabled",
               "false", "--out", final, aligned)
        report = invoke(*sig, "verify", "--verbose", "--print-certs", final)
        check(re.findall(r"Signer #\d+ certificate SHA-256 digest: (\w+)", report) == [digest(c)]
              and "Verified using v2 scheme (APK Signature Scheme v2): true" in report, "code-free cert")
        invoke(align, "-c", "4", final)
        tree = invoke(aapt, "dump", "xmltree", "--file", "AndroidManifest.xml", final)
        check(re.findall(r"E: ([\w-]+)", tree) == ["manifest", "uses-sdk", "application"]
              and HOLDER in tree and "permission" not in tree and "sharedUser" not in tree
              and 'hasCode(0x0101000c)=false' in tree and "allowBackup(0x01010280)=false" in tree,
              "code-free surface")
        with ZipFile(final) as z:
            check(sorted(z.namelist()) == ["AndroidManifest.xml", "gmscompat_config", "resources.arsc"]
                  and z.read("gmscompat_config") == data, "fixture inventory")
        return final

    good = signed("holder", key, cert, payload)
    changed = signed("changed", key, cert, bytes([payload[0] ^ 1]) + payload[1:])
    foreign = signed("foreign", other, other_cert, payload)
    files = [good, changed, foreign]
    check(len({p.stat().st_size for p in files}) == 1 and len({digest(p) for p in files}) == 3,
          "fixture lengths or APK identities")
    pairs = [("4a6d49e99c7b72b4d780780da40aec87a992fcba810b1aa30cb1ab64b61e5ee4", digest(good)),
             ("6ebb65c5daa95641f7a774ea35d26ff251575cb32e34a8a5d655b2742b57321f", digest(cert)),
             ("= 24755;", f"= {good.stat().st_size};")]
    return files, pairs


def extend(src, own, directory, holder, change):
    def source(name):
        base = ROOT / "services-config-client" if name == "StartupFlags.java" else directory
        return trusted(base / name, PINS[name]).decode()

    def patch(name, *pairs):
        file = src / name
        file.write_text(change(file.read_text(), *pairs))

    if own == SERVER:
        for name in ["GmsCompatConfigParser.java", "PinnedHolder.java", "Snapshot.java"]:
            edits = [(PREFIX, SERVER)]
            if name == "PinnedHolder.java":
                edits.extend([("app.grapheneos.gmscompat.config", HOLDER),
                              ("names.size() <= 13", "names.size() <= 3"),
                              ("names.size() == 13", "names.size() == 3"), *holder])
            (src / name).write_text(change(source(name), *edits))
        patch("Start.java",
              ("    private static final long SAMPLE = 0x696e7fd320000021L;", ""),
              ('                return SAMPLE;\n            }\n\n            @Override public long getConfig',
               '''                long checked = Snapshot.read(Start.this);
                Log.i("REPLY_PEER", mode + "_AUTH1");
                return checked;
            }

            @Override public long getConfig'''),
              ('                return SAMPLE;\n            }\n\n            @Override public boolean onTransact',
               '''                long checked = Snapshot.read(Start.this);
                Log.i("REPLY_PEER", mode + "_AUTH2");
                return checked;
            }

            @Override public boolean onTransact'''))
        return
    check(own == CLIENT, "unexpected caller")
    (src / "Caps.java").write_text(change(source("Caps.java"), (PREFIX, CLIENT)))
    (src / "StartupFlags.java").write_text(change(source("StartupFlags.java"),
        ("com.android.internal.gmscompat.review", CLIENT), ("com.google.android.gms", CLIENT)))
    patch("Run.java", ("        completed = true;", """        if (clean && result == ReviewSession.Result.MATCH) {
            try {
                StartupFlags plan = StartupFlags.preview(this, Application.getProcessName(), result, caps);
                int count = 0;
                for (var group : plan.phenotype.values()) count += group.size();
                clean = count == 33 && plan.gservices.size() == 2;
                if (clean) Log.i("REPLY_TRIAL", mode + "_PREVIEW_33_2");
            } catch (RuntimeException unavailable) {
                clean = false;
            }
        }
        completed = true;"""))


def namespace_inventory(dex, client):
    # The checked-in templates include Play flag namespaces and permission guard
    # names as comparison data. Match the exact subset in the standard D8 DEX.
    count, start = struct.unpack_from("<II", dex, 56)
    selected = []
    for i in range(count):
        offset, = struct.unpack_from("<I", dex, start + 4 * i)
        while dex[offset] & 128:
            offset += 1
        value = dex[offset + 1:dex.index(b"\0", offset + 1)]
        if any(s in value for s in (b"com.google.", b"android.permission.", b"com.android.vending")):
            selected.append(value)
    expected = ((29, "6aa40fb45b741920540bbde9b59e105244b87dc3da40861897136f4f0ba39600") if client else
                (11, "2c4e43d57c0c431bb8e511cead619ac90aa0be6cd1f6e42efbccdb1454baa166"))
    check((len(selected), sha256(b"\n".join(sorted(selected))).hexdigest()) == expected,
          "unexpected Play or Android permission strings")


def inspect(dex, client, holder):
    namespace_inventory(dex, client)
    required = ([b"StartupFlags", b"checkSelfPermission", b"_PREVIEW_33_2", b"Unknown startup projection"]
                if client else [b"PinnedHolder", b"Snapshot", b"GmsCompatConfigParser", b"_AUTH1", b"_AUTH2",
                                CONTENT.encode(), b"delete", b"getPackageArchiveInfo"])
    check(all(s in dex for s in [HOLDER.encode(), holder[0][1].encode(), holder[1][1].encode(), *required])
          and b"app.grapheneos.gmscompat.config" not in dex
          and not any(s in dex for s in (b"sendBroadcast", b"com.android.vending", b"requestPermissions",
              b"getContentResolver", b"grantRuntimePermission", b"getSharedPreferences",
              b"ACCESS_NETWORK_STATE", b"android.permission.INTERNET")), "configuration DEX")
