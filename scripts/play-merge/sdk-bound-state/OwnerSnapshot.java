// SPDX-License-Identifier: Apache-2.0
package android.app;

import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.Signature;
import android.content.pm.SigningInfo;
import android.os.Process;
import android.util.PackageUtils;

import java.util.Arrays;

/** Historical snapshot consistency only. No enrollment, IPC, loading, or permission changes. */
final class OwnerSnapshot {
    private static final String CORE = "com.google.android.gms";
    private static final String STORE = "com.android.vending";
    private static final int REQUIRED = ApplicationInfo.FLAG_INSTALLED | ApplicationInfo.FLAG_HAS_CODE;
    private static final int DENIED = ApplicationInfo.FLAG_SYSTEM | ApplicationInfo.FLAG_UPDATED_SYSTEM_APP
            | ApplicationInfo.FLAG_PERSISTENT | ApplicationInfo.FLAG_DEBUGGABLE | ApplicationInfo.FLAG_TEST_ONLY
            | ApplicationInfo.FLAG_SUSPENDED;
    private static final int PRIVATE_DENIED = ApplicationInfo.PRIVATE_FLAG_PRIVILEGED
            | ApplicationInfo.PRIVATE_FLAG_SIGNED_WITH_PLATFORM_KEY | ApplicationInfo.PRIVATE_FLAG_HIDDEN
            | ApplicationInfo.PRIVATE_FLAG_INSTANT | ApplicationInfo.PRIVATE_FLAG_STATIC_SHARED_LIBRARY;

    private static final String OLD = "f0fd6c5b410f25cb25c3b53346c8972fae30f8ee7411df910480ad6b2d60db83";
    private static final String MAIN = "7ce83c1b71f3d572fed04c8d40c5cb10ff75e6d87d9df6fbd53f0468c2905053";
    private static final String GMS = "5f2391277b1dbd489000467e4c2fa6af802430080457dce2f618992e9dfb5402";
    private static final OwnerSnapshot SERVICES = new OwnerSnapshot(CORE, 263234035,
            new String[]{OLD, MAIN, GMS}, new String[]{
                "AdsDynamite_installtime", "CronetDynamite_installtime", "DynamiteLoader_installtime",
                "DynamiteModulesA_installtime", "DynamiteModulesC_installtime",
                "GoogleCertificates_installtime", "MapsDynamite_installtime",
                "MeasurementDynamite_installtime", "config.en", "config.xxhdpi",
                "maps_core_dynamite_ondemand"});
    private static final OwnerSnapshot MARKET = new OwnerSnapshot(STORE, 85312740,
            new String[]{OLD, MAIN}, new String[]{"config.arm64_v8a", "config.en",
                "phonesky_data_loader", "phonesky_data_loader.config.arm64_v8a",
                "phonesky_webrtc_native_lib", "phonesky_webrtc_native_lib.config.arm64_v8a"});

    private final String name;
    private final int version;
    private final String[] history;
    private final String[] splits;

    private OwnerSnapshot(String name, int version, String[] history, String[] splits) {
        this.name = name;
        this.version = version;
        this.history = history;
        this.splits = splits;
    }

    private boolean sameSigning(SigningInfo info) {
        if (info == null || info.hasMultipleSigners() || !info.hasPastSigningCertificates()) return false;
        Signature[] current = info.getApkContentsSigners();
        Signature[] all = info.getSigningCertificateHistory();
        if (current == null || current.length != 1 || current[0] == null
                || all == null || all.length != history.length
                || !current[0].equals(all[history.length - 1])) return false;
        for (int i = 0; i < history.length; ++i) {
            if (all[i] == null || !history[i].equalsIgnoreCase(
                    PackageUtils.computeSha256Digest(all[i].toByteArray()))) return false;
        }
        return true;
    }

    private boolean ordinary(ApplicationInfo app, int uid, String path) {
        if (app == null || app.uid != uid || !app.enabled || app.isArchived || !name.equals(app.packageName)
                || !name.equals(app.processName) || app.targetSdkVersion != 37
                || app.longVersionCode != version || app.versionCode != version
                || (app.flags & (REQUIRED | DENIED)) != REQUIRED || (app.privateFlags & PRIVATE_DENIED) != 0
                || !"arm64-v8a".equals(app.primaryCpuAbi) || !path.equals(app.sourceDir)
                || !path.equals(app.publicSourceDir) || !Arrays.equals(app.splitNames, splits)
                || app.splitSourceDirs == null || app.splitSourceDirs.length != splits.length
                || !Arrays.equals(app.splitSourceDirs, app.splitPublicSourceDirs)) return false;
        String dir = path.substring(0, path.length() - "base.apk".length());
        for (int i = 0; i < splits.length; ++i) {
            if (!(dir + "split_" + splits[i] + ".apk").equals(app.splitSourceDirs[i])) return false;
        }
        return true;
    }

    private static OwnerSnapshot candidate(String process) {
        if (CORE.equals(process) || (CORE + ".persistent").equals(process)) return SERVICES;
        if (STORE.equals(process)) return MARKET;
        return null;
    }

    static boolean signingFor(String process, SigningInfo signing) {
        OwnerSnapshot candidate = candidate(process);
        return candidate != null && candidate.sameSigning(signing);
    }

    // Both launch snapshots can predate PM clearing FLAG_STOPPED. Require agreement
    // here and always check the current state separately in matches().
    static boolean local(int uid, String process, ApplicationInfo bound, ApplicationInfo loaded) {
        if (uid < Process.FIRST_APPLICATION_UID || uid > Process.LAST_APPLICATION_UID
                || bound == null || loaded == null
                || ((bound.flags ^ loaded.flags) & ApplicationInfo.FLAG_STOPPED) != 0) return false;
        OwnerSnapshot candidate = candidate(process);
        if (candidate == null) return false;
        String path = bound.sourceDir;
        return path != null && path.startsWith("/") && path.endsWith("/base.apk")
                && path.length() > 9 && !path.contains("//") && !path.contains("/../")
                && !path.contains("/./") && path.indexOf('\0') < 0
                && candidate.ordinary(bound, uid, path) && candidate.ordinary(loaded, uid, path);
    }

    // Feed only system-sourced process and package data. This comparison cannot authenticate a caller.
    static boolean matches(int uid, String process, String[] peers, ApplicationInfo bound,
            ApplicationInfo loaded, PackageInfo installed) {
        if (!local(uid, process, bound, loaded) || peers == null || peers.length != 1
                || installed == null || installed.sharedUserId != null) return false;
        OwnerSnapshot candidate = candidate(process);
        return candidate.name.equals(peers[0]) && candidate.name.equals(installed.packageName)
                && installed.getLongVersionCode() == candidate.version
                && Arrays.equals(installed.splitNames, candidate.splits)
                && candidate.ordinary(installed.applicationInfo, uid, bound.sourceDir)
                && (installed.applicationInfo.flags & ApplicationInfo.FLAG_STOPPED) == 0
                && candidate.sameSigning(installed.signingInfo);
    }
}
