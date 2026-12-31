"""Check the locally built host against the unmodified upstream application."""
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile

upstream = Path(sys.argv[1])
if sha256(upstream.read_bytes()).hexdigest() != "d9a244b7f74c3eece8e03b54762fe6616337f10daf344c3fef8adf045e6cd6a1":
    sys.exit("Unexpected upstream APK")
with ZipFile(upstream) as source, ZipFile(sys.argv[2]) as built:
    names = built.namelist()
    if len(set(names)) != len(names):
        sys.exit("Duplicate APK paths")
    expected = {p for p in source.namelist() if p.startswith(
        ("lib/", "assets/", "res/", "kotlin/", "META-INF/services/", "META-INF/androidx/"))
        or p in {"classes.dex", "resources.arsc"}}
    for path in expected:
        if built.read(path) != source.read(path):
            sys.exit(f"Unexpected change to {path}")
    for name in ("health.sh", "install.sh", "session.sh", "audio.sh"):
        path = Path("../../scripts/slider",name) if name != "audio.sh" else Path("../../scripts/linux/trierarch-audio-profile.sh")
        if path.read_bytes() != built.read("assets/tiro/" + name):
            sys.exit("Unexpected guest script")
    if set(p for p in names if p.endswith(".dex")) != {"classes.dex", "classes2.dex"}:
        sys.exit("Unexpected code inventory")
    print(f"Checked {len(expected)} upstream files and four local scripts")
