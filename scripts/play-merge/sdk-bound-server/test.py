"""Offline Android 16 bind comparison using system-server's unfiltered package snapshot."""
from hashlib import file_digest, sha256
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
CLIENT = HERE.parent / "sdk-bound-state"
client = runpy.run_path(str(CLIENT / "test.py"))
verify, require = client["verify"], client["require"]
AM = "com/android/server/am/"
SERVICE = "ActivityManagerService"
MAIN = AM + SERVICE + ".class"
RECORD = AM + "ProcessRecord.class"
SHARD = "frameworks/base/services/core/services.core.unboosted/android_common/javac/services.core.unboosted.jar42"


def service_path(stock, base):
    """Parse only this javac edge, then verify the ordered file names and contents."""
    prefix = "out/soong/.intermediates/"
    edge = ("        " + prefix + SHARD + " $\n").encode()
    tag = b"    classpath = -classpath "
    with (stock / "soong/build.lineage_tiro.8.ninja").open("rb") as src:
        require(any(line == edge for line in src), "missing services javac edge")
        for _ in range(220):
            line = src.readline(65536)
            require(line.startswith(b"    ") and line.endswith(b"\n"), "unexpected build edge")
            if line.startswith(tag):
                break
        require(line.startswith(tag), "missing classpath")
    names = line[len(tag):-1].decode("ascii").split(":")
    require(len(names) == 154, "class path count")
    files = []
    fingerprint = sha256()
    for name in names:
        relative = name.removeprefix(prefix)
        require(name.startswith(prefix) and re.fullmatch(r"[-a-zA-Z0-9_./+]+\.jar", relative)
                and relative == Path(relative).as_posix() and not relative.startswith("/")
                and ".." not in Path(relative).parts, "invalid services class path")
        path = base / relative
        require(path.is_file() and path.resolve() == path, "missing services input")
        with path.open("rb") as jar:
            fingerprint.update(relative.encode() + b"\0" + file_digest(jar, "sha256").digest())
        files.append(path)
    require(fingerprint.hexdigest() == "0f9281abf5baaf0b8257d7a2efb58db269f1cfc1bb7363e6c9b3a567e08d63a6",
            "services dependencies changed")
    return os.pathsep.join(map(str, files))


def stage_service(text):
    check = "        // If this application record is still attached to a previous\n"
    entry = "                thread.bindApplication(\n"
    require(text.count(check) == text.count(entry) == 1 and text.index(check) < text.index(entry),
            "unexpected attach site")
    call = """                OwnerAttach.observe(this, app, thread, pid, callingUid, startSeq, appInfo,
                        ownerFirstAttach && normalMode && !isRestrictedBackupMode
                        && mConstants.mEnableWaitForFinishAttachApplication
                        && (backupTarget == null || backupTarget.appInfo.uid != callingUid)
                        && instr == null && instr2 == null && !isSdkInSandbox && profilerInfo == null
                        && testMode == ApplicationThreadConstants.DEBUG_OFF
                        && !enableTrackAllocation && !mBinderTransactionTrackingEnabled);
"""
    # Keep all later LineNumberTables fixed by consuming blank lines within this method.
    before, body = text.split(check)
    body, after = body.split(entry)
    count = call.count("\n") + 1
    require(body.count("\n\n") >= count, "insufficient blank lines")
    body = body.replace("\n\n", "\n", count)
    edited = (before + "        final boolean ownerFirstAttach = app.getThread() == null;\n"
              + check + body + call + entry + after)
    finish = "            final HostingRecord hostingRecord = app.getHostingRecord();\n"
    offset = edited.index("    private void finishAttachApplicationInner(")
    end = edited.index("    public final void finishAttachApplication(", offset)
    body = edited[offset:end]
    require(body.count(finish) == 1 and body.index("if (badApp)") < body.index(finish),
            "missing successful finish")
    call = """            if (mConstants.mEnableWaitForFinishAttachApplication) {
                OwnerAttach.finish(this, app, pid, uid, startSeq);
            }
"""
    body = body.replace("\n\n", "\n", call.count("\n")).replace(finish, call + finish)
    edited = edited[:offset] + body + edited[end:]
    require(edited.count("\n") == text.count("\n"), "line count drift")
    return edited


def stage_record(text):
    for site, line in (
        ("    private long mStartSeq;", '    @GuardedBy("mService") OwnerAttach mOwnerAttachCheck;'),
        ("        mThread = null;", "        mOwnerAttachCheck = null;"),
        ("        mStartSeq = startSeq;", "        mOwnerAttachCheck = null;"),
    ):
        require(text.count("\n" + site + "\n") == 1, "unexpected ProcessRecord lifecycle")
        text = text.replace("\n" + site + "\n", "\n" + site + "\n" + line + "\n")
    return text


