"""Offline replay of stock Settings URI visibility and system-server target selection."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


def checked(path, digest):
    source = path.read_bytes()
    if sha256(source).hexdigest() != digest:
        raise ValueError(f"review changed source {path.name}")
    return source.decode()


def between(source, start, end):
    if source.count(start) != 1:
        raise ValueError("review source anchor " + start)
    first = source.index(start)
    return source[first:source.index(end, first)]


def replay(tree):
    settings = tree / "packages/apps/Settings"
    apps = settings / "src/com/android/settings/applications"
    base = tree / "frameworks/base"
    api = checked(base / "services/core/java/com/android/server/uri/UriGrantsManagerService.java",
                  "8a19c73006dd0c2529d13d3ae7f2cbac9de60d5b42a168784c667c1b05b2d06a")
    ui = checked(apps / "AppStorageSettings.java",
                 "717645f630ac4a2d6c74abfbbe0c7ddc4c53e515ba3ce31f41ee6fed333790fd")
    strings = ET.parse(settings / "res/values/strings.xml")
    for key, name in (("storage_settings_for_app", "Storage & cache"),
                      ("clear_uri_btn_text", "Clear access")):
        if strings.findtext(f"./string[@name='{key}']") != name:
            raise ValueError("review Settings label")
    for path, snippets in (
        (apps / "appinfo/AppStoragePreferenceController.java", ["return AppStorageSettings.class;"]),
        (apps / "appinfo/AppPermissionPreferenceController.java",
         ["Intent.ACTION_MANAGE_APP_PERMISSIONS", "getPermissionControllerPackageName()",
          "Intent.EXTRA_PACKAGE_NAME, mParent.getAppEntry().info.packageName"]),
        (base / "core/java/android/app/ActivityManager.java",
         [f".{op}GrantedUriPermissions(packageName);" for op in ("get", "clear")]),
        (base / "core/java/android/app/UriGrantsManager.java",
         [f"{op}GrantedUriPermissions(packageName, mContext.getUserId())" for op in ("get", "clear")]),
    ):
        text = path.read_text()
        if any(s not in text for s in snippets):
            raise ValueError(f"review changed navigation {path.name}")
    selection = []
    for name in ("public ParceledListSlice<GrantedUriPermission> getGrantedUriPermissions(",
                 "public void clearGrantedUriPermissions(", "private void removeUriPermissionsForPackageLocked("):
        selection.append(between(api, name, "\n    }") + "\n    }")
    group = between(ui, "Map<CharSequence, MutableInt> uriCounters", "// Dynamically add")
    fixture = Path(__file__).with_name("Review.java.in").read_text()
    fixture = fixture.replace("// METHODS", "\n".join(selection)).replace("// GROUP", group)
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "Review.java"
        target.write_text(fixture)
        subprocess.run(["javac", "--release", "17", "-proc:none", "-cp", tmp, target],
                       cwd=tmp, check=True, timeout=30)
        subprocess.run(["java", "-ea", "-cp", tmp, "Review"], cwd=tmp, check=True, timeout=15)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: test.py FROZEN")
    replay(Path(sys.argv[1]))
