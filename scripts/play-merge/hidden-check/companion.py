"""Scan two non-installable companion DEX samples against the stock hidden API policy."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
from struct import unpack_from
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit import FLAGS, baseline, check, digest, inventory, regular, veridex
from probe import pinned

SAMPLES = {
    "full": ("97856dfe9b27a5f86b64afbba3ffad10ad2088c3bf47a3d72b39d0d8da3f553d",
             "31f8482aef9243247b8031f5605960d1cbb1b1557e9ca0468c65b16a9590ebf4"),
    "without-endpoints": ("ef67c006c70c71666d16c75654633ca45ae9aaf68c4e3605e762ccb7b27f876b",
                          "8f29e06731772f9ad404225588ba67e9a13c2325e33cd30abdc7ffa0e332dc88"),
}
ADAPTED = {
    "full": ("4ce91ba4266990e25590f105a9dadd1d993b591cbf8d98aceced195561426d48",
             "70c3d09fe0a47045cb123ab25d69181827e3e471a4749084d2527f684e40bea3"),
    "without-unused-binding": ("50988b1bdad35b44728ca3f9498ddf462ad16f3bef41f2c673d675d7c5f21110",
                               "4c6156c5a089e66828291d48f0d94c004a5981931e74c3f3b4e89121bfc7823f"),
}
BINDING = re.compile(r"app/grapheneos/gmscompat/TempServiceBinding\.class$")
ENDPOINT = re.compile(r"app/grapheneos/gmscompat/Binder(?:Gms2Gca|ClientOfGmsCore2Gca)(?:\$|\.class)")


def absent_types(path, sdk):
    # Trusted generated single-DEX samples. Ignore non-platform namespaces.
    with ZipFile(path) as z:
        data = z.read("classes.dex")

    def u4(offset):
        return unpack_from("<I", data, offset)[0]

    def descriptor(index):
        name_index = u4(u4(68) + 4 * index)
        pos = u4(u4(60) + 4 * name_index)
        while data[pos] >= 128:
            pos += 1
        return data[pos + 1:data.index(b"\0", pos + 1)].decode("ascii").lstrip("[")

    names = {descriptor(i) for i in range(u4(64))}
    return {s for s in names if s.startswith(("Landroid/", "Lcom/android/internal/"))
            and s[1:-1] + ".class" not in sdk}


def inspect(data, public):
    groups = Counter()
    for match in re.finditer(r"^#\d+: Linking (\S+) (\S+) use\(s\):\n((?: +[^\n]+\n)+)", data, re.M):
        label, name, calls = match.groups()
        category = label.split(",")[0]
        if category == "sdk" and name not in public:
            category = "sdk-nonpublic"
        groups[category] += 1
        if category not in ("invalid", "sdk"):
            callers = {s.split("/")[-1].split("$")[0] for s in re.findall(r"(L[^;]+);->", calls)}
            print(category, name, ", ".join(sorted(callers)))
    check(sum(groups.values()) == len(re.findall(r"^#\d+:", data, re.M)), "unparsed reference")
    print(dict(groups))


def scan(frozen, out, preview, jar, work):
    revision = inventory(frozen, preview)[0]
    if revision == 6:
        class_pin = "ad6505bda77856d377b172c53fb868c8a8fa5b1940e7c871beda2aa16590c4ba"
        samples, omitted = ADAPTED, BINDING
    else:
        check(revision == 5, "expected revision 5")
        class_pin = "12fe6030810d3b1535cd15c88c913f612ae4dcdce5745931d489906985d90ef9"
        samples, omitted = SAMPLES, ENDPOINT
    boot, _ = baseline(out, frozen)
    with (out / FLAGS).open() as stream:
        public = {s.partition(",")[0] for s in stream if "public-api" in s.strip().split(",")[1:]}
    android = pinned(frozen, "prebuilts/sdk/36/public/android.jar",
                     "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    with ZipFile(android) as sdk:
        types = set(sdk.namelist())
    java = pinned(frozen, "prebuilts/jdk/jdk21/linux-x86/bin/java",
                  "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    d8 = pinned(out, "host/linux-x86/framework/d8.jar",
                "a57e21de93a986056f4f3cfa185b4e0afe82e2ee5f57ef7737d7cf3bbc299dfc")
    with ZipFile(jar) as archive:
        names = [n for n in archive.namelist() if n.endswith(".class")]
        h = sha256()
        for n in sorted(names):
            h.update(n.encode() + b"\0" + sha256(archive.read(n)).digest())
        check(h.hexdigest() == class_pin,
              "unexpected companion class content")
        for name, pins in samples.items():
            print(name)
            path = work / (name + ".jar")
            dex = work / (name + ".zip")
            with ZipFile(path, "w") as z:
                for n in names:
                    if name == "full" or not omitted.match(n):
                        z.writestr(n, archive.read(n))
            run([java, "-Xmx512m", "-XX:ActiveProcessorCount=3", "-XX:-UsePerfData",
                 "-Djava.io.tmpdir=" + str(work), "-cp", d8, "com.android.tools.r8.D8",
                 "--release", "--min-api", "36", "--output", dex, path], cwd=work, check=True,
                env={"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8", "TMPDIR": str(work)})
            inspect(veridex(frozen, out, boot, dex, *pins), public)
            missing = absent_types(dex, types)
            print(len(missing), "type IDs absent from API 36 public stubs")
            print(*sorted(missing), sep="\n")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for key in ("frozen", "stock", "preview", "relocated_jar"):
        parser.add_argument(key, type=Path)
    paths = [p.resolve(strict=True) for p in vars(parser.parse_args()).values()]
    with TemporaryDirectory(prefix="tiro-companion-") as tmp:
        scan(*paths, Path(tmp).resolve())
