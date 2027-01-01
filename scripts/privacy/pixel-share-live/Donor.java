package org.redmagicworkstation.pixellab;

import android.content.ClipData;
import android.content.Intent;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.Bundle;
import android.os.SystemClock;
import android.os.ResultReceiver;
import java.io.ByteArrayInputStream;

public final class Donor extends Trial {
    private Uri current;
    private boolean expiry;
    private long deadline;

    static boolean timed(Intent launch) {
        if (!launch.hasExtra("trial")) return false;
        require("expiry".equals(launch.getStringExtra("trial")));
        return true;
    }

    // The unmodified provider alone must schedule automatic revocation.
    private void checkTime(ResultReceiver reply, boolean after) {
        try {
            require(!isDestroyed() && !isFinishing());
            identities();
            long delta = SystemClock.elapsedRealtime() - deadline;
            if (after) {
                require("NEAR".equals(status) && delta >= 0 && delta <= 10000
                        && CopyProvider.size(current) == -1);
                show("EXPIRY");
                reply.send(EXPIRED, null);
            } else {
                require("WAIT_EXPIRY".equals(status) && delta >= -10000 && delta < 0
                        && CopyProvider.size(current) > 0);
                show("NEAR");
                reply.send(NEAR, null);
            }
        } catch (Exception e) {
            fail();
        }
    }

    @Override void runTest() throws Exception {
        expiry = timed(getIntent());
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
        deadline = SystemClock.elapsedRealtime() + CopyProvider.TTL;
        main.postDelayed(this::fail, expiry ? CopyProvider.TTL + 35000 : 25000);
        Intent share = new Intent(Intent.ACTION_SEND).setClassName(READER, ROOT + ".Reader")
                .putExtra("expiry", expiry).setType("image/png").putExtra(Intent.EXTRA_STREAM, current).addFlags(READ);
        share.setClipData(new ClipData(null, new String[]{CopyProvider.MIME}, new ClipData.Item(current)));
        share.putExtra("reply", remote(new ResultReceiver(main) {
            @Override protected void onReceiveResult(int code, Bundle data) {
                try {
                    require(code == READY && "SHARE".equals(status) && !isFinishing()
                            && !isDestroyed() && CopyProvider.size(current) > 0);
                    identities();
                    ResultReceiver reply = data.getParcelable("reply", ResultReceiver.class);
                    require(reply != null);
                    if (expiry) {
                        long left = deadline - SystemClock.elapsedRealtime();
                        require(left > 10000);
                        show("WAIT_EXPIRY");
                        main.postDelayed(() -> checkTime(reply, false), left - 10000);
                        main.postDelayed(() -> checkTime(reply, true), left + 1000);
                        return;
                    }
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
            require(request == REQUEST && (expiry ? "EXPIRY" : "REVOKE").equals(status)
                    && data == null && CopyProvider.size(current) == -1);
            identities();
            main.removeCallbacksAndMessages(null);
            show(outcome(expiry, result));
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
