package org.redmagicworkstation.fixture;

import android.app.Service;
import android.content.Intent;
import android.os.Binder;
import android.os.IBinder;
import android.os.RemoteException;

public final class Relay extends Service {
    @Override public IBinder onBind(Intent intent) {
        return new IRelay.Stub() {
            @Override public void forward(IGate gate) throws RemoteException {
                Peers.requireRunner(Relay.this);
                if (gate.asBinder() instanceof Binder) throw new IllegalStateException("local gate");
                // Positive control must work first. An inaccessible gate is not a rejection.
                gate.client(Peers.RELAY);
                Peers.denied(() -> gate.client(Peers.RUNNER));
                Peers.denied(() -> gate.restricted(Peers.RUNNER));
                Peers.denied(() -> gate.restricted(Peers.RELAY));
                Peers.denied(() -> gate.restricted(null));
                Peers.denied(() -> gate.eligibility(true));
            }
        };
    }
}
