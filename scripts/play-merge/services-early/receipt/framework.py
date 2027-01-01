# SPDX-License-Identifier: Apache-2.0
"""Private pre-factory and post-create comparison. No source checkout writes."""
from hashlib import sha256
import os
from pathlib import Path
import re
from runpy import run_path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def load(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("review " + str(path.name))
    return run_path(str(path))


base = load(HERE.parent / "framework.py", "38ee138b7d83cf29cc7f61673d1297c146a55e8100dc393ec40dd701f40f152a")
trial = load(HERE / "test.py", "6555ff928853a631a23468f06f4049a40ebc90bd441c74c6ebfcf66cf1a20119")
check, pin, BEFORE, AFTER, FQ = [base[k] for k in ("check", "pin", "BEFORE", "AFTER", "FQ")]
replace = base["full"]["replace"]
g = base["boot"]["g"]


class Compare:
    sequence = ("EarlyLaunch.capture:", "IPackageManager.getExtraAppBindArgs:", "OwnerObservation.begin:",
                "Method getPackageInfo:", "ContextImpl.createAppContext:", "ActivityThreadHooks.onBind:",
                "LoadedApk.makeApplicationInner:", "Method installContentProviders:",
                "Instrumentation.callApplicationOnCreate:", "OwnerObservation.same:", "FirstResume.afterCreate:")

    def extra(self, src):
        return [HERE / "OwnerObservation.java"]

    def connect(self, text):
        before = f"""        final OwnerObservation launch;
        if ({FQ}.REVIEW) {{
            EarlyLaunch early = EarlyLaunch.capture(data, Process.myUid(), UserHandle.myUserId(),
                    Process.myProcessName(), !mSystemThread && mBoundApplication == data
                            && mInitialApplication == null);
            OwnerObservation first = null;
            if (early != null) {{
                try {{
                    Bundle self = getPackageManager().getExtraAppBindArgs(data.appInfo.packageName);
                    first = OwnerObservation.begin(early, self, data.appInfo,
                            Process.myUid(), Process.myProcessName());
                }} catch (RemoteException | RuntimeException unavailable) {{
                    // Keep the ordinary bind path intact.
                }}
            }}
            launch = first;
        }}
"""
        after = f"""
                if ({FQ}.REVIEW && launch != null && data.info != null
                        && launch.same(extraAppBindArgs, data, data.info.getApplicationInfo(),
                            Process.myUid(), UserHandle.myUserId(), Process.myProcessName(),
                            !mSystemThread && mBoundApplication == data && app == mInitialApplication
                                    && appContext.mPackageInfo == data.info)) {{
                    {FQ}.afterCreate(app);
                }}"""
        return replace(replace(text, BEFORE, before + BEFORE), AFTER, AFTER + after)

    def validate(self, work, frozen, out, tree, env, javac, javap, off, active):
        check("OwnerObservation" not in off and "IPackageManager.getExtraAppBindArgs:" not in off,
              "disabled code references")
        for mark in self.sequence:
            check(active.count(mark) == 1, f"unexpected launch code {mark} {active.count(mark)}")
        server(work, frozen, out, tree, env, javac, javap)


class Startup(Compare):
    sequence = ("EarlyLaunch.capture:", "IPackageManager.getExtraAppBindArgs:", "OwnerObservation.begin:",
                "PreparedLaunch.begin:", "Method getPackageInfo:", "ContextImpl.createAppContext:",
                "ActivityThreadHooks.onBind:", "PreparedLaunch.prepare:",
                "LoadedApk.makeApplicationInner:", "Method installContentProviders:",
                "Instrumentation.callApplicationOnCreate:", "PreparedLaunch.take:", "FirstResume.afterCreate:")

    def __init__(self, delivery):
        self.delivery = delivery

    def extra(self, src):
        policy = run_path(str(HERE / "policy.py"))
        return super().extra(src) + [HERE / "PreparedLaunch.java", policy["stage"](self.delivery, src)]

    def connect(self, text):
        # Keep the early observation local. Use only the existing onBind reply for
        # the second view, before making the application. No async wait on this path.
        early = super().connect(text)
        early = replace(early, "        final OwnerObservation launch;", "        final PreparedLaunch launch;")
        early = replace(early, "            launch = first;",
                        "            launch = PreparedLaunch.begin(first, Process.myProcessName());")
        early = replace(early, "            if (early != null) {",
                        '            if (early != null && "com.google.android.gms".equals(Process.myProcessName())) {')
        mark = "            app = data.info.makeApplicationInner(data.restrictedBackupMode, null);"
        early = replace(early, mark, f"""            if ({FQ}.REVIEW && launch != null && data.info != null) {{
                launch.prepare(extraAppBindArgs, data, data.info.getApplicationInfo(),
                        Process.myUid(), UserHandle.myUserId(), Process.myProcessName(),
                        !mSystemThread && mBoundApplication == data && mInitialApplication == null
                                && appContext.mPackageInfo == data.info);
            }}
{mark}""")
        return replace(early, f"""                if ({FQ}.REVIEW && launch != null && data.info != null
                        && launch.same(extraAppBindArgs, data, data.info.getApplicationInfo(),
                            Process.myUid(), UserHandle.myUserId(), Process.myProcessName(),
                            !mSystemThread && mBoundApplication == data && app == mInitialApplication
                                    && appContext.mPackageInfo == data.info)) {{
                    {FQ}.afterCreate(app);
                }}""", f"""                if ({FQ}.REVIEW && launch != null && data.info != null) {{
                    {FQ}.afterCreate(app,
                            launch.take(extraAppBindArgs, data, data.info.getApplicationInfo(),
                                    Process.myUid(), UserHandle.myUserId(), Process.myProcessName(),
                                    !mSystemThread && mBoundApplication == data && app == mInitialApplication
                                            && appContext.mPackageInfo == data.info));
                }}""")

    def validate(self, work, frozen, out, tree, env, javac, javap, off, active):
        check("PreparedLaunch" not in off and "CorePolicy" not in off, "static policy reference")
        super().validate(work, frozen, out, tree, env, javac, javap, off, active)


def server(work, frozen, out, tree, env, javac, javap):
    compare = work / "pm"
    compare.mkdir()
    ext = tree / "frameworks/base/services/core/java/com/android/server/ext"
    original = pin(ext / "PackageManagerHooks.java",
                   "71aab142039ae3aadddfd1445ed002dcd9c84ec75f40bd54cdd2eed5b5c614ce")
    anchor = "        b.putIntArray(AppBindArgs.KEY_FLAGS_ARRAY, flagsArr);"
    candidate = compare / original.name
    candidate.write_text(replace(original.read_text(), anchor, anchor + """
        if (OwnerReceipt.REVIEW) {
            OwnerReceipt.append(b, pmComputer, callingUid, packageName, appInfo);
        }"""))
    identity = work / "test/identity/OwnerSnapshot.java"
    helpers = trial["translated"](identity, compare)
    receipt = HERE / "OwnerReceipt.java"
    active = compare / receipt.name
    active.write_text(replace(receipt.read_text(), "static final boolean REVIEW = false;",
                              "static final boolean REVIEW = true;"))
    cp, system = service_inputs(work, frozen, out, tree, env)
    def compile_read(name, files):
        folder = compare / name
        folder.mkdir()
        subprocess.run([javac, "-J-Xmx768m", "-proc:none", "-sourcepath", "", "--system", system,
                        "-cp", os.pathsep.join(map(str, cp)), "-XDstringConcat=inline", "-d", folder, *files],
                       cwd=compare, env=env, check=True, stdin=subprocess.DEVNULL, timeout=90)
        data = subprocess.check_output([javap, "-p", "-c", "-classpath", folder,
                                        "com.android.server.ext.PackageManagerHooks"],
                                       cwd=compare, env=env, stdin=subprocess.DEVNULL, text=True, timeout=20)
        check('Compiled from "PackageManagerHooks.java"' in data, "missing server disassembly")
        return data
    before = compile_read("control", [original])
    off = compile_read("off", [candidate, *helpers, receipt])
    on = compile_read("branch", [candidate, *helpers, active])
    # javac retains a Class and Utf8 constant for the qualified REVIEW even
    # with no executable reference. Account for those two slots explicitly.
    def shift(m):
        old, new = m[1], str(int(m[1]) + 2)
        field = m[2]
        if len(new) > len(old):
            check("  //" in field, "unexpected field padding")
            field = field.replace("  //", " //")
        return "#" + new + field
    expected, moved = re.subn(r"#(\d+)((?:, +\d+)? +// )", shift, before)
    check(moved == 51 and expected == off and "OwnerReceipt" not in off, "default server changed")
    print("Verified", moved, "server references renumbered by two")
    body = on.split(" getExtraAppBindArgs(")[1].split("\n\n")[0]
    sequence = ["PackageManagerService.snapshotComputer:", ".getPackageStateInternal:",
                ".getApplicationInfo:", "GosPackageStatePmHooks.getFiltered:", "Bundle.putParcelable:",
                "Bundle.putIntArray:", "OwnerReceipt.append:"]
    check(all(body.count(mark) == 1 for mark in sequence) and on.count("OwnerReceipt.append:") == 1,
          "server call count")
    order = [body.index(mark) for mark in sequence]
    check(order == sorted(order), "server call order")
    print("PackageManagerHooks unchanged when disabled. Review follows ordinary filtered state.")


def service_inputs(work, frozen, out, tree, env):
    # Reconstruct the generated sources and compiler classpath using the same edited
    # input files and framework headers that were used by the application comparison.
    j = out / g["BASE"][4:]
    factory = j / "services/core/services.core.protologsrc/android_common"
    proto = pin(factory / "genrule.sbox.textproto",
                "faf23a5f947d918d12746469b4bfecd4c802b76f87b410ed9aee85bfdfa0c1ea").read_text()
    entries = re.findall(r' from: "(frameworks/[^"]+\.java)"', proto)
    check(g["source"]["g"].fingerprint_files(frozen, entries, "") ==
          "a880d15bd87561c38008e2a65afdd3de550e7fe8e3a4facd79a28d149488d69a", "AM/WM input changes")
    am = {str(k.relative_to(tree)) for k in
          (tree / g["source"]["SERVICE"] / "com/android/server/am").rglob("*.java")}
    g["transform"](frozen, j, factory, tree, entries, am, work, g["pinned"], check)
    java = pin(frozen / g["JDK"] / "java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    build = work / "server"
    build.mkdir()
    merge, cp, system, *other = g["inputs"](frozen, out)
    g["framework"](frozen, out, build, env, java, merge, cp, True)
    g["compile_module"](frozen, out, tree, build, env, java, cp, system, *other, True)
    return [build / "services.jar", *cp], system


if __name__ == "__main__":
    startup = sys.argv[1:2] == ["--startup"]
    args = sys.argv[2:] if startup else sys.argv[1:]
    if len(args) != 5:
        sys.exit("framework.py [--startup] OWNER_LAB SERVICES_SOURCE_RUN JOINED SESSION_SRC DELIVERY")
    os.umask(0o077)
    paths = [Path(v).resolve(strict=True) for v in args]
    base["main"](*paths, extension=Startup(paths[-1]) if startup else Compare())
