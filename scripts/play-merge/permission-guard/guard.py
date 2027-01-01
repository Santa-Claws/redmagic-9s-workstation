#!/usr/bin/env python3
"""Preserve Lineage install and grant policy in the disabled host review."""
from hashlib import sha256
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from appconf import run_stage
from trim import check, remove, replace_block

BASE = "frameworks/base/"
PM = BASE + "services/core/java/com/android/server/pm/"
ACCESS = BASE + "services/permission/java/com/android/server/permission/access/permission/"
UI = "packages/modules/Permission/PermissionController/src/com/android/permissioncontroller/permission/"
HOOKS = PM + "GosPackageStatePmHooks.java"
SETTING = PM + "PackageSetting.java"
VERITY = PM + "PackageVerityExt.java"
PROMPT = UI + "ui/GrantPermissionsActivity.java"
RESTORE = (
    ACCESS + "AppIdPermissionPolicy.kt",
    ACCESS + "PermissionService.kt",
    PM + "permission/PermissionManagerServiceInternal.java",
    PM + "InstallRequest.java",
    PM + "InstallPackageHelper.java",
    PM + "parsing/pkg/AndroidPackageUtils.java",
    PM + "SharedUserSetting.java",
    PM + "pkg/SharedUserApi.java",
    UI + "utils/KotlinUtils.kt",
)
# Confirm the role gate, scope-only prompt predicates and empty special permission set.
KEEP = (
    BASE + "core/java/android/app/compat/gms/GmsCompat.java",
    BASE + "core/java/android/content/pm/AppPermissionUtils.java",
    PM + "permission/SpecialRuntimePermUtils.java",
)

INPUT = {
    HOOKS: 'd99f694f5a78c0d035689d6e0d61814a0531768d686f71763d8b76a1f3e22308',
    SETTING: 'd25495a99ebc309aafe12c081e9021cbcd411da3dc0766a1dc702271f9795a28',
    VERITY: '6f6ffcf320f811ce21e0684a18cef686f2230a8be8d8773b3d046d31468bcef6',
    PROMPT: '213b8d659d5e5d48fa629a194af6a903a8cfb5b4494b48d73740b2b6b1002f97',
    KEEP[0]: 'a445a6f5907c677935da718096eaf853996f0af5df63811c9ebe835a5350cba3',
    KEEP[1]: 'e81368e0d07ce33f2d5bd48a7fab2f57478825836f00706504e40edef6a9751c',
    KEEP[2]: '79a10f758396112678b8880008ccc2b7a1568260374c8088c400f69c6b9a0d16',
    RESTORE[0]: '99815e4610ff3c5c62348cb074cab2813ba00d4ebf35df719c23305a9ae9e95f',
    RESTORE[1]: '3ea7b0116e5b4088e3b05397da04b4efddaf36f89057143fd3c63eb44fdf6b75',
    RESTORE[2]: '24df4e63ae4f1216cc54e804a56d2498e00595f8f15603cfe588ea50c088f96e',
    RESTORE[3]: 'b739e608a0e3131fe33138145f336d2e378a839c4f6fa42f4e479491e756f421',
    RESTORE[4]: '05195a2040aad1ef153eb0b43039a267be1235eb9a5573490f3de8a90f531413',
    RESTORE[5]: '3f0586dfebd17290dc8db4e1a15990a419d26b8758ada80e413aa647b60ba29a',
    RESTORE[6]: '80cb28046c6704f1a3bb27c7e5cd93baee70e25531911ed3b0313fa8308096e7',
    RESTORE[7]: 'cf801217801ac4a5bf072aec93c85600e67cfb734bf60fb5ccf333db0ec42880',
    RESTORE[8]: '7efad7d2738674b0ff3a8b484fb8f4fc561401f0d61210406d112ecea4181245',
}

STOCK = {
    RESTORE[0]: '5a03ad1e88bb9efa87b82400ea07ad2db483e3dc062a985b88af7117fe3ec9e6',
    RESTORE[1]: '055cccdfb37aad6f4f93019ccc5aecd8cafc1f9c6145faa5ea5cff5e1cefb8c3',
    RESTORE[2]: '56a7d419615902dc05942b515de03a48caf2c17938df56291d877a1d75624fed',
    RESTORE[3]: '1ae9b36c9db2ca01b4d715216ee4ea945f53bcca0208fcc5e87241e1445543db',
    RESTORE[4]: '8864d3426513fa5656599feb11b1cf063eab7c2b82f132395c1966633783c592',
    RESTORE[5]: 'acef4c50aac9ae96ca6979338ba6608a9cfe5697c13a1fba970a221f9d1df6ae',
    RESTORE[6]: '5a1ac3a0e58dc1b745f1de512dc66344a0435a5060393124f4d10955939c2568',
    RESTORE[7]: '68626eb119976d0743dc771e1d72926be3562eb441725d4cdabb0ada3ee1d68f',
    RESTORE[8]: '738be15ae5548814e056b0dd798808c09a4cc5d44659f253aeabdfa2dd2fbd2c',
}


def once(data, old, new):
    check(data.count(old) == 1, old)
    return data.replace(old, new)


