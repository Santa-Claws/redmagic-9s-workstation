// SPDX-License-Identifier: GPL-3.0-or-later
package org.redmagicworkstation.desktop;

import android.content.*;

public final class IdleExit extends BroadcastReceiver {
    @Override public void onReceive(Context context, Intent intent) {
        if ("org.redmagicworkstation.desktop.IDLE_EXIT".equals(intent.getAction()))
            ((Desktop)context.getApplicationContext()).idleExit(goAsync());
    }
}
