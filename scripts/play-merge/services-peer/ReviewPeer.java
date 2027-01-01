// SPDX-License-Identifier: Apache-2.0
package com.android.internal.gmscompat.review;

import android.content.Context;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.content.pm.Signature;
import android.content.pm.SigningInfo;
import android.os.Process;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.io.File;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;

/** Worker-only comparison for one ReviewSession. No reviewed service exists. */
final class ReviewPeer implements ReviewSession.Checks {
    private static final String SERVER = ReviewSession.TARGET.getPackageName();
    private static final String HOLDER = ReviewSession.HOLDER;
    private static final String SERVER_SIGNER = "";
    private static final String SERVER_APK = "";
    private static final int SERVER_SIZE = 0;
    private static final String HOLDER_SIGNER =
            "6ebb65c5daa95641f7a774ea35d26ff251575cb32e34a8a5d655b2742b57321f";
    private static final String HOLDER_APK =
            "4a6d49e99c7b72b4d780780da40aec87a992fcba810b1aa30cb1ab64b61e5ee4";
    private static final int HOLDER_SIZE = 24755;
    private static final int QUERY = PackageManager.GET_SIGNING_CERTIFICATES
            | PackageManager.GET_PERMISSIONS | PackageManager.GET_SERVICES
            | PackageManager.GET_ACTIVITIES | PackageManager.GET_RECEIVERS
            | PackageManager.GET_PROVIDERS | PackageManager.GET_INSTRUMENTATION
            | PackageManager.MATCH_DISABLED_COMPONENTS;
    private static final int DENY = ApplicationInfo.FLAG_SYSTEM | ApplicationInfo.FLAG_UPDATED_SYSTEM_APP
            | ApplicationInfo.FLAG_PERSISTENT | ApplicationInfo.FLAG_DEBUGGABLE
            | ApplicationInfo.FLAG_TEST_ONLY | ApplicationInfo.FLAG_SUSPENDED
            | ApplicationInfo.FLAG_EXTERNAL_STORAGE | ApplicationInfo.FLAG_IS_DATA_ONLY
            | ApplicationInfo.FLAG_FACTORY_TEST;

    private static void require(boolean ok) {
        if (!ok) throw new SecurityException();
    }

    private static String hash(byte[] bytes) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    private static void service(ServiceInfo s, int uid, String path) {
        require(SERVER.equals(s.packageName) && ReviewSession.TARGET.getClassName().equals(s.name)
                && SERVER.equals(s.processName) && s.enabled && s.exported && !s.directBootAware
                && s.flags == 0 && s.permission == null && s.getForegroundServiceType() == 0);
        checkApp(s.applicationInfo, true, SERVER, uid, path);
    }

    private static void checkApp(ApplicationInfo a, boolean server, String name, int uid, String path) {
        require(a.uid == uid && name.equals(a.packageName) && name.equals(a.processName)
                && a.enabled && !a.isArchived && a.permission == null
                && (a.flags & (ApplicationInfo.FLAG_INSTALLED | DENY)) == ApplicationInfo.FLAG_INSTALLED
                && ((a.flags & ApplicationInfo.FLAG_HAS_CODE) != 0) == server
                && (!server || (a.flags & (ApplicationInfo.FLAG_STOPPED | ApplicationInfo.FLAG_ALLOW_BACKUP)) == 0)
                && a.minSdkVersion == (server ? 36 : 32) && a.targetSdkVersion == (server ? 36 : 37)
                && a.splitNames == null && a.splitSourceDirs == null && a.splitPublicSourceDirs == null
                && path.equals(a.sourceDir) && path.equals(a.publicSourceDir));
    }

    private static String inspect(PackageManager pm, boolean server, int uid) throws Exception {
        String name = server ? SERVER : HOLDER;
        PackageInfo p = pm.getPackageInfo(name, PackageManager.PackageInfoFlags.of(QUERY));
        require(name.equals(p.packageName) && p.sharedUserId == null && !pm.isInstantApp(name)
                && name.equals(pm.getNameForUid(uid))
                && Arrays.equals(pm.getPackagesForUid(uid), new String[]{name})
                && pm.getPackageUid(name, 0) == uid && p.firstInstallTime > 0 && p.lastUpdateTime > 0
                && p.getLongVersionCode() == (server ? 1011 : 179)
                && (server || "179".equals(p.versionName)));
        for (Object[] group : new Object[][] {p.splitNames, p.permissions, p.requestedPermissions,
                p.activities, p.receivers, p.providers, p.instrumentation}) {
            require(group == null || group.length == 0);
        }
        String path = p.applicationInfo.sourceDir;
        require(path.startsWith("/") && path.endsWith("/base.apk") && !path.contains("|")
                && path.equals(new File(path).getCanonicalPath()));
        checkApp(p.applicationInfo, server, name, uid, path);
        if (server) {
            require(p.services != null && p.services.length == 1);
            service(p.services[0], uid, path);
            service(pm.getServiceInfo(ReviewSession.TARGET, 0), uid, path);
        } else {
            require(p.services == null || p.services.length == 0);
        }
        SigningInfo signing = p.signingInfo;
        require(!signing.hasMultipleSigners() && !signing.hasPastSigningCertificates()
                && signing.getSchemeVersion() == (server ? SigningInfo.VERSION_SIGNING_BLOCK_V3
                        : SigningInfo.VERSION_SIGNING_BLOCK_V2));
        Signature[] certs = signing.getApkContentsSigners();
        require(certs.length == 1 && hash(certs[0].toByteArray()).equals(server ? SERVER_SIGNER : HOLDER_SIGNER));
        int length = server ? SERVER_SIZE : HOLDER_SIZE;
        try (InputStream in = Files.newInputStream(new File(path).toPath(), LinkOption.NOFOLLOW_LINKS)) {
            byte[] bytes = in.readNBytes(length + 1);
            require(bytes.length == length && hash(bytes).equals(server ? SERVER_APK : HOLDER_APK));
        }
        return "|" + uid + "|" + path + "|" + p.firstInstallTime + "|" + p.lastUpdateTime;
    }

    @Override public String snapshot(Context ctx, String process) {
        require(SERVER_SIZE > 0 && SERVER_SIZE <= 4 * 1024 * 1024 && SERVER_APK.length() == 64
                && SERVER_SIGNER.length() == 64 && !SERVER_SIGNER.equals(HOLDER_SIGNER));
        String local = OwnerCaller.snapshot(ctx, process);
        try {
            PackageManager pm = ctx.getPackageManager();
            // Public API 36 asks the system directly. A cached PackageInfo alone can be stale.
            require(!pm.isPackageStopped(SERVER));
            int server = pm.getPackageUid(SERVER, 0);
            int holder = pm.getPackageUid(HOLDER, 0);
            require(server != holder);
            for (int uid : new int[]{server, holder}) {
                require(uid != Process.myUid() && uid >= Process.FIRST_APPLICATION_UID
                        && uid <= Process.LAST_APPLICATION_UID && Process.isApplicationUid(uid));
            }
            String state = local + inspect(pm, true, server) + inspect(pm, false, holder);
            require(!pm.isPackageStopped(SERVER));
            return hash(state.getBytes(StandardCharsets.UTF_8));
        } catch (Exception unavailable) {
            throw new SecurityException();
        }
    }
}
