package org.redmagicworkstation.pixellab;

import android.content.ClipData;
import android.content.Intent;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.Bundle;
import android.os.ResultReceiver;
import java.io.ByteArrayInputStream;

public final class Donor extends Trial {
    private Uri current;

    @Override void runTest() throws Exception {
        show("DECODE");
        Bitmap image = Pixels.decode(new ByteArrayInputStream(Sample.input()));
        byte[] png;
        try {
            png = Pixels.encode(image);
        } finally {
            image.recycle();
        }
        Sample.verify(new ByteArrayInputStream(png));
        show("SHARE");
        current = CopyProvider.publish(getApplicationContext(), png);
        main.postDelayed(this::fail, 25000);
        Intent share = new Intent(Intent.ACTION_SEND).setClassName(READER, ROOT + ".Reader")
                .setType("image/png").putExtra(Intent.EXTRA_STREAM, current).addFlags(READ);
        share.setClipData(new ClipData(null, new String[]{CopyProvider.MIME}, new ClipData.Item(current)));
        share.putExtra("reply", remote(new ResultReceiver(main) {
            @Override protected void onReceiveResult(int code, Bundle data) {
                try {
                    require(code == REVOKE && "SHARE".equals(status) && !isFinishing()
                            && !isDestroyed() && CopyProvider.size(current) > 0);
                    identities();
                    ResultReceiver reply = data.getParcelable("reply", ResultReceiver.class);
                    require(reply != null);
                    show("REVOKE");
                    CopyProvider.stop(Donor.this, current);
                    require(CopyProvider.size(current) == -1);
                    reply.send(STOPPED, null);
                } catch (Exception e) {
                    fail();
                }
            }
        }));
        launch(share);
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        try {
            require(request == REQUEST && result == RESULT_OK && "REVOKE".equals(status)
                    && data == null && CopyProvider.size(current) == -1);
            identities();
            main.removeCallbacksAndMessages(null);
            show("PASS");
        } catch (Exception e) {
            fail();
        }
    }

    @Override void fail() {
        main.removeCallbacksAndMessages(null);
        if (!status.startsWith("FAILED_")) show("FAILED_" + status);
        CopyProvider.stop(this, current);
    }

    @Override protected void onDestroy() {
        CopyProvider.stop(this, current);
        super.onDestroy();
    }
}
