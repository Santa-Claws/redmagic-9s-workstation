// SPDX-License-Identifier: Apache-2.0
package com.android.internal.gmscompat.review;

import android.app.Application;
import android.content.Context;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.content.pm.SigningInfo;
import android.os.Build;
import android.os.Process;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.regex.Pattern;

/** Local comparison only. Never use as peer authentication or a release decision. */
final class OwnerCaller {
    private static final String CORE = "com.google.android.gms";
    private static final String STORE = "com.android.vending";
    private static final String OLD = "f0fd6c5b410f25cb25c3b53346c8972fae30f8ee7411df910480ad6b2d60db83";
    private static final String MAIN = "7ce83c1b71f3d572fed04c8d40c5cb10ff75e6d87d9df6fbd53f0468c2905053";
    private static final String GMS = "5f2391277b1dbd489000467e4c2fa6af802430080457dce2f618992e9dfb5402";
    private static final int REQUIRED = ApplicationInfo.FLAG_INSTALLED | ApplicationInfo.FLAG_HAS_CODE;
    private static final int DENIED = ApplicationInfo.FLAG_SYSTEM | ApplicationInfo.FLAG_UPDATED_SYSTEM_APP
            | ApplicationInfo.FLAG_PERSISTENT | ApplicationInfo.FLAG_DEBUGGABLE | ApplicationInfo.FLAG_TEST_ONLY
            | ApplicationInfo.FLAG_SUSPENDED | ApplicationInfo.FLAG_EXTERNAL_STORAGE
            | ApplicationInfo.FLAG_IS_DATA_ONLY | ApplicationInfo.FLAG_FACTORY_TEST;

    private static final String[] SERVICES = {
        "AdsDynamite_installtime", "CronetDynamite_installtime", "DynamiteLoader_installtime",
        "DynamiteModulesA_installtime", "DynamiteModulesC_installtime", "GoogleCertificates_installtime",
        "MapsDynamite_installtime", "MeasurementDynamite_installtime", "config.en", "config.xxhdpi",
        "maps_core_dynamite_ondemand"
    };
    private static final String[] MARKET = {
        "config.arm64_v8a", "config.en", "phonesky_data_loader", "phonesky_data_loader.config.arm64_v8a",
        "phonesky_webrtc_native_lib", "phonesky_webrtc_native_lib.config.arm64_v8a"
    };

    private OwnerCaller() {}

    private static void require(boolean ok) {
        if (!ok) throw new SecurityException();
    }

    private static String hash(byte[] bytes) throws NoSuchAlgorithmException {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    private static void signer(SigningInfo info, String... pins) throws NoSuchAlgorithmException {
        require(!info.hasMultipleSigners() && info.hasPastSigningCertificates());
        Signature[] current = info.getApkContentsSigners();
        Signature[] history = info.getSigningCertificateHistory();
        require(current.length == 1 && history.length == pins.length
                && pins[pins.length - 1].equals(hash(current[0].toByteArray())));
        for (int i = 0; i < pins.length; i++) {
            require(pins[i].equals(hash(history[i].toByteArray())));
        }
    }

    private static void checkApp(ApplicationInfo a, int uid, String name, String path, String[] splits) {
        require(a.uid == uid && a.enabled && !a.isArchived && a.targetSdkVersion == 37
                && name.equals(a.packageName) && name.equals(a.processName)
                && (a.flags & (REQUIRED | DENIED)) == REQUIRED
                && path.equals(a.sourceDir) && path.equals(a.publicSourceDir)
                && Arrays.equals(a.splitNames, splits) && a.splitSourceDirs.length == splits.length
                && Arrays.equals(a.splitSourceDirs, a.splitPublicSourceDirs));
        String dir = path.substring(0, path.length() - "base.apk".length());
        for (int i = 0; i < splits.length; ++i) {
            require((dir + "split_" + splits[i] + ".apk").equals(a.splitSourceDirs[i]));
        }
    }

    /** Worker thread only. Compare within the same process. Never publish the result. */
    static String snapshot(Context ctx, String mainProcess) {
        try {
            boolean core = CORE.equals(mainProcess);
            int uid = Process.myUid();
            require(Build.VERSION.SDK_INT == 36 && "arm64-v8a".equals(Build.SUPPORTED_64_BIT_ABIS[0])
                    && (core || STORE.equals(mainProcess)) && uid >= Process.FIRST_APPLICATION_UID
                    && uid <= Process.LAST_APPLICATION_UID && Process.isApplicationUid(uid)
                    && !Process.isIsolated() && !Process.isSdkSandbox() && Process.is64Bit()
                    && mainProcess.equals(Process.myProcessName())
                    && mainProcess.equals(Application.getProcessName())
                    && mainProcess.equals(ctx.getPackageName()) && mainProcess.equals(ctx.getOpPackageName()));
            String path = ctx.getPackageCodePath();
            String token = "[A-Za-z0-9_-]{22}==";
            require(path.matches("/data/app/~~" + token + "/" + Pattern.quote(mainProcess)
                    + "-" + token + "/base[.]apk"));
            String[] splits = core ? SERVICES : MARKET;
            checkApp(ctx.getApplicationInfo(), uid, mainProcess, path, splits);

            PackageManager pm = ctx.getPackageManager();
            PackageInfo p = pm.getPackageInfo(mainProcess, PackageManager.PackageInfoFlags.of(
                    PackageManager.GET_SIGNING_CERTIFICATES));
            require(mainProcess.equals(p.packageName) && p.sharedUserId == null
                    && p.firstInstallTime > 0 && p.lastUpdateTime > 0
                    && p.getLongVersionCode() == (core ? 264032035L : 85354840L)
                    && Arrays.equals(splits, p.splitNames) && !pm.isInstantApp(mainProcess)
                    && pm.getPackageUid(mainProcess, 0) == uid
                    && mainProcess.equals(pm.getNameForUid(uid))
                    && Arrays.equals(pm.getPackagesForUid(uid), new String[]{mainProcess}));
            checkApp(p.applicationInfo, uid, mainProcess, path, splits);
            // The initial launch snapshot can predate the system clearing FLAG_STOPPED.
            require((p.applicationInfo.flags & ApplicationInfo.FLAG_STOPPED) == 0);
            if (core) signer(p.signingInfo, OLD, MAIN, GMS);
            else signer(p.signingInfo, OLD, MAIN);
            return hash(("1011|" + uid + "|" + path + "|" + p.getLongVersionCode() + "|"
                    + p.firstInstallTime + "|" + p.lastUpdateTime).getBytes(StandardCharsets.UTF_8));
        } catch (RuntimeException | PackageManager.NameNotFoundException | NoSuchAlgorithmException e) {
            throw new SecurityException();
        }
    }
}
