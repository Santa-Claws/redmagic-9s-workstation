package app.grapheneos.gmscompat;

import android.content.Context;
import android.content.pm.PackageManager;
import android.os.Binder;
import android.os.Bundle;

/** Synthetic pair only. Returns a plain, empty Binder without an interface or methods. */
final class Receipt {
    private static final String BASE = "org.redmagicworkstation.rpctrial";

    private Receipt() {}

    static Bundle forClient(Context ctx, String name) {
        PackageManager pm = ctx.getPackageManager();
        String own = ctx.getPackageName();
        if (!(BASE + ".receiver").equals(own) || !(BASE + ".client").equals(name)
                || pm.checkSignatures(name, own) != PackageManager.SIGNATURE_MATCH) {
            throw new SecurityException("RPC_PAIR");
        }
        Bundle result = new Bundle(1);
        result.putBinder("binder", new Binder());
        return result;
    }
}
