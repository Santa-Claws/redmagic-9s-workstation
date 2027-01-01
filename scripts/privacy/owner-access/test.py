"""Offline stage, API compile and execution of the staged handlers against fakes."""
from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

here = Path(__file__).resolve().parent
stage = runpy.run_path(str(here / "stage.py"))
root = Path(sys.argv[1]).resolve()
settings = root / "packages/apps/Settings"


def pin(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Review changed " + path.name)
    return path


def classpath(tmp):
    sdk = root / "prebuilts/sdk"
    paths = [pin(sdk / "36/system/android.jar",
                 "925a995836cdf386ef9a971c1c67b5d491a77bae9b0ae485773a898a03211e48")]
    for group, name, version, digest in [
        ("appcompat", "appcompat", "1.8.0-alpha01",
         "a1dc83cac66b68849b3d96bf7f9f2eb3a5e06380b599e58ba27b4dd33c7059a9"),
        ("navigationevent", "navigationevent-android", "1.0.0-alpha08",
         "0e7aa27312d8f2ae2a515fcbe0d671694ea17ee7f51495902165a50243df1f66"),
        ("activity", "activity", "1.12.0-alpha08",
         "7cf1248d525f0127196b6426a03c1343880a911e301ac86b263e266733a74b86"),
        ("savedstate", "savedstate-android", "1.4.0-alpha03",
         "11d7149315a89df918134b28fa153224ad0b7b437f2bf0291d8b402ad9c1e8f0"),
        ("lifecycle", "lifecycle-common-jvm", "2.10.0-alpha04",
         "ee37d7927dba6cffd167c6244fc33e483f2b6d407def89395c8a2986bc2504c5"),
    ]:
        folder = sdk / "current/androidx/m2repository/androidx" / group / name / version
        ext = "jar" if name.endswith("jvm") else "aar"
        src = pin(folder / f"{name}-{version}.{ext}", digest)
        if ext == "aar":
            with zipfile.ZipFile(src) as aar:
                src = tmp / (name + ".jar")
                src.write_bytes(aar.read("classes.jar"))
        paths.append(src)
    return ":".join(map(str, paths))


def check(tmp):
    pin(root / "frameworks/base/services/core/java/com/android/server/uri/UriGrantsManagerService.java",
        "8a19c73006dd0c2529d13d3ae7f2cbac9de60d5b42a168784c667c1b05b2d06a")
    core = root / "frameworks/base/core/java/android/app"
    pin(core / "ActivityManager.java",
        "3210de247e2b167a9299432f3e888b3cc7e18d33fc3313211b9caf19787cd4ef")
    pin(core / "UriGrantsManager.java",
        "ba54ce4d29ed8acab2f87c982e002d6eed4303e1de78d0f441e907ae34e27573")
    overlay = tmp / "overlay"
    stage["stage"](settings, overlay)
    for bad, error in [(overlay, FileExistsError), (settings / "src", ValueError)]:
        try:
            stage["stage"](settings, bad)
        except error:
            continue
        raise RuntimeError("accepted unsafe stage")
    source = (overlay / stage["SCREEN"]).read_text()
    click = source.split("    public void onClick(View v) {")[1].split("\n    }")[0]
    click = "    public void onClick(View v) {" + click + "\n    }\n"
    include = (here / "OwnerAccess.java.in").read_text()
    if source.count(include) != 1 or click.count("reviewOwnerAccess();") != 1:
        raise ValueError("missing review")
    resources = ET.parse(overlay / stage["STRINGS"]).findall("string")
    if len(resources) != 3 or any("R.string." + r.attrib["name"] not in source for r in resources):
        raise ValueError("unlinked resources")
    for name, methods in [("Host", click + include), ("Api", include)]:
        template = (here / (name + ".java.in")).read_text()
        (tmp / (name + ".java")).write_text(stage["replace"](template, "    // INSERT", methods))

    vm = ["-Xmx384m", "-XX:-UsePerfData", f"-Djava.io.tmpdir={tmp}"]
    subprocess.run(["javac", *["-J" + s for s in vm], "-proc:none", "-Xlint:-classfile",
                    "--release", "17", "-cp", classpath(tmp), "Api.java", "Host.java"],
                   cwd=tmp, check=True)
    subprocess.run(["java", *vm, "-ea", "-cp", ".", "Host"], cwd=tmp, check=True)
    print("PASS Settings stage, API 36/AppCompat method compile, synthetic confirmation lifecycle")


with tempfile.TemporaryDirectory() as folder:
    check(Path(folder))
