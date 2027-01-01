# SPDX-License-Identifier: Apache-2.0
"""Disposable SDK 36 typed comparison. Unsigned compile controls by default."""
from hashlib import sha256
from pathlib import Path
from runpy import run_path
import struct

HERE = Path(__file__).resolve().parent
m = run_path(str(HERE / "model.py"))
prev, cfg, require, check, change, rt, CLIENT, SERVER, HOLDER = (
    m[k] for k in ("prev", "cfg", "require", "check", "change", "RT", "CLIENT", "SERVER", "HOLDER"))
wire = prev["wire"]
RIGHT = SERVER + ".READ_TRIAL"


def manifest(client, known):
    body = prev["manifest"](client, known).replace("retiretrial", "typedtrial")
    return change(body, ("Retire trial", "Typed trial"),
                  ("</queries>", f'<package android:name="{HOLDER}"/></queries>'))


def caller(src):
    return change(src,
        ('!"RETIRE".equals(getIntent().getAction())', '''!("TYPED".equals(getIntent().getAction())
                     || "REJECT".equals(getIntent().getAction()))'''),
        ("        for (int i = 0; i < 2; i++) {", """        long received = 0;
        for (int i = 0; i < 2; i++) {"""),
        ("            check(live && word == SAMPLE);", """            check(live && word == SAMPLE && (i == 0 || received == word));
            received = word;"""),
        ("        check(link.handle.pingBinder() && !finished);", """        if (live) {
            TypedReview.read(this, Application.getProcessName(),
                    () -> !finished && link.handle.isBinderAlive(), Caps.decode(received));
            check(peer(link.target) == uid && link.handle.pingBinder() && !finished);
            Log.i(TAG, "VERIFIED");
        }
        check(link.handle.pingBinder() && !finished);"""),
        ("        probe(first, true);", """        if ("REJECT".equals(getIntent().getAction())) {
            try {
                TypedReview.read(this, Application.getProcessName(),
                        () -> !finished && first.handle.isBinderAlive(), Caps.decode(SAMPLE));
                throw new IllegalStateException();
            } catch (SecurityException expected) {
                check(!finished && first.handle.pingBinder());
                Log.i(TAG, "REJECTED");
            }
            probe(first, false);
            check(status(monitor) == base);
            first.release();
            await(monitor, base + 1);
            hold.release();
            await(monitor, base + 1 + (1 << 16));
            monitor.release();
            Log.i(TAG, "BOTH_DENIED");
            return;
        }
        probe(first, true);"""))


def receiver(src):
    return change(src, ("return 0x696e7fd320000021L;", """long word = 0x696e7fd320000021L;
        try {
            TypedReview.read(context, Application.getProcessName(),
                    () -> SdkIdentity.requireRole(context, null) != null, Caps.decode(word));
        } catch (SecurityException denied) {
            Log.i("TYPED_PEER", "REJECTED");
            throw new SecurityException();
        }
        Log.i("TYPED_PEER", "VERIFIED");
        return word;"""))


def sources(tmp, client, pins, joined, delivery, pairs):
    require(rt / "Run.java", "c082c20103503110572020210953c699cc6d77b8de07589280a16f993cf1ee1e")
    require(rt / "Status.java", "624551a449ab447778de0f27b4f8fd6a701d510f3e920605451f26dbf4b1f62d")
    files = prev["sources"](tmp, client, pins)
    for path in files:
        body = path.read_text().replace("retiretrial", "typedtrial").replace("RETIRE_", "TYPED_")
        if path.name == "Run.java":
            body = caller(body)
        if path.name == "Status.java":
            body = receiver(body)
        path.write_text(body)
    out = files[0].parent
    for name, body in m["model"](joined, delivery, CLIENT if client else SERVER, pairs).items():
        wire.write(out / name, body)
    return sorted(out.glob("*.java"))


