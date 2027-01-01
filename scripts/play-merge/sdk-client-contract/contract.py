"""Version the reduced ordinary client protocol in a disposable AIDL tree."""
from hashlib import sha256
from pathlib import Path
from subprocess import run
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sdk-foundation"))
import startup as st

CLIENT = "IClientOfGmsCore2Gca"
LEGACY = "com.android.internal.gmscompat." + CLIENT
DIGESTS = {
    st.G: "11935880d96f81f4e6203e64c803a0a9965b2e399a3eb78dd49c0fd3ea746c03",
    st.LOCAL: "f8848b4c3b9ed9eb743215cc32f463b81b4be31bdde733f5e137b1aaec54c124",
}
DESCRIPTOR = LEGACY + ".ReducedV1_" + DIGESTS[st.G]


def version(raw, pkg):
    st.check(sha256(raw).hexdigest() == DIGESTS[pkg], "re-review reduced client interface")
    text = raw.decode()
    decl = "interface " + CLIENT + " {"
    if pkg == st.G:
        return st.replace(text, decl, '@Descriptor(value="' + DESCRIPTOR + '")\n' + decl)
    return st.replace(text, '"' + LEGACY + '"', '"' + DESCRIPTOR + '"')


def compare(old, new, name):
    expect = st.body(old)
    if name == CLIENT:
        expect = st.replace(expect, '"' + LEGACY + '"', '"' + DESCRIPTOR + '"')
    st.check(st.body(new) == expect, "generated protocol mismatch in " + name)


def prepare(frozen, stock, joint, root):
    base = root / "baseline"
    base.mkdir()
    st.prepare(frozen, stock, joint, base)
    for folder, pkg in (("src", st.G), ("contracts", st.LOCAL)):
        for name in st.NAMES:
            rel = Path(folder) / pkg / (name + ".aidl")
            raw = (base / rel).read_bytes()
            st.write(root / rel, version(raw, pkg) if name == CLIENT else raw.decode())
    aidl = stock / "host/linux-x86/bin/aidl"
    prep = stock / "soong/framework.aidl"
    env = dict(PATH="/usr/bin:/bin", TMPDIR=str(root), HOME=str(root), LC_ALL="C.UTF-8")
    include = ["-I" + str(frozen / st.foundation["CORE"]),
               "-I" + str(frozen / "frameworks/native/libs/permission/aidl")]
    for folder, output, pkg in (("src", "gen", st.G), ("src", "caller", st.G),
                                ("contracts", "app", st.LOCAL)):
        params = (["--transaction_names", "--min_sdk_version=current", *include]
                  if output == "gen" else ["--min_sdk_version=36"])
        run([aidl, "--lang=java", *params, "-p" + str(prep), "-I" + str(root / folder),
             "-o" + str(root / output), *(root / folder / pkg / (name + ".aidl") for name in st.NAMES)],
            cwd=root, env=env, check=True, timeout=90)
        expected = {Path(output) / pkg / (n + ".java") for n in st.NAMES}
        st.check({p.relative_to(root) for p in (root / output).rglob("*") if p.is_file()}
                 == expected, "unexpected generated files")
        for name in st.NAMES:
            rel = Path(output) / pkg / (name + ".java")
            compare((base / rel).read_text(), (root / rel).read_text(), name)
    print("Reduced client descriptor separated. Only three descriptor literals changed.")
    return root / "gen", root / "caller", root / "app"
