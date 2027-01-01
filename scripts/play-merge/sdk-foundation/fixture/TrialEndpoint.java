// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.holderparser;

import android.app.ApplicationErrorReport;
import android.app.Notification;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.IBinder;
import android.os.Parcel;
import android.os.RemoteException;

import app.grapheneos.gmscompat.wire.IEmulatedSettingObserver;
import app.grapheneos.gmscompat.wire.IGca2Gms;
import app.grapheneos.gmscompat.wire.IGms2Gca;
import app.grapheneos.gmscompat.wire.fileservice.IFileProxyService;

import static org.redmagicworkstation.holderparser.StartupProvider.*;

final class TrialEndpoint extends IGms2Gca.Stub {
    private static final String HOLDER = "org.redmagicworkstation.deliverytrial.holder";
    private final Context owner;

    TrialEndpoint(Context ctx) { owner = ctx; }

    @Override public boolean onTransact(int code, Parcel data, Parcel reply, int flags)
            throws RemoteException {
        // Only the second AIDL method. Reject other app transactions before unmarshalling any arguments.
        if (code >= IBinder.FIRST_CALL_TRANSACTION && code <= IBinder.LAST_CALL_TRANSACTION
                && (code != IBinder.FIRST_CALL_TRANSACTION + 1 || (flags & IBinder.FLAG_ONEWAY) != 0
                    || reply == null)) throw denied();
        return super.onTransact(code, data, reply, flags);
    }

    @Override public long connect(String name, String process, IGca2Gms callback) {
        authorize(owner, name, false);
        // Process is a claimed label, never an identity. Do not call, retain or inspect the callback.
        if (!CLIENT.equals(process) || callback == null) throw denied();
        try {
            owner.getPackageManager().getPackageInfo(HOLDER, 0);
        } catch (PackageManager.NameNotFoundException absent) {
            throw new SecurityException("TRIAL_MISSING");
        }
        long token = Snapshot.read(owner);
        authorize(owner, name, false);
        return token;
    }

    @Override public long connectGmsCore(String n, IGca2Gms c, IFileProxyService f) { throw denied(); }
    @Override public int noteBinderUse(String p, int s, String i) { throw denied(); }
    @Override public void onPlayStorePendingUserAction(Intent i, String n) { throw denied(); }
    @Override public Intent maybeGetPlayStorePendingUserActionIntent() { throw denied(); }
    @Override public void showPlayStoreMissingObbPermissionNotification() { throw denied(); }
    @Override public void startActivityFromTheBackground(String n, PendingIntent i) { throw denied(); }
    @Override public void showGmsCoreMissingPermissionForNearbyShareNotification() { throw denied(); }
    @Override public void showGmsCoreMissingNearbyDevicesPermissionGeneric() { throw denied(); }
    @Override public void showMissingPostNotifsPermissionNotification(String p) { throw denied(); }
    @Override public void maybeShowContactsSyncNotification() { throw denied(); }
    @Override public void maybeShowGmsCoreRestrictedBackgroundDataNotif() { throw denied(); }
    @Override public void onUncaughtException(ApplicationErrorReport e) { throw denied(); }
    @Override public long requestConfigUpdate(String r) { throw denied(); }
    @Override public String privSettingsGetString(String n, String k) { throw denied(); }
    @Override public boolean privSettingsPutString(String n, String k, String v) { throw denied(); }
    @Override public boolean privSettingsPutStrings(String n, String[] k, String[] v) { throw denied(); }
    @Override public boolean privSettingsRegisterObserver(String n, String k, IEmulatedSettingObserver o) {
        throw denied();
    }
    @Override public void privSettingsUnregisterObserver(IEmulatedSettingObserver o) { throw denied(); }
    @Override public Notification getMediaProjectionNotification() { throw denied(); }
    @Override public void raisePackageToForeground(String p, long d, String r, int c) { throw denied(); }
    @Override public void maybeShowRcsRequirementsNotification(boolean t) { throw denied(); }
}
