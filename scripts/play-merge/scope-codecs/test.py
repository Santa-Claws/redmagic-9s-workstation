#!/usr/bin/env python3
"""Compile production edits first and execute the codec and restore paths on the JVM."""
from argparse import ArgumentParser
from pathlib import Path
from runpy import run_path
from subprocess import run
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
api = run_path(str(HERE / "codecs_guard.py"))


def check_sources(tree):
    before = {path: (tree / path).read_bytes() for path in api["PINS"]}
    saved = before.copy()
    after = api["transform"](before)
    if before != saved or len(after) != len(saved):
        raise AssertionError("input mutation or unexpected output")
    for path in saved:
        if after[path] == saved[path]:
            raise AssertionError("unchanged source")
        try:
            api["transform"]({**before, path: saved[path] + b" "})
        except ValueError:
            continue
        raise AssertionError("accepted unpinned input")
    pm = after[api["PM"]]
    order = [pm.index(fragment) for fragment in (
        b"permission.filterWrite(", b"if (GosPackageStatePersistence.validated(updatedGosPs)",
        b"packageSetting.setGosPackageState(", b"pm.scheduleWritePackageRestrictions(")]
    if order != sorted(order):
        raise AssertionError("setter order")
    print("Four pinned transformations, four drift rejections and PM write order passed", flush=True)
    return after


def main():
    parser = ArgumentParser()
    for name in ("frozen", "tree", "out", "build"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    after = check_sources(args.tree)
    jdk = args.frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    base = args.out / "soong/.intermediates/frameworks/base"
    jars = [args.build / "classes", args.build / "server",
            base / "framework-minus-apex/android_common/combined/framework.jar",
            base / "framework/android_common/turbine-combined/framework.jar",
            base / "services/core/services.core.unboosted/android_common/combined/services.core.unboosted.jar"]
    cp = ":".join(str(p.resolve(strict=True)) for p in jars)
    javac = [jdk / "javac", "-J-Xmx512m", "-proc:none", "--release", "17"]
    with TemporaryDirectory(prefix="scopes-") as name:
        root = Path(name)
        files = []
        for path, data in after.items():
            target = root / Path(path).name
            target.write_bytes(data)
            files.append(target)
        xml = args.frozen / "libcore/xml/src/main/java/org/xmlpull/v1"
        files.extend(xml / (item + ".java") for item in ("XmlPullParser", "XmlPullParserException", "XmlSerializer"))
        classes = root / "classes"
        host = root / "host"
        run([*javac, "-cp", cp, "-d", classes, *files], check=True)
        run([*javac, "-cp", f"{classes}:{cp}", "-d", host,
             HERE / "Fixture.java", HERE / "GosPackageState.java"], check=True)
        run([jdk / "java", "-Xmx64m", "-cp", f"{host}:{classes}:{cp}",
             "com.android.server.pm.Fixture"], check=True)


if __name__ == "__main__":
    main()
