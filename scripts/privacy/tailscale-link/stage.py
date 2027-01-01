"""Stage a Settings overlay after the matching Nubia and network changes."""
from hashlib import sha256
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
SRC = Path("src/com/android/settings/datausage")
XML = Path("res/xml/app_data_usage.xml")
USAGE = SRC / "AppDataUsage.java"
HELPER = SRC / "TiroTailscale.java"
STRINGS = Path("res/values/tiro_tailscale.xml")
PINS = {XML: "c0723c7abfac90f3ce831acfe258317d3c1326a19a84f7f4e9239d246c3ef579",
        USAGE: "347686bb494876e2a6f0ad9b9f9ecd3a97f34875cf9700710d0330abd4cc5aa9"}

ROW = """
        <com.android.settingslib.RestrictedPreference
            android:key="tiro_tailscale_settings"
            android:title="@string/tiro_ts_title"
            android:summary="@string/tiro_ts_summary"
            android:icon="@drawable/ic_vpn_key"
            android:persistent="false"
            settings:searchable="false"
            settings:isPreferenceVisible="false"
            settings:useAdminDisabledSummary="true"
            settings:userRestriction="no_config_vpn" />

"""


def stage(source, output):
    source = source.resolve(strict=True)
    output = output.resolve()
    if output.is_relative_to(source):
        raise ValueError("choose a fresh output outside Settings")
    content = {}
    for name, pin in PINS.items():
        file = source / name
        if file.resolve(strict=True) != file or sha256(file.read_bytes()).hexdigest() != pin:
            raise ValueError(f"review changed input {name.name}")
        content[name] = file.read_text()
    for name in (HELPER, STRINGS):
        if (source / name).exists() or (source / name).is_symlink():
            raise FileExistsError(name)
        content[name] = (HERE / name.name).read_text()
    anchors = [
        (XML, '    </com.android.settingslib.widget.UntitledPreferenceCategory>', ROW),
        (USAGE, '            final Preference vpnSettings = findPreference("tiro_vpn_settings");',
         '            TiroTailscale.bind(getActivity(), findPreference("tiro_tailscale_settings"),\n'
         '                    mAppItem.key, hasInternetPermission);\n'),
    ]
    for name, anchor, change in anchors:
        if content[name].count(anchor) != 1:
            raise ValueError("routing controls changed")
        content[name] = content[name].replace(anchor, change + anchor)
    for file in (XML, STRINGS):
        ET.fromstring(content[file])
    output.mkdir(mode=0o700)
    for name, data in content.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: stage.py NUBIA_SETTINGS NEW_OUTPUT")
    stage(*map(Path, sys.argv[1:]))
