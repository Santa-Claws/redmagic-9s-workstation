// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.clientpair.receiver;

import android.content.Context;
import android.util.Log;
import app.grapheneos.gmscompat.wire.IClientOfGmsCore2Gca;
import app.grapheneos.gmscompat.wire.fileservice.IFileProxyService;
import static org.redmagicworkstation.clientpair.receiver.RpcProvider.*;

final class Endpoint extends IClientOfGmsCore2Gca.Stub {
    private final Context context;
    private final int uid;
    Endpoint(Context context, int uid) {
        this.context = context;
        this.uid = uid;
    }

    @Override public int noteBinderUse(String pkg, int state, String iface) {
        if (caller(context, pkg) != uid || state != 17 || !"trial.unknown".equals(iface)) throw denied();
        Log.i("PAIR_ENDPOINT", "NOTE_ACCEPTED");
        return 0;
    }

    @Override public IFileProxyService getGmsCoreFileProxyService() { throw denied(); }
    @Override public void showMissingAppNotification(String name) { throw denied(); }
    @Override public void showPlayIntegrityNotification(String name, boolean blocked) { throw denied(); }
    @Override public void onGoogleIdCredentialOptionInit() { throw denied(); }
}
