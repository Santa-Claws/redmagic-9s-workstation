// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.replytrial.receiver;

import android.app.Application;
import android.app.Service;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.*;
import android.util.Log;
import java.io.IOException;

public final class Start extends Service {
    private static final String CLIENT = "org.redmagicworkstation.replytrial.client";
    private static final String SERVER = "org.redmagicworkstation.replytrial.receiver";
    private static final String RIGHT = SERVER + ".READ_TRIAL";
    private static final long SAMPLE = 0x696e7fd320000021L;

    private void caller() {
        if (!SERVER.equals(Application.getProcessName()) || !SERVER.equals(getPackageName())
                || Binder.getCallingPid() <= 0
                || checkCallingPermission(RIGHT) != PackageManager.PERMISSION_GRANTED) {
            throw new SecurityException();
        }
        Peer.require(this, Binder.getCallingUid(), CLIENT);
    }

    @Override public IBinder onBind(Intent intent) {
        String mode = intent.getAction();
        if (mode == null || !mode.matches("PASS|EXTRA|SHORT|STALE|FAIL|FD|WRONG|UNKNOWN|FIRST")) {
            return null;
        }
        return new IGms2Gca.Stub() {
            @Override public long connect(String pkg, String process, IBinder token) {
                caller();
                if (!CLIENT.equals(pkg) || !CLIENT.equals(process)
                        || token == null || !token.isBinderAlive()) throw new SecurityException();
                Log.i("REPLY_PEER", mode + "_CONNECT");
                return "FIRST".equals(mode) ? SAMPLE ^ 1 : SAMPLE;
            }

            @Override public long getConfig() {
                caller();
                Log.i("REPLY_PEER", mode + "_GET");
                return SAMPLE;
            }

            @Override public boolean onTransact(int code, Parcel in, Parcel out, int flags)
                    throws RemoteException {
                if (code == INTERFACE_TRANSACTION) {
                    // AIDL emits the constant directly here, independent of attachInterface().
                    if (!"WRONG".equals(mode)) return super.onTransact(code, in, out, flags);
                    out.writeString(DESCRIPTOR + "_old");
                    return true;
                }
                caller();
                Request.shape(code, in, out, flags, true);
                if (code == TRANSACTION_connect) return super.onTransact(code, in, out, flags);
                if (code != TRANSACTION_getConfig) throw new SecurityException();
                in.enforceInterface(DESCRIPTOR);
                in.enforceNoDataAvail();
                long sample = getConfig();
                if ("UNKNOWN".equals(mode)) return false;
                if ("FAIL".equals(mode)) {
                    out.writeException(new SecurityException());
                    return true;
                }
                out.writeNoException();
                if ("SHORT".equals(mode)) return true;
                out.writeLong("STALE".equals(mode) ? sample ^ 1 : sample);
                if ("EXTRA".equals(mode)) out.writeInt(7);
                if ("FD".equals(mode)) {
                    try {
                        ParcelFileDescriptor[] pair = ParcelFileDescriptor.createPipe();
                        try (ParcelFileDescriptor read = pair[0]; ParcelFileDescriptor write = pair[1]) {
                            out.writeFileDescriptor(read.getFileDescriptor());
                        }
                    } catch (IOException e) {
                        throw new IllegalStateException();
                    }
                    Log.i("REPLY_PEER", "FD_ADDED");
                }
                return true;
            }
        };
    }
}
