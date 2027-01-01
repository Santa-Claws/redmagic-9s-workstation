"""Link and check three unsigned, code-free Owner App info fixtures offline."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile

NS = 'http://schemas.android.com/apk/res/android'
ET.register_namespace("android", NS)
VISUAL = ("READ_MEDIA_IMAGES", "READ_MEDIA_VIDEO", "READ_MEDIA_VISUAL_USER_SELECTED")
CASES = {
    "both": ("READ_CONTACTS", "WRITE_CONTACTS", *VISUAL),
    "read": ("READ_CONTACTS",),
    "write": ("WRITE_CONTACTS",),
}


def require(value, detail):
    if not value:
        raise ValueError(detail)


def pinned(path, digest):
    require(hashlib.sha256(path.read_bytes()).hexdigest() == digest,
            f"Unexpected frozen input {path.name}")
    return path


def attributes(**kwargs):
    return {"{" + NS + "}" + k: v for k, v in kwargs.items()}


def manifest(package, label, names):
    root = ET.Element("manifest", attributes(versionCode="1", versionName="1"), package=package)
    ET.SubElement(root, "uses-sdk", attributes(minSdkVersion="36", targetSdkVersion="36"))
    for name in names:
        ET.SubElement(root, "uses-permission", attributes(name=name))
    ET.SubElement(root, "application", attributes(label=label, hasCode="false", allowBackup="false"))
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def check(aapt, apk, package, label, names):
    with zipfile.ZipFile(apk) as archive:
        require(sorted(archive.namelist()) == ["AndroidManifest.xml", "resources.arsc"]
                and archive.testzip() is None, "Unexpected APK contents")

    def dump(*args):
        return subprocess.check_output([aapt, "dump", *args], text=True)

    xml = dump("xmltree", apk, "--file", "AndroidManifest.xml")
    expected = ["manifest", "uses-sdk", *(["uses-permission"] * len(names)), "application"]
    require(re.findall(r"^ *E: ([^ ]+)", xml, re.M) == expected, "Unexpected components")
    require("sharedUserId" not in xml and ":hasCode(0x0101000c)=false" in xml
            and ":allowBackup(0x01010280)=false" in xml, "Unexpected app policy")
    info = dump("badging", apk)
    require(info.startswith(f"package: name='{package}' ") and
            f"application: label='{label}' " in info and
            "minSdkVersion:'36'" in info and "targetSdkVersion:'36'" in info, "Identity or SDK")
    require(re.findall(r"^uses-permission: name='([^']+)'", info, re.M) == names,
            "Unexpected requested permissions")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("android", type=Path, help="frozen LineageOS checkout")
    parser.add_argument("--out", type=Path, help="retain fixtures in a new directory")
    args = parser.parse_args()
    os.umask(0o077)
    sdk = args.android.resolve() / "prebuilts/sdk"
    aapt = pinned(sdk / "tools/linux/bin/aapt2",
                  "0f4474300b737e9bf68fcb3cbb3338c958e51899e3be93c6f429b3aae0ca48df")
    jar = pinned(sdk / "36/public/android.jar",
                 "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        outputs = {}
        for variant, bits in CASES.items():
            package = "org.redmagicworkstation.ownertrial." + variant
            label = "Tiro trial " + variant
            names = ["android.permission." + bit for bit in bits]
            source = work / "AndroidManifest.xml"
            source.write_bytes(manifest(package, label, names))
            apk = work / (variant + "-unsigned.apk")
            subprocess.run([aapt, "link", "-I", jar, "--manifest", source, "-o", apk], check=True)
            check(aapt, apk, package, label, names)
            outputs[apk.name] = apk.read_bytes()
            outputs[variant + "-manifest.xml"] = source.read_bytes()
            print(f"{variant} passed compiled manifest and ZIP checks")
        if args.out:
            args.out.mkdir(mode=0o700)
            for name, data in outputs.items():
                with (args.out / name).open("xb") as handle:
                    handle.write(data)
    print("Offline checks only. No signatures, installation or permission changes.")


if __name__ == "__main__":
    main()
