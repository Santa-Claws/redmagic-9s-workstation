// SPDX-License-Identifier: Apache-2.0
package com.android.server.am;

import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.content.pm.SigningInfo;
import android.os.UserHandle;

import com.android.server.pm.PackageManagerLocal.UnfilteredSnapshot;
import com.android.server.pm.pkg.PackageState;
import com.android.server.pm.pkg.SharedUserApi;

import java.util.Arrays;
import java.util.Map;

/** A private, read-only comparison. The package snapshot and process snapshot are NOT atomic. */
final class OwnerPackages {
    private final int uid;
    private final String process;
    private final String name;
    private final String base;
    private final String[] splits;
    private final String[] paths;
    private final long version;

    private OwnerPackages(int uid, String process, ApplicationInfo app) {
        this.uid = uid;
        this.process = process;
        name = app.packageName;
        base = app.sourceDir;
        splits = app.splitNames.clone();
        paths = app.splitSourceDirs.clone();
        version = app.longVersionCode;
    }

    // Only the historical allowlist and exact split counts can reach the array copies.
    static OwnerPackages capture(int uid, String process, ApplicationInfo app) {
        if (!OwnerSnapshot.local(uid, process, app, app)) return null;
        return new OwnerPackages(uid, process, app);
    }

    boolean stillMatches(ApplicationInfo app) {
        return OwnerSnapshot.local(uid, process, app, app) && base.equals(app.sourceDir)
                && Arrays.equals(splits, app.splitNames) && Arrays.equals(paths, app.splitSourceDirs);
    }

    private boolean alone(Map<String, ? extends PackageState> packages, boolean expected) {
        boolean found = false;
        for (var entry : packages.entrySet()) {
            var state = entry.getValue();
            if (state == null || entry.getKey() == null || !entry.getKey().equals(state.getPackageName())) return false;
            boolean sameName = name.equals(entry.getKey());
            if (state.getAppId() == uid || sameName) {
                if (found || !expected || !sameName || state.getAppId() != uid) return false;
                found = true;
            }
        }
        return found == expected;
    }

    private boolean current(PackageState state) {
        if (state == null || !name.equals(state.getPackageName()) || state.getAppId() != uid
                || state.hasSharedUser() || state.isSystem() || state.isUpdatedSystemApp()
                || state.isPrivileged() || state.isApex() || state.isApkInUpdatedApex()
                || state.isPendingRestore() || state.isExternalStorage()
                || state.getVersionCode() != version || !"arm64-v8a".equals(state.getPrimaryCpuAbi())
                || !(state.getPath().getPath() + "/base.apk").equals(base)) return false;

        // Do not fall back to PackageUserState.DEFAULT (treated as installed).
        var user = state.getUserStates().get(UserHandle.USER_SYSTEM);
        if (user == null || !user.isInstalled() || user.isHidden() || user.isStopped()
                || user.isNotLaunched() || user.isSuspended() || user.isQuarantined()
                || user.isInstantApp() || user.getArchiveState() != null) return false;
        int enabled = user.getEnabledState();
        if (enabled != PackageManager.COMPONENT_ENABLED_STATE_DEFAULT
                && enabled != PackageManager.COMPONENT_ENABLED_STATE_ENABLED) return false;

        var pkg = state.getAndroidPackage();
        if (pkg == null || !pkg.isEnabled() || !pkg.isDeclaredHavingCode() || pkg.isDebuggable()
                || pkg.isTestOnly() || pkg.isPersistent() || pkg.getUid() != uid
                || state.isLeavingSharedUser() != pkg.isLeavingSharedUser()
                || !name.equals(pkg.getPackageName()) || !name.equals(pkg.getProcessName())
                || pkg.getTargetSdkVersion() != 37 || pkg.getLongVersionCode() != version
                || !base.equals(pkg.getBaseApkPath()) || !base.equals(pkg.getPath() + "/base.apk")
                || !Arrays.equals(splits, pkg.getSplitNames())
                || !Arrays.equals(paths, pkg.getSplitCodePaths())) return false;
        // Core declares an old shared name with a maxSdk cutoff. Check both the declaration
        // and the real assignment. Never infer current sharing from that string alone.
        if ("com.google.android.gms".equals(name)) {
            if (!pkg.isLeavingSharedUser() || !"com.google.uid.shared".equals(pkg.getSharedUserId()))
                return false;
        } else if (pkg.isLeavingSharedUser() || pkg.getSharedUserId() != null) return false;
        return OwnerSnapshot.signingFor(process, state.getSigningInfo())
                && OwnerSnapshot.signingFor(process, new SigningInfo(pkg.getSigningDetails()));
    }

    // All three maps must come from a single system-server snapshot.
    boolean reviewMaps(Map<String, ? extends PackageState> packages,
            Map<String, ? extends PackageState> disabled, Map<String, ? extends SharedUserApi> shared) {
        if (!alone(packages, true) || !alone(disabled, false)) return false;
        for (var identity : shared.values()) {
            if (identity == null || identity.getAppId() == uid) return false;
        }
        return current(packages.get(name));
    }

    // No snapshot objects escape. The caller owns close() including on errors.
    boolean review(UnfilteredSnapshot snapshot) {
        if (snapshot == null) return false;
        try {
            return reviewMaps(snapshot.getPackageStates(), snapshot.getDisabledSystemPackageStates(),
                    snapshot.getSharedUsers());
        } catch (RuntimeException unavailable) {
            return false;
        }
    }
}
