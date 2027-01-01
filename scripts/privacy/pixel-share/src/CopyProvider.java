package org.redmagicworkstation.pixelshare;

import android.content.*;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.*;
import android.os.storage.StorageManager;
import android.provider.OpenableColumns;
import android.system.ErrnoException;
import android.system.OsConstants;
import java.io.*;
import java.util.UUID;

/** The manifest requires an exact Android URI grant from another UID. */
public final class CopyProvider extends ContentProvider {
    static final long TTL = 120000;
    static final String MIME = "image/png";
    private static Uri active;
    private static byte[] image;
    private static long deadline;

    static synchronized Uri publish(Context context, byte[] png) {
        if (active != null) stop(context, active);
        final Uri uri = Uri.parse("content://org.redmagicworkstation.pixelshare.copy/" + UUID.randomUUID());
        Handler handler = new Handler(Looper.getMainLooper());
        if (!handler.postDelayed(() -> stop(context, uri), TTL)) throw new IllegalStateException();
        deadline = SystemClock.elapsedRealtime() + TTL;
        image = png;
        active = uri;
        return uri;
    }

    static synchronized void stop(Context context, Uri uri) {
        if (uri == null || !uri.equals(active)) return;
        active = null;
        image = null;
        try {
            context.revokeUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION);
        } catch (SecurityException ignored) {
            // The token is already invalid. No further reads can be served here.
        }
    }

    static synchronized int size(Uri uri) {
        if (uri == null || !uri.equals(active) || SystemClock.elapsedRealtime() >= deadline) return -1;
        return image.length;
    }

    static final class Read extends ProxyFileDescriptorCallback {
        private final Uri uri;
        Read(Uri uri) { this.uri = uri; }
        @Override public long onGetSize() throws ErrnoException {
            int length = size(uri);
            if (length < 0) throw new ErrnoException("size", OsConstants.ENOENT);
            return length;
        }
        @Override public int onRead(long pos, int count, byte[] dest) throws ErrnoException {
            synchronized (CopyProvider.class) {
                long length = onGetSize();
                if (pos < 0 || count < 0 || count > dest.length)
                    throw new ErrnoException("read", OsConstants.EINVAL);
                if (pos >= length) return 0;
                int n = (int) Math.min(length - pos, count);
                System.arraycopy(image, (int) pos, dest, 0, n);
                return n;
            }
        }
        @Override public void onRelease() {}
    }

    @Override public boolean onCreate() { return true; }
    @Override public String getType(Uri uri) { return size(uri) > 0 ? MIME : null; }
    @Override public String getTypeAnonymous(Uri uri) { return null; }
    @Override public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        if (!"r".equals(mode) || size(uri) <= 0) throw new FileNotFoundException();
        try {
            return getContext().getSystemService(StorageManager.class).openProxyFileDescriptor(
                    ParcelFileDescriptor.MODE_READ_ONLY, new Read(uri), new Handler(Looper.getMainLooper()));
        } catch (IOException e) {
            throw new FileNotFoundException();
        }
    }
    @Override public Cursor query(Uri uri, String[] columns, String where, String[] args, String order) {
        int n = size(uri);
        if (n <= 0 || where != null || args != null || order != null) return null;
        if (columns == null) columns = new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE};
        if (columns.length > 32) return null;
        MatrixCursor c = new MatrixCursor(columns);
        MatrixCursor.RowBuilder row = c.newRow();
        for (String col : columns) {
            if (OpenableColumns.DISPLAY_NAME.equals(col)) row.add("image.png");
            else if (OpenableColumns.SIZE.equals(col)) row.add(n);
            else row.add(null);
        }
        return c;
    }
    @Override public Uri insert(Uri uri, ContentValues v) { throw new UnsupportedOperationException(); }
    @Override public int update(Uri u, ContentValues v, String w, String[] a) { throw new UnsupportedOperationException(); }
    @Override public int delete(Uri u, String w, String[] a) { throw new UnsupportedOperationException(); }
}
