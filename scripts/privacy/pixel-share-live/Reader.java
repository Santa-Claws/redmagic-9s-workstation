package org.redmagicworkstation.pixellab;

import android.content.ClipData;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.os.ResultReceiver;
import java.io.InputStream;

public final class Reader extends Trial {
    private Uri uri;
    private ResultReceiver revoke;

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
        revoke = getIntent().getParcelableExtra("reply", ResultReceiver.class);
        require(revoke != null);
        main.postDelayed(this::fail, 18000);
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
            show("WAIT_STOP");
            Bundle response = new Bundle();
            response.putParcelable("reply", remote(new ResultReceiver(main) {
                @Override protected void onReceiveResult(int code, Bundle unused) {
                    try {
                        require(code == STOPPED && "WAIT_STOP".equals(status) && !isFinishing()
                                && !isDestroyed());
                        grant(uri, false);
                        setResult(RESULT_OK);
                        finish();
                    } catch (Exception e) {
                        fail();
                    }
                }
            }));
            revoke.send(REVOKE, response);
        } catch (Exception e) {
            fail();
        }
    }
}
