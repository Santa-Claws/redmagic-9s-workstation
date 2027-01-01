// SPDX-License-Identifier: Apache-2.0
package android.app;

import android.os.Binder;
import android.os.Empty;
import android.os.IBinder;
import android.os.Process;
import com.android.internal.os.BinderInternal;
import com.android.server.pm.Cluster;
import java.util.concurrent.TimeUnit;

/** Entry point matching the previously checked two-child launcher and fixed JNI shim. */
public final class Smoke {
    private static native boolean publish(Binder context);

    public static void main(String[] args) {
        try {
            run();
        } catch (Throwable e) {
            e.printStackTrace();
            System.exit(1);
        }
    }

    static void run() throws Exception {
        if (Process.myUid() == 10000) {
            System.load("/system/lib64/libfixture.so");
            Empty context = new Empty();
            if (!publish(context)) throw new AssertionError("missing guest context");
            System.out.println("EMPTY READY");
            if (!context.done.await(125, TimeUnit.SECONDS)) throw new AssertionError("timeout");
            Thread.sleep(500);
        } else {
            if (Process.myUid() != 10001) throw new AssertionError("unexpected uid");
            IBinder root = null;
            for (int i = 0; i < 100 && root == null; i++) {
                Thread.sleep(100);
                root = BinderInternal.getContextObject();
            }
            if (root == null) throw new AssertionError("missing context");
            Cluster.run();
            Empty.finish(root);
        }
    }
}
