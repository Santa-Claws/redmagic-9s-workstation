"""Compare pinned parcelables and run generated AIDL through Android 16 host Parcel."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "android-lab")]
import runpy, types
audit = types.SimpleNamespace(**runpy.run_path(str(HERE.parent / "services-contract/audit.py")))
import host
sys.path.insert(0, str(HERE.parent / "sdk-foundation"))
import dictionary

COMMON = {
    audit.PKG + "GmsCompatConfig": "47fe64d36cb60943074cf4bf651e40e5e808330c91ab296e023f8708479bca04",
    audit.PKG + "flags/GmsFlag": "5ee53a39a40d55b2d5d77b7d6f691f2b43631e41349f43f975b9b07c4750caa0",
    audit.PKG + "StubDef": "13224fc796832ef0fcb330fb69aa375fd773202bdb1d0baceda1caad0e1aa0f5",
}
BINDER = {
    "1009": "20dd7854f4657baf23a1ccdcf30dea2bd5e8feff882a069b3fd3164e61265b58",
    "1011": "32cbaf99228748e41f0e091bd7ac295b08a56754bf590c558ebee7383b737327",
}
GEN = {
    "1009": {
        "IGms2Gca": "bb2a0ebe699a3ea97b0d952aa0e3a32edc6027f5792f055421b60e9c81ab6d4b",
        "IClientOfGmsCore2Gca": "59bb1ea5070faae0a4ef663c69c5a41db5a95e7d46932687c87bca7a763ef2ed",
        "IGca2Gms": "c42f6e3eeaee8ac61ff2dacf4779042b769fb4937f076bc9aa09c95a75cf3928",
        "fileservice/IFileProxyService": "fa4d62d0508343606d31ad6a06dfbc56a0a8c145008fa6904df259832df77131",
    },
    "1011": {
        "IGms2Gca": "020602d8d5d92b58089812d72f402f5160dba0b59cc29350d3bd69a970b7970d",
        "IClientOfGmsCore2Gca": "2976721a449d2f0d09df08b148b78c2f14cd607ccf39add030c74afa2628a5fb",
    },
}


def sources(root, fetch):
    if fetch:
        from urllib.request import build_opener, HTTPRedirectHandler

        class Direct(HTTPRedirectHandler):
            def redirect_request(self, *args):
                return None

        host.require(not any(root.iterdir()), "fetch requires empty private storage")
        opener = build_opener(Direct)
    for version, binder in BINDER.items():
        for name, digest in (COMMON | {"android/os/BinderDef": binder}).items():
            path = root / version / (Path(name).name + ".java")
            if fetch:
                rev = audit.REVISIONS[version][0]
                url = f"https://raw.githubusercontent.com/GrapheneOS/platform_frameworks_base/{rev}/core/java/{name}.java"
                with opener.open(url, timeout=15) as reply:
                    host.require(reply.status == 200 and reply.url == url, "bad source")
                    audit.put(path, reply.read(65537), digest)
            yield version, audit.pinned(path, digest)


def stage(root, gen, delivery, out):
    caps = dictionary.extract(delivery)
    (out / "Caps.java").write_text("package com.android.internal.gmscompat;\n" + caps)
    projection = audit.pinned(HERE.parent / "sdk-projection/Projection.java",
        "6d9b1f8e93ea6b155039271c2d4eb3a5e86418eb32f66774835607de099cb5c0")
    (out / "Projection.java").write_bytes(projection.read_bytes())
    for version, path in sources(root, False):
        if version == "1009":
            continue
        text = path.read_text()
        if path.name == "BinderDef.java":
            text = text.replace("import android.annotation.Hide;\n", "").replace("@Hide\n", "")
            old = (root / "1009" / path.name).read_text().replace(" *\n * @hide\n", "")
            host.require(old == text, "binder code differs")
        (out / path.name).write_text(text)
    # The host needs these symbols for compilation. No real app context is allowed.
    (out / "GmsCompat.java").write_text("""package android.app.compat.gms;
public class GmsCompat {
    public static boolean isEnabled() { return false; }
    public static android.content.Context appContext() { throw new AssertionError(); }
    public static boolean hasPermission(String p) { throw new AssertionError(); }
}""")
    (out / "GmsInfo.java").write_text("""package com.android.internal.gmscompat;
public class GmsInfo { public static final String PACKAGE_GMS_CORE = "fixture"; }""")
    (out / "SneakyThrow.java").write_text("""package libcore.util;
public class SneakyThrow { public static void sneakyThrow(Throwable t) { throw new AssertionError(t); } }""")
    for version, names in GEN.items():
        for rel, digest in names.items():
            path = gen / version / audit.PKG / (rel + ".java")
            # Drop the build-specific invocation header, never compile unchecked text.
            body = path.read_bytes().split(b"\n", 3)[3]
            host.require(sha256(body).hexdigest() == digest, "regenerate AIDL with services-contract")
            text = "/*\n" + body.decode()
            name = Path(rel).name
            if name in GEN["1011"]:
                if version == "1009":
                    text = text.replace(name, "Old" + name)
                    text = text.replace(f'"com.android.internal.gmscompat.Old{name}"',
                                        f'"com.android.internal.gmscompat.{name}"')
                    name = "Old" + name
                # Reuse generated Default method signatures to reject unrelated calls.
                methods = re.findall(r"    (@Override public [^\n]+ throws android.os.RemoteException)", text.split(
                    "  /** Local-side IPC")[0])
                host.require(len(methods) == text.count("mRemote.transact("), "missing handler")
                rejects = "".join(m + " {throw new AssertionError();}\n" for m in methods)
                (out / (name + "Base.java")).write_text("package com.android.internal.gmscompat;\n"
                    f"class {name}Base extends {name}.Stub {{\n"
                    "public android.os.IInterface queryLocalInterface(String s) {return null;}\n" + rejects + "}")
            (out / (name + ".java")).write_text(text)
    (out / "ServicesTest.java").write_bytes((HERE / "ServicesTest.java.in").read_bytes())


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser()
    cli.add_argument("cache", type=Path)
    cli.add_argument("inputs", nargs="*", type=Path, metavar="PATH")
    cli.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    cache = host.private(args.cache)
    if args.fetch and not args.inputs:
        print("Pinned sources:", len(list(sources(cache, True))))
    elif not args.fetch and len(args.inputs) == 5:
        gen, delivery, frozen, deps, scratch = [d.resolve(strict=True) for d in args.inputs]
        host.run(frozen, deps, scratch, lambda out: stage(cache, gen, delivery, out),
                 "com.android.internal.gmscompat.ServicesTest")
    else:
        cli.error("CACHE --fetch or CACHE AIDL_GEN DELIVERY FROZEN HOST_DEPS SCRATCH")
