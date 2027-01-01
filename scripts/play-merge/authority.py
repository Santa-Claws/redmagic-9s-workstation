#!/usr/bin/env python3
"""Constrain the offline Play experiment to its two signed roles and stock platform permissions."""
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from appconf import run_stage
from trim import check, digest, remove, replace_block, PM

INPUT = "414658d32508d42bb158d2577f2431d25d51698b5d1558607cf8f69257b39bfb"
STOCK = "19413366bd0ffcf9e89ed38dfe5e7af3cf32d36e95b57edc7da6be6c17acc5df"
FW = "frameworks/base/"
CORE = FW + "core/"
JAVA = CORE + "java/android/"
MANIFEST = CORE + "res/AndroidManifest.xml"
INSTALLER = JAVA + "content/pm/PackageInstaller.java"
SESSION = PM + "PackageInstallerSession.java"

# Remove unrelated runtime, telephony, USB, vehicle, Bluetooth and policy edits.
# Resolve by suffix only against the fully pinned stage. Refuse ambiguous names.
RESTORE = """
core/res/AndroidManifest.xml core/api/current.txt
IUsbManager.aidl DeviceIdentifiersPolicyService.java
UsbService.java UsbUserPermissionManager.java UsbProfileGroupSettingsManager.java
CompanionDeviceManagerService.java AssociationRequestsProcessor.java
WifiPermissionsUtil.java BluetoothServiceBinder.java
A2dpServiceBinder.java HeadsetServiceBinder.java AdapterServiceBinder.java
bluetooth/Utils.java ContentProvider.java AudioManager.java AudioPolicy.java
TelecomManager.java DefaultPermissionGrantPolicy.java
SmsProvider.java InboundSmsHandler.java
core/res/res/values/config.xml ImageExporter.java SurfaceFlinger.cpp property_service.cpp
IPackageInstaller.aidl PackageInstallerService.java
""".split()


def inputs(frozen, before):
    names = [INSTALLER, SESSION]
    for suffix in RESTORE:
        matches = [n for n in before if n.endswith("/" + suffix)]
        check(len(matches) == 1, (suffix, matches))
        names += matches
    check(len(names) == len(set(names)), "duplicate path")
    return {n: (frozen / n).read_bytes() for n in names}


def installer(stock, current):
    # Select just the compatibility insertions, leaving the Lineage permission
    # state and API intact. Both files have been pinned before this operation.
    data = stock.splitlines(keepends=True)
    updated = current.splitlines(keepends=True)
    edits = ((50, 50, 51), (81, 82, 83), (89, 91, 92), (91, 94, 95),
             (1048, 1052, 1056), (1123, 1131, 1141), (2341, 2369, 2373),
             (2436, 2468, 2482), (3176, 3222, 3228), (3192, 3244, 3248),
             (3235, 3291, 3292), (3274, 3331, 3332), (4143, 4211, 4212),
             (6035, 6104, 6109))
    for index, start, end in reversed(edits):
        data[index:index] = updated[start:end]
    result = b"".join(data)
    check(result.count(b"maxAllowedVersion") == 5, "installer version field")
    check(b"private final ArrayMap<String, Integer> mPermissionStates;" in result,
          "Lineage session permissions")
    return result


def transform(frozen, before):
    check(digest(before) == INPUT, "expected the pinned dynamite.py output")
    stock = inputs(frozen, before)
    check(digest(stock) == STOCK, "unexpected frozen platform sources")
    after = {**before, **stock}
    for suffix in ("SmsProviderExt.java", "InboundSmsHandlerExt.java"):
        name, = [n for n in before if n.endswith("/" + suffix)]
        check(not (frozen / name).exists(), name)
        del after[name]
    api = CORE + "api/system-current.txt"
    for perm in ("BLUETOOTH_PRIVILEGED_ANDROID_AUTO", "WIFI_PRIVILEGED_ANDROID_AUTO"):
        line = f'    field public static final String {perm} = "android.permission.{perm}";\n'
        after[api] = remove(after[api], line.encode())

    after[INSTALLER] = installer(stock[INSTALLER], before[INSTALLER])
    # Keep the controlled lab channel and getId() without changing permission states.
    session = before[SESSION].splitlines(keepends=True)
    del session[7248:7266]
    session = b"".join(session)
    for name in (b"ANDROID_AUTO_NAME", b"PIXEL_HEALTH_NAME"):
        session = remove(session, b"            case PackageId." + name + b":\n")
    check(b"mOriginalInstallerUid != Process.SHELL_UID" in session and
          b"if (!isInstallerShell" in session, "managed installation channel")
    after[SESSION] = session

    compat = JAVA + "app/compat/gms/GmsCompat.java"
    for suffix in (b"", b"_NAME"):
        names = [b"PLAY_STORE", b"G_SEARCH_APP", b"ANDROID_AUTO", b"G_CARRIER_SETTINGS"]
        cases = [b"                PackageId." + pkg + suffix for pkg in names]
        old = b",\n".join(cases) + b" ->"
        check(after[compat].count(old) == 1, compat)
        after[compat] = after[compat].replace(old, cases[0] + b" ->")
    hooks = PM + "ext/PackageHooksRegistry.java"
    for pkg, cls in (("G_CARRIER_SETTINGS", "GCarrierSettingsHooks"), ("ANDROID_AUTO", "AndroidAutoHooks")):
        after[hooks] = remove(after[hooks], f"            case PackageId.{pkg} -> new {cls}();\n".encode())

    core = PM + "ext/GmsCoreHooks.java"
    after[core] = replace_block(after[core],
        b"        @Override\n        public List<ParsedUsesPermissionImpl> addUsesPermissions()",
        b"        @Override\n        public List<ParsedService> addServices(")
    store = PM + "ext/PlayStoreHooks.java"
    change = b",\n                    Manifest.permission.UPDATE_PACKAGES_WITHOUT_USER_ACTION"
    after[store] = remove(after[store], change)
    check(b"REQUEST_INSTALL_PACKAGES" in after[store], "user-approved installer")
    check(after[MANIFEST] == stock[MANIFEST], "unexpected platform permission delta")
    for name, body in after.items():
        for token in (b".BLUETOOTH_PRIVILEGED_ANDROID_AUTO", b".WIFI_PRIVILEGED_ANDROID_AUTO",
                      b".MANAGE_USB_ANDROID_AUTO", b".READ_PRIVILEGED_PHONE_STATE_ANDROID_AUTO",
                      b".READ_DEVICE_SERIAL_NUMBER", b".ASSOCIATE_COMPANION_DEVICES_RESTRICTED",
                      b"updatePermissionStates(", b"replacePermissionStates("):
            check(token not in body, (name, token))
    print(f"Stock framework manifest, {len(RESTORE)} restored inputs and two managed roles verified")
    return after


if __name__ == "__main__":
    run_stage(transform, __doc__)
