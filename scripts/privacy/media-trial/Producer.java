package org.redmagicworkstation.media;

import android.content.ContentResolver;
import android.content.ContentUris;
import android.content.ContentValues;
import android.database.Cursor;
import android.net.Uri;
import android.provider.MediaStore;
import android.provider.MediaStore.MediaColumns;

import java.io.InputStream;
import java.io.OutputStream;
import java.util.EnumMap;

public final class Producer extends Trial {
    private static final Uri COLLECTION = MediaStore.Images.Media.getContentUri(
            MediaStore.VOLUME_EXTERNAL_PRIMARY);
    private final EnumMap<Markers, Uri> rows = new EnumMap<>(Markers.class);

    @Override void ready() {
        offer("Create two synthetic markers", () -> {
            for (Markers marker : Markers.values()) create(marker);
            stop("Created. Switch to Tiro Pick via Home. Return here via Recents.");
            offer("Remove verified pair", () -> {
                for (Markers marker : Markers.values()) verify(marker);
                for (Markers marker : Markers.values()) {
                    verify(marker);
                    require(getContentResolver().delete(rows.get(marker), null, null) == 1);
                }
                stop("Both synthetic markers removed. Restore snapshot.");
            });
        });
    }

    private void create(Markers marker) throws Exception {
        ContentResolver resolver = getContentResolver();
        ContentValues values = new ContentValues();
        values.put(MediaColumns.DISPLAY_NAME, marker.file);
        values.put(MediaColumns.RELATIVE_PATH, Markers.FOLDER);
        values.put(MediaColumns.MIME_TYPE, "image/png");
        values.put(MediaColumns.IS_PENDING, 1);
        Uri row = resolver.insert(COLLECTION, values);
        long id = ContentUris.parseId(row);
        require(id > 0 && ContentUris.withAppendedId(COLLECTION, id).equals(row));
        rows.put(marker, row);
        try (OutputStream out = resolver.openOutputStream(row)) {
            out.write(marker.bytes);
        }
        values.clear();
        values.put(MediaColumns.IS_PENDING, 0);
        require(resolver.update(row, values, null, null) == 1);
        verify(marker);
    }

    private void verify(Markers marker) throws Exception {
        Uri row = rows.get(marker);
        ContentResolver resolver = getContentResolver();
        String[] columns = {MediaColumns.OWNER_PACKAGE_NAME, MediaColumns.DISPLAY_NAME,
                MediaColumns.RELATIVE_PATH, MediaColumns.MIME_TYPE, MediaColumns.IS_PENDING};
        try (Cursor cursor = resolver.query(row, columns, null, null, null)) {
            require(cursor.getCount() == 1 && cursor.moveToFirst()
                    && marker.owned(cursor.getString(0), cursor.getString(1), cursor.getString(2),
                            cursor.getString(3), cursor.getString(4)));
        }
        try (InputStream input = resolver.openInputStream(row)) {
            require(marker.matches(input));
        }
    }
}
