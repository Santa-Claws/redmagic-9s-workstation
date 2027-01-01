"""Compare complete ActivityThread classes with the local startup comparison compiled out."""
from hashlib import sha256
import os
from pathlib import Path
import re
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
prior = ROOT / "services-first-resume/framework.py"
if sha256(prior.read_bytes()).hexdigest() != "a58f48609dbe2d5fb1cf7bef2d11a670e6cae84dc6585709607da937d8b0c9a0":
    raise ValueError("review foreground framework checks")
fg = run_path(str(prior))
full, boot, client, check, pin = (fg[k] for k in ("full", "boot", "client", "check", "pin"))
ACTIVITY = "frameworks/base/core/java/android/app/ActivityThread.java"
BEFORE = "        final boolean isSdkSandbox = data.sdkSandboxClientAppPackage != null;"
AFTER = "                mInstrumentation.callApplicationOnCreate(app);"
FQ = fg["FQ"]


def connect(text):
    replace = full["replace"]
    text = replace(text, BEFORE, f"""        final EarlyLaunch launch;
        if ({FQ}.REVIEW) {{
            launch = EarlyLaunch.capture(data, Process.myUid(), UserHandle.myUserId(),
                    Process.myProcessName(), !mSystemThread && mBoundApplication == data
                            && mInitialApplication == null);
        }}
{BEFORE}""")
    return replace(text, AFTER, AFTER + f"""
                if ({FQ}.REVIEW && launch != null && data.info != null
                        && launch.matches(data, data.info.getApplicationInfo(),
                            Process.myUid(), UserHandle.myUserId(), Process.myProcessName(),
                            !mSystemThread && mBoundApplication == data && app == mInitialApplication
                                    && appContext.mPackageInfo == data.info)) {{
                    {FQ}.afterCreate(app);
                }}""")


def inputs(src, joined, session, delivery):
    full["inputs"](src, joined, session)
    client["extra"](src)
    for name, content in full["generate"](delivery).items():
        client["write"](src / client["REVIEW"] / name, content)
    review = sorted(src.rglob("*.java"))
    check(len(review) == 11, "unexpected review classes")
    gate = pin(src / client["REVIEW"] / "FirstResume.java",
               "60ec3e76afdfc027a4bc5e126ee9af47f7a8f8fe8a9921dc060531cf5da84a6a")
    identity = pin(ROOT / "sdk-bound-state/OwnerSnapshot.java",
                   "d2797ec749f23925e74ba04a645bc152d1c885ed7df7154bd1a9ca8e8411a4e2")
    owner = pin(ROOT / "sdk-bound-state/OwnerBind.java",
                "bcddec7196ced35d677f8881fa9425c769db3949e266fe2ee71d549612e5f724")
    newer = run_path(str(pin(ROOT / "services-identity/prepare.py",
                              "7639760bce486e7eeff6980e5d18b17f9f18c16c7d76fd1bffd9b471d860bc0c")))
    specialized = newer["specialize"](identity, src / "identity" / identity.name, check)
    return gate, review + [owner, specialized, HERE / "EarlyLaunch.java"]


