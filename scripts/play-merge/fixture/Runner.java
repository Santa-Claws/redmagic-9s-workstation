package org.redmagicworkstation.fixture;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.ServiceConnection;
import android.os.Binder;
import android.os.Bundle;
import android.os.IBinder;
import android.os.RemoteException;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;

public final class Runner extends Instrumentation {
    @Override public void onCreate(Bundle args) {
        super.onCreate(args);
        start(); // onStart runs off the application's main loop, which receives bind callbacks.
    }

    private final class Binding implements ServiceConnection, AutoCloseable {
        final ArrayBlockingQueue<IBinder> queue = new ArrayBlockingQueue<>(1);

        Binding(String pkg, String name) {
            Intent intent = new Intent().setClassName(pkg, Peers.PREFIX + "." + name);
            if (!getTargetContext().bindService(intent, this, Context.BIND_AUTO_CREATE))
                throw new IllegalStateException("bind failed");
        }

        @Override public void onServiceConnected(ComponentName name, IBinder binder) {
            queue.offer(binder);
        }
        @Override public void onServiceDisconnected(ComponentName name) {}
        @Override public void close() { getTargetContext().unbindService(this); }

        IBinder remote() throws InterruptedException {
            IBinder binder = queue.poll(10, TimeUnit.SECONDS);
            if (binder == null || binder instanceof Binder) throw new IllegalStateException("no remote");
            return binder;
        }
    }

    static void count(IGate gate, int expected) throws RemoteException {
        if (gate.accepted() != expected) throw new IllegalStateException("unexpected state");
    }

    @Override public void onStart() {
        String stage = "identities";
        Bundle result = new Bundle();
        int status = Activity.RESULT_CANCELED;
        try {
            Context ctx = getTargetContext();
            if (Peers.peer(ctx, Peers.GATE) == Peers.peer(ctx, Peers.RELAY))
                throw new IllegalStateException("shared uid");
            stage = "binding";
            try (Binding a = new Binding(Peers.GATE, "Gate"); Binding b = new Binding(Peers.RELAY, "Relay")) {
                IGate gate = IGate.Stub.asInterface(a.remote());
                IRelay relay = IRelay.Stub.asInterface(b.remote());
                stage = "direct";
                count(gate, 0);
                gate.client(Peers.RUNNER);
                gate.restricted(Peers.RUNNER);
                gate.restricted(null);
                Peers.denied(() -> gate.client(Peers.RELAY));
                Peers.denied(() -> gate.restricted(Peers.RELAY));
                count(gate, 2);
                stage = "forwarded";
                relay.forward(gate);
                count(gate, 2);
                stage = "revoked";
                gate.eligibility(false);
                gate.client(Peers.RUNNER);
                Peers.denied(() -> gate.restricted(Peers.RUNNER));
                Peers.denied(() -> gate.restricted(null));
                count(gate, 2);
                stage = "restored";
                gate.eligibility(true);
                gate.restricted(Peers.RUNNER);
                count(gate, 3);
            }
            status = Activity.RESULT_OK;
            result.putString("fixture", "PASS");
        } catch (Exception e) {
            result.putString("fixture", "FAIL " + stage + " " + e.getClass().getSimpleName());
        }
        finish(status, result);
    }
}
