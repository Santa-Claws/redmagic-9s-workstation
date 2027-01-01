package org.redmagicworkstation.guest.vpn;

import android.app.Activity;
import android.content.Intent;
import android.net.VpnService;
import android.os.Bundle;
import android.util.Log;

public final class Consent extends Activity {
    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        org.redmagicworkstation.guest.Guest.requireOwner();
        if (saved != null) return;
        String mode = getIntent().getStringExtra("mode");
        if ("off".equals(mode)) {
            // Android holds a binding while the tunnel exists. Close its descriptor first.
            startTunnel();
            return;
        }
        if (!("a".equals(mode) || "b".equals(mode) || "omit".equals(mode))) {
            finish();
            return;
        }
        Intent consent = VpnService.prepare(this);
        if (consent != null) startActivityForResult(consent, 1);
        else startTunnel();
    }

    @Override protected void onActivityResult(int code, int result, Intent data) {
        super.onActivityResult(code, result, data);
        if (code == 1 && result == RESULT_OK && VpnService.prepare(this) == null) {
            startTunnel();
        } else {
            Log.i("GuestTunnel", "consent denied");
            finish();
        }
    }

    private void startTunnel() {
        startForegroundService(new Intent(this, Tunnel.class)
                .setAction(getIntent().getStringExtra("mode")));
        finish();
    }
}