def main(lab, prior, joined, session, delivery, *, extension=None):
    frozen, out, home, _ = boot["g"]["prepare"](lab, prior)
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    javac = pin(jdk / "javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    javap = pin(jdk / "javap", "1092ec926f284417f617bf7fb1d9b5d7933d778aac5f99f5293341930e128aaf")
    with TemporaryDirectory(dir=home, prefix="early.") as temp:
        work = Path(temp)
        env = dict(PATH="/usr/bin:/bin", LC_ALL="C.UTF-8", HOME=temp, TMPDIR=temp)
        pin(prior / "tree" / ACTIVITY, "1ead9cf83dc6afe2a1c05be12aa3f9983b54cb094be9bbafc657fda36be90ec1")
        fg["redact"]["stage"](prior / "tree", work / "redacted")
        tree = work / "redacted/tree"
        ninja, cp, options, groups = boot["inputs"](frozen, out, work)
        cp[0], _ = boot["candidate"](frozen, out, tree, work, env, ninja, groups)
        gate, review = inputs(work / "test", joined, session, delivery)
        original = tree / ACTIVITY
        candidate = work / ACTIVITY
        patch = connect
        if extension is not None:
            patch = extension.connect
            review.extend(extension.extra(work / "test"))
        client["write"](candidate, patch(original.read_text()))

        def compile_and_read(name, sources):
            dst = work / name
            boot["compile_shard"](javac, env, dst, sources, cp, options)
            folder = dst / "classes/android/app"
            siblings = sorted(folder.glob("ActivityThread$*.class"))
            check(len(siblings) == 33, "unexpected ActivityThread sibling count")
            files = [folder / "ActivityThread.class", *siblings]
            classes = ["android.app." + f.stem for f in files]
            code = subprocess.check_output([javap, "-p", "-c", "-classpath", dst / "classes", *classes],
                    cwd=work, env=env, stdin=subprocess.DEVNULL, text=True, timeout=40)
            check(code.count('Compiled from "ActivityThread.java"') == len(files), "missing disassembly")
            norm = re.sub(r"#\d+(, +\d+)? +// ", r"\1// ", code)
            method = norm.split("private void handleBindApplication(android.app.ActivityThread$AppBindData);")
            check(len(method) == 2, "missing bind method")
            body = method[1].split("\n\n")[0]
            print(name, len(files), "classes,", len(body.splitlines()), "bind disassembly lines", flush=True)
            return norm, body

        before, old = compile_and_read("control", [original])
        off, disabled = compile_and_read("off", [candidate, *review])
        # javac reserves one local for the final, conditionally assigned comparison even
        # when the branch is constant false. Check the exact move, including all operands,
        # offsets, jump targets, handlers and the other 33 disassemblies. Avoid static state.
        moved = 0
        def shift(m):
            nonlocal moved
            at, slot = int(m[1]), int(m[3])
            if at < 509 or slot < 4:
                return m[0]
            moved += 1
            return m[1] + m[2] + str(slot + 1)
        expected = re.sub(r"(\d+)(: +(?:[ailfd](?:load|store)|iinc) +)(\d+)", shift, old)
        check(moved == 91 and before.count(old) == 1, "changed local layout")
        if expected != disabled:
            from difflib import unified_diff
            from itertools import islice
            print(*islice(unified_diff(expected.splitlines(), disabled.splitlines(), n=2), 18), sep="\n")
        check(expected == disabled and before.replace(old, expected) == off,
              "disabled ActivityThread changed beyond one local renumbering")
        print("Verified", moved, "local slot references moved by one")
        check("EarlyLaunch" not in off and "FirstResume" not in off, "disabled references")
        # Only the private comparison compiles this branch. The service pins are still empty.
        gate.write_text(full["replace"](gate.read_text(), "public static final boolean REVIEW = false;",
                                        "public static final boolean REVIEW = true;"))
        _, active = compile_and_read("branch", [candidate, *review])
        sequence = ["EarlyLaunch.capture:", "Method getPackageInfo:", "LoadedApk.makeApplicationInner:",
                    "Method installContentProviders:", "Instrumentation.callApplicationOnCreate:",
                    "EarlyLaunch.matches:", "FirstResume.afterCreate:"]
        if extension is not None:
            sequence = extension.sequence
            extension.validate(work, frozen, out, tree, env, javac, javap, off, active)
        for mark in sequence:
            check(active.count(mark) == 1, f"unexpected startup calls {mark} {active.count(mark)}")
        offsets = [active.index(mark) for mark in sequence]
        check(offsets == sorted(offsets), "startup order changed")
        check("OwnerBind.review:" not in active and "OwnerBind.observed:" not in active,
              "late package lookup in startup")
        print("Default dispatch unchanged. Private branch surrounds package loading and calls the foreground gate.")


if __name__ == "__main__":
    if len(sys.argv) != 6:
        sys.exit("framework.py OWNER_LAB SERVICES_SOURCE_RUN JOINED SESSION_SRC DELIVERY")
    os.umask(0o077)
    main(*(Path(v).resolve(strict=True) for v in sys.argv[1:]))
