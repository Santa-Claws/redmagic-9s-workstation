package org.redmagicworkstation.share;

import android.content.ClipData;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.Process;
import android.os.ResultReceiver;

import java.io.InputStream;

public final class Reader extends Trial {
    private static boolean baseline;
    private int step = 1;
    private final Handler main = new Handler(Looper.getMainLooper());

    private void scope(Uri uri, boolean canRead) throws Exception {
        int pid = Process.myPid(), uid = Process.myUid();
        require(checkUriPermission(uri, pid, uid, WRITE) == PackageManager.PERMISSION_DENIED);
        require(checkUriPermission(uri, pid, uid, READ) == (canRead
                ? PackageManager.PERMISSION_GRANTED : PackageManager.PERMISSION_DENIED));
        require(Marker.denied(() -> getContentResolver().openFileDescriptor(uri, "w")));
        if (canRead) {
            try (InputStream input = getContentResolver().openInputStream(uri)) {
                require(Marker.matches(input));
            }
        } else {
            require(Marker.denied(() -> getContentResolver().openFileDescriptor(uri, "r")));
        }
    }

    private void check(boolean shared) throws Exception {
        step = 3;
        require(getContentResolver().getPersistedUriPermissions().isEmpty());
        step = 4;
        scope(ONE, shared);
        step = 5;
        scope(Uri.parse(Marker.TWO), false);
        step = 6;
        scope(Uri.parse(Marker.CHILD), false);
        if (shared) {
            step = 7;
            try {
                getContentResolver().takePersistableUriPermission(ONE, READ);
                throw new IllegalStateException();
            } catch (SecurityException denied) {
                require(denied.getClass() == SecurityException.class);
            }
            require(getContentResolver().getPersistedUriPermissions().isEmpty());
        }
    }

    @Override void ready() {
        try {
            require(Marker.DONOR.equals(getCallingPackage())
                    && Marker.DONOR.equals(getInitialCaller().getPackage())
                    && getInitialCaller().getUid() == peer(this, Marker.DONOR));
            step = 2;
            Intent launch = getIntent();
            require(launch.getData() == null && launch.getSelector() == null);
            ClipData clip = launch.getClipData();
            if (clip == null) {
                require((launch.getFlags() & MASK) == 0 && !launch.hasExtra(RETURN));
                baseline = false;
                check(false);
                baseline = true;
                done();
                return;
            }
            step = 21;
            require(baseline && (launch.getFlags() & MASK) == READ && clip.getItemCount() == 1);
            baseline = false;
            step = 22;
            ClipData.Item item = clip.getItemAt(0);
            require(ONE.equals(item.getUri()) && item.getIntent() == null
                    && item.getHtmlText() == null && item.getText() == null);
            step = 23;
            ResultReceiver revoke = launch.getParcelableExtra(RETURN, ResultReceiver.class);
            require(revoke != null);
            check(true);
            step = 8;
            show("READ_VERIFIED");
            Bundle response = new Bundle();
            response.putParcelable(RETURN, remote(new ResultReceiver(main) {
                @Override protected void onReceiveResult(int code, Bundle data) {
                    try {
                        require(code == REVOKED && "READ_VERIFIED".equals(status) && !isFinishing());
                        check(false);
                        done();
                    } catch (Exception e) {
                        fail();
                    }
                }
            }));
            main.postDelayed(this::fail, 12000);
            revoke.send(SHARED, response);
        } catch (Exception e) {
            fail();
        }
    }

    private void fail() {
        if (isFinishing()) return;
        setResult(step);
        finish();
    }

    private void done() {
        setResult(RESULT_OK, new Intent().putExtra("process", PROCESS));
        finish();
    }

    @Override protected void onDestroy() {
        main.removeCallbacksAndMessages(null);
        super.onDestroy();
    }
}
