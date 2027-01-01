// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.holdercheck;

import android.content.Context;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.content.pm.SigningInfo;
import java.io.File;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.Enumeration;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/** Only the independently authenticated offline v179 snapshot. No policy activation. */
final class PinnedHolder {
    private static final int APK_SIZE = 24755;
    private static final int CONFIG_SIZE = 13869;
    private static final String NAME = "app.grapheneos.gmscompat.config";
    private static final String APK =
            "4a6d49e99c7b72b4d780780da40aec87a992fcba810b1aa30cb1ab64b61e5ee4";
    private static final String CONFIG =
            "696e2af0cfd9ecdbd38266e4e06d182014b1b33b51f1197c8737a9cd1278d2fd";
    private static final String SIGNER =
            "6ebb65c5daa95641f7a774ea35d26ff251575cb32e34a8a5d655b2742b57321f";

    private PinnedHolder() {}

    private static void require(boolean ok) {
        if (!ok) throw new SecurityException("Unverified holder");
    }

    private static void digest(byte[] bytes, String pin) throws Exception {
        require(MessageDigest.isEqual(MessageDigest.getInstance("SHA-256").digest(bytes),
                HexFormat.of().parseHex(pin)));
    }

    private static byte[] read(InputStream in, int length, String pin) throws Exception {
        try (in) {
            byte[] data = in.readNBytes(length + 1);
            require(data.length == length);
            digest(data, pin);
            return data;
        }
    }

    private static void signer(SigningInfo signing) throws Exception {
        require(signing != null && signing.getSchemeVersion() == SigningInfo.VERSION_SIGNING_BLOCK_V2
                && !signing.hasMultipleSigners() && !signing.hasPastSigningCertificates());
        Signature[] certs = signing.getApkContentsSigners();
        require(certs != null && certs.length == 1);
        digest(certs[0].toByteArray(), SIGNER);
    }

    private static void archive(PackageManager pm, File file) throws Exception {
        String path = file.getAbsolutePath();
        SigningInfo verified = PackageManager.getVerifiedSigningInfo(path,
                SigningInfo.VERSION_SIGNING_BLOCK_V2);
        signer(verified);
        long flags = PackageManager.GET_SIGNING_CERTIFICATES | PackageManager.GET_PERMISSIONS
                | PackageManager.GET_ACTIVITIES | PackageManager.GET_RECEIVERS
                | PackageManager.GET_PROVIDERS | PackageManager.GET_SERVICES
                | PackageManager.GET_INSTRUMENTATION;
        PackageInfo info = pm.getPackageArchiveInfo(path, PackageManager.PackageInfoFlags.of(flags));
        require(info != null && NAME.equals(info.packageName) && info.getLongVersionCode() == 179
                && "179".equals(info.versionName) && info.sharedUserId == null);
        signer(info.signingInfo);
        require(verified.signersMatchExactly(info.signingInfo));
        ApplicationInfo app = info.applicationInfo;
        require(app != null && NAME.equals(app.packageName) && app.minSdkVersion == 32
                && app.targetSdkVersion == 37 && (app.flags & ApplicationInfo.FLAG_HAS_CODE) == 0);
        for (Object[] group : new Object[][] {info.splitNames, info.permissions, info.requestedPermissions,
                info.activities, info.receivers, info.services, info.providers, info.instrumentation}) {
            require(group == null || group.length == 0);
        }
    }

    private static byte[] payload(File file) throws Exception {
        try (ZipFile zip = new ZipFile(file)) {
            HashSet<String> names = new HashSet<>();
            Enumeration<? extends ZipEntry> entries = zip.entries();
            while (entries.hasMoreElements()) {
                ZipEntry entry = entries.nextElement();
                String n = entry.getName();
                require(names.add(n) && !entry.isDirectory() && !n.startsWith("/")
                        && !n.contains("..") && !n.contains("\\") && !n.endsWith(".dex")
                        && !n.endsWith(".so") && names.size() <= 13);
            }
            ZipEntry cfg = zip.getEntry("gmscompat_config");
            require(names.size() == 13 && cfg != null && cfg.getSize() == CONFIG_SIZE);
            return read(zip.getInputStream(cfg), CONFIG_SIZE, CONFIG);
        }
    }

    // The caller never supplies a pathname, URL, parcel, package name or a pin.
    // The private cache entry exists only while Android verifies this signed snapshot.
    static byte[] readSnapshot(Context ctx) throws Exception {
        byte[] apk = read(ctx.getAssets().open("holder.bin"), APK_SIZE, APK);
        File file = File.createTempFile("policy-", ".apk", ctx.getCacheDir());
        try {
            try (OutputStream out = Files.newOutputStream(file.toPath())) {
                require(file.setReadOnly());
                out.write(apk);
            }
            read(Files.newInputStream(file.toPath()), APK_SIZE, APK);
            archive(ctx.getPackageManager(), file);
            byte[] cfg = payload(file);
            read(Files.newInputStream(file.toPath()), APK_SIZE, APK);
            return cfg;
        } finally {
            Files.delete(file.toPath());
        }
    }
}
