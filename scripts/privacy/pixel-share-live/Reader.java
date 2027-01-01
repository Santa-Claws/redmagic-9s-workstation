package org.redmagicworkstation.pixellab;

import android.content.ClipData;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;
import java.io.IOException;
import android.os.ResultReceiver;
import java.io.InputStream;

public final class Reader extends Trial {
    private Uri uri;
    private ResultReceiver donor;
    private ParcelFileDescriptor held;
    private boolean expiry;

    interface ReadOne { int attempt() throws ErrnoException, IOException; }

    static int observe(ReadOne read) {
        try {
            int n = read.attempt();
            require(n == 0 || n == 1);
            return n == 0 ? HELD_EOF : HELD_BYTES;
        } catch (ErrnoException e) {
            return e.errno == OsConstants.ENOENT || e.errno == OsConstants.EACCES
                    || e.errno == OsConstants.EPERM ? HELD_DENIED : HELD_IO;
        } catch (IOException e) {
            return HELD_IO;
        }
    }

    private void closeHeld() {
        if (held == null) return;
        try {
            held.close();
        } catch (IOException ignored) {
        } finally {
            held = null;
        }
    }

    @Override void fail() {
        closeHeld();
        super.fail();
    }

    @Override protected void onDestroy() {
        closeHeld();
        super.onDestroy();
    }

    static Uri incoming(Intent i) {
        require(Intent.ACTION_SEND.equals(i.getAction()) && "image/png".equals(i.getType())
                && i.getData() == null && i.getSelector() == null && (i.getFlags() & MASK) == READ);
        ClipData clip = i.getClipData();
        require(clip != null && clip.getItemCount() == 1
                && clip.getDescription().getMimeTypeCount() == 1
                && "image/png".equals(clip.getDescription().getMimeType(0)));
        ClipData.Item item = clip.getItemAt(0);
        Uri u = item.getUri();
        require(item.getIntent() == null && item.getHtmlText() == null && item.getText() == null
                && u != null && token(u.getLastPathSegment()).equals(u)
                && u.equals(i.getParcelableExtra(Intent.EXTRA_STREAM, Uri.class)));
        return u;
    }

    private void verify() throws Exception {
        grant(uri, true);
        try (InputStream in = getContentResolver().openInputStream(uri)) {
            Sample.verify(in);
        }
    }

    @Override void runTest() throws Exception {
        from(DONOR);
        uri = incoming(getIntent());
        donor = getIntent().getParcelableExtra("reply", ResultReceiver.class);
        require(donor != null && getIntent().hasExtra("expiry"));
        expiry = getIntent().getBooleanExtra("expiry", false);
        // Only while this test window is visible. Activity teardown clears the flag.
        if (expiry) getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        main.postDelayed(this::fail, expiry ? 145000 : 18000);
        verify();
        show("WITNESS");
        // Opaque string, never a Uri, data or ClipData. No grant flags.
        launch(new Intent().setClassName(WITNESS, ROOT + ".Witness")
                .putExtra("token", uri.getLastPathSegment()));
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        try {
            require(request == REQUEST && result == RESULT_OK && data == null
                    && "WITNESS".equals(status) && !isFinishing());
            identities();
            verify(); // the exact same item was still available during outsider denial
            held = getContentResolver().openFileDescriptor(uri, "r");
            require(held != null && held.getFileDescriptor().valid());
            show(expiry ? "WAIT_EXPIRY" : "WAIT_STOP");
            Bundle response = new Bundle();
            response.putParcelable("reply", remote(new ResultReceiver(main) {
                @Override protected void onReceiveResult(int code, Bundle unused) {
                    try {
                        require(!isFinishing() && !isDestroyed() && unused == null);
                        identities();
                        if (expiry && code == NEAR) {
                            require("WAIT_EXPIRY".equals(status));
                            verify(); // separate fresh descriptor, leaving held untouched
                            show("WAIT_DEADLINE");
                            return;
                        }
                        require(expiry ? code == EXPIRED && "WAIT_DEADLINE".equals(status)
                                : code == STOPPED && "WAIT_STOP".equals(status));
                        grant(uri, false);
                        require(held.getFileDescriptor().valid());
                        int observation = observe(() ->
                                Os.read(held.getFileDescriptor(), new byte[1], 0, 1));
                        closeHeld();
                        main.removeCallbacksAndMessages(null);
                        setResult(observation);
                        finish();
                    } catch (Exception e) {
                        fail();
                    }
                }
            }));
            donor.send(READY, response);
        } catch (Exception e) {
            fail();
        }
    }
}
