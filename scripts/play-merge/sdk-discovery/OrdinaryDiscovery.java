// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.discovery;

import android.content.ContentProviderClient;
import android.content.Context;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.ProviderInfo;
import android.content.pm.Signature;
import android.os.Binder;
import android.os.Bundle;
import android.os.IBinder;
import android.os.Process;
import android.os.RemoteException;

import com.android.internal.gmscompat.IClientOfGmsCore2Gca;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

/** Host compilation only. No peer pin, entry call, role method, callback or retained Binder. */
final class OrdinaryDiscovery {
    private OrdinaryDiscovery() {}
    static final String PACKAGE = "app.grapheneos.gmscompat";
    static final String AUTHORITY = PACKAGE + ".RpcProvider";

    static boolean ready(Context context) {
        if (false) {
            try {
                // Enrollment deliberately absent. Only evaluate from a worker after client checks.
                byte[] pin = null;
                int uid = lookup(context.getPackageManager(), pin);
                if (uid < 0) return false;
                try (ContentProviderClient session = context.getContentResolver()
                        .acquireUnstableContentProviderClient(AUTHORITY)) {
                    if (session == null || uid != lookup(context.getPackageManager(), pin)) return false;
                    Bundle b = session.call("1", null, null);
                    if (uid != lookup(context.getPackageManager(), pin) || b == null
                            || b.size() != 1 || b.hasFileDescriptors()) return false;
                    return remote(b.getBinder("binder")) && uid == lookup(context.getPackageManager(), pin);
                }
            } catch (PackageManager.NameNotFoundException | RemoteException | RuntimeException missing) {
                return false;
            }
        }
        return false;
    }

    private static int lookup(PackageManager pm, byte[] pin) throws PackageManager.NameNotFoundException {
        if (pin == null || pin.length != 32) return -1;
        PackageInfo pkg = pm.getPackageInfo(PACKAGE, PackageManager.PackageInfoFlags.of(
                PackageManager.GET_SIGNING_CERTIFICATES | PackageManager.GET_PROVIDERS));
        ProviderInfo resolved = pm.resolveContentProvider(AUTHORITY, 0);
        if (resolved == null || resolved.applicationInfo == null || pm.isInstantApp(PACKAGE)) return -1;
        int uid = resolved.applicationInfo.uid;
        return PACKAGE.equals(pm.getNameForUid(uid)) && authentic(pkg, resolved, pm.getPackagesForUid(uid),
                Process.myUid(), pin) ? uid : -1;
    }

    private static boolean ordinary(int uid) {
        return uid >= Process.FIRST_APPLICATION_UID && uid <= Process.LAST_APPLICATION_UID;
    }

    private static boolean app(ApplicationInfo a, int uid, String path) {
        int required = ApplicationInfo.FLAG_INSTALLED | ApplicationInfo.FLAG_HAS_CODE;
        int denied = ApplicationInfo.FLAG_SYSTEM | ApplicationInfo.FLAG_UPDATED_SYSTEM_APP
                | ApplicationInfo.FLAG_DEBUGGABLE | ApplicationInfo.FLAG_TEST_ONLY
                | ApplicationInfo.FLAG_PERSISTENT | ApplicationInfo.FLAG_SUSPENDED;
        return a != null && a.uid == uid && PACKAGE.equals(a.packageName) && PACKAGE.equals(a.processName)
                && a.enabled && !a.isArchived && (a.flags & (required | denied)) == required
                && a.splitSourceDirs == null && path.equals(a.sourceDir);
    }

    private static boolean provider(ProviderInfo p, int uid, String path) {
        return p != null && AUTHORITY.equals(p.authority) && AUTHORITY.equals(p.name)
                && PACKAGE.equals(p.packageName) && PACKAGE.equals(p.processName)
                && p.enabled && p.exported && p.directBootAware && !p.multiprocess
                && p.readPermission == null && p.writePermission == null && !p.grantUriPermissions
                && app(p.applicationInfo, uid, path);
    }

    static boolean authentic(PackageInfo p, ProviderInfo resolved, String[] peers, int self, byte[] pin) {
        if (pin == null || pin.length != 32 || !ordinary(self) || p == null || !PACKAGE.equals(p.packageName)
                || p.getLongVersionCode() != 1009 || p.sharedUserId != null || p.splitNames != null
                || peers == null || peers.length != 1 || !PACKAGE.equals(peers[0])
                || p.providers == null || p.providers.length != 1 || p.applicationInfo == null
                || p.signingInfo == null || p.signingInfo.hasMultipleSigners()) return false;
        int uid = p.applicationInfo.uid;
        String path = p.applicationInfo.sourceDir;
        if (!ordinary(uid) || uid == self || path == null || path.isBlank() || !app(p.applicationInfo, uid, path)
                || !provider(p.providers[0], uid, path) || !provider(resolved, uid, path)) return false;
        Signature[] current = p.signingInfo.getApkContentsSigners();
        Signature[] history = p.signingInfo.getSigningCertificateHistory();
        if (current == null || current.length != 1 || current[0] == null
                || history == null || history.length != 1 || !current[0].equals(history[0])) return false;
        byte[] cert = current[0].toByteArray();
        try {
            return cert.length != 0 && MessageDigest.isEqual(pin, MessageDigest.getInstance("SHA-256").digest(cert));
        } catch (NoSuchAlgorithmException unavailable) {
            return false;
        }
    }

    static boolean remote(IBinder b) throws RemoteException {
        String expected = IClientOfGmsCore2Gca.DESCRIPTOR;
        if (b == null || b instanceof Binder || !b.isBinderAlive() || !b.pingBinder()
                || !expected.equals(b.getInterfaceDescriptor()) || b.queryLocalInterface(expected) != null) {
            return false;
        }
        IClientOfGmsCore2Gca client = IClientOfGmsCore2Gca.Stub.asInterface(b);
        return client != null && client.asBinder() == b && b.isBinderAlive();
    }
}
