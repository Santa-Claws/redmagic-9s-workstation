package org.redmagicworkstation.guest;

import android.os.Build;
import android.os.Process;

public final class Guest {
    private static final String IMAGE = "generic/aosp_cf_x86_64_only_phone/vsoc_x86_64_only:"
            + "16/BP4A.251205.006/14654133:userdebug/test-keys";

    public static void requireOwner() {
        int uid = Process.myUid();
        if (uid < 10000 || uid > 19999 || !IMAGE.equals(Build.FINGERPRINT)) {
            throw new SecurityException("Requires the disposable Android 16 Cuttlefish Owner");
        }
    }
}
