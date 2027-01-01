"""Run frozen Android 16 picker and URI grant methods against synthetic Owner records."""
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
BASE = Path("frameworks/base")
SERVER = BASE / "services/core/java/com/android/server"
URI = SERVER / "uri"
PROVIDER = Path("packages/providers/MediaProvider")
MEDIA = PROVIDER / "src/com/android/providers/media"
PINS = {
    URI / "GrantUri.java": "578e27a8e2c54e14e9cc901bd00be7eae4535f1cd8e8c0956083a588f95da8c6",
    URI / "UriPermission.java": "2567b60115374e7de61d56b89f70c2d7ecb31fae9ffcc6542a36cf57c1c8d2fb",
    URI / "UriPermissionOwner.java": "52711be4ca1055bd9bc54d776e8c8b0aa0434bbe242a9e1e3e6dbbc7593b78d9",
    URI / "UriGrantsManagerService.java": "8a19c73006dd0c2529d13d3ae7f2cbac9de60d5b42a168784c667c1b05b2d06a",
    SERVER / "wm/ActivityRecord.java": "1c294e071bbd6f5263b705a20807d4c5987bd7cb5034c96278232f4e1dc66fd2",
    SERVER / "am/ActivityManagerService.java":
        "9e555d20e0bb3c79f4f654204f53bcc6e70604f06a8028d2eaf260164ac363a6",
    BASE / "core/java/android/app/ActivityManager.java":
        "3210de247e2b167a9299432f3e888b3cc7e18d33fc3313211b9caf19787cd4ef",
    BASE / "core/java/android/content/Intent.java":
        "ee0a4c02cde0f2183062d4e85d9b6d2c9a4ac5e5b61110f66454756d3f1c833a",
    Path("packages/apps/Settings/src/com/android/settings/applications/AppStorageSettings.java"):
        "717645f630ac4a2d6c74abfbbe0c7ddc4c53e515ba3ce31f41ee6fed333790fd",
    Path("packages/apps/Settings/src/com/android/settings/applications/appinfo/AppButtonsPreferenceController.java"):
        "5d5947379a28719924b8403f2c8efc6b17890063251c0ec56d0733954c6ee339",
    MEDIA / "PickerUriResolver.java": "d0ac5afb1b3c820d53de147e88a85524747c7a21e8009dee5bc351fb45822deb",
    MEDIA / "LocalCallingIdentity.java":
        "e42c46ad491c15c5412f69719dc5958c06b2996d2f5d5ef2142dbca1dbc12a25",
    MEDIA / "MediaProvider.java": "a3e8736f0e12a66b7e7f557872f78f16ed5141bffb8b4e79e9367ace26c260ca",
    MEDIA / "photopicker/data/PickerResult.java":
        "fac5347ab6d0ae465ca24d20b67dea007fc0b65d2a39dc62ff882fccd7d409e1",
    PROVIDER / "photopicker/src/com/android/photopicker/MainActivity.kt":
        "cff427638a80b1197571d086cc25501a3ba7b6f13952ddba562fa063c6b84b37",
}


def section(src, start, end):
    if src.count(start) != 1:
        raise ValueError("review source anchor " + start)
    at = src.index(start)
    return src[at:src.index(end, at)]


def methods(src, *names):
    return "\n".join(section(src, name, "\n    }") + "\n    }" for name in names)


