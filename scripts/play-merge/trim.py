#!/usr/bin/env python3
"""Trim only a disposable copy of the pinned review tree. Does not process companion files."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

PIN = "bc79ab16a4ad0ba0d69662081f38331a77beb5eb206d234ba6c1a19c6e50c7a0"
PM = "frameworks/base/services/core/java/com/android/server/pm/"
PERM = "frameworks/base/core/java/android/permission/"
BASE = {
    PM + "PackageManagerShellCommand.java":
        "ee035699b161e1eb1596ef3e09054ad3c36b4995948a7529f7b234934ef04726",
    "libcore/dalvik/src/main/java/dalvik/system/DexFile.java":
        "7fc2953762e541aee441c95a30a416feae974dedc1c0429a90de79b863bcfc1e",
}
CONFIG = {
    PM + "permission/PermissionManagerServiceInterface.java":
        "d4366a310bab3a37b95f9983e476453616089aa64d599a7b64620d67ca734ea7",
    PM + "permission/PermissionManagerService.java":
        "66574db49dfef6c02a683a4d32bc5036da284c181207b04537611fa37f7d7533",
    PERM + "IPermissionManager.aidl":
        "68234acd6d2a08ef924cddbbfd38b2b73e26df961f6a41251f9490ed58c10403",
}


def check(ok, reason):
    if not ok:
        raise SystemExit(f"Refusing trim: {reason}")


def digest(files):
    # Match compile.sh's sorted sha256sum list.
    result = sha256()
    for name, data in sorted(files.items()):
        result.update(f"{sha256(data).hexdigest()}  ./{name}\n".encode())
    return result.hexdigest()


def read_tree(root):
    files = {}
    for path in root.rglob("*"):
        check(not path.is_symlink(), path)
        if path.is_dir():
            continue
        check(path.is_file(), path)
        files[path.relative_to(root).as_posix()] = path.read_bytes()
    return files


def remove(data, fragment):
    check(data.count(fragment) == 1, fragment)
    return data.replace(fragment, b"")


def replace_block(data, start, stop, replacement=b""):
    check(data.count(start) == 1, start)
    prefix, _, tail = data.partition(start)
    check(stop in tail, stop)
    return prefix + replacement + tail[tail.index(stop):]


def trim_installer(after):
    # No trusted first-party app store exists in this build. Keep Android's
    # original installation and signing policy outside the protected targets.
    core = "frameworks/base/core/"
    compat = core + "java/com/android/internal/gmscompat/"
    config = core + "res/res/values/config_ext.xml"
    after[config] = remove(after[config], b'''
    <string name="config_first_party_app_source_package_name">app.grapheneos.apps</string>
    <java-symbol type="string" name="config_first_party_app_source_package_name" />
''')
    utils = core + "java/android/util/PackageUtils.java"
    after[utils] = remove(after[utils], b'''
    public static String getFirstPartyAppSourcePackageName(Context ctx) {
        return ctx.getString(com.android.internal.R.string.config_first_party_app_source_package_name);
    }
''')
    client = compat + "sysservice/GmcPackageManager.java"
    data = remove(after[client], b"import android.content.ContentResolver;\n")
    data = remove(data, b"import android.util.PackageUtils;\n")
    # Report actual ownership for installed apps. Preserve pseudo-disabled handling.
    after[client] = replace_block(data,
        b"        switch (packageName) {\n            case PackageId.ANDROID_AUTO_NAME:",
        b"        return res;\n    }")
    store = compat + "PlayStoreHooks.java"
    after[store] = replace_block(remove(after[store], b"import android.ext.PackageId;\n"),
        b"    public static boolean isInstallAllowed(String pkgName, ContentResolver cr) {",
        b"    @Nullable\n    public static LocaleList overrideApplicationLocales(")

    session = PM + "PackageInstallerSession.java"
    data = remove(after[session], b"import com.android.server.pm.ext.PackageExt;\n")
    data = replace_block(data,
        b"        if (existingPkgSetting != null && (existingPkgSetting.isSystem() || existingPkgSetting.isUpdatedSystemApp())) {",
        b"        if (!isInstallationAllowed(existingPkgSetting)) {")
    # No exception based on a supplied package name, Global setting, source
    # attribution or client-supplied version cap. Do not grant Shell any rights.
    after[session] = replace_block(data,
        b"        final String initiatingPackageName = mInstallSource.mInitiatingPackageName;",
        b"        return packageLite;", b'''        switch (mPackageName) {
            case PackageId.GMS_CORE_NAME:
            case PackageId.PLAY_STORE_NAME:
            case PackageId.ANDROID_AUTO_NAME:
            case PackageId.PIXEL_HEALTH_NAME:
                // Lab staging only. All normal Android installation checks still apply.
                if (!isInstallerShell || mOriginalInstallerUid != Process.SHELL_UID) {
                    throw new PackageManagerException(INSTALL_FAILED_SESSION_INVALID,
                            "No approved in-app update channel for " + mPackageName);
                }
                break;
        }

''')


def trim(args):
    frozen = args.frozen.resolve(strict=True)
    root = args.review_root
    if (root / "review").is_dir():
        root /= "review"
    check(not root.is_symlink(), root)
    root = root.resolve(strict=True)
    check(not root.is_relative_to(frozen) and not frozen.is_relative_to(root),
          "input and output trees overlap")
    before = read_tree(root)
    check(digest(before) == PIN, "unexpected review content")
    after = before.copy()
    for name, pin in (BASE | (CONFIG if args.drop_config_api else {})).items():
        data = (frozen / name).read_bytes()
        check(sha256(data).hexdigest() == pin, f"unexpected frozen {name}")
        after[name] = data

    # Shell dispatch is already reverted above. Remove only its trailing handlers.
    hooks = PM + "GosPackageStatePmHooks.java"
    prefix, marker, _ = before[hooks].partition(b"\n    static int runShellCommand(")
    check(marker, hooks)
    for line in (b"import android.annotation.Nullable;\n", b"import android.os.ShellCommand;\n",
                 b"import static com.android.server.pm.GosPackageStateUtils.parseFlag;\n"):
        prefix = remove(prefix, line)
    after[hooks] = prefix + b"}\n"
    del after[PM + "GosPackageStateUtils.java"]  # only the command's flag parser
    api = "libcore/api/module-lib-current.txt"
    after[api] = remove(before[api], b"    method public static void enableDynCodeLoadingChecks(int);\n")
    forbidden = [b"edit-gos-package-state", b"GosPackageStateUtils",
                 b"GosPackageStatePmHooks.runShellCommand", b"enableDynCodeLoadingChecks"]

    if args.drop_config_api:
        manifest = "frameworks/base/core/res/AndroidManifest.xml"
        after[manifest] = remove(before[manifest], b'''    <!--- @hide -->
    <permission android:name="android.permission.UPDATE_AND_INVALIDATE_PERMISSION_STATE"
        android:protectionLevel="internal|preinstalled" />

''')
        wrapper = PERM + "PermissionManager.java"
        prefix, marker, _ = before[wrapper].partition(
            b"\n    /** @hide */\n    public void updatePermissionStateAndInvalidateCache(")
        check(marker, wrapper)
        after[wrapper] = prefix + b"}\n"
        access = "frameworks/base/services/permission/java/com/android/server/permission/access/permission/"
        service = access + "PermissionService.kt"
        after[service] = remove(before[service], b'''
    override fun updatePermissions(pkgState: PackageState, userId: Int) {
        service.mutateState {
            with(policy) {
                evaluateAllPermissionStatesForPackageAndUser(pkgState, userId, null)
            }
        }
    }
''')
        policy = access + "AppIdPermissionPolicy.kt"
        method = b"\n    fun MutateStateScope.evaluateAllPermissionStatesForPackageAndUser("
        check(before[policy].count(method) == 1, policy)
        after[policy] = before[policy].replace(method, method.replace(b"fun ", b"private fun "))

        # Remove package-specific grant bits only. Scopes and Play Integrity
        # settings have separate fields/flags and remain available.
        state = PM + "GosPackageStatePermissions.java"
        data = before[state]
        for part in (b"import static com.android.server.pm.GosPackageStatePermission.FIELD_PACKAGE_FLAGS;\n",
                     b",\n                        FIELD_PACKAGE_FLAGS",
                     b"                .readWriteFields(FIELD_PACKAGE_FLAGS)\n",
                     b"                .readFields(FIELD_PACKAGE_FLAGS)\n"):
            data = remove(data, part)
        check(b"FIELD_PACKAGE_FLAGS" not in data, state)
        after[state] = data

        # Neither app may elevate permissions via restored package-state bits.
        # Inherit normal PackageHooks permission and FGS behavior. Keep common
        # compatibility parsing and all unrelated Play services hooks.
        core = PM + "ext/GmsCoreHooks.java"
        prefix, marker, tail = before[core].partition(b"    @Override\n    public int overridePermissionState(")
        _, parsing, rest = tail.partition(b"    static class ParsingHooks extends GmsCompatPkgParsingHooks")
        check(marker and parsing, core)
        for cls in (b"android.app.compat.gms.GmsCorePackageFlag", b"android.content.pm.GosPackageState",
                    b"android.content.pm.PackageManagerInternal", b"android.ext.PackageId",
                    b"com.android.server.LocalServices"):
            prefix = remove(prefix, b"import " + cls + b";\n")
        after[core] = prefix + parsing + remove(
            rest, b",\n                    Manifest.permission.USE_ICC_AUTH_WITH_DEVICE_IDENTIFIER")
        auto = PM + "ext/AndroidAutoHooks.java"
        after[auto] = b'''package com.android.server.pm.ext;

public class AndroidAutoHooks extends PackageHooks {
    static class ParsingHooks extends GmsCompatPkgParsingHooks {}

    public static boolean isAndroidAutoWithGrantedBasePrivPerms(String packageName, int userId) {
        return false;
    }
}
'''
        forbidden += [b"UPDATE_AND_INVALIDATE_PERMISSION_STATE", b"updatePermissionStateAndInvalidateCache",
                      b"mPermissionManagerServiceImpl.updatePermissions(", b".hasPackageFlag("]
        trim_installer(after)
        forbidden += [b"app.grapheneos.apps", b"getFirstPartyAppSourcePackageName",
                      b"config_first_party_app_source_package_name", b"gmscompat_play_store_can_install_",
                      b"persist.allow_unknown_system_app_updates", b"PlayStoreHooks.isInstallAllowed("]
        print("Requires separate removal of companion controls, permission request and installer RPC.")

    for name, data in after.items():
        check(not any(token in data for token in forbidden), f"orphan reference in {name}")
    changed = [name for name in before if before[name] != after.get(name)]
    print("Review output digest:", digest(after))
    if args.dry_run:
        return

    # Stage every output before replacing files. Never write through a hard link.
    with TemporaryDirectory(dir=root) as tmp:
        for name in changed:
            if name in after:
                dest = Path(tmp) / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(after[name])
        for name in changed:
            if name in after:
                (Path(tmp) / name).replace(root / name)
            else:
                (root / name).unlink()
    check(read_tree(root) == after, "post-write mismatch, discard the disposable copy")
    print(f"Trimmed {len(changed)} paths")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("frozen", type=Path)
    parser.add_argument("review_root", type=Path, help="disposable copy of the stage or its review/ tree")
    parser.add_argument("--drop-config-api", action="store_true",
                        help="remove configuration APIs, optional grants and donor installer trust; requires companion changes")
    parser.add_argument("--dry-run", action="store_true")
    trim(parser.parse_args())
