"""Optional, disabled-by-default VPN action for isolated Settings staging."""
from hashlib import sha256
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
SRC = Path("src/com/android/settings/datausage")
XML = Path("res/xml/app_data_usage.xml")
USAGE = SRC / "AppDataUsage.java"
HELPER = SRC / "TiroRequireVpn.java"
STRINGS = Path("res/values/tiro_require_vpn.xml")
PINS = {
    ("19848441a7f59ee015563d75b26312c9b5971274170879ce205d39ae672c3b1f",
     "1681e7c7b52c0b687925d3295ec1909ed145ebe98117cd4b4a6ebc0d5526b8e1"),
    ("5e4685a2b6d0bc04773fa7d7321a2a8b74e63e09fe857a60a1af1018fdba7165",
     "b05627affa1af101ec0437f3a7e1c9296c0387ab281978814c64fdf252773baa"),
    ("19848441a7f59ee015563d75b26312c9b5971274170879ce205d39ae672c3b1f",
     "cb4833338f56fc0a2770337d14c1678ead1fb0ad7ebc5b9badf4be61a68370fb"),
    ("19848441a7f59ee015563d75b26312c9b5971274170879ce205d39ae672c3b1f",
     "c8bd5f74839ac024ed88198151675318a2e6f6341c17ca0f9ddfbf3d4caf53de"),
}

ROW = """        <Preference
            android:key="tiro_require_vpn"
            android:title="@string/tiro_require_title"
            android:summary="@string/tiro_require_summary"
            android:persistent="false"
            settings:searchable="false"
            settings:isPreferenceVisible="false" />

"""
FIELD = """    private TiroRequireVpn mTiroRequireVpn;

    private boolean tiroCurrentTarget(int uid, String name) {
        return isResumed() && mAppItem != null && mAppItem.key == uid
                && mAppItem.uids.size() == 1 && mAppItem.uids.keyAt(0) == uid
                && name != null && name.equals(mPackageName)
                && mPackages.size() == 1 && mPackages.contains(name)
                && mRestrictWifi != null && mRestrictCellular != null && mRestrictVpn != null
                && mRestrictAll != null && mRestrictAll.isVisible() && mRestrictAll.isEnabled()
                && mRestrictWifi.isVisible() && mRestrictWifi.isEnabled()
                && mRestrictCellular.isVisible() && mRestrictCellular.isEnabled()
                && mRestrictVpn.isVisible() && mRestrictVpn.isEnabled();
    }

"""
START = """        if (mAppItem != null && mPackageName != null) {
            final int uid = mAppItem.key;
            final String name = mPackageName;
            final Preference action = findPreference("tiro_require_vpn");
            if (action != null) {
                mTiroRequireVpn = new TiroRequireVpn(requireActivity(), action,
                        services.mPolicyManager, name, uid,
                        () -> tiroCurrentTarget(uid, name), this::updatePrefs);
            }
        }
"""
STOP = """        if (mTiroRequireVpn != null) {
            mTiroRequireVpn.stop();
            mTiroRequireVpn = null;
        }
"""
REFRESH = """        if (mTiroRequireVpn != null) mTiroRequireVpn.update();
"""


def stage(source, output):
    source, output = source.resolve(strict=True), output.resolve()
    if output.is_relative_to(source):
        raise ValueError("use a fresh destination outside Settings")
    data = {}
    for path in (XML, USAGE):
        file = source / path
        if file.resolve(strict=True) != file:
            raise ValueError("unexpected symlink")
        data[path] = file.read_bytes()
    if tuple(sha256(d).hexdigest() for d in data.values()) not in PINS:
        raise ValueError("review input")
    content = {p: b.decode() for p, b in data.items()}
    for path in (HELPER, STRINGS):
        if (source / path).exists() or (source / path).is_symlink():
            raise FileExistsError(path)
        content[path] = (HERE / path.name).read_text()
    if content[HELPER].count("private static final byte[] TRIAL_PIN = {};") != 1:
        raise ValueError("trial must be disabled")
    for path, anchor, before, after in [
        (XML, '        <com.android.settingslib.RestrictedSwitchPreference\n'
              '            android:key="unrestricted_data_saver"', ROW, ""),
        (USAGE, "    private AppItem mAppItem;", FIELD, ""),
        (USAGE, "            mDataSaverBackend.addListener(this);\n        }\n", "", START),
        (USAGE, "    public void onPause() {\n", "", STOP),
        (USAGE, "\n                hasInternetPermission());\n", "", REFRESH),
    ]:
        if content[path].count(anchor) != 1:
            raise ValueError("review changed integration")
        content[path] = content[path].replace(anchor, before + anchor + after)
    for path in (XML, STRINGS):
        ET.fromstring(content[path])
    output.mkdir(mode=0o700)
    for path, text in content.items():
        dest = output / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: stage.py SETTINGS NEW_OUTPUT")
    stage(*map(Path, sys.argv[1:]))
