"""In-memory SEND rejection experiment for pinned stock permissions and a disabled GmsCompat overlay."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
BASE = "frameworks/base/"
PERM = BASE + "services/permission/java/com/android/server/permission/access/permission/"
APP = PERM + "AppIdPermissionPolicy.kt"
SERVICE = PERM + "PermissionService.kt"
MANIFEST = "packages/apps/GmsCompat/AndroidManifest.xml"
ARRAYS = "packages/apps/GmsCompat/res/values/arrays.xml"
DISABLED = BASE + "core/java/android/app/compat/gms/GmsCompat.java"
PINS = {
    APP: "5a03ad1e88bb9efa87b82400ea07ad2db483e3dc062a985b88af7117fe3ec9e6",
    SERVICE: "055cccdfb37aad6f4f93019ccc5aecd8cafc1f9c6145faa5ea5cff5e1cefb8c3",
    MANIFEST: "87173da2349e7eab5c2315d92538e8d9cdbb405b9738c4d9f5099d802028dfdd",
    ARRAYS: "0a0bf7e1eca71e5cc007abc26c0d5fa2dc377b3e17b255b9bca2f81dde7258ab",
    DISABLED: "a445a6f5907c677935da718096eaf853996f0af5df63811c9ebe835a5350cba3",
}


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError("unexpected source shape")
    return text.replace(old, new)


def transform(before):
    for name, pin in PINS.items():
        if sha256(before.get(name, b"")).hexdigest() != pin:
            raise ValueError("unreviewed input " + name)
    after = before.copy()
    # Leave the original Google-signed APK declarations and Android collision handling intact.
    manifest = before[MANIFEST].decode()
    start = manifest.index("    <!-- These permissions are normally declared")
    end = manifest.index("    <application", start)
    manifest = manifest[:start] + manifest[end:]
    defs = ET.fromstring(manifest).findall("permission")
    if len(defs) != 2 or "com.google.android." in manifest.split("<application")[0]:
        raise ValueError("unexpected messaging declarations")
    after[MANIFEST] = manifest.encode()
    # Keep the now-unreferenced resource file to avoid resource-build churn.
    app = before[APP].decode()
    anchor = "        val packageNames = newState.externalState.appIdPackageNames[appId]!!\n        // Repeatedly checking"
    app = replace(app, anchor, """        if (permissionName == TiroSender.SEND && !TiroSender.eligible(this, appId, userId)) {
            if (getPermissionFlags(appId, userId, permissionName) != 0) {
                setPermissionFlags(appId, userId, permissionName, 0)
            }
            return
        }
""" + anchor)
    after[APP] = (app + "\n" + (HERE / "Sender.kt.in").read_text()).encode()

    service = before[SERVICE].decode()
    anchor = "        val appId = packageState.appId\n        // Note that instant apps"
    service = replace(service, anchor, """        if (permissionName == TiroSender.SEND &&
            !TiroSender.eligible(this, packageState.appId, userId, packageState)) return false
""" + anchor)
    anchor = "        return if (isSystemUidPermissionGranted(uid, permissionName)) {"
    service = replace(service, anchor, """        if (permissionName == TiroSender.SEND) return PackageManager.PERMISSION_DENIED
""" + anchor)
    anchor = "            val isPermissionGranted =\n                service.getState {\n                    isPermissionGranted(packageState, userId, permissionName, deviceId)"
    service = replace(service, anchor, """            if (permissionName == TiroSender.SEND &&
                uid != UserHandle.getUid(userId, packageState.appId)) return PackageManager.PERMISSION_DENIED
""" + anchor)
    after[SERVICE] = service.encode()
    return after


def read(tree, frozen):
    return {name: ((frozen if name in (APP, SERVICE) else tree) / name).read_bytes() for name in PINS}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path)
    parser.add_argument("frozen", type=Path)
    args = parser.parse_args()
    before = read(args.tree, args.frozen)
    for name, result in transform(before).items():
        if result != before[name]:
            print(sha256(result).hexdigest(), name)
    print("Review only. Active mode disabled. No files written.")
