"""Separate v179 startup values. Host compiler and synthetic delivery checks, no system integration."""
from argparse import ArgumentParser
import os
from pathlib import Path
import runpy
from subprocess import run
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
# Load the synthetic contract runner without taking the parser runner's module name.
foundation = runpy.run_path(str(HERE / "run.py"))
require = foundation["require"]
from policy import check, replace, projection, check_drift, EXPECTED, DIGEST

SHA = "696e2af0cfd9ecdbd38266e4e06d182014b1b33b51f1197c8737a9cd1278d2fd"
TOKEN = 0x696e7fd320000021
DESCRIPTOR = ".StartupV2_" + SHA
PKG = "org.redmagicworkstation.holderparser"


def extract(tmp):
    # Call only after sdk-delivery's metadata, signer, archive and strict-parser replay.
    text = require(tmp / "179", SHA).read_text(encoding="utf-8")
    previous = require(tmp / "170", DIGEST).read_text(encoding="utf-8")
    check(projection(previous)[0] == EXPECTED, "previous layout changed")
    check_drift(previous)
    token, rows = projection(text, version=179)
    check(token == TOKEN and token >> 47 == int(SHA[:8], 16) >> 15, "unexpected startup layout")
    check_drift(text, version=179, expected=TOKEN)
    for version, raw in ((179, previous), (170, text), (180, text)):
        try:
            projection(raw, version=version)
        except ValueError:
            continue
        raise AssertionError("cross-version projection")
    caps = require(BASE / "sdk-policy/Caps.java.in",
                   "3765cd6da221349a02a6aad45206b8f188e384b2a83650a8d0eb8c041a9caf20").read_text()
    caps = replace(replace(caps, "version = 170;", "version = 179;"), hex(EXPECTED), hex(TOKEN))
    return replace(caps, "DICTIONARY", rows)


def snapshot():
    # No arbitrary caller path, flags, visibility changes or constants from an unpinned APK.
    return """final class Snapshot {
    private Snapshot() {}

    static long read(android.content.Context owner) {
        PinnedHolder.readSnapshot(owner);
        return """ + hex(TOKEN) + """L;
    }
}
"""


def comparison():
    raw = require(BASE / "sdk-policy/Fixture.java.in",
                  "c067623d7be88e18f3a0e5e3a13dbe0b4a42c5bfeab3c74bc3692c7a626f70bd").read_text()
    methods = raw[raw.index("    static void immutable"):raw.index("    public static void main")]
    methods = methods[:methods.index("        check(ref.stubs")] + methods[methods.index("        immutable(data.flags"):]
    for old, new in (("data.version == ref.version", "data.version == 179"),
                     ("size() == 17", "size() == 21"), ("count == 27", "count == 33"),
                     ("components.size() == 5", "components.size() == 6")):
        methods = replace(methods, old, new)
    return methods + """
    static void rejectToken(long token) {
        try { Caps.decode(token); } catch (SecurityException expected) { return; }
        throw new AssertionError("unknown projection accepted");
    }
"""


def test_source():
    raw = require(BASE / "sdk-delivery/Smoke.java",
                  "a83b3e878cba940ad74f5c72b36984c7398bdf778e88f3562fedaef42109554e").read_text()
    raw = replace(raw, "final class Smoke {", "final class Candidate {\n" + comparison())
    raw = replace(raw, "PinnedHolder.readSnapshot(ctx);", "Snapshot.read(ctx);")
    raw = replace(raw, "Verified installed selection model, exact parser data, 6 parser controls, ",
                  "Verified v179 startup delivery, ")
    raw = replace(raw, "        System.out.println(\"Verified v179", "        check(rejected == 83);\n"
                  "        System.out.println(\"Verified v179")
    start, end = raw.index("        byte[] bytes"), raw.index("        // A successful read")
    return raw[:start] + """
        long token = Snapshot.read(valid);
        check(valid.pm.reads == 2 && valid.pm.archives == 1);
        check(token == """ + hex(TOKEN) + """L);
        compare(Caps.decode(token), GmsCompatConfigParser.inspect(Files.readString(Path.of("179"))));
        for (int i = 0; i < 64; i++) rejectToken(token ^ (1L << i));
        rejectToken(""" + hex(EXPECTED) + """L);
        rejectToken(0);
        clean();
""" + raw[end:]


def compare(frozen, tmp):
    caps = extract(tmp)
    (tmp / "Candidate.java").write_text(test_source())
    for name, code in (("Caps", caps), ("Snapshot", snapshot())):
        (tmp / (name + ".java")).write_text("package " + PKG + ";\n" + code)
    pre = frozen / "prebuilts"
    sdk = pre / "sdk/36/public/android.jar"
    sig = pre / "sdk/tools/linux/lib/apksigner.jar"
    j = pre / "jdk/jdk21/linux-x86/bin"
    opts = dict(cwd=tmp, check=True, timeout=60, env=dict(PATH="/usr/bin:/bin", HOME=str(tmp),
                TMPDIR=str(tmp), LC_ALL="C.UTF-8", JAVA_TOOL_OPTIONS="-Xmx384m -XX:ActiveProcessorCount=2"))
    cp = f"test:app:{sig}:{sdk}"
    run([j / "javac", "--release", "17", "-proc:none", "-sourcepath", "", "-d", "check",
         "-cp", cp, "Caps.java", "Snapshot.java", "Candidate.java"], **opts)
    # The earlier verifier deliberately ends on a symlink. Replay in a fresh directory.
    with TemporaryDirectory(dir=tmp) as repeat:
        for name in ("holder.apk", "179"):
            (Path(repeat) / name).write_bytes((tmp / name).read_bytes())
        run([j / "java", "-cp", f"{tmp}/check:{tmp}/test:{tmp}/app:{sig}:{sdk}", PKG + ".Candidate"],
            **{**opts, "cwd": repeat})
    print("PASS v179 projection, 33 flags, 3 guards, 2 strings, 6 components, default and ceilings.")
    print("All 64 bit flips, zero, v170 token and mismatched layouts refused.")
    return caps


def build(frozen, stock, host, catalog, cache, tmp):
    verifier = runpy.run_path(str(require(BASE / "sdk-delivery/check.py",
                              "a20bd23eb532f40d4a012ac847f7ae97fb277540d989c563cb6cc0488a4c44c5")))
    verifier["test"](frozen, stock, host, catalog, cache, tmp)
    return compare(frozen, tmp)


def main():
    os.umask(0o077)
    cli = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "host", "catalog", "cache", "scratch"):
        cli.add_argument(name, type=Path)
    *inputs, scratch = [p.resolve(strict=True) for p in vars(cli.parse_args()).values()]
    if (scratch.stat().st_uid != os.getuid() or scratch.stat().st_mode & 0o077
            or any(scratch.is_relative_to(p) for p in [*inputs, HERE.parents[2]])):
        cli.error("use private external scratch")
    with TemporaryDirectory(dir=scratch) as root:
        build(*inputs, Path(root))


if __name__ == "__main__":
    main()
