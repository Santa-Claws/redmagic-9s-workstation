# SPDX-License-Identifier: Apache-2.0
"""Offline signed Android 16 startup lookup and real joined consumer comparison."""
from hashlib import sha256
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
import subprocess
import sys

HERE = Path(__file__).resolve().parent
TRIAL = HERE.parent / "services-typed-trial"
MODEL = TRIAL / "model.py"
if sha256(MODEL.read_bytes()).hexdigest() != "ed13da3f53fd773ff12c600662367057e41b5095b6be5adfb70c017c37f25c76":
    raise ValueError("review model changed")
model = run_path(str(MODEL))
typed = model["typed"]
prior, host, pkg, rev = (typed[k] for k in ("prior", "host", "PKG", "REVIEW"))
pin, check, edit, write = (typed[k] for k in ("pin", "check", "replace", "write"))
PACKAGE = "com.android.internal.gmscompat.review"


def adapt(folder, compact):
    read = folder / "ReviewSession.java"
    body = read.read_text()
    check(body.count("TypedReview.read(context, process, () -> current(READING) && endpoint.isBinderAlive(), caps);")
          == 1, "untyped session")
    read.write_text(edit(body, "void begin()", "void beginTyped()"))
    write(folder / "FlagLookup.java", (HERE / "FlagLookup.java").read_text())
    # Keep signed holder checks and real package names. Reuse only the additional digest check.
    review = folder / "TypedReview.java"
    trial = compact["TypedReview.java"]
    block = trial[trial.index("var model = "):trial.rindex("        require(current.getAsBoolean());")]
    check(model["REMAINDER"] in block and "compare(model, projection)" in block, "review coverage")
    review.write_text(edit(review.read_text(), "var result = compare(TypedHolder.readSnapshot(context), projection);",
                           block.rstrip()))


