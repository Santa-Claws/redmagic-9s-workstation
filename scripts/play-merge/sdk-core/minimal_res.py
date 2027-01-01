"""Build a closed resource table for the protocol-only experiment."""
from hashlib import sha256
import re
from subprocess import run
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from gate import APP_R, CONFIG, SHELL, R_HASH, check, gate, pinned

DRAWABLE = {
    "ic_configuration_required": "0348a53d224e7b728c2f8c53b7478c88fb3c7ff0933f20a151dd85147edf633c",
    "ic_screen_share": "1ed967aded461bdc0a82fac8b50f14a1e749bd8df0492b88739ee86d966a3801",
    "ic_pending_action": "80151f6ae68dc3118c3ff055debc2a5f7d581ce4457917d3e26d671402725f72",
}


def select(original, out, code):
    refs = set()
    for f in code.rglob("*"):
        if f.is_file() and f.suffix in (".kt", ".java"):
            refs.update(re.findall(r"(?<![\w.])R\.(\w+)\.(\w+)", f.read_text()))
    refs.add(("string", "app_name"))
    check({k for k, _ in refs} == {"drawable", "string"}
          and {n for k, n in refs if k == "drawable"} == DRAWABLE.keys(), "unexpected UI references")
    for n, digest in DRAWABLE.items():
        name = "res/drawable/" + n + ".xml"
        xml = pinned(original, name, digest).read_text()
        # Use the public platform tint since AppCompat is absent.
        (out / name).write_text(xml.replace('"?attr/colorControlNormal"', '"?android:attr/colorControlNormal"'))
    source = pinned(original, "res/values/strings.xml",
                    "aba4bf6ce6abfb948fc2a6b0d7240c4db479abffdd7ceecb81a3bfd9e4345f8f")
    strings = {n for k, n in refs if k == "string"}
    result = ET.Element("resources")
    for element in ET.parse(source).getroot():
        if element.tag == "string" and element.get("name") in strings:
            result.append(element)
    check(len(strings) == len(result) and {s.get("name") for s in result} == strings,
          "missing or duplicate resource")
    (out / "res/values/strings.xml").write_bytes(ET.tostring(result, encoding="utf-8"))
    return refs


def link_resources(java, ref, work, host, stock, sdk, options):
    aapt = pinned(stock, "host/linux-x86/bin/aapt2",
                  "b1780a9109c450912a75cd3b6ff7e8eac9cb02533bd771f0bdc43762c38e9811")
    original = host / "overlay/tree/packages/apps/GmsCompat"
    asset = pinned(original, CONFIG, "e848dc308448578a5b5f221cdac6ff5980ee9abe83dde11c9a46eaada0773244")
    old = pinned(ref / "generated", APP_R + ".java", R_HASH)
    check(java.count(old) == 1, "ambiguous original R input")
    out = work / "minimal"
    out.mkdir(mode=0o700)
    for dirname in ("assets", "res/drawable", "res/values"):
        (out / dirname).mkdir(parents=True)
    refs = select(original, out, work / "module/src")
    gate(SHELL)
    (out / CONFIG).write_bytes(asset.read_bytes())
    (out / "AndroidManifest.xml").write_text(SHELL)

    def tool(*args):
        return run([aapt, *args], **dict(options, cwd=out), timeout=40, stdout=-1).stdout

    tool("compile", "--dir", "res", "-o", "compiled.zip")
    tool("link", "-A", "assets", "-I", sdk, "--java", "gen", "--manifest", "AndroidManifest.xml",
         "--min-sdk-version", "36", "--target-sdk-version", "36", "-o", "resources.apk", "compiled.zip")
    binary = tool("dump", "xmltree", "resources.apk", "--file", "AndroidManifest.xml")
    with ZipFile(out / "resources.apk") as z:
        names = z.namelist()
        check(len(names) == len(set(names)) and set(names) == {"res/drawable/" + n + ".xml" for n in DRAWABLE}
              | {"AndroidManifest.xml", "resources.arsc", CONFIG}
              and z.read(CONFIG) == asset.read_bytes(), "unexpected resource payload")
    check(len(refs) == 30 and sha256(binary).hexdigest() ==
          "4ae0ae01628211b7a1a49d0dc703ebfdc478f6cb04e2b47c49311da5ab5dafc4", "changed resource shell")
    linked = pinned(out / "gen", APP_R + ".java",
                    "87bed4b9bf284ec351d8f16fe17aceaa76c57cf2318423682bf115bba68afbb8")
    return [linked if f == old else f for f in java]
