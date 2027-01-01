package org.redmagicworkstation.pixellab;

import android.content.Intent;
import android.net.Uri;

public final class Witness extends Trial {
    static Uri probe(Intent i) {
        require(i.getData() == null && i.getClipData() == null && i.getSelector() == null
                && i.getAction() == null && (i.getFlags() & MASK) == 0
                && i.getExtras() != null && i.getExtras().size() == 1);
        return token(i.getStringExtra("token"));
    }

    @Override void runTest() throws Exception {
        from(READER);
        grant(probe(getIntent()), false);
        setResult(RESULT_OK);
        finish();
    }
}
