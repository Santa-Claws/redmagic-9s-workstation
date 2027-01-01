package org.redmagicworkstation.fixture

import android.content.pm.ApplicationInfo

// The one platform policy dependency absent on an ordinary Android build.
internal object FixtureEligibility {
    @JvmField @Volatile var allowed = true

    fun isEnabledFor(app: ApplicationInfo, client: Boolean): Boolean =
        allowed && !client && app.packageName == "org.redmagicworkstation.fixture.runner"
}
