package org.redmagicworkstation.contactpicker;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.os.Process;
import android.provider.BaseColumns;
import android.provider.ContactsContract;

public final class PickerActivity extends Activity {
    private static final int READ = Intent.FLAG_GRANT_READ_URI_PERMISSION;
    private static final int WRITE = Intent.FLAG_GRANT_WRITE_URI_PERMISSION;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (state != null) {
            finish();
            return;
        }
        Intent pick = new Intent(Intent.ACTION_PICK)
                .setType(ContactsContract.CommonDataKinds.Phone.CONTENT_TYPE)
                .setClassName("com.android.contacts",
                        "com.android.contacts.activities.ContactSelectionActivity");
        try {
            ActivityInfo info = getPackageManager().getActivityInfo(pick.getComponent(), 0);
            int system = ApplicationInfo.FLAG_SYSTEM | ApplicationInfo.FLAG_UPDATED_SYSTEM_APP;
            if (!info.exported || (info.applicationInfo.flags & system) == 0 || !limited()) {
                complete(RESULT_FIRST_USER);
                return;
            }
            startActivityForResult(pick, 1);
        } catch (PackageManager.NameNotFoundException | RuntimeException e) {
            complete(RESULT_FIRST_USER);
        }
    }

    private boolean granted(Uri uri, int mode) {
        return checkUriPermission(uri, Process.myPid(), Process.myUid(), mode)
                == PackageManager.PERMISSION_GRANTED;
    }

    private boolean limited() {
        return checkSelfPermission(Manifest.permission.READ_CONTACTS) == PackageManager.PERMISSION_DENIED
                && checkSelfPermission(Manifest.permission.WRITE_CONTACTS) == PackageManager.PERMISSION_DENIED
                && !granted(ContactsContract.Data.CONTENT_URI, READ)
                && !granted(ContactsContract.Contacts.CONTENT_URI, READ);
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        if (isFinishing()) return;
        if (request != 1 || result != RESULT_OK) {
            complete(RESULT_CANCELED);
            return;
        }
        try {
            if (data != null && Policy.accepts(data.getDataString(), data.getFlags(),
                    data.getClipData() != null)) {
                Uri row = data.getData();
                new Thread(() -> {
                    int status = count(row);
                    runOnUiThread(() -> complete(status));
                }).start();
                return;
            }
        } catch (RuntimeException ignored) {
            // Fail closed without including the returned URI in diagnostics.
        }
        complete(RESULT_FIRST_USER);
    }

    private int count(Uri row) {
        try {
            if (!limited() || !granted(row, READ) || granted(row, WRITE)) return RESULT_FIRST_USER;
            try (Cursor rows = getContentResolver().query(row, new String[]{BaseColumns._ID},
                    null, null, null)) {
                return rows != null && rows.getCount() == 1 ? RESULT_OK : RESULT_FIRST_USER;
            }
        } catch (RuntimeException ignored) {
            return RESULT_FIRST_USER;
        }
    }

    private void complete(int status) {
        if (isFinishing() || isDestroyed()) return;
        setResult(status);
        finish();
    }
}
