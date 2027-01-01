"""Compile the prospective foreground gate against the redacted Android 16 framework."""
from hashlib import sha256
import os
import re
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
checkfile = HERE / "test.py"
if sha256(checkfile.read_bytes()).hexdigest() != "a71f2e82f7175b6cd638d128917fc76ebd6c7c8996a7516afd7e97aa7fc012cf":
    raise ValueError("review changed client")
client = run_path(str(checkfile))
full, pin, check = (client[k] for k in ("full", "pin", "check"))
boot = run_path(str(pin(HERE.parent / "services-boot/test.py",
                        "58c8e059e39399eb7f1ec5f0ae3670ea2ed866704f37a2474f599c85964ec6d1")))
redact = run_path(str(pin(HERE.parent / "services-privacy/stage.py",
                          "52457f75c8b5293c188bb70e97304e9adb958bd2a6bb2e09b3f9ba20db61347e")))
INSTR = "frameworks/base/core/java/android/app/Instrumentation.java"
FQ = "com.android.internal.gmscompat.review.FirstResume"
METHOD = "public void callApplicationOnCreate(Application app) {\n        app.onCreate();"
GATE = METHOD + "\n        if (" + FQ + ".REVIEW) {\n            " + FQ + ".afterCreate(app);\n        }"


def main(lab, prior, joined, session, delivery):
    frozen, out, home, _ = boot["g"]["prepare"](lab, prior)
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    javac = pin(jdk / "javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    javap = pin(jdk / "javap", "1092ec926f284417f617bf7fb1d9b5d7933d778aac5f99f5293341930e128aaf")
    with TemporaryDirectory(dir=home, prefix="foreground.") as temp:
        work = Path(temp)
        env = dict(PATH="/usr/bin:/bin", LC_ALL="C.UTF-8", HOME=temp, TMPDIR=temp)
        redact["stage"](prior / "tree", work / "redacted")
        tree = work / "redacted/tree"
        ninja, cp, options, groups = boot["inputs"](frozen, out, work)
        cp[0], _ = boot["candidate"](frozen, out, tree, work, env, ninja, groups)
        original = pin(tree / INSTR, "11f14ebeb76dfd7d37337a89eed3f29f94097fc6780dad6c560ffdf49ce90a64")
        src = work / "test"
        full["inputs"](src, joined, session)
        client["extra"](src)
        for name, content in full["generate"](delivery).items():
            client["write"](src / client["REVIEW"] / name, content)
        review = sorted(src.rglob("*.java"))
        check(len(review) == 11, "incorrect review source set")
        # Only sources, never the SDK test's deps/ classes, go into this compile.
        gate = src / client["REVIEW"] / "FirstResume.java"
        candidate = work / INSTR
        client["write"](candidate, full["replace"](original.read_text(), METHOD, GATE))

        def compile_and_read(name, inputs):
            dst = work / name
            boot["compile_shard"](javac, env, dst, inputs, cp, options)
            def read(cls):
                return subprocess.check_output([javap, "-p", "-c", "-classpath", dst / "classes", cls],
                        cwd=work, env=env, stdin=subprocess.DEVNULL, text=True, timeout=20)
            files = sorted((dst / "classes/android/app").rglob("Instrumentation*.class"))
            check(len(files) > 1, "missing Instrumentation")
            signature = "public void callApplicationOnCreate(android.app.Application);"
            bodies = {f.stem: read("android.app." + f.stem) for f in files}
            # Preserve decoded constant references and control flow, ignore pool indices.
            bodies = {k: re.sub(r"#\d+(, +\d+)? +// ", r"\1// ", v) for k, v in bodies.items()}
            method = bodies["Instrumentation"].split(signature)[1].split("\n\n")[0]
            print(name, len(files), "classes,", len(method.splitlines()) - 2, "instructions", flush=True)
            return bodies, method

        before, old = compile_and_read("control", [original])
        off, disabled = compile_and_read("off", [candidate, *review])
        check(old == disabled and "Application.onCreate:()V" in old and len(old.splitlines()) == 5,
              "default startup changed")
        check(before == off, "disabled Instrumentation bytecode differs")
        # Compile only in private scratch. Peer trust values remain empty even in this case.
        gate.write_text(full["replace"](gate.read_text(), "public static final boolean REVIEW = false;",
                                        "public static final boolean REVIEW = true;"))
        _, active = compile_and_read("branch", [candidate, *review])
        target = FQ.replace(".", "/") + ".afterCreate:(Landroid/app/Application;)V"
        check(active.count(target) == 1 and active.index("Application.onCreate:()V") < active.index(target)
              and len(active.splitlines()) == 7, "prospective startup order changed")
        print("Default dispatch preserved. Private branch compiles after app.onCreate.")


if __name__ == "__main__":
    if len(sys.argv) != 6:
        sys.exit("framework.py OWNER_LAB SERVICES_SOURCE_RUN JOINED SESSION_SRC DELIVERY")
    os.umask(0o077)
    main(*(Path(v).resolve(strict=True) for v in sys.argv[1:]))
