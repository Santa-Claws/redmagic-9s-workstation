package org.redmagicworkstation.contactpicker;

import android.Manifest;
import android.content.ContentUris;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Process;
import android.os.SystemClock;
import android.os.UserManager;
import android.provider.BaseColumns;
import android.provider.ContactsContract;
import android.provider.ContactsContract.Data;
import android.provider.ContactsContract.CommonDataKinds.Phone;

final class Access implements Trial.Access {
    private final Context context;
    Access(Context context) { this.context = context.getApplicationContext(); }

    static boolean lab(Context c) {
        return Build.SUPPORTED_ABIS.length > 0 && Trial.eligible(Build.VERSION.SDK_INT,
                Build.HARDWARE, Build.PRODUCT, Build.TYPE, Build.SUPPORTED_ABIS[0],
                c.getSystemService(UserManager.class).isSystemUser());
    }

    static Uri row(int index) { return ContentUris.withAppendedId(Data.CONTENT_URI, Trial.IDS[index]); }

    private boolean granted(Uri uri, int mode) {
        return context.checkUriPermission(uri, Process.myPid(), Process.myUid(), mode)
                == PackageManager.PERMISSION_GRANTED;
    }

    private int modes(Uri uri) {
        return (granted(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION) ? Trial.READ : 0)
                | (granted(uri, Intent.FLAG_GRANT_WRITE_URI_PERMISSION) ? Trial.WRITE : 0);
    }

    public boolean limited() {
        return lab(context)
                && context.checkSelfPermission(Manifest.permission.READ_CONTACTS) == PackageManager.PERMISSION_DENIED
                && context.checkSelfPermission(Manifest.permission.WRITE_CONTACTS) == PackageManager.PERMISSION_DENIED
                && modes(Data.CONTENT_URI) == 0 && modes(ContactsContract.Contacts.CONTENT_URI) == 0;
    }

    public int grants(int index) { return modes(row(index)); }

    public Trial.Result probe(int index) {
        Uri row = row(index);
        // The provider compares the synthetic marker. Never fetch a phone number.
        Cursor result;
        try {
            result = context.getContentResolver().query(row, new String[]{BaseColumns._ID},
                    Data.MIMETYPE + "=? AND " + Data.DATA1 + "=?",
                    new String[]{Phone.CONTENT_ITEM_TYPE, Trial.NUMBERS[index]}, null);
        } catch (SecurityException denied) {
            return Trial.Result.DENIED;
        }
        try (Cursor rows = result) {
            return rows != null && rows.getCount() == 1 ? Trial.Result.MATCH : Trial.Result.OTHER;
        }
    }

    public long now() { return SystemClock.elapsedRealtime(); }
    public void pause() { SystemClock.sleep(50); }
}
