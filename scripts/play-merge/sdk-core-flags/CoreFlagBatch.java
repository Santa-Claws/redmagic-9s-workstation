// SPDX-License-Identifier: Apache-2.0
package com.android.internal.gmscompat;

import android.content.Intent;
import java.util.ArrayList;
import java.util.List;

/** Host only. GmsFlag still consults the host's synthetic permission context. */
final class CoreFlagBatch {
    private CoreFlagBatch() {}

    static List<Intent> collect(long word) {
        var projected = Projection.fromWord(word);
        var batch = new ArrayList<Intent>(22);
        GservicesFlags.collect(projected, batch);
        PhenotypeFlags.collect(projected, batch);
        return List.copyOf(batch);
    }
}