def inspect(dex, pairs):
    # Bound the exact namespace and permission literals in Caps and the parser.
    count, start = struct.unpack_from("<II", dex, 56)
    selected = []
    for i in range(count):
        pos, = struct.unpack_from("<I", dex, start + 4 * i)
        while dex[pos] & 128:
            pos += 1
        s = dex[pos + 1:dex.index(b"\0", pos + 1)]
        if any(t in s for t in (b"com.google.", b"android.permission.", b"com.android.vending")):
            selected.append(s)
    check(len(selected) == 39 and sha256(b"\n".join(sorted(selected))).hexdigest() ==
          "81c16e09c7c550d4aa4bcd3b4f01f72885c8fb1ec9dd24e4acf4fbb6f6c71bb8", "namespace drift")
    check(all(t.encode() in dex for t in (HOLDER, m["REMAINDER"], cfg["CONTENT"],
          "TypedReview", "TypedHolder", "Remainder", "parseStubDef", "getVerifiedSigningInfo",
          "getPackageArchiveInfo", "REJECTED", "VERIFIED", *(x[1] for x in pairs[:2]))), "typed check absent")
    check(not any(t.encode() in dex for t in ("Lcom/android/internal/", "Landroid/app/compat/gms/",
          "app.grapheneos.gmscompat.config", "retiretrial", "requestPermissions", "setComponentEnabledSetting",
          "getContentResolver", "getSharedPreferences", "android.permission.INTERNET", "GmsHooks",
          "stubOutMethod", "sendBroadcast", "grantRuntimePermission")), "typed trial action")


def fixtures(delivery, tmp, invoke, aapt, align, sdk, sig, trial, keys):
    # This module was loaded into a fresh private namespace by run_path.
    fixture = cfg["fixture"]
    fixture.__globals__["HOLDER"] = HOLDER
    return fixture(delivery, tmp, invoke, aapt, align, sdk, sig, trial["digest"],
                   [keys[k][1] for k in ("receiver", "client", "ancestor")])


def main():
    # Keep the complete pinned trial's tool checks, signers, manifest mutations,
    # archive inventory and output hygiene. No unverified source is executed.
    builder = require(rt / "build.py", "9e938bcf544c7dd7462d8858a8bf92d1567b5bab523dbe49bd5a0954903efba2").read_text()
    code = builder[builder.index("def build("):builder.index('if __name__ ==')]
    code = change(code,
        ("frozen, stock, donor, tmp, sign", "frozen, stock, donor, joined, delivery, tmp, sign"),
        ('"stock", "donor", "output"', '"stock", "donor", "joined", "delivery", "output"'),
        ('    known = digests["client"].upper()', '''        files, pairs = fixtures(delivery, tmp, invoke, aapt, align, sdk, sig, trial, keys)
        yield from files
    else:
        pairs = [("4a6d49e99c7b72b4d780780da40aec87a992fcba810b1aa30cb1ab64b61e5ee4", "0" * 64),
                 ("6ebb65c5daa95641f7a774ea35d26ff251575cb32e34a8a5d655b2742b57321f", "1" * 64),
                 ("= 24755;", "= 1;")]
    known = digests["client"].upper()'''),
        ("sources(tmp, client, signers)", "sources(tmp, client, signers, joined, delivery, pairs)"),
        ('"com.google.", "com.android.vending", "replytrial"', '"replytrial"'),
        ('"android.permission.",', '"android.permission.INTERNET",'),
        ('        markers =', '        inspect(dex, pairs)\n        markers ='),
        ('        controls = [', '        controls = [(HOLDER, HOLDER + ".other"),'),
        ("b3a40b4b31151eda22ca7129f1fe8ee7db6a43fc55dc49a3428ed4e646769352", "472bf476d5220aaa1f0cb1168275c8e543b3006df309fa0fff45c7cef057d176"),
        ("bdc01d244e15bef42109affc46e3d905e65b737bb1e0c8dcc9b40a4ac97905b0", "aa54445ab5f7f7de2f4a62b6bdc38fbb42e8bc0cad02f9c38f075e87d3d0f64c"),
        ("disposable signed pair", "disposable signed pair and three code-free controls"))
    env = dict(prev, **globals())
    exec(compile(code, "pinned-retirement-builder", "exec"), env)
    env["main"]()


if __name__ == "__main__":
    main()