def render(tree):
    files = {}
    for path, digest in PINS.items():
        data = (tree / path).read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError("review changed source " + path.name)
        files[path.stem] = data.decode()
    service = files["UriGrantsManagerService"]
    perm = files["UriPermission"]
    owner = files["UriPermissionOwner"]
    force_stop = methods(files["ActivityManagerService"], "private boolean forceStopPackageInternalLocked(")
    cleanup = section(force_stop, "mUgmInternal.removeUriPermissionsForPackage(", ";") + ";"
    kotlin = methods(files["MainActivity"], "private suspend fun setResultForApp(")
    if re.findall(r"resultData.addFlags\(Intent\.(\w+)\)", kotlin) != [
            "FLAG_GRANT_READ_URI_PERMISSION", "FLAG_GRANT_PERSISTABLE_URI_PERMISSION"]:
        raise ValueError("review picker flags")
    for key, token in [
        ("ActivityRecord", "resultTo.getUriPermissionsLocked());"),
        ("ActivityRecord", "uriPermissions.removeUriPermissions();"),
        ("AppButtonsPreferenceController", "am.forceStopPackage(pkgName);"),
        ("ActivityManager", "forceStopPackageAsUser(packageName, mContext.getUserId());"),
        ("ActivityManager", "getService().forceStopPackage(packageName, userId);"),
        ("MediaProvider", "return mPickerUriResolver.openFile(uri, mode, signal,"),
        ("MediaProvider", "removeMediaGrantsOnModeChange(packageName, op, userId);"),
        ("AppStorageSettings", "mClearUriButton.setVisibility(View.GONE);"),
    ]:
        if token not in files[key]:
            raise ValueError("review " + key)
    flags = re.findall(r"public static final int FLAG_GRANT_\w+_URI_PERMISSION = 0x\w+;",
                       files["Intent"])
    if len(flags) != 4:
        raise ValueError("review Intent flags")
    body = {
        "FLAGS": "\n".join(flags) + methods(files["Intent"], "public static boolean isAccessUriMode("),
        "STOP": cleanup,
        "RESULT": methods(files["PickerResult"], "public static Intent getPickerResponseIntent("),
        "KEY": "static " + section(files["GrantUri"], "public class GrantUri {",
                                   "    public void dumpDebug(") + "}",
        "PERMISSION": "static " + section(perm, "final class UriPermission {",
                                          "    @Override\n    public String toString()")
        + methods(perm, "public static class PersistedTimeComparator",
                  "public GrantedUriPermission buildGrantedUriPermission(") + "}",
        "OWNER": section(owner, "private ArraySet<UriPermission> mReadPerms;", "    class ExternalToken")
        + section(owner, "public void removeUriPermissions()", "    public void dump("),
        "SERVICE": section(service, "private static final int MAX_PERSISTED_URI_GRANTS =", "\n")
        + methods(service, "private void grantUriPermissionUnchecked(",
                  "private UriPermission findOrCreateUriPermissionLocked(",
                  "private UriPermission findUriPermissionLocked(",
                  "private void removeUriPermissionIfNeededLocked(",
                  "public void takePersistableUriPermission(", "public void releasePersistableUriPermission(",
                  "private boolean maybePrunePersistedUriGrantsLocked(",
                  "private boolean checkUriPermissionLocked(",
                  "public ParceledListSlice<GrantedUriPermission> getGrantedUriPermissions(",
                  "public void clearGrantedUriPermissions(", "private void removeUriPermissionsForPackageLocked("),
        "PICKER": methods(files["PickerUriResolver"], "public ParcelFileDescriptor openFile(",
                          "private ParcelFileDescriptor openPickerFile(",
                          "public void checkUriPermission(Uri uri, int pid, int uid)",
                          "public static void checkUriPermission(Context context,",
                          "private static boolean isSelf("),
        "APP_OP": methods(files["MediaProvider"], "private void removeMediaGrantsOnModeChange(",
                          "private boolean isReadMediaAppOp("),
        "SELECTED": methods(files["LocalCallingIdentity"], "public boolean checkCallingPermissionUserSelected("),
        "CLEAR": methods(files["AppStorageSettings"], "private void clearUriPermissions()",
                         "private void refreshGrantedUriPermissions()"),
    }
    java = (HERE / "Replay.java.in").read_text()
    for key, fragment in body.items():
        token = "/*" + key + "*/"
        if java.count(token) != 1:
            raise ValueError("review replay " + key)
        java = java.replace(token, fragment)
    return java + (HERE / "Cases.java.in").read_text()


def run(tree, scratch):
    java = render(tree)
    with TemporaryDirectory(dir=scratch) as tmp:
        path = Path(tmp) / "Replay.java"
        path.write_text(java)
        subprocess.run([shutil.which("java") or "java", "-Xmx96m", "-XX:+UseSerialGC",
                        "-XX:ActiveProcessorCount=2", "-XX:-UsePerfData", "-Djava.io.tmpdir=" + tmp,
                        "-cp", tmp, str(path)], cwd=tmp, env={}, timeout=30, check=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("test.py FROZEN PRIVATE_SCRATCH")
    os.umask(0o077)
    tree, scratch = [Path(p).resolve(strict=True) for p in sys.argv[1:]]
    if (not scratch.is_dir() or scratch.is_relative_to(tree)
            or scratch.stat().st_uid != os.getuid() or scratch.stat().st_mode & 0o077):
        sys.exit("use a separate private scratch directory (0700)")
    run(tree, scratch)
