// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.holderparser;

import android.content.Context;

/** Three comparison fields only. Never accept, publish or retain a peer config. */
record StoreLimits(long version, long core, long store) {
    // Worker thread in a trusted process, after the remote call. Context is local.
    static StoreLimits recheck(Context owner, StoreLimits current, StoreLimits reply) {
        if (current == null || !current.equals(reply)) {
            throw new SecurityException("Missing or inconsistent Store limits");
        }
        // Re-read on every agreement, including equal versions. This profile has
        // one reviewed holder, so even a unanimous newer proposal is unsupported.
        Caps pinned = Caps.decode(Snapshot.read(owner));
        StoreLimits local = new StoreLimits(pinned.version, pinned.maxGmsCoreVersion,
                pinned.maxPlayStoreVersion);
        if (!local.equals(current)) {
            throw new SecurityException("Unreviewed Store limits");
        }
        return local;
    }
}
