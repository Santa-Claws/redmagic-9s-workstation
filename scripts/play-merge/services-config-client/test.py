"""Offline SDK 36 preview and comparison with joined framework consumer bytecode."""
from hashlib import sha256
from pathlib import Path
from runpy import run_path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
P = HERE.parent
PKG = Path("com/android/internal/gmscompat")
REVIEW = PKG / "review"
READER = P / "services-sdk/verify_read.py"
if sha256(READER.read_bytes()).hexdigest() != "81e7d555fbebe55d782ad7c187a7af5dcd67708068070c600cfd8bfd84dd1dac":
    raise ValueError("reader changed")
reader = run_path(str(READER))
wire = reader["wire"]
pin = wire.pinned
SESSION = {
    "BoundRead.java": "d544d418e3e34d3ead81392e0c405080fa841b66429cde62a7084e988ac61a24",
    "Caps.java": "555db615c19b91df6220d9ef95db6aa7b999409bf44ac4cb3d679167d096fae3",
    "IClientOfGmsCore2Gca.java": "a0387944cd5984bf2e9b38a87160b20c4c6aa25590d02ccf9d076c8863e30601",
    "IGms2Gca.java": "26e409df6a268a6e8757465cee93579bec7fd5b5d6b2b706d5d17050ffb4e38c",
    "OwnerCaller.java": "fc9d4737b56ae4d14d32b8e2e106183cfc3afddbc21480eddf3f8936de5367a4",
}
JOINED = {
    "GmsCompatConfig$1.class": "6a530fda065b594745a8fdabc3f8133257ac63aaf1bf83881a272ac0d3373a81",
    "GmsCompatConfig$ArrayMapEntryReader.class": "438e6e9f608fb7af3c2d6ac7363c92f281ff0d60fb19d4eee0127804a1262d7e",
    "GmsCompatConfig$ArrayMapEntryWriter.class": "2e2bf170b3e3b66e4ffdbd9f24b4f38bb81c8fd6fc7d2b1ddfb0550f59f1a807",
    "GmsCompatConfig.class": "1236fc968dcbd1a9c47d0b69d4c4c35ef88307c7be33c5075e548a234a3908d5",
    "StubDef$1.class": "1f62ae15b689dee05354d2fedc6ff32953489c4c696902bdcc75f3ca5f24de7f",
    "StubDef.class": "69ad70c810b7f8a7671b366263ea1f47f3562f9480b00b87dd22ae7bd85c1972",
    "flags/GmsFlag$1.class": "0ddbc960ca2d459e5d311ecd70937139f7848bae64c98dd13e6f85d841dc6746",
    "flags/GmsFlag.class": "00b66b371bac6927a9f7feecc5f3689775316e5d6896fe7af3509c535809ef67",
    "flags/GmsFlagOverrides$1.class": "15ec21d56ec68ebca5515df13f9adfdeb6fc543e8d95887360a071314adf32a3",
    "flags/GmsFlagOverrides.class": "d059d0c3956f821dfbfba37fab98e59ce6cc9d929c73df1c474ebf79c408d7ae",
    "flags/GservicesFlags.class": "d7d77573146da5eaf6bfc19be74ce849a685e4b92119752033f00e5bd70ae96b",
    "flags/PhenotypeFlags.class": "f7a3797cc87d4fc9678207e79cf92c60b55b21b502d5c0c6558b60adf13df59f",
}


