package org.redmagicworkstation.share;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.database.Cursor;
import android.net.Uri;
import android.os.Binder;
import android.os.ParcelFileDescriptor;

import java.io.FileNotFoundException;
import java.io.OutputStream;

public final class Markers extends ContentProvider {
    @Override public boolean onCreate() { return true; }

    @Override public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        // Provider failures must never satisfy a negative Android permission probe.
        ParcelFileDescriptor read = null;
        try {
            if (!"r".equals(mode) || Binder.getCallingUid() != Trial.peer(getContext(), Marker.READER))
                throw new FileNotFoundException();
            byte[] bytes = Marker.bytes(uri.toString());
            ParcelFileDescriptor[] pipe = ParcelFileDescriptor.createPipe();
            read = pipe[0];
            try (OutputStream output = new ParcelFileDescriptor.AutoCloseOutputStream(pipe[1])) {
                output.write(bytes);
            }
            return read;
        } catch (Exception e) {
            if (read != null) try { read.close(); } catch (Exception ignored) {}
            throw new FileNotFoundException();
        }
    }

    @Override public String getType(Uri uri) { return null; }
    @Override public Cursor query(Uri uri, String[] columns, String where, String[] args, String order) {
        throw new UnsupportedOperationException();
    }
    @Override public Uri insert(Uri uri, ContentValues values) { throw new UnsupportedOperationException(); }
    @Override public int update(Uri uri, ContentValues v, String where, String[] args) {
        throw new UnsupportedOperationException();
    }
    @Override public int delete(Uri uri, String where, String[] args) {
        throw new UnsupportedOperationException();
    }
}