def sdk_compile(frozen, system, root, build, session, delivery, compact):
    src = root / "src"
    typed["inputs"](src, build, session)
    folder = src / rev
    for name, text in typed["generate"](delivery).items():
        for key in ("GmsCompatConfig", "flags.GmsFlag", "StubDef"):
            text = text.replace("import com.android.internal.gmscompat." + key + ";", "")
        write(folder / name, text)
    for name in ("GmsCompatConfig.java", "GmsFlag.java", "StubDef.java", "Remainder.java"):
        write(folder / name, compact[name])
    adapt(folder, compact)
    files = sorted(folder.glob("*.java"))
    forbidden = ("import com.android.internal.", "Log.", "sendBroadcast", "getContentResolver",
                 "System.exit(", ".applyTo", ".setComponentEnabledSetting", ".getDeclared")
    check(all(not any(s in file.read_text() for s in forbidden) for file in files), "unsafe SDK dependency")
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86"
    javac = pin(jdk / "bin/javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    sdk = pin(frozen / "prebuilts/sdk/36/public/android.jar",
              "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    pin(system / "lib/modules", "2ada6a6722c34e8061085d402088b907809575dafa36c73ef2e08ca29e37399a")
    subprocess.run([javac, "-proc:none", "-J-Xmx384m", "--system", system, "-source", "17", "-target", "17",
                    "-XDstringConcat=inline", "-cp", sdk, "-sourcepath", "", "-d", "classes", *files],
                   cwd=root, env=dict(PATH="/usr/bin:/bin", HOME=str(root), TMPDIR=str(root), LC_ALL="C.UTF-8"),
                   stdin=subprocess.DEVNULL, check=True, timeout=90)
    print("SDK 36 compilation passed", len(files), "files", flush=True)


def stage(out, root, build, session, source, delivery, compact):
    typed["stage"](out, build, session, source, delivery)
    folder = out / rev
    adapt(folder, compact)
    write(folder / "Remainder.java", edit(compact["Remainder.java"], typed["PACKAGE"],
          typed["PACKAGE"] + "\nimport com.android.internal.gmscompat.GmsCompatConfig;"))
    # Host-only synthetic generations. No Google packages are loaded.
    (folder / "OwnerCaller.java").write_text(typed["PACKAGE"] + """
final class OwnerCaller {
    static String snapshot(android.content.Context context, String process) {
        return SessionTest.owner(context);
    }
}
""")
    # Reuse the typed session's fake remote and Android signing fixture.
    suite = folder / "SessionTest.java"
    text = suite.read_text()
    body = text[:text.index("        void ready()")] + "    }\n" + (HERE / "LookupTest.java.in").read_text()
    body = edit(body, "int copies;", "int copies, ownerReads, ownerChange; boolean mismatch;")
    suite.write_text(edit(body, "out.writeLong(0x696e7fd320000021L);",
                          "out.writeLong(0x696e7fd320000021L ^ (mismatch && code == 14 ? 1L : 0L));"))

    client = root / "consumer"
    prior["stage"](client, root / "client-src", build)
    for item in client.rglob("*"):
        if not item.is_file():
            continue
        rel = item.relative_to(client)
        if rel in (rev / "SessionTest.java", pkg / "Projection.java"):
            continue
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if rel == pkg / "GmsHooks.java":
            write(dest, """package com.android.internal.gmscompat;
public class GmsHooks {
    public static GmsCompatConfig model;
    public static GmsCompatConfig config() { return java.util.Objects.requireNonNull(model); }
}
""")
        elif dest.exists() and rel != Path("android/app/compat/gms/GmsCompat.java"):
            check(dest.read_bytes() == item.read_bytes(), "consumer class mismatch")
        else:
            dest.write_bytes(item.read_bytes())


def main(frozen, system, build, session, source, delivery, cache, deps, scratch):
    hooks = pin(build / "tree/frameworks/base/core/java" / pkg / "GmsHooks.java",
                "acc569a1e40358adec513daff6c6ae098d2bc7bdb58a0dcd696fad5a47d04949")
    check("if (inMainGmsCoreProcess) {\n            GmsFlagOverrides.init(ctx);" in hooks.read_text(), "scope")
    pin(typed["HERE"] / "InstalledTest.java.in", "bc8f73972a8d7a740d977e23cca07f34440875fda4e222fb464bcc018ff63088")
    pin(TRIAL / "Remainder.java.in", "778257a86e4d7effa3ed895366601aea5db75ce03a5e7f5fb1bd0d8ee74ddb0a")
    pin(prior["HERE"] / "StartupTest.java.in", "d690d2aeab9e3a3aeddbe47a0d6dc22dd4039a3662d56957dbbf0763bcf48c61")
    startup = pin(prior["HERE"] / "StartupFlags.java", "64911712fb63004ff9fee5ef4ac4b87ae850ee299fb6afa0fabe5f21fa8f399e")
    holder = "app.grapheneos.gmscompat.config"
    apk = pin(cache / "base.apk", "4a6d49e99c7b72b4d780780da40aec87a992fcba810b1aa30cb1ab64b61e5ee4")
    compact = model["model"](build, delivery, PACKAGE, [])
    with TemporaryDirectory(dir=host.private(scratch)) as path:
        root = Path(path)
        sdk_compile(frozen, system, root, build, session, delivery, compact)
        directory = root / holder
        directory.mkdir(mode=0o700)
        (directory / "base.apk").write_bytes(apk.read_bytes())
        (directory / "base.apk").chmod(0o600)
        write(root / "client-src/StartupFlags.java", startup.read_text())
        write(root / "client-src/Caps.java", (root / "src" / rev / "Caps.java").read_text())
        host.run(frozen, deps, scratch, lambda out: stage(out, root, build, session, source, delivery, compact),
                 PACKAGE + ".SessionTest", apk_clusters={holder: directory})


if __name__ == "__main__":
    if len(sys.argv) != 10:
        sys.exit("test.py FROZEN SDK_SYSTEM JOINED SESSION_SRC COMPANION_1011 DELIVERY CACHE OFFLINE_DEPS PRIVATE_SCRATCH")
    main(*(Path(v).resolve(strict=True) for v in sys.argv[1:]))
