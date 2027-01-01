package org.redmagicworkstation.fixture;

import android.app.Service;
import android.content.Intent;
import android.os.IBinder;
import java.util.concurrent.atomic.AtomicInteger;

public final class Gate extends Service {
    @Override public IBinder onBind(Intent intent) {
        FixtureEligibility.allowed = true;
        return new IGate.Stub() {
            final AtomicInteger count = new AtomicInteger();

            @Override public void client(String expected) {
                RoleKt.requireClient(Gate.this, expected);
            }

            @Override public void restricted(String expected) {
                RoleKt.requireRole(Gate.this, expected);
                count.incrementAndGet();
            }

            @Override public void eligibility(boolean allowed) {
                Peers.requireRunner(Gate.this);
                FixtureEligibility.allowed = allowed;
            }

            @Override public int accepted() {
                Peers.requireRunner(Gate.this);
                return count.get();
            }
        };
    }
}
