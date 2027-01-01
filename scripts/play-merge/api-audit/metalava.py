"""Compare partial Metalava outputs. A matching delta does not certify a build."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import CORE, FILES, PIN, declarations, reviewed, signatures

JAR = "268f9fae1479de8713236e8782f6d783c3b16b703b587d1ea7f08e5d70d82c13"
CLIENT = "android.annotation.SystemApi(client=android.annotation.SystemApi.Client.{})"
PRIV = CLIENT.format("PRIVILEGED_APPS")
OPTIONS = {
    "system": ["--show-annotation", PRIV],
    "module-lib": ["--show-for-stub-purposes-annotation", PRIV,
                   "--show-annotation", CLIENT.format("MODULE_LIBRARIES")],
    "public": [],
}


def run(work, frozen, tool, jars, profile, variant):
    name = profile + "-" + variant
    api = work / (name + ".txt")
    removed = work / (name + "-removed.txt")
    configs = frozen / "build/soong/java/metalava"
    cmd = [
        frozen / "prebuilts/jdk/jdk21/linux-x86/bin/java", "-Xmx1100m",
        "-XX:ActiveProcessorCount=2", "-XX:TieredStopAtLevel=1", "-XX:-UsePerfData",
        "--add-opens=java.base/java.util=ALL-UNNAMED",
        f"-Djava.io.tmpdir={work}", f"-Duser.home={work}", "-jar", tool,
        "--java-source", "1.8", *sorted((work / variant).rglob("*.java")),
        "--classpath", ":".join(map(str, jars)), "--quiet", "--hide", "UnresolvedImport",
        "--api-class-resolution", "api", "--format-defaults",
        "overloaded-method-order=source,add-additional-overrides=yes",
        "--config-file", configs / "main-config.xml",
        "--config-file", configs / "source-model-selection-config.xml",
        "--api-surface", profile, "--hide-annotation", "android.annotation.Hide",
        "--api", api, "--removed-api", removed,
        "--hide", "HiddenTypedefConstant", "--hide", "SuperfluousPrefix",
        "--hide", "CallbackInterface", "--hide", "HiddenSuperclass",
        "--manifest", frozen / (CORE + "res/AndroidManifest.xml"),
        *OPTIONS[profile], "--use-same-format-as", frozen / FILES[profile][0],
    ]
    proc = subprocess.run(cmd, cwd=work, env={"HOME": str(work), "TMPDIR": str(work),
                          "LANG": "C.UTF-8", "PATH": "/usr/bin:/bin"},
                          text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=180)
    log = re.sub(r"\x1b\[[\d;]*m", "", proc.stdout)
    issues = Counter(re.sub(r"\.java:\d+:", ".java:", line.removeprefix(variant + "/"))
                     for line in log.splitlines() if line.strip())
    errors = log.count("error:")
    print(f"{name} exit {proc.returncode}, {errors} errors, {log.count('warning:')} warnings",
          flush=True)
    if (proc.returncode != (255 if errors else 0) or not api.is_file() or not removed.is_file()
            or not api.stat().st_size or not removed.stat().st_size):
        raise ValueError(f"api={api.is_file()} removed={removed.is_file()} {log[:250]}")
    return declarations(api.read_bytes()), removed.read_bytes(), issues


def main(frozen, stage, scratch, out):
    files = reviewed.generate(frozen, stage, scratch)
    if reviewed.digest(files) != PIN:
        raise ValueError("preview revision changed")
    signatures(frozen, files)
    print("Javadoc-corrected overlay", reviewed.digest(files), flush=True)
    tool = out / "host/linux-x86/framework/metalava.jar"
    if sha256(tool.read_bytes()).hexdigest() != JAR:
        raise ValueError("unexpected local Metalava jar")
    base = out / "soong/.intermediates"
    jars = [
        base / "frameworks/base/framework-minus-apex/android_common/combined/framework.jar",
        base / "frameworks/base/framework/android_common/turbine-combined/framework.jar",
        base / "external/conscrypt/conscrypt/android_common_apex31/combined/conscrypt.jar",
        frozen / ("prebuilts/sdk/current/androidx/m2repository/androidx/annotation/"
                  "annotation-jvm/1.11.0-alpha01/annotation-jvm-1.11.0-alpha01.jar"),
        frozen / "prebuilts/sdk/current/public/core-for-system-modules.jar",
    ]
    for jar in jars:
        if not jar.is_file():
            raise FileNotFoundError(jar)
    with TemporaryDirectory(dir=scratch) as temp:
        work = Path(temp)
        new = {k: v for k, v in files.items()
               if k.startswith(CORE + "java/android/") and k.endswith(".java")}
        old = {k: (frozen / k).read_bytes() for k in new if (frozen / k).is_file()}
        reviewed.write_new(old, work / "before")
        reviewed.write_new(new, work / "after")
        for profile in OPTIONS:
            path = FILES[profile][0]
            a = declarations((frozen / path).read_bytes())
            b = declarations(files[path])
            c, removed, issues = run(work, frozen, tool, jars, profile, "before")
            d, now_removed, now_issues = run(work, frozen, tool, jars, profile, "after")
            if removed != now_removed or issues != now_issues:
                raise ValueError(f"{profile} removed API or diagnostics changed "
                                 f"{(now_issues - issues).most_common(4)}")
            for expected, actual in ((b - a, d - c), (a - b, c - d)):
                if expected != actual:
                    raise ValueError(f"{profile} delta mismatch {sorted(expected ^ actual)[:8]}")
            print(f"{profile} +{len(d-c)} -{len(c-d)} declarations, unchanged diagnostics "
                  "and removed API", flush=True)
    print("Differential comparison only. Standalone errors remain. Run platform checkapi.")


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("Usage: metalava.py FROZEN STAGE/review PRIVATE_SCRATCH LINEAGE_OUT")
    main(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))
