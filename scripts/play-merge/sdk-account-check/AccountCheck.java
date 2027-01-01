package org.redmagicworkstation.accountcheck;

import android.accounts.AccountManager;
import android.accounts.AuthenticatorDescription;
import android.content.ComponentName;
import android.content.Context;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.os.UserManager;

import java.security.NoSuchAlgorithmException;

/** Advisory snapshot only. Never authorize or route a request based on this result. */
public final class AccountCheck {
    private static final String CORE = "com.google.android.gms";
    private static final String AUTH = CORE + ".auth.account.authenticator.GoogleAccountAuthenticatorService";
    private AccountCheck() {}

    /** Pass the ordinary application's own Owner context. Returns no account or package data. */
    public static boolean matchesReviewedSetup(Context context) {
        try {
            UserManager users = context.getSystemService(UserManager.class);
            if (!users.isSystemUser() || !users.isUserUnlocked()) return false;
            PackageManager pm = context.getPackageManager();
            int uid = pm.getPackageUid(CORE, 0);
            PackageInfo first = Snapshot.installed(pm, uid, CORE);
            if (!Snapshot.reviewedSnapshot(first)) return false;
            AccountManager am = context.getSystemService(AccountManager.class);
            if (!registered(am) || !expectedService(pm, uid)) return false;
            PackageInfo last = Snapshot.installed(pm, uid, CORE);
            return Snapshot.reviewedSnapshot(last) && last.lastUpdateTime == first.lastUpdateTime
                    && registered(am) && expectedService(pm, uid) && users.isUserUnlocked();
        } catch (PackageManager.NameNotFoundException | NoSuchAlgorithmException | RuntimeException e) {
            return false;
        }
    }

    private static boolean registered(AccountManager am) {
        boolean found = false;
        for (AuthenticatorDescription entry : am.getAuthenticatorTypes()) {
            if (entry == null || entry.type == null) return false;
            if (!"com.google".equals(entry.type)) continue;
            if (found || !CORE.equals(entry.packageName) || !entry.customTokens) return false;
            found = true;
        }
        return found;
    }

    private static boolean expectedService(PackageManager pm, int uid)
            throws PackageManager.NameNotFoundException {
        // Nonexported. Inspect its declaration only. Never bind to or start this service.
        ServiceInfo s = pm.getServiceInfo(new ComponentName(CORE, AUTH), PackageManager.GET_META_DATA);
        return s.enabled && !s.exported && (s.flags & ServiceInfo.FLAG_ISOLATED_PROCESS) == 0
                && CORE.equals(s.packageName) && AUTH.equals(s.name)
                && (CORE + ".persistent").equals(s.processName)
                && s.applicationInfo.uid == uid && s.applicationInfo.enabled
                && CORE.equals(s.applicationInfo.packageName)
                && s.metaData.getInt(AccountManager.AUTHENTICATOR_META_DATA_NAME) == 0x7f19000e;
    }
}
