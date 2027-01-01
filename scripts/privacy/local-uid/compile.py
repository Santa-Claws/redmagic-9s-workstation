"""Isolated pre-jarjar compile of PermissionMonitor with the DNS candidate."""
from pathlib import Path
from hashlib import sha256
import os
import runpy
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
DNS = ROOT.parent / "local-network-fix"
if sha256((DNS/"compile.py").read_bytes()).hexdigest() != (
        "8143fd228bf91c1bd5cf31cea3fedb2fc50f7f34c64d2d80a26abe06f7585aaa"):
    raise ValueError("review changed compiler replay")
BUILD = runpy.run_path(str(DNS/"compile.py"))
UID = runpy.run_path(str(ROOT/"candidate.py"))
require = BUILD["require"]


def compile_pair(tree, out, tmp):
    jdk, jar, sources, cp = BUILD["inputs"](tree, out)
    monitor = tree / UID["MONITOR"]
    service = tree / BUILD["SOURCE"]
    require(sources.count(monitor) == 1, "monitor input")
    dns = runpy.run_path(str(DNS/"candidate.py"))["candidate"](service.read_text())
    require(sha256(dns.encode()).hexdigest() ==
            "b11ee0e8c42ae377eb72155e935b90982127b8ddce8a0488d10c3937e061469c", "DNS candidate")
    (tmp/service.name).write_text(dns)
    (tmp/monitor.name).write_text(UID["candidate"](tree))
    vm = ["-J-Xmx1536m", "-J-XX:ActiveProcessorCount=2", "-J-XX:+UseSerialGC",
          "-J-XX:-UsePerfData", "-J-Djava.io.tmpdir=" + str(tmp), "-J-Duser.home=" + str(tmp)]

    def invoke(tool, args):
        proc = subprocess.run([jdk/"bin"/tool, *vm, *args], cwd=tmp, stdout=subprocess.PIPE,
                              env={"HOME": str(tmp), "TMPDIR": str(tmp), "LC_ALL": "C.UTF-8"},
                              timeout=120)
        require(proc.returncode == 0, tool)
        return proc.stdout

    require(all(":" not in str(p) for p in cp), "classpath")
    dest = tmp/"classes"
    dest.mkdir()
    invoke("javac", ["-encoding", "UTF-8", "-sourcepath", "", "-g", "-XDskipDuplicateBridges=true",
                     "-XDstringConcat=inline", "-XDturbine.noMethodParameters", "-proc:none",
                     "-g:source,lines", "-Xlint:-dep-ann", "--system", out/BUILD["SYS"],
                     "-classpath", os.pathsep.join(map(str, cp)), "-source", "21", "-target", "21",
                     "-d", dest, *(tmp/p.name if p in (monitor, service) else p for p in sources)])
    classes = {p.relative_to(dest).as_posix(): p for p in dest.rglob("*.class")}
    with zipfile.ZipFile(jar) as stock:
        require(classes.keys() == {p for p in stock.namelist() if p.endswith(".class")}, "inventory")
        diff = sorted(p for p in classes if classes[p].read_bytes() != stock.read(p))
    roots = (BUILD["CLASS"], "com/android/server/connectivity/PermissionMonitor")
    require(all(name+".class" in diff for name in roots) and all(
        any(p == name+".class" or p.startswith(name+"$") for name in roots) for p in diff), "delta")
    names = [p[:-6].replace("/", ".") for p in diff]
    def api(path):
        return invoke("javap", ["-protected", "-s", "-classpath", path, *names])
    signatures = api(jar)
    require(signatures.count(b"Compiled from ") == len(diff) and signatures == api(dest), "API")
    print(f"PASS {len(classes)} classes, {len(diff)} changes confined to the two source families,"
          " public/protected descriptors match stock")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: python3 -IB compile.py FROZEN_ANDROID_ROOT STOCK_OUT PRIVATE_SCRATCH")
    tree, out, scratch = (Path(p).resolve(strict=True) for p in sys.argv[1:])
    require(not any(scratch.is_relative_to(root) for root in (tree, out)), "scratch overlaps inputs")
    require(scratch.stat().st_uid == os.getuid() and scratch.stat().st_mode & 0o022 == 0, "scratch")
    with tempfile.TemporaryDirectory(dir=scratch) as work:
        require(Path(work).stat().st_mode & 0o077 == 0, "private temporary directory")
        compile_pair(tree, out, Path(work))
