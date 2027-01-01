// SPDX-License-Identifier: Apache-2.0
package com.android.server.permission.access

import android.os.UserHandle
import java.lang.ref.WeakReference

/**
 * Process-local freshness check for previously reviewed Owner AppOps.
 * A match says nothing about current authorization or PackageManager identity.
 * Capture only from the live service. Never take a caller-supplied snapshot.
 */
internal class InstallerGeneration private constructor(
    private val uid: Int,
    private val packageName: String,
    owner: UserState,
) {
    private val uidModes = WeakReference(owner.appIdAppOpModes)
    private val packageModes = WeakReference(owner.packageAppOpModes)

    fun unchanged(service: AccessCheckingService, caller: Int, source: String): Boolean {
        if (caller != uid || source != packageName) return false
        return service.getState {
            val owner = state.userStates[UserHandle.USER_SYSTEM] ?: return@getState false
            uidModes.get() === owner.appIdAppOpModes &&
                packageModes.get() === owner.packageAppOpModes
        }
    }

    companion object {
        fun capture(service: AccessCheckingService, caller: Int, source: String): InstallerGeneration? {
            if (caller < 0 || UserHandle.getUserId(caller) != UserHandle.USER_SYSTEM ||
                !UserHandle.isApp(caller) || source.isBlank()) return null
            return service.getState {
                state.userStates[UserHandle.USER_SYSTEM]?.let { InstallerGeneration(caller, source, it) }
            }
        }
    }
}