def exclude_shared(data):
    # Cover raw server reads, app bind, ordinary Binder reads, and all editors.
    data = once(data, b"if (psi == null) {", b"if (psi == null || psi.hasSharedUser()) {")
    data = once(data, b"        final int appId = packageState.getAppId();",
                b"""        if (packageState.hasSharedUser()) {
            return NONE;
        }
        final int appId = packageState.getAppId();""")
    data = once(data, b"if (appId == Process.SYSTEM_UID) {",
                b"if (packageSetting.hasSharedUser()) {\n                return false;\n            }\n\n"
                b"            if (appId == Process.SYSTEM_UID) {")
    data = replace_block(data, b"            SharedUserSetting sharedUser = ",
                         b"            // will invalidate app-side caches",
                         b"            packageSetting.setGosPackageState(userId, updatedGosPs);\n\n")
    data = replace_block(data, b"        SharedUserApi sharedUser = null;",
                         b"        gosPs.derivedFlags = flags |",
                         b"        int flags = deriveFlags(0, pkg);\n")
    data = remove(data, b"import com.android.server.pm.pkg.SharedUserApi;\n")
    return remove(data, b"import java.util.List;\n\n")


def protect_settings(data):
    # Disable the install-time synchronization and discard old state on a UID boundary.
    for cls in (b"android.content.pm.PackageManagerInternal", b"com.android.server.LocalServices",
                b"com.android.server.pm.pkg.SharedUserApi"):
        data = remove(data, b"import " + cls + b";\n")
    data = replace_block(data, b"        if (inst) {\n            int sharedUserAppId = ",
                         b"        onChanged();")
    data = once(data, b"        mSharedUserAppId = sharedUserAppId;", b"""        boolean resetScopes = hasSharedUser() || sharedUserAppId > 0;
        mSharedUserAppId = sharedUserAppId;
        if (resetScopes) {
            for (int i = 0; i < mUserStates.size(); i++) {
                var state = mUserStates.valueAt(i);
                if (state.getGosPackageState() != GosPackageState.DEFAULT) {
                    state.setGosPackageState(GosPackageState.DEFAULT);
                }
            }
        }""")
    data = once(data, b"modifyUserState(userId).setGosPackageState(state);",
                b"modifyUserState(userId).setGosPackageState(hasSharedUser() ? GosPackageState.DEFAULT : state);")
    return once(data, b".setGosPackageState(gosPackageState)",
                b".setGosPackageState(hasSharedUser() ? GosPackageState.DEFAULT : gosPackageState)")


def protect_prompt(data):
    # Keep the original callback order, but also filter mutable lists used by
    # follower dialogs. A second concurrent request must not re-add scoped media.
    data = replace_block(data, b"        List<String> requestedPermissionsForViewModel = ",
                         b"            mForceResultDelivery = true;", b"""        GosPackageState promptState = GosPackageState.get(mTargetPackage, getUser());
        mRequestedPermissions = filterForDialog(promptState, mRequestedPermissions);
        mSystemRequestedPermissions.removeIf(perm ->
                AppPermissionUtils.shouldSkipPermissionRequestDialog(promptState, perm));
        if (mRequestedPermissions.isEmpty()) {
""")
    data = once(data, b"                        requestedPermissionsForViewModel,",
                b"                        mRequestedPermissions,")
    data = once(data, b"if (mForceResultDelivery || (mDelegated ||", b"if ((mForceResultDelivery || mDelegated ||")
    data = replace_block(data, b"    private List<String> filterRequestedPermissionsForViewModel(",
                         b"\n}", b"""    private static List<String> filterForDialog(GosPackageState state, List<String> requested) {
        List<String> filtered = new ArrayList<>(requested);
        filtered.removeIf(perm -> AppPermissionUtils.shouldSkipPermissionRequestDialog(state, perm));
        return filtered;
    }""")
    # Recheck both sides of a merge. The leader may have started before a scope change.
    return once(data, b"        mRequestedPermissions = currentPermissions;",
                b"""        mRequestedPermissions = filterForDialog(
                GosPackageState.get(mTargetPackage, getUser()), currentPermissions);""")


def transform(frozen, before):
    for path, pin in INPUT.items():
        check(path in before and sha256(before[path]).hexdigest() == pin, path)
    check(not (frozen / VERITY).exists(), VERITY)
    after = before.copy()
    for path, pin in STOCK.items():
        source = frozen / path
        check(source.is_file() and not source.is_symlink() and
              source.resolve(strict=True).is_relative_to(frozen.resolve(strict=True)), path)
        data = source.read_bytes()
        check(sha256(data).hexdigest() == pin, "frozen " + path)
        after[path] = data
    del after[VERITY]
    after[HOOKS] = exclude_shared(before[HOOKS])
    after[SETTING] = protect_settings(before[SETTING])
    after[PROMPT] = protect_prompt(before[PROMPT])
    for path, data in after.items():
        if path.endswith((".java", ".kt")):
            for symbol in (b"PackageVerityExt", b"NewlyInstalledInUserId", b"syncGosPackageState"):
                check(symbol not in data, path)
    return after


if __name__ == "__main__":
    run_stage(transform, __doc__)
