package org.redmagicworkstation.share;

import android.app.ActivityOptions;
import android.content.ClipData;
import android.content.Intent;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.ResultReceiver;

import java.util.UUID;

public final class Donor extends Trial {
    private final Handler main = new Handler(Looper.getMainLooper());
    private int uid;

    @Override void ready() {
        show("READY");
        button.setEnabled(true);
        button.setText("Run one synthetic sharing test");
        button.setFocusableInTouchMode(true);
        button.requestFocus();
        button.setOnClickListener(v -> {
            if (!"READY".equals(status)) return;
            try {
                uid = peer(this, Marker.READER);
                show("BASELINE");
                main.postDelayed(() -> stop("TIMEOUT"), 20000);
                launch(BASELINE);
            } catch (Exception e) {
                stop("START_FAILED");
            }
        });
    }

    private void launch(int stage) throws Exception {
        require(uid == peer(this, Marker.READER));
        Intent i = new Intent().setClassName(Marker.READER, "org.redmagicworkstation.share.Reader");
        if (stage == SHARED) {
            i.setClipData(ClipData.newRawUri("Marker", ONE));
            i.addFlags(READ);
            i.putExtra(RETURN, remote(new ResultReceiver(main) {
                @Override protected void onReceiveResult(int code, Bundle data) {
                    try {
                        require("SHARED".equals(status) && code == SHARED && data != null);
                        require(uid == peer(Donor.this, Marker.READER));
                        ResultReceiver ack = data.getParcelable(RETURN, ResultReceiver.class);
                        require(ack != null);
                        // The package-specific overload excludes activity grants.
                        revokeUriPermission(ONE, READ);
                        show("REVOKED");
                        ack.send(REVOKED, null);
                    } catch (Exception e) {
                        stop("REVOKE_FAILED");
                    }
                }
            }));
        }
        startActivityForResult(i, stage, ActivityOptions.makeBasic()
                .setShareIdentityEnabled(true).toBundle());
    }

    @Override protected void onActivityResult(int stage, int code, Intent data) {
        try {
            require(uid == peer(this, Marker.READER));
            require(code == RESULT_OK && data != null);
            String token = UUID.fromString(data.getStringExtra("process")).toString();
            require(!PROCESS.equals(token));
            if (stage == BASELINE && "BASELINE".equals(status)) {
                other = token;
                show("SHARED");
                launch(SHARED);
            } else {
                require(stage == SHARED && "REVOKED".equals(status) && other.equals(token));
                main.removeCallbacksAndMessages(null);
                show("PASS");
            }
        } catch (Exception e) {
            stop("FAILED_" + status + "_" + code);
        }
    }

    private void stop(String reason) {
        main.removeCallbacksAndMessages(null);
        show(reason);
        try { revokeUriPermission(ONE, READ); }
        catch (RuntimeException e) { show("CLEANUP_FAILED"); }
    }

    @Override protected void onDestroy() {
        if ("SHARED".equals(status) || "BASELINE".equals(status) || "REVOKED".equals(status))
            stop("INTERRUPTED");
        super.onDestroy();
    }
}
