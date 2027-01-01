package app.grapheneos.gmscompat;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;

/** A stand-alone experiment. No App initialization, storage, notification or service. */
public final class RpcProvider extends ContentProvider {
    @Override public boolean onCreate() {
        return true;
    }

    @Override public Bundle call(String authority, String method, String arg, Bundle extras) {
        Context ctx = getContext();
        if (ctx == null || !(ctx.getPackageName() + ".RpcProvider").equals(authority)
                || arg != null || extras != null || !("0".equals(method) || "1".equals(method))) {
            throw new SecurityException("RPC_SHAPE");
        }
        String caller = getCallingPackage();
        if (caller == null) throw new SecurityException("RPC_CALLER");
        if ("0".equals(method)) {
            try {
                SdkIdentity.requireRole(ctx, caller);
            } catch (SecurityException denied) {
                throw new SecurityException("RPC_ROLE");
            }
            throw new SecurityException("RPC_DISABLED");
        }
        String checked = SdkIdentity.requireClient(ctx, caller);
        return Receipt.forClient(ctx, checked);
    }

    @Override public Bundle call(String method, String arg, Bundle extras) {
        throw new SecurityException("RPC_AUTHORITY");
    }

    @Override public String getType(Uri uri) { return null; }

    @Override public Cursor query(Uri uri, String[] projection, String filter, String[] args, String sort) {
        throw new UnsupportedOperationException();
    }

    @Override public Uri insert(Uri uri, ContentValues values) { throw new UnsupportedOperationException(); }
    @Override public int delete(Uri uri, String filter, String[] args) { throw new UnsupportedOperationException(); }
    @Override public int update(Uri uri, ContentValues values, String filter, String[] args) {
        throw new UnsupportedOperationException();
    }
}
