// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.clientpair.receiver;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.os.Binder;
import android.os.Build;
import android.os.Bundle;

public final class RpcProvider extends ContentProvider {
    static final String CLIENT = "org.redmagicworkstation.clientpair.client";
    static final String SERVER = "org.redmagicworkstation.clientpair.receiver";
    static SecurityException denied() { return new SecurityException("TRIAL_DENIED"); }

    static int caller(Context ctx, String name) {
        if (!CLIENT.equals(name) || !SERVER.equals(ctx.getPackageName()) || Build.VERSION.SDK_INT != 36) {
            throw denied();
        }
        int uid = Binder.getCallingUidOrThrow();
        Peer.require(ctx, uid, name);
        return uid;
    }

    @Override public boolean onCreate() { return true; }

    @Override public Bundle call(String authority, String method, String arg, Bundle extras) {
        if (!(SERVER + ".RpcProvider").equals(authority) || !"1".equals(method)
                || arg != null || extras != null) throw denied();
        Context context = getContext();
        int uid = caller(context, getCallingPackage());
        Bundle result = new Bundle(1);
        result.putBinder("binder", new Endpoint(context, uid));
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
