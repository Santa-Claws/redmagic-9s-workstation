package org.redmagicworkstation.bindtrial;

import android.app.Service;
import android.content.Intent;
import android.os.Binder;
import android.os.IBinder;
import android.os.Parcel;
import android.os.Process;
import android.os.RemoteException;

/** Private process. Forward only the fixed empty test transaction. */
public final class Relay extends Service {
    @Override public IBinder onBind(Intent intent) {
        return new Binder() {
            @Override protected boolean onTransact(int code, Parcel data, Parcel reply, int flags)
                    throws RemoteException {
                if (code != Probe.FORWARD) return super.onTransact(code, data, reply, flags);
                if (reply == null || (flags & FLAG_ONEWAY) != 0) return false;
                data.enforceInterface(Probe.TOKEN);
                IBinder target = data.readStrongBinder();
                data.enforceNoDataAvail();
                boolean ok = Process.isIsolated() && Probe.ask(target, Probe.ISOLATED, null);
                reply.writeNoException();
                reply.writeBoolean(ok);
                return true;
            }
        };
    }
}
