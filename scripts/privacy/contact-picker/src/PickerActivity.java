package org.redmagicworkstation.contactpicker;

import android.app.Activity;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.provider.ContactsContract;
import android.view.WindowManager;

public final class PickerActivity extends Activity {
    static final String INDEX = "index", START = "start";
    private int index;
    private boolean awaitingPick;
    private final Handler timer = new Handler(Looper.getMainLooper());
    private final Runnable timeout = () -> complete(RESULT_FIRST_USER);

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        index = getIntent().getIntExtra(INDEX, -1);
        if (state != null || (index != 0 && index != 1) || !Access.lab(this)) {
            complete(RESULT_FIRST_USER);
            return;
        }
        check(false);
    }

    private void check(boolean picked) {
        timer.postDelayed(timeout, Trial.TIMEOUT_MS);
        Access access = new Access(this);
        new Thread(() -> {
            try {
                boolean ok = picked ? Trial.selected(access, index) : Trial.baseline(access);
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    timer.removeCallbacks(timeout);
                    if (!ok) complete(RESULT_FIRST_USER);
                    else if (picked) complete(RESULT_OK);
                    else launch();
                });
            } catch (RuntimeException ignored) {
                runOnUiThread(timeout);
            }
        }).start();
    }

    private void launch() {
        Intent pick = new Intent(Intent.ACTION_PICK)
                .setType(ContactsContract.CommonDataKinds.Phone.CONTENT_TYPE)
                .setClassName("com.android.contacts",
                        "com.android.contacts.activities.ContactSelectionActivity");
        try {
            ActivityInfo info = getPackageManager().getActivityInfo(pick.getComponent(), 0);
            int system = ApplicationInfo.FLAG_SYSTEM | ApplicationInfo.FLAG_UPDATED_SYSTEM_APP;
            if (!info.exported || (info.applicationInfo.flags & system) == 0) {
                complete(RESULT_FIRST_USER);
                return;
            }
            awaitingPick = true;
            startActivityForResult(pick, 1);
        } catch (PackageManager.NameNotFoundException | RuntimeException e) {
            complete(RESULT_FIRST_USER);
        }
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        if (isFinishing() || !awaitingPick) return;
        awaitingPick = false;
        if (request == 1 && result == RESULT_CANCELED) {
            complete(RESULT_CANCELED);
            return;
        }
        try {
            if (request == 1 && result == RESULT_OK && data != null
                    && Policy.accepts(data.getDataString(), data.getFlags(), data.getClipData() != null)
                    && Access.row(index).equals(data.getData())) {
                check(true);
                return;
            }
        } catch (RuntimeException ignored) {
            // Never log result data.
        }
        complete(RESULT_FIRST_USER);
    }

    private void complete(int status) {
        if (isFinishing() || isDestroyed()) return;
        timer.removeCallbacks(timeout);
        if (status == RESULT_OK) {
            setResult(status, new Intent().putExtra(START, SystemClock.elapsedRealtime()));
        } else {
            setResult(status);
        }
        finish();
    }
}
