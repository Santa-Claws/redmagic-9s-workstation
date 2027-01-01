"""Stage a read-only row over Nubia Settings, with or without the Tailscale link."""
from hashlib import sha256
from pathlib import Path
import sys
from textwrap import indent
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
SRC = Path("src/com/android/settings/datausage")
XML = Path("res/xml/app_data_usage.xml")
USAGE = SRC / "AppDataUsage.java"
HELPER = SRC / "TiroDefaultNetwork.java"
STRINGS = Path("res/values/tiro_default_network.xml")
PINS = {
    ("c0723c7abfac90f3ce831acfe258317d3c1326a19a84f7f4e9239d246c3ef579",
     "347686bb494876e2a6f0ad9b9f9ecd3a97f34875cf9700710d0330abd4cc5aa9"),
    ("f77367e4e016d60e99a053ae011ca9d6dd4fb5155991db5db2b3f30323577b3a",
     "cdde649898d37fb2eaa9b9475a7f3e43064c377900069aabe58131b7c3b109a6"),
}

ROW = """        <Preference
            android:key="tiro_default_network"
            android:title="@string/tiro_default_title"
            android:selectable="false"
            android:persistent="false"
            settings:searchable="false"
            settings:isPreferenceVisible="false" />

"""
FIELD = "    private TiroDefaultNetwork mTiroDefaultNetwork;\n"
START = """
        if (mAppItem != null && mPackages.size() == 1 && mRestrictAll != null) {
            mTiroDefaultNetwork = TiroDefaultNetwork.start(mContext,
                    findPreference("tiro_default_network"), mAppItem.key, mPackageName);
        }"""
UPDATE = """
            if (mTiroDefaultNetwork != null) {
                mTiroDefaultNetwork.updatePolicy(hasInternetPermission, restrictAll,
                        restrictCellular, restrictVpn, restrictWifi);
            }"""
STOP = """        if (mTiroDefaultNetwork != null) {
            mTiroDefaultNetwork.stop();
            mTiroDefaultNetwork = null;
        }
"""


def policy_changes(src):
    # Keep Data Saver event arguments, even if the backend still has the old state.
    for spaces, background, allowed in (
            (8, "getAppRestrictBackground()", "getUnrestrictData()"),
            (12, "getAppRestrictBackground()", "isAllowlisted"),
            (12, "isDenylisted", "getUnrestrictData()")):
        old = f"""updatePrefs({background}, {allowed}, getAppRestrictAll(),
        getAppRestrictCellular(), getAppRestrictVpn(), getAppRestrictWifi(),
        hasInternetPermission());"""
        denied = "isDenylisted" if background == "isDenylisted" else "(policy & POLICY_REJECT_METERED_BACKGROUND) != 0"
        new = f"""final int policy = services.mPolicyManager.getUidPolicy(mAppItem.key);
updatePrefs({denied}, {allowed},
        (policy & POLICY_REJECT_ALL) != 0, (policy & POLICY_REJECT_CELLULAR) != 0,
        (policy & POLICY_REJECT_VPN) != 0, (policy & POLICY_REJECT_WIFI) != 0,
        hasInternetPermission());"""
        yield indent(old, " " * spaces), indent(new, " " * spaces)
    # Remove only the old private per-bit readers, preserving the following method.
    for first, following in [("getAppRestrictBackground()", "getUnrestrictData()"),
                             ("getAppRestriction(int policy)", "hasInternetPermission()")]:
        start = src.index("    private boolean " + first)
        keep = "    private boolean " + following
        yield src[start:src.index(keep, start)] + keep, keep


def stage(source, output):
    source = source.resolve(strict=True)
    output = output.resolve()
    if output.is_relative_to(source):
        raise ValueError("choose a fresh output outside Settings")
    data = {}
    for name in (XML, USAGE):
        file = source / name
        if file.resolve(strict=True) != file:
            raise ValueError("unexpected input symlink")
        data[name] = file.read_bytes()
    if tuple(sha256(d).hexdigest() for d in data.values()) not in PINS:
        raise ValueError("review changed input")
    content = {name: buf.decode() for name, buf in data.items()}
    for name in (HELPER, STRINGS):
        if (source / name).exists() or (source / name).is_symlink():
            raise FileExistsError(name)
        content[name] = (HERE / name.name).read_text()
    # Reuse the Route Check implementation without creating a second source file
    # in the frozen build graph. Both classes have package visibility.
    checker = (HERE.parent / "route-prefix-check/PrefixCheck.java").read_bytes()
    if sha256(checker).hexdigest() != "41ff2ecb811c90cda4419e382c55976b73fd9fb1cf885db4bf215b5d6fdb8e7e":
        raise ValueError("review changed prefix evaluator")
    content[HELPER] += checker.decode().removeprefix("package org.redmagicworkstation.routecheck;\n")
    for name, anchor, before, after in [
        (XML, '        <com.android.settingslib.RestrictedPreference\n'
              '            android:key="tiro_vpn_settings"', ROW, ""),
        (USAGE, "    private AppItem mAppItem;", FIELD, ""),
        (USAGE, "            mDataSaverBackend.addListener(this);\n        }",
         "", START),
        (USAGE, "            mRestrictAll.setChecked(!restrictAll);", "", UPDATE),
        (USAGE, "        super.onPause();", STOP, ""),
    ]:
        if content[name].count(anchor) != 1:
            raise ValueError("routing or lifecycle changed")
        content[name] = content[name].replace(anchor, before + anchor + after)
    for old, new in policy_changes(content[USAGE]):
        if content[USAGE].count(old) != 1:
            raise ValueError("policy refresh changed")
        content[USAGE] = content[USAGE].replace(old, new)
    for name in (XML, STRINGS):
        ET.fromstring(content[name])
    output.mkdir(mode=0o700)
    for name, text in content.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: stage.py SETTINGS_TREE NEW_OUTPUT")
    stage(*map(Path, sys.argv[1:]))
