// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.discovery;

import static org.junit.Assert.*;
import android.os.Build;
import android.os.IBinder;
import android.os.Parcel;
import android.os.RemoteException;
import app.grapheneos.gmscompat.wire.fileservice.IFileProxyService;
import com.android.internal.gmscompat.IClientOfGmsCore2Gca;
import java.lang.reflect.Proxy;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 36, manifest = Config.NONE)
@GraphicsMode(GraphicsMode.Mode.LEGACY)
public class ContractTest {
    private static final String OLD = trial.old.caller.IClientOfGmsCore2Gca.DESCRIPTOR;

    private static final class Endpoint extends app.grapheneos.gmscompat.wire.IClientOfGmsCore2Gca.Stub {
        int notes;
        @Override public int noteBinderUse(String pkg, int state, String iface) {
            assertEquals("trial.client", pkg);
            assertEquals(17, state);
            assertEquals("trial.unknown", iface);
            notes++;
            return 0;
        }
        @Override public IFileProxyService getGmsCoreFileProxyService() { throw new AssertionError(); }
        @Override public void showMissingAppNotification(String name) { throw new AssertionError(); }
        @Override public void showPlayIntegrityNotification(String n, boolean blocked) { throw new AssertionError(); }
        @Override public void onGoogleIdCredentialOptionInit() { throw new AssertionError(); }
    }

    private static final class OldEndpoint extends trial.old.app.IClientOfGmsCore2Gca.Stub {
        @Override public int noteBinderUse(String p, int state, String iface) { throw new AssertionError(); }
        @Override public IFileProxyService getGmsCoreFileProxyService() { throw new AssertionError(); }
        @Override public void showMissingAppNotification(String name) { throw new AssertionError(); }
        @Override public void showPlayIntegrityNotification(String n, boolean blocked) { throw new AssertionError(); }
        @Override public void onGoogleIdCredentialOptionInit() { throw new AssertionError(); }
    }

    private interface Dispatch {
        boolean send(int code, Parcel data, Parcel reply, int flags) throws RemoteException;
    }

    private final Endpoint endpoint = new Endpoint();
    private int transactions;

    // Simulate remote lookups and Parcel cursor resets. Use the actual generated stub for dispatch.
    private IBinder transport(String advertised, boolean alive) {
        return transport(advertised, alive, endpoint::onTransact);
    }

    private IBinder transport(String advertised, boolean alive, Dispatch dispatch) {
        return (IBinder) Proxy.newProxyInstance(getClass().getClassLoader(), new Class<?>[]{IBinder.class},
                (proxy, method, args) -> switch (method.getName()) {
                    case "getInterfaceDescriptor" -> advertised;
                    case "isBinderAlive", "pingBinder" -> alive;
                    case "queryLocalInterface" -> null;
                    case "transact" -> {
                        transactions++;
                        assertEquals(IBinder.FIRST_CALL_TRANSACTION, args[0]);
                        assertEquals(0, args[3]);
                        Parcel data = (Parcel) args[1], reply = (Parcel) args[2];
                        data.setDataPosition(0);
                        boolean ok = dispatch.send((int) args[0], data, reply, (int) args[3]);
                        reply.setDataPosition(0);
                        yield ok;
                    }
                    default -> throw new AssertionError(method.getName());
                });
    }

    private static boolean discover(IBinder binder) throws RemoteException {
        if (!OrdinaryDiscovery.remote(binder)) return false;
        return IClientOfGmsCore2Gca.Stub.asInterface(binder)
                .noteBinderUse("trial.client", 17, "trial.unknown") == 0;
    }

    @Test public void matchedFirstNote() throws Exception {
        assertEquals(36, Build.VERSION.SDK_INT);
        assertFalse(OrdinaryDiscovery.ready(null));
        assertNotEquals(OLD, endpoint.getInterfaceDescriptor());
        assertTrue(discover(transport(endpoint.getInterfaceDescriptor(), true)));
        assertEquals(1, transactions);
        assertEquals(1, endpoint.notes);
    }

    @Test public void refuseBeforeTransaction() throws Exception {
        assertFalse(discover(null));
        assertFalse(discover(endpoint));
        assertFalse(discover(transport(OLD, true)));
        assertFalse(discover(transport(OLD + ".unknown", true)));
        assertFalse(discover(transport(endpoint.getInterfaceDescriptor(), false)));
        assertEquals(0, transactions);
        assertEquals(0, endpoint.notes);
    }

    @Test public void reducedProxyRejectedAtOldStub() throws Exception {
        var old = new OldEndpoint();
        assertEquals(OLD, old.getInterfaceDescriptor());
        IBinder binder = transport(old.getInterfaceDescriptor(), true, old::onTransact);
        assertFalse(discover(binder));
        assertEquals(0, transactions);
        var caller = IClientOfGmsCore2Gca.Stub.asInterface(binder);
        assertThrows(SecurityException.class, () -> caller.noteBinderUse("trial.client", 17, "trial.unknown"));
        assertEquals(1, transactions);
    }

    @Test public void oldProxyRejectedAtStub() {
        IBinder binder = transport(endpoint.getInterfaceDescriptor(), true);
        var caller = trial.old.caller.IClientOfGmsCore2Gca.Stub.asInterface(binder);
        assertThrows(SecurityException.class, () -> caller.noteBinderUse("trial.client", 17, "trial.unknown"));
        assertEquals(1, transactions);
        assertEquals(0, endpoint.notes);
    }
}