def compile_trial(frozen, stock, root, env, template, source):
    base = stock / "soong/.intermediates"
    java = frozen / "frameworks/base/services/core/java" / AM
    original = verify(java / (SERVICE + ".java"),
                      "9e555d20e0bb3c79f4f654204f53bcc6e70604f06a8028d2eaf260164ac363a6")
    verify(java / "ApplicationThreadDeferred.java",
           "c9516f36453d505a8cd62c933e7d69e3b4803c23f1483155b944e020ab11a51a")
    record = verify(java / "ProcessRecord.java",
                    "2aca3f124746991b80d09c2e32a37a3e997d5222d8d773c50b86d9bf62d3a50d")
    ref = verify(base / SHARD, "f8a547f4dc2862eedcf2b65a9aa6579381c6c5695e48d46bdfa9000294009f2d")
    with ZipFile(ref) as z:
        control = {n: z.read(n) for n in z.namelist() if n in (MAIN, RECORD) or
                   (n.startswith(AM + SERVICE + "$") and n.endswith(".class"))}
    require(len(control) == 53 and MAIN in control and RECORD in control, "unexpected control set")
    cp = service_path(stock, base)
    # The caller verified the JDK, system modules and framework before invoking this trial.
    system = base / "build/soong/java/core-libraries/legacy-core-platform-api-stubs-system-modules/android_common/system"
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    javap = verify(jdk / "javap", "1092ec926f284417f617bf7fb1d9b5d7933d778aac5f99f5293341930e128aaf")

    def build(dest, *inputs, extra=None):
        jars = cp if extra is None else str(extra) + os.pathsep + cp
        subprocess.run([jdk / "javac", "-proc:none", "--system", system, "-sourcepath", "", "-cp",
                        jars, "-J-Xmx1200m", "-XDstringConcat=inline", "-source", "21", "-target", "21",
                        "-d", dest, *inputs], env=env, cwd=root, check=True, timeout=120)
        return {p.relative_to(dest).as_posix(): p.read_bytes() for p in dest.rglob("*.class")}

    require(build(root / "control", original, record) == control, "original differs from built ROM classes")
    # Match the exact same generation and staged source as the app-side probe.
    translated = root / source.name
    translated.write_text(source.read_text().replace("package android.app;", "package com.android.server.am;"))
    helpers = root / "helpers"
    changed = root / record.name
    changed.write_text(stage_record(record.read_text()))
    inputs = build(helpers, translated, HERE / "OwnerPackages.java", HERE / "OwnerAttach.java", changed)
    require(inputs.pop(RECORD) != control.pop(RECORD), "missing process lifecycle")
    require(set(inputs) == {AM + f"Owner{suffix}.class" for suffix in ("Packages", "Attach", "Snapshot")},
            "unexpected helper classes")
    edited = root / original.name
    edited.write_text(stage_service(original.read_text()))
    result = root / "edited"
    built = build(result, edited, extra=helpers)
    require(built.keys() == control.keys() and [n for n in built if built[n] != control[n]] == [MAIN],
            "unexpected system server scope")
    disassembly = subprocess.run([javap, "-c", "-p", result / MAIN], env=env, cwd=root, text=True,
                                 stdout=-1, check=True, timeout=50).stdout.splitlines()
    calls = [i for i, line in enumerate(disassembly) if AM + "OwnerAttach.observe:" in line]
    require(len(calls) == 1 and "invokestatic" in disassembly[calls[0]]
            and disassembly[calls[0]].endswith("Z)V")
            and any("android/app/IApplicationThread.bindApplication:" in x
                    for x in disassembly[calls[0]+1:calls[0]+120]), "invalid attach observer placement")
    ready = [i for i, line in enumerate(disassembly) if AM + "OwnerAttach.finish:" in line]
    require(len(ready) == 1 and "invokestatic" in disassembly[ready[0]]
            and any("ProcessRecord.getHostingRecord:" in x for x in disassembly[ready[0]+1:ready[0]+6]),
            "invalid successful attach placement")
    print("PASS 53 original classes, only AMS and ProcessRecord changed, bind and finish sites unique")
    runpy.run_path(str(HERE / "replay/test.py"))["run"](jdk, helpers, root, env)
    # Only two private helpers and the test-only bridge go to the offline Android 16 runtime.
    classes = root / "compiled"
    target = classes / AM
    target.mkdir(parents=True)
    for name in ("OwnerPackages.class", "OwnerSnapshot.class"):
        (target / name).write_bytes(inputs[AM + name])
    bridge = build(root / "bridge", HERE / "ServerTestBridge.java", extra=helpers)
    require(bridge.keys() == {AM + "ServerTestBridge.class"}, "unexpected bridge classes")
    (target / "ServerTestBridge.class").write_bytes(bridge[AM + "ServerTestBridge.class"])
    require(template.rstrip().endswith("\n}"), "unexpected host test")
    return template.rstrip()[:-1] + (HERE / "ServerTest.java.in").read_text() + "}\n"


if __name__ == "__main__":
    os.umask(0o077)
    args = sys.argv[1:]
    merged = args[:1] == ["--generation-1011"]
    if merged:
        args = args[1:]
    if len(args) != 6:
        sys.exit("test.py [--generation-1011] FROZEN STOCK_OUT OVERLAY_TREE CATALOG HOST_DEPS SCRATCH")
    client["trial"](*(Path(arg).resolve(strict=True) for arg in args),
                    server=compile_trial, companion=1011 if merged else 1009)
