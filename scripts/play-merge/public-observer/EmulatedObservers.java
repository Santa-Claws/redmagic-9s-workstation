package com.android.internal.gmscompat;

import android.app.compat.gms.GmsCompat;
import android.database.ContentObserver;
import android.net.Uri;
import android.os.Binder;
import android.os.Process;
import android.os.RemoteException;
import android.os.UserHandle;
import android.provider.Settings;
import android.util.Log;

import java.util.ArrayList;
import java.util.List;

/** @hide Process-local bridge. No private observer binder crosses the boundary. */
final class EmulatedObservers {
    private static final ArrayList<Callback> entries = new ArrayList<>();

    private static final class Callback extends IEmulatedSettingObserver.Stub {
        // All state guarded by entries. Cancellation drops strong application references.
        ContentObserver target;
        Uri uri;
        boolean active;
        Callback(ContentObserver target, Uri uri) {
            this.target = target;
            this.uri = uri;
        }

        @Override public void changed(int ownerUid) {
            int caller = Binder.getCallingUid();
            if (!GmsCompat.isEnabled() || ownerUid != Process.myUid()) return;
            long identity = Binder.clearCallingIdentity();
            try {
                if (!GmsCompatLib.isTrustedCompanion(GmsCompat.appContext(), caller)) return;
                ContentObserver observer;
                Uri local;
                synchronized (entries) {
                    if (!active) return;
                    observer = target;
                    local = uri;
                }
                // ContentObserver handles its own executor. Never call it while holding entries.
                observer.dispatchChange(false, local);
            } catch (RuntimeException failure) {
                Log.w("GmsCompat", "Emulated setting delivery failed");
            } finally {
                Binder.restoreCallingIdentity(identity);
            }
        }

        void cancelLocked() {
            active = false;
            target = null;
            uri = null;
        }

        void detach() {
            try {
                GmsCompatApp.iGms2Gca().privSettingsUnregisterObserver(this);
            } catch (RemoteException | RuntimeException failure) {
                // Already locally detached. Death cleanup bounds residual remote state.
                Log.w("GmsCompat", "Emulated setting detach failed");
            }
        }
    }

    // True means the URI is consumed, including rejection. Never retry a failed
    // emulated registration with the real settings provider.
    static boolean intercept(Uri uri, ContentObserver observer, int userHandle) {
        if (!"content".equals(uri.getScheme()) || !"settings".equals(uri.getAuthority())) return false;
        List<String> segments = uri.getPathSegments();
        if (segments.isEmpty()) return false;
        String ns = segments.get(0);
        if (!"global".equals(ns) && !"secure".equals(ns)) return false;
        if (segments.size() != 2 || uri.getQuery() != null || uri.getFragment() != null) return true;
        String key = segments.get(1);
        if (!key.matches("[A-Za-z0-9_.:-]{1,256}")) return true;
        if ("global".equals(ns) ? Settings.Global.isKnownKey(key) : Settings.Secure.isKnownKey(key)) {
            return false;
        }
        if (userHandle != UserHandle.USER_SYSTEM || UserHandle.myUserId() != userHandle) return true;
        Uri local = Settings.NameValueTable.getUriFor(Uri.parse("content://settings/" + ns), key);
        Callback entry;
        synchronized (entries) {
            int count = 0;
            for (Callback other : entries) {
                if (other.target != observer) continue;
                if (other.uri.equals(local)) return true;
                count++;
            }
            if (count >= 64 || entries.size() >= 128) return true;
            entry = new Callback(observer, local);
            entries.add(entry);
        }
        boolean registered = false;
        try {
            registered = GmsCompatApp.iGms2Gca().privSettingsRegisterObserver(ns, key, entry);
        } catch (RemoteException | RuntimeException failure) {
            Log.w("GmsCompat", "Emulated setting registration failed");
        }
        synchronized (entries) {
            if (registered && entry.target != null) {
                entry.active = true;
                return true;
            }
            entries.remove(entry);
            entry.cancelLocked();
        }
        // Cancellation may have won while the remote registration was in flight.
        // A lost reply may also leave a successfully installed remote token.
        entry.detach();
        return true;
    }

    static void unregister(ContentObserver observer) {
        ArrayList<Callback> removed = new ArrayList<>();
        synchronized (entries) {
            for (int i = entries.size() - 1; i >= 0; i--) {
                Callback entry = entries.get(i);
                if (entry.target != observer) continue;
                entries.remove(i);
                if (entry.active) removed.add(entry);
                entry.cancelLocked();
            }
        }
        for (Callback entry : removed) entry.detach();
    }
}
