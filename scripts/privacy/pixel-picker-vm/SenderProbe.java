package org.redmagicworkstation.pixelshare;

import android.content.Intent;
import android.graphics.Bitmap;
import android.net.Uri;
import java.io.ByteArrayInputStream;

/** Host-only access to the unchanged package-private sender methods. */
public final class SenderProbe {
    public static Intent outgoing(Uri u) {
        return ShareActivity.outgoing(u);
    }

    public static Uri selected(Uri u) {
        return ShareActivity.selected(new Intent().setData(u).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION));
    }

    public static byte[] encode(byte[] sample) throws Exception {
        Bitmap bitmap = Pixels.decode(new ByteArrayInputStream(sample));
        try {
            return Pixels.encode(bitmap);
        } finally {
            bitmap.recycle();
        }
    }
}
