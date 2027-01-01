"""Private namespace entry point. Only the data file and reviewed generators are used."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from shutil import copyfile
from subprocess import run
import sys

BIN = Path("out/host/linux-x86/bin")
BASE = Path("out/soong/.intermediates/frameworks/base/api")


def aidl(pair):
    index, sources = pair
    files = Path("out/generated") / f"aidl{index}"
    files.mkdir(parents=True)
    for name in sources:
        java = files / Path(name).with_suffix(".java")
        java.parent.mkdir(parents=True, exist_ok=True)
        run([BIN / "aidl", *config["flags"], name, java], check=True)
    jar = files.with_suffix(".srcjar")
    run([BIN / "soong_zip", "-srcjar", "-write_if_changed", "-o", jar,
         "-C", files, "-D", files], check=True)
    for module in config["modules"]:
        target = BASE / module / "android_common/gen/aidl" / jar.name
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(jar, target)


def metalava(module):
    folder = BASE / module / "android_common"
    dest = folder / "everything"
    dest.mkdir()
    print("Running", module, flush=True)
    status = run([BIN / "sbox", "--sandbox-path", "out/soong/.temp",
                  "--output-dir", dest, "--manifest", folder / "metalava.sbox.textproto",
                  "--write-if-changed"]).returncode
    print(module, "exit", status, flush=True)
    return status


if __name__ == "__main__":
    if sys.argv[1:] != ["--in-namespace"] or Path.cwd() != Path("/src"):
        sys.exit("Run replay.py")
    config = json.loads(Path("/plan.json").read_text())
    Path("out/soong/.temp").mkdir()
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(aidl, enumerate(config["groups"])))
    print("Regenerated", len(config["groups"]), "Binder source archives", flush=True)
    failed = [m for m in config["modules"] if metalava(m)]
    sys.exit(bool(failed))
