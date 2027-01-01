"""Build an erased projection boundary above sdk-entry. Host tests only."""
from hashlib import sha256
import os
from pathlib import Path
import runpy
from subprocess import run
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
HOOK_PIN = "19b7ee1e67bc8b343185bdd1c0b3bdfcb251d5116e997b9b45b2ff6994d33ca3"
PINS = {
    "sdk-entry/run.py": "0a290e16e7fef08ec87ff7d255fa69e9e6cf074bc8534a8a45051e2b1e529f68",
    "sdk-entry/StartupEntry.java.in": HOOK_PIN,
    "sdk-entry/Checks.java.in": "0ef4f062c6e6218afc3a5c044991a64442fa99456cfc96194565c69ac8fcbc24",
    "sdk-entry/StartupClient.java.in": "5dcd48e546e26b0b7b92821e90000df8526f9745936789254ac29c3c76f49d33",
    "sdk-foundation/startup.py": "e75de6fb98e9fa96d1bd968e54d779fea39aa995fc7248079329d36721be2e7a",
    "sdk-foundation/dictionary.py": "7796c950ff99267cd2d4b0eb5f1c7ea18ef1095ec719799fd3e8b427f31e290a",
    "sdk-projection/test.py": "18625edb792aff6a2778f2c86f16af71a174ddb4e4e64994914475d16aacd8a8",
    "sdk-projection/Projection.java": "6d9b1f8e93ea6b155039271c2d4eb3a5e86418eb32f66774835607de099cb5c0",
    "sdk-projection/GmsCompat.java.in": "209f186a6a7e03abd33a8fca431ce825ec60755f1605767b4b24355324371b10",
    "sdk-projection/Exercise.java.in": "bdee9a399675b98d3affb555699d68e0d55a891868cd35947493c0fb25974c2c",
}


def pinned(raw, digest):
    if sha256(raw).hexdigest() != digest:
        raise ValueError("protected input drift")


def transform(source):
    pinned(source, HOOK_PIN)
    return source.decode().replace("Caps.decode(", "Projection.fromWord(")


def verify(frozen, stock, joint, root, entry):
    startup, files = entry["startup"], entry["files"]
    v = startup.dictionary
    real = root / "replay"
    real.mkdir()
    caps = v.require(root / "inputs/Caps.java", "a4b585d131d40ed7049f5c628b0908cdfeb616f3375de0e3c8a66955203db9ef")
    replay = runpy.run_path(str(BASE / "sdk-projection/test.py"))["replay"]
    replay(frozen, joint / "build", caps.read_text().split("\n", 1)[1], real)

    source = (root / "StartupEntry.java").read_bytes()
    for bad in (source.replace(b"if (false)", b"if (true)"), source.replace(b"Caps.decode", b"apply")):
        try:
            transform(bad)
        except ValueError:
            continue
        raise AssertionError("accepted a modified entry")
    layer = startup.write(root / "layer/StartupEntry.java", transform(source))
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    base = stock / "soong/.intermediates"
    system = base / "build/soong/java/core-libraries/legacy-core-platform-api-stubs-system-modules/android_common/system"
    opts = dict(cwd=root, timeout=90, check=True, env=dict(HOME=str(root), TMPDIR=str(root),
                PATH="/usr/bin:/bin", LC_ALL="C.UTF-8"))
    cc = [jdk / "javac", "-J-Xmx512m", "-J-XX:ActiveProcessorCount=2", "--system", system,
          "-proc:none", "-XDstringConcat=inline", "-source", "21", "-target", "21", "-sourcepath", ""]
    cp = os.pathsep.join(["replay/real", *(str(base / jar) for jar in entry["CP"])])
    # An optional compiler dependency, deliberately excluded from the output.
    run([*cc, "-cp", cp + ":candidate", "-d", "compile-only",
         BASE / "sdk-projection/Projection.java"], **opts)
    v.check(set(files(root / "compile-only")) == {entry["PKG"] + "Projection.class"}, "compiler helper drift")
    run([*cc, "-cp", cp + ":compile-only", "-d", "layer-classes", root / "ActivityThread.java",
         root / "StartupClient.java", layer, caps, *sorted((root / "gen").rglob("*.java"))], **opts)
    baseline = files(root / "candidate")
    v.check(len(baseline) == 58 and baseline == files(root / "layer-classes"), "startup output changed")
    print("PASS two source drift controls and all 58 sdk-entry classes byte-identical.")

    # Check that the erased branch really depends on the new compiler input.
    bad = run([*cc, "-cp", cp + ":candidate", "-d", "negative-layer", layer],
              **{**opts, "check": False}, stderr=-1)
    v.check(bad.returncode == 1 and b"cannot find symbol" in bad.stderr and b"Projection" in bad.stderr,
            "missing compiler dependency did not fail")
    witness(jdk, layer, entry, opts)


