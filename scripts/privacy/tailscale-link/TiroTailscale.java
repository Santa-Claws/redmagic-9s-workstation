// SPDX-License-Identifier: Apache-2.0
package com.android.settings.datausage;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.net.Uri;
import android.os.Process;
import android.os.UserManager;
import android.widget.Toast;

import androidx.preference.Preference;

import com.android.settings.R;

/** Opens a fixed Tailscale page. Does not send a target app, query routes or change policy. */
final class TiroTailscale {
    private static final String CLIENT = "com.tailscale.ipn";
    private static final String PAGE = "tailscale://navigate/settings";
    private static final String SIGNER =
            "5cdb295551bfe1a087fed6acda07141c6c929fa7c29bd273a7092813acc434bf";
    private static final long MIN_REVIEWED = 299575270L;

    private TiroTailscale() {}

    private static boolean ownerApp(int uid) {
        return uid >= Process.FIRST_APPLICATION_UID && uid <= Process.LAST_APPLICATION_UID;
    }

    private static Intent destination(Activity activity, int uid) {
        if (activity == null || activity.isFinishing() || activity.isDestroyed()
                || !ownerApp(uid) || Process.myUserHandle().getIdentifier() != 0) return null;
        try {
            UserManager um = activity.getSystemService(UserManager.class);
            if (um == null || !um.isUserUnlocked()
                    || um.hasUserRestriction(UserManager.DISALLOW_CONFIG_VPN)) return null;
            PackageManager pm = activity.getPackageManager();
            PackageInfo pkg = pm.getPackageInfo(CLIENT, 0);
            if (pkg == null || !CLIENT.equals(pkg.packageName) || pkg.applicationInfo == null
                    || !pkg.applicationInfo.enabled || !ownerApp(pkg.applicationInfo.uid)
                    || pkg.applicationInfo.uid == uid || pkg.getLongVersionCode() < MIN_REVIEWED
                    || !pm.hasSigningCertificate(CLIENT, java.util.HexFormat.of().parseHex(SIGNER),
                            PackageManager.CERT_INPUT_SHA256)) return null;
            Intent link = new Intent(Intent.ACTION_VIEW, Uri.parse(PAGE)).setPackage(CLIENT);
            ResolveInfo resolved = pm.resolveActivity(link, PackageManager.MATCH_DEFAULT_ONLY);
            ActivityInfo info = resolved == null ? null : resolved.activityInfo;
            if (info == null || !info.enabled || !info.exported || info.permission != null
                    || !CLIENT.equals(info.packageName) || info.applicationInfo == null
                    || !info.applicationInfo.enabled || info.applicationInfo.uid != pkg.applicationInfo.uid
                    || !(CLIENT + ".MainActivity").equals(info.name)) return null;
            return link.setClassName(CLIENT, info.name);
        } catch (PackageManager.NameNotFoundException | SecurityException unavailable) {
            return null;
        }
    }

    static void bind(Activity activity, Preference row, int uid, boolean hasInternet) {
        if (row == null) return;
        row.setOnPreferenceClickListener(null);
        row.setVisible(false);
        if (!hasInternet || destination(activity, uid) == null) return;
        row.setOnPreferenceClickListener(pref -> {
            Intent link = destination(activity, uid);
            if (link != null) {
                try {
                    activity.startActivity(link);
                    return true;
                } catch (SecurityException | ActivityNotFoundException removed) {
                    // Do not fall back to a browser, chooser or implicit intent.
                }
            }
            pref.setOnPreferenceClickListener(null);
            pref.setVisible(false);
            if (!activity.isFinishing() && !activity.isDestroyed()) {
                Toast.makeText(activity, R.string.tiro_ts_missing, Toast.LENGTH_SHORT).show();
            }
            return true;
        });
        row.setVisible(true);
    }
}
