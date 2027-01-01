#!/usr/bin/env python3
"""Stage the signed-manifest QPR2 donor subset outside a frozen Android tree."""
import argparse
import concurrent.futures
import hashlib
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
from urllib.request import urlopen
import xml.etree.ElementTree as ET
import zipfile

MANIFEST = "7fbe1f9633af516174aea3d876a39b5536c075ca"
LINEAGE = "9267ac4a5fd7a2480466c486f956b5c1698b147d"
AOSP = "refs/tags/android-16.0.0_r4"
RAW = "https://raw.githubusercontent.com"
CONFIG = {
    "AppCompatConfig": ("app.grapheneos.AppCompatConfig", 6,
        "e5044303e85b4cceaae00ecf8823c9c6f937a8e3a2fb632ec9fa45b2c33b4bd1"),
    "GmsCompatConfig": ("app.grapheneos.gmscompat.config", 170,
        "6ebb65c5daa95641f7a774ea35d26ff251575cb32e34a8a5d655b2742b57321f"),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify_config(tools, tree, module):
    package, version, expected = CONFIG[module]
    apk = tree / "external" / module / "prebuilt/app-release.apk"
    certs = subprocess.check_output([tools / "apksigner", "verify", "--print-certs", apk],
                                    text=True)
    require(re.findall(r"^Signer #\d+ certificate SHA-256 digest: (\w+)$", certs,
                       re.MULTILINE) == [expected], f"{module} signer mismatch")
    info = subprocess.check_output([tools / "aapt2", "dump", "badging", apk], text=True)
    require(f"package: name='{package}' versionCode='{version}'" in info,
            f"{module} identity mismatch")
    with zipfile.ZipFile(apk) as archive:
        require(not any(n.endswith((".dex", ".so")) for n in archive.namelist()),
                f"{module} contains executable code")
        if module == "GmsCompatConfig":
            source = tree / "packages/apps/GmsCompat/gmscompat_config"
            require(archive.read("gmscompat_config") == source.read_bytes(),
                    "Config payload differs from source")
    print(f"Verified {package} v{version}")


def stage(lineage, root, cache):
    manifest = ET.parse(lineage / ".repo/tiro-frozen.xml")
    require(manifest.find("remote[@name='aosp']").get("revision") == AOSP and
            manifest.find("project[@path='frameworks/base']").get("revision") == LINEAGE,
            "Unexpected Lineage revision")
    inputs = root / "inputs"
    hashes = {}
    for line in Path(__file__).with_name("inputs.sha256").read_text().splitlines():
        digest, name = line.split()
        hashes[name] = digest

    def get(name, url):
        if cache:
            data = (cache / name).read_bytes()
        else:
            with urlopen(url, timeout=30) as response:
                data = response.read(2_000_000)
        require(hashlib.sha256(data).hexdigest() == hashes[name], f"Checksum failed: {name}")
        path = inputs / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    donor = ET.parse(get("default.xml", f"{RAW}/GrapheneOS/platform_manifest/{MANIFEST}/default.xml"))
    require(donor.find("default").get("revision") == AOSP, "Unexpected donor revision")
    projects = {p.get("name"): p for p in donor.findall("project")}
    base = projects["platform_frameworks_base"].get("revision")
    fw = f"{RAW}/GrapheneOS/platform_frameworks_base/{base}"

    def fetch(name):
        if name.startswith("fw/"):
            get(name, f"{fw}/{name[3:]}")
        elif name.startswith("server/"):
            get(name, f"{fw}/services/core/java/com/android/server/pm/ext/{name[7:]}")
        elif name.startswith("in/"):
            get(name, f"{RAW}/LineageOS/android_frameworks_base/{LINEAGE}/core/java/{name[3:]}")
        elif name.endswith(".tar.gz"):
            repo = name.removesuffix(".tar.gz")
            revision = projects[repo].get("revision")
            archive = get(name, f"https://codeload.github.com/GrapheneOS/{repo}/tar.gz/{revision}")
            tree = root / "components"
            folder = tree / projects[repo].get("path")
            folder.parent.mkdir(parents=True, exist_ok=True)
            with tarfile.open(archive) as tar:
                for item in tar:
                    require((item.isfile() or item.isdir()) and
                            Path(item.name).parts[0] == f"{repo}-{revision}", item.name)
                    tar.extract(item, tree, filter="data")
            (tree / f"{repo}-{revision}").rename(folder)
        elif name != "default.xml":
            raise ValueError(name)

    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        list(pool.map(fetch, hashes))
    for module in CONFIG:
        verify_config(lineage / "out/host/linux-x86/bin", root / "components", module)
    print(f"Verified {len(hashes)} pinned inputs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lineage", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cache", type=Path, help="read only this inputs directory, offline")
    args = parser.parse_args()
    output = args.output.resolve()
    require(not output.exists() and not output.is_relative_to(args.lineage.resolve()),
            "Select a new directory outside Lineage")
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        tree = Path(tmp) / "stage"
        tree.mkdir(mode=0o700)
        stage(args.lineage, tree, args.cache)
        tree.rename(output)


if __name__ == "__main__":
    main()
