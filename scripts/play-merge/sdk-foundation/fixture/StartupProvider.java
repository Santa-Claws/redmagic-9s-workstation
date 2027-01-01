// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.holderparser;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.PermissionInfo;
import android.database.Cursor;
import android.net.Uri;
import android.os.Binder;
import android.os.Build;
import android.os.Bundle;
import android.os.Process;
import android.os.UserHandle;

/** Disposable endpoint discovery. The negative control can get a handle but cannot use it. */
public final class StartupProvider extends ContentProvider {
    static final String CLIENT = "org.redmagicworkstation.startupclient";
    private static final String SERVER = "org.redmagicworkstation.holderparser";
    private static final String PERMISSION = SERVER + ".STARTUP_TRIAL";

    static SecurityException denied() { return new SecurityException("TRIAL_DENIED"); }

    static void authorize(Context ctx, String name, boolean discovery) {
        final int uid = Binder.getCallingUid();
        if ((!CLIENT.equals(name) && !(discovery && (CLIENT + ".wrong").equals(name)))
                || Build.VERSION.SDK_INT != 36 || !SERVER.equals(ctx.getPackageName())
                || !Process.myUserHandle().equals(UserHandle.getUserHandleForUid(0))
                || uid == Process.myUid() || !Process.isApplicationUid(uid)
                || !Process.myUserHandle().equals(UserHandle.getUserHandleForUid(uid))
                || ctx.checkCallingPermission(PERMISSION) != PackageManager.PERMISSION_GRANTED) {
            throw denied();
        }
        PackageManager pm = ctx.getPackageManager();
        try {
            PermissionInfo grant = pm.getPermissionInfo(PERMISSION, 0);
            PackageInfo caller = pm.getPackageInfo(name, 0);
            String[] names = pm.getPackagesForUid(uid);
            if (!SERVER.equals(grant.packageName) || grant.protectionLevel != PermissionInfo.PROTECTION_SIGNATURE
                    || names == null || names.length != 1 || !name.equals(names[0])
                    || caller.sharedUserId != null || caller.applicationInfo.uid != uid
                    || !caller.applicationInfo.enabled || !name.equals(caller.applicationInfo.processName)
                    || pm.checkSignatures(SERVER, name) != PackageManager.SIGNATURE_MATCH) {
                throw denied();
            }
        } catch (PackageManager.NameNotFoundException missing) {
            throw denied();
        }
    }

    @Override public boolean onCreate() { return true; }

    @Override public Bundle call(String method, String arg, Bundle extras) {
        if (!"startup".equals(method) || arg != null || extras != null) throw denied();
        Context ctx = getContext();
        authorize(ctx, getCallingPackage(), true);
        Bundle result = new Bundle(1);
        result.putBinder("endpoint", new TrialEndpoint(ctx));
        return result;
    }

    @Override public Cursor query(Uri uri, String[] projection, String selection, String[] args, String order) {
        throw denied();
    }
    @Override public String getType(Uri uri) { throw denied(); }
    @Override public Uri insert(Uri uri, ContentValues values) { throw denied(); }
    @Override public int update(Uri uri, ContentValues values, String selection, String[] args) { throw denied(); }
    @Override public int delete(Uri uri, String selection, String[] args) { throw denied(); }
}
