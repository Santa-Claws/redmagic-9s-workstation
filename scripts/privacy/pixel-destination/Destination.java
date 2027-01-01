package org.redmagicworkstation.pixelshare;

import android.content.*;
import android.content.pm.*;
import android.net.Uri;
import android.os.Process;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.List;

/** Host prototype only. No installed-app discovery or trust roots in the existing sender. */
final class Destination {
    static final String PACKAGE = "com.instagram.android";
    private final byte[] certificate;
    private final String activity;

    // In an integrated variant both inputs must be independently reviewed build constants.
    Destination(byte[] sha256, String activity) {
        if (sha256 == null || sha256.length != 32 || activity == null || activity.isEmpty())
            throw new IllegalArgumentException();
        this.certificate = sha256.clone();
        this.activity = activity;
    }

    static Intent probe() {
        return new Intent(Intent.ACTION_SEND).setPackage(PACKAGE).setType(CopyProvider.MIME);
    }

    boolean accepts(PackageInfo pkg, int uid) {
        if (pkg == null || !PACKAGE.equals(pkg.packageName) || pkg.sharedUserId != null
                || uid < Process.FIRST_APPLICATION_UID || uid > Process.LAST_APPLICATION_UID
                || pkg.signingInfo == null || !enabled(pkg.applicationInfo, uid)) return false;
        Signature[] current = pkg.signingInfo.getApkContentsSigners();
        if (current == null || current.length != 1 || current[0] == null) return false;
        try {
            return MessageDigest.isEqual(certificate,
                    MessageDigest.getInstance("SHA-256").digest(current[0].toByteArray()));
        } catch (NoSuchAlgorithmException unavailable) {
            return false;
        }
    }

    private static boolean enabled(ApplicationInfo app, int uid) {
        int refused = ApplicationInfo.FLAG_SYSTEM | ApplicationInfo.FLAG_UPDATED_SYSTEM_APP
                | ApplicationInfo.FLAG_SUSPENDED;
        return app != null && app.uid == uid && PACKAGE.equals(app.packageName) && app.enabled
                && (app.flags & (refused | ApplicationInfo.FLAG_INSTALLED)) == ApplicationInfo.FLAG_INSTALLED;
    }

    Intent prepare(Context ctx, byte[] reviewed) throws PackageManager.NameNotFoundException {
        PackageManager pm = ctx.getPackageManager();
        List<ResolveInfo> matches = pm.queryIntentActivities(probe(), PackageManager.MATCH_DEFAULT_ONLY);
        return explicit(ctx, pm.getPackageInfo(PACKAGE, PackageManager.GET_SIGNING_CERTIFICATES),
                matches, reviewed);
    }

    Intent explicit(Context ctx, PackageInfo pkg, List<ResolveInfo> matches, byte[] reviewed) {
        if (pkg == null || pkg.applicationInfo == null || !accepts(pkg, pkg.applicationInfo.uid)
                || matches == null || reviewed == null || reviewed.length == 0) return null;
        boolean found = false;
        for (ResolveInfo result : matches) {
            ActivityInfo info = result == null ? null : result.activityInfo;
            if (info == null || !PACKAGE.equals(info.packageName)
                    || !enabled(info.applicationInfo, pkg.applicationInfo.uid)) return null;
            if (!activity.equals(info.name)) continue;
            if (found || !info.enabled || !info.exported || info.permission != null
                    || info.targetActivity != null) return null;
            found = true;
        }
        if (!found) return null;
        Uri copy = CopyProvider.publishDirect(ctx, reviewed, this, pkg.applicationInfo.uid);
        Intent send = probe().setClassName(PACKAGE, activity)
                .putExtra(Intent.EXTRA_STREAM, copy).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        send.setClipData(new ClipData(null, new String[]{CopyProvider.MIME}, new ClipData.Item(copy)));
        return send;
    }
}