def witness(jdk, layer, entry, opts):
    # Extract the statement, replacing only its IPC input with a primitive.
    v = entry["startup"].dictionary
    statement, = [s.strip() for s in layer.read_text().splitlines() if "endpoint.connect(" in s]
    expr = v.replace(statement, "endpoint.connect(context.getPackageName(), processName, callback)", "word")
    v.check(expr == "Projection.fromWord(word);", "not a direct discard")
    src = (HERE / "Witness.java.in").read_text()
    for tag, val in (("TOKEN179", v.TOKEN), ("TOKEN170", v.EXPECTED)):
        src = v.replace(src, tag, hex(val) + "L")
    sdk = jdk.parents[3] / "sdk/36/public/android.jar"
    # Exclude the SDK replay's copies of Caps and Projection altogether.
    root = opts["cwd"]
    for rel, raw in entry["files"](root / "replay/compiled/android").items():
        dest = root / "host/android" / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
    cp = "compile-only:layer-classes:replay/shims:host:replay/real:" + str(sdk)
    good = v.replace(src, "EXPRESSION;", expr)
    bad = v.replace(src, "EXPRESSION;", "apply(" + expr[:-1] + ");")
    bad = v.replace(bad, "final class Witness {", """final class Witness {
    static void apply(GmsCompatConfig value) { throw new AssertionError(); }""")
    for label, code in (("discard", good), ("apply", bad)):
        path = entry["startup"].write(root / label / "Witness.java", code)
        run([jdk / "javac", "-J-Xmx256m", "-proc:none", "-sourcepath", "", "-cp", cp,
             "-d", label, path], **opts)
        data = run([jdk / "javap", "-p", "-c", path.parent / entry["PKG"] / "Witness.class"],
                   **opts, stdout=-1, text=True).stdout
        block = data.split("static void consume(long);")[1].split("static void reject(")[0]
        ops = [line.split()[1] for line in block.splitlines() if line.strip() and ":" in line and "Code:" not in line]
        direct = (ops == ["lload_0", "invokestatic", "pop", "return"]
                  and "Projection.fromWord:(J)Lcom/android/internal/gmscompat/GmsCompatConfig;" in block)
        v.check(direct == (label == "discard"), "consumption test failed")
        if label == "apply":
            v.check("Method apply:(Lcom/android/internal/gmscompat/GmsCompatConfig;)V" in block,
                    "missing consumer control")
    run([jdk / "java", "-Xmx256m", "-cp", "discard:" + cp, "com.android.internal.gmscompat.Witness"], **opts)
    print("PASS missing dependency rejected, direct discard verified, extra consumer rejected, 66 invalid words refused.")


def main():
    os.umask(0o077)
    if len(sys.argv) != 8:
        sys.exit("run.py FROZEN STOCK_OUT JOINT BUILD CATALOG CACHE SCRATCH")
    *inputs, scratch = [Path(p).resolve(strict=True) for p in sys.argv[1:]]
    if (not scratch.is_dir() or scratch.stat().st_uid != os.getuid() or scratch.stat().st_mode & 0o077
            or any(scratch.is_relative_to(p) for p in [*inputs, HERE.parents[2]])
            or any(os.pathsep in str(p) for p in [*inputs, scratch])):
        sys.exit("need private external scratch and paths without classpath separators")
    for name, digest in PINS.items():
        pinned((BASE / name).read_bytes(), digest)
    entry = runpy.run_path(str(BASE / "sdk-entry/run.py"))
    with TemporaryDirectory(dir=scratch) as name:
        root = Path(name)
        entry["startup"].build(*inputs, root)
        entry["compare"](*inputs[:2], root)
        verify(*inputs[:3], root, entry)


if __name__ == "__main__":
    main()
