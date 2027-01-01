package app.grapheneos.gmscompat;

import android.content.Context;
import android.os.Bundle;

/** This variant cannot issue a handle, even for a recognized caller. */
final class Receipt {
    private Receipt() {}

    static Bundle forClient(Context ctx, String name) {
        throw new SecurityException("RPC_DISABLED");
    }
}
