"""Compile the closed SDK receiver with an extra guard, then test identity in isolation."""
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
gen = run_path(str(HERE / "generate.py"))
owner, read = gen["OWNER"], gen["read"]
read(owner / "test.py", "02452051cf35bd281e0e91a8a66d0d11b64006cdbddd13fd12774430e5dc026b")
api = run_path(str(owner / "test.py"))
pinned = api["pinned"]
SUPPORT = {
    "GmsClientCompatService.java": "098d6ac72fdef56e5ed94e344c550a1b417eb77965e5c92b9a14f4967eaa7c35",
    "GmsCompatConfigParser.java": "c695e64f1cec10a96c7a355263a3b89643891a3995f700b1889e0bf41ecc7c31",
    "PinnedHolder.java": "dedabb157366f9b62646b8bea131207cc874eff6165d8653055f948fccff90bb",
    "SdkIdentity.java": "e1ba412affe1c32073049b0a04338a0e3598951394952506b835d38a0e26cb98",
    "Snapshot.java": "73950f10a8f92511eccd2becf3ccf401c657f3c2b3104db58e1081c88330d45e",
    "wire/IClientOfGmsCore2Gca.java": "73199862a7f73340d622265ab9c9101a6a13300766ec4e34076d38416450bb9e",
    "wire/IGms2Gca.java": "4d5faf9b4536e3782c1db4e2fe00bdbb4d91f53761a0760da54e0f491d486e71",
}


def controls():
    src = read(owner / "Controls.java.in",
               "1ca7d5c111f5dba12d7bf4830a00f4448ece315716bf041e42bbb1e06b9186b1")
    # Reuse the actual signer fixtures and all installed (not locally loaded) PM failures.
    prefix = src[:src.index("    private void reject(")].replace(
        "com.android.internal.gmscompat.review;", "app.grapheneos.gmscompat;\nimport android.os.Binder;")
    tail = src[src.index("        reject(x -> x.pm.absent"):]
    tail = gen["once"](tail, "for (boolean loaded : new boolean[]{true, false}) {", "{")
    tail = gen["once"](tail, "loaded ? x.loaded : x.pm.p.applicationInfo", "x.pm.p.applicationInfo")
    return prefix + (HERE / "Controls.java.in").read_text() + tail.replace("caller snapshot", "caller peer")


def main(lab, stock, system, receiver, scratch):
    if scratch.stat().st_uid != os.getuid() or scratch.stat().st_mode & 0o077:
        raise ValueError("expected private scratch")
    pre = lab / "frozen/prebuilts"
    sdk = pinned(pre / "sdk/36/public/android.jar",
                 "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    signer = pinned(pre / "sdk/tools/linux/lib/apksigner.jar",
                    "9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9")
    pinned(system / "lib/modules", "2ada6a6722c34e8061085d402088b907809575dafa36c73ef2e08ca29e37399a")
    pinned(system / "lib/jrt-fs.jar", "a4be90296718af401080e1a2d83d786b144e170d8d8428be70d3ebf0bbe3c7e3")
    plan = run_path(str(pinned(owner.parent / "sdk-split-plan/test.py",
        "f8a8fc6c9798b47405edace7948b8a913d527a7d25877b67516b370abbbbe459")))
    base = lab / "frozen/frameworks/base"
    engine = (base / "services/core/java/com/android/server/pm/ComputerEngine.java").read_text()
    binder = (base / "core/java/android/os/Binder.java").read_text()
    plan["require"]('return sus.name + ":" + sus.mAppId;' in engine.split(
        "public String getNameForUid(int uid) {")[1].split("return ps.getPackageName();")[0],
        "review shared identity handling")
    plan["require"]("!isDirectlyHandlingTransaction() && !hasExplicitIdentity()" in binder.split(
        "public static final int getCallingUidOrThrow() {")[1].split("return getCallingUid();")[0],
        "review Binder identity handling")
    package = receiver / "app/grapheneos/gmscompat"
    sources = [pinned(package / file, digest) for file, digest in SUPPORT.items()]
    sources.append(pinned(gen["SDK"] / "Request.java",
                   "fb46e8070cf4ef864ae81506f8ce1c7ae8df3481eb6522264ed66f94db29e122"))
    with TemporaryDirectory(dir=scratch) as tmp:
        td = Path(tmp)
        java = pre / "jdk/jdk21/linux-x86"
        os.environ.clear()
        os.environ.update(PATH=f"{java}/bin:/usr/bin:/bin", HOME=tmp, JAVA_HOME=str(java),
                          TMPDIR=tmp, LANG="C.UTF-8",
                          JAVA_TOOL_OPTIONS=f"-XX:-UsePerfData -XX:ActiveProcessorCount=2 -Djava.io.tmpdir={tmp}")
        for key, method in [("CallerPeer", "source"), ("GmsCompatService", "guarded")]:
            file = td / (key + ".java")
            file.write_text(gen[method]())
            sources.append(file)
        javac = ["javac", "-J-Xmx192m", "-proc:none", "-sourcepath", "", "-implicit:none", "-d", td]
        subprocess.run([*javac, "-source", "17", "-target", "17", "-XDstringConcat=inline",
                        "--system", system, "-cp", sdk, *sources], check=True, cwd=td)
        inputs = list(api["candidates"](lab, plan, stock / "host/linux-x86/bin"))
        target = td / "Controls.java"
        target.write_text(controls())
        cp = f"{tmp}:{signer}"
        doubles = api["doubles"](td)
        pm = td / "PackageManager.java"
        pm.write_text(gen["once"](pm.read_text(), "public String[] getPackagesForUid(int uid) {",
                                 """public Runnable lastLookup = () -> {};
    public String[] getPackagesForUid(int uid) {
        lastLookup.run();"""))
        subprocess.run([*javac, "--release", "17", "-cp", cp, *doubles, target],
                       check=True, cwd=td)
        subprocess.run(["java", "-Xmx192m", "-cp", cp, "app.grapheneos.gmscompat.Controls", *inputs],
                       check=True, cwd=td)


if __name__ == "__main__":
    main(*(Path(x).resolve(strict=True) for x in sys.argv[1:]))
