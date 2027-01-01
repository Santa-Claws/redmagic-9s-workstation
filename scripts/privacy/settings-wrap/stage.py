"""Stage only the two expanded Settings rows after default-network."""
from hashlib import sha256
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
SRC = Path("src/com/android/settings/datausage")
XML = Path("res/xml/app_data_usage.xml")
PIN = "19848441a7f59ee015563d75b26312c9b5971274170879ce205d39ae672c3b1f"
PREFIX = "com.android.settings.datausage."
ROWS = (
    ("tiro_default_network", "Preference", "TiroNetworkStatusPreference"),
    ("tiro_tailscale_settings", "com.android.settingslib.RestrictedPreference", "TiroTailscalePreference"),
)


def stage(source, output):
    source = source.resolve(strict=True)
    output = output.resolve()
    if output.is_relative_to(source):
        raise ValueError("choose a fresh directory outside Settings")
    path = source / XML
    if path.resolve(strict=True) != path or sha256(path.read_bytes()).hexdigest() != PIN:
        raise ValueError("review changed network preferences")
    data = path.read_text()
    files = {}
    for key, old, new in ROWS:
        anchor = f'<{old}\n            android:key="{key}"'
        if data.count(anchor) != 1:
            raise ValueError("review class or key")
        data = data.replace(anchor, anchor.replace("<" + old, "<" + PREFIX + new))
        name = SRC / (new + ".java")
        if (source / name).exists() or (source / name).is_symlink():
            raise FileExistsError(name)
        files[name] = (HERE / name.name).read_text()
    ET.fromstring(data)
    files[XML] = data
    output.mkdir(mode=0o700)
    for name, value in files.items():
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(value)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: stage.py STAGED_SETTINGS NEW_OUTPUT")
    stage(*map(Path, sys.argv[1:]))