def stage(out, src, build):
    flags = {
        "GservicesFlags": "dd3bb70f6d4d6bac14a7cf712b2c6a2baacf174f075f410851bbc4e34bac0211",
        "PhenotypeFlags": "b13c277007671215ad0e425a41cb048c8a6746b737c408f0490ab7caa0d9560d",
    }
    for name, digest in flags.items():
        rel = PKG / "flags" / (name + ".java")
        source = pin(build / "tree/frameworks/base/core/java" / rel, digest).read_text()
        # Stock Android 16 lacks the joined Bundle.toStringDeep debug helper.
        start = source.index("            Log.d(")
        end = source.index("            GmsCompat.appContext().sendBroadcast(intent);", start)
        wire.check(source[start:end].count(";") == 1 and ".toStringDeep()" in source[start:end],
                   "unexpected logging")
        wire.write(out / rel, source[:start] + source[end:])
    package_id = Path("android/ext/PackageId.class")
    dest = out / "deps" / package_id
    dest.parent.mkdir(parents=True)
    dest.write_bytes(pin(build / "classes" / package_id,
        "5341d6b8b4c3f18c3842f34f56dbeee33cbd861b68588dfa8b1ce852fe7c5c77").read_bytes())
    for name, digest in JOINED.items():
        source = pin(build / "classes" / PKG / name, digest)
        if name in {"flags/" + k + ".class" for k in flags}:
            continue
        dst = out / "deps" / PKG / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(source.read_bytes())
    for file in src.glob("*.java"):
        wire.write(out / REVIEW / file.name, file.read_text())
    wire.write(out / REVIEW / "StartupTest.java", (HERE / "StartupTest.java.in").read_text())
    lifecycle = pin(P / "services-session/SessionTest.java.in",
        "669e27eaced4a01341c3c646be611f40ae8f204ba8286b5d771572e8b7ebc517").read_text()
    marker = "                result.add(status);"
    wire.check(lifecycle.count(marker) == 1, "callback drift")
    # Keep the original assertions. Intercept the result inside the real listener.
    wire.write(out / REVIEW / "SessionTest.java", lifecycle.replace(marker, """
                StartupTest.Sink sink = new StartupTest.Sink();
                sink.pkg = process;
                if (status == MATCH && CORE.equals(process)) {
                    assertEquals(2, StartupFlags.preview(sink, process, status, caps).gservices.size());
                    assertEquals(4, sink.reads);
                } else {
                    assertThrows(SecurityException.class,
                        () -> StartupFlags.preview(sink, process, status, caps));
                    assertEquals(0, sink.reads);
                }
                assertTrue(sink.events.isEmpty());
                assertNull(sink.receiver);
""" + marker))
    projection = pin(P / "sdk-projection/Projection.java",
        "6d9b1f8e93ea6b155039271c2d4eb3a5e86418eb32f66774835607de099cb5c0")
    wire.write(out / PKG / "Projection.java", projection.read_text())
    wire.write(out / PKG / "Caps.java", (src / "Caps.java").read_text().replace(
        "package com.android.internal.gmscompat.review;", "package com.android.internal.gmscompat;"))
    wire.write(out / PKG / "GmsHooks.java", """package com.android.internal.gmscompat;
public final class GmsHooks {
    public static GmsCompatConfig config() { return Holder.INSTANCE; }
    private static class Holder {
        static final GmsCompatConfig INSTANCE = Projection.fromWord(0x696e7fd320000021L);
    }
}
""")
    rel = Path("android/app/compat/gms/GmsCompat.java")
    orig = pin(build / "tree/frameworks/base/core/java" / rel,
        "deb6a9b13b86d2a845ce15344477503495eb139cba75b4bd9b0082e06a8c5e79").read_text()
    pos = orig.index("    public static boolean hasPermission(@NonNull String perm)")
    wire.write(out / rel, """package android.app.compat.gms;
import android.annotation.NonNull;
import android.content.Context;
import android.content.pm.IPackageManager;
import android.content.pm.PackageManager;
import android.os.RemoteException;
import com.android.internal.gmscompat.GmsHooks;
public final class GmsCompat {
    public static Context sink;
    public static Context appContext() { return sink; }
    public static boolean isEnabled() { return false; }
    private static class ActivityThread {
        static IPackageManager getPackageManager() { throw new AssertionError("Unexpected bypass"); }
    }
""" + orig[pos:orig.index("\n    }", pos)] + "\n    }\n}\n")


def main(frozen, work, build, session, deps, scratch):
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    pin(jdk / "java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    pin(jdk / "javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    pin(work / "sdk-java-base/system/lib/modules",
        "2ada6a6722c34e8061085d402088b907809575dafa36c73ef2e08ca29e37399a")
    host = reader["host"]
    with TemporaryDirectory(dir=host.private(scratch)) as path:
        root = Path(path)
        src = root / "src" / REVIEW
        for name, digest in SESSION.items():
            wire.write(src / name, pin(session / REVIEW / name, digest).read_text())
        session_src = pin(P / "services-session/ReviewSession.java",
            "aea9ec3a1bfc38ca07bffab6cdb2408c41b35a0c7e813b2e085dee8e78860e5f")
        wire.write(src / session_src.name, session_src.read_text())
        wire.write(src / "StartupFlags.java", (HERE / "StartupFlags.java").read_text())
        dex = reader["dex_client"](frozen, work, root, 7)
        for name in (b"sendBroadcast", b"putString", b"setComponentEnabledSetting", b"GmsHooks",
                     b"GmsFlagOverrides", b"applyOverrides", b"GmsCompatConfig"):
            wire.check(name not in dex, "unexpected client path")
        digest = sha256(dex).hexdigest()
        wire.check(digest == "8d0f9f4d8ec0bf2e824cef421e5862637d3ef3c698d430ba35a462d173c35870",
                   "client DEX drift")
        print("Review client DEX", digest, flush=True)
        host.run(frozen, deps, root, lambda out: stage(out, src, build),
                 "com.android.internal.gmscompat.review.StartupTest",
                 "com.android.internal.gmscompat.review.SessionTest")


if __name__ == "__main__":
    if len(sys.argv) != 7:
        raise SystemExit("test.py FROZEN WORK JOINED SESSION_SRC OFFLINE_DEPS PRIVATE_SCRATCH")
    main(*(Path(p).resolve() for p in sys.argv[1:]))
