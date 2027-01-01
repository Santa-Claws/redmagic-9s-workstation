package org.redmagicworkstation.pickervm;

import android.app.ActivityOptions;
import android.content.*;
import android.database.Cursor;
import android.net.Uri;
import android.provider.MediaStore.MediaColumns;
import java.io.*;
import java.util.*;

public final class Donor extends Gate {
    private static final String DIR = "Pictures/TiroPickerVM/";
    private static final String[] FILES = {"RGB.png", "Minus.png"};
    private final Uri[] rows = new Uri[2];
    private boolean waiting;

    static byte[] marker(int index) {
        if (index == 0) return Sample.input();
        need(index == 1);
        // The orange minus from media-trial. It cannot match the 3x2 RGB oracle.
        return Base64.getDecoder().decode(
            "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAAAVUlEQVR42u3WwQkAQAgDQd/Wa/93RQhCYMI2ML/Um4"
            + "6uAAAAAAAAAAAAAAAAAAAAAAAAMgHhAwAAAAAAAABYAbxRAAAAAAAAAAAAAAAAAAAAAACA+z6p4lGlO+0x/QAAAABJRU5ErkJggg==");
    }

    @Override void begin() {
        need("empty-offline".equals(getIntent().getStringExtra("vm")));
        show("READY", "Create RGB and orange minus on empty VM only", () -> {
            create(0);
            create(1);
            verifyPair();
            // Numeric IDs only. No Uri, ClipData, permission flags or forwarded extras.
            Intent arm = new Intent().setClassName(READER, ROOT + ".Arm")
                    .putExtra("rgb", ContentUris.parseId(rows[0]))
                    .putExtra("minus", ContentUris.parseId(rows[1]));
            waiting = true;
            startActivityForResult(arm, 1, ActivityOptions.makeBasic()
                    .setShareIdentityEnabled(true).toBundle());
        });
    }

    private void create(int index) throws Exception {
        ContentResolver resolver = getContentResolver();
        ContentValues v = new ContentValues();
        v.put(MediaColumns.DISPLAY_NAME, FILES[index]);
        v.put(MediaColumns.RELATIVE_PATH, DIR);
        v.put(MediaColumns.MIME_TYPE, "image/png");
        v.put(MediaColumns.IS_PENDING, 1);
        Uri row = resolver.insert(COLLECTION, v);
        long id = ContentUris.parseId(row);
        need(id > 0 && ContentUris.withAppendedId(COLLECTION, id).equals(row));
        rows[index] = row;
        try (OutputStream out = resolver.openOutputStream(row)) {
            out.write(marker(index));
        }
        v.clear();
        v.put(MediaColumns.IS_PENDING, 0);
        need(resolver.update(row, v, null, null) == 1);
    }

    static boolean matches(int index, String[] values, InputStream input) throws IOException {
        byte[] sample = marker(index);
        return Arrays.equals(values, new String[]{DONOR, FILES[index], DIR, "image/png", "0"})
                && Arrays.equals(sample, input.readNBytes(sample.length + 1));
    }

    private void verify(int index) throws Exception {
        String[] columns = {MediaColumns.OWNER_PACKAGE_NAME, MediaColumns.DISPLAY_NAME,
                MediaColumns.RELATIVE_PATH, MediaColumns.MIME_TYPE, MediaColumns.IS_PENDING};
        Uri row = rows[index];
        ContentResolver r = getContentResolver();
        try (Cursor c = r.query(row, columns, null, null, null)) {
            need(c.getCount() == 1 && c.moveToFirst());
            String[] values = new String[columns.length];
            for (int i = 0; i < columns.length; i++) values[i] = c.getString(i);
            try (InputStream in = r.openInputStream(row)) {
                need(matches(index, values, in));
            }
        }
    }

    private void verifyPair() throws Exception {
        need(!rows[0].equals(rows[1]));
        verify(0);
        verify(1);
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        try {
            check();
            need(waiting && request == 1 && data == null);
            waiting = false;
            verifyPair();
            String outcome = result == RESULT_OK ? "COPY_VERIFIED_ROWS_DENIED" : "INCONCLUSIVE";
            show(outcome, "Remove verified pair", () -> {
                verifyPair();
                for (int i = 0; i < 2; i++) {
                    verify(i);
                    need(getContentResolver().delete(rows[i], null, null) == 1);
                }
                show(outcome + "_REMOVED", "Discard VM", null);
            });
        } catch (Exception e) {
            fail();
        }
    }
}
