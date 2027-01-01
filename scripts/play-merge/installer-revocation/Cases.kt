// SPDX-License-Identifier: Apache-2.0
package com.android.server.permission.access

import android.app.AppOpsManager.MODE_ALLOWED
import android.app.AppOpsManager.MODE_DEFAULT
import android.app.AppOpsManager.MODE_ERRORED
import android.app.AppOpsManager.OPSTR_REQUEST_INSTALL_PACKAGES as OP
import java.util.concurrent.CountDownLatch
import java.util.concurrent.FutureTask
import java.util.concurrent.TimeUnit.SECONDS

private const val UID = 10234
private const val PKG = "fixture.source"

private fun service() = AccessCheckingService().apply {
    mutateState {
        for (user in listOf(0, 10)) newState.mutateUserStatesNoWrite().put(user, MutableUserState())
    }
}
private fun AccessCheckingService.token() = checkNotNull(InstallerGeneration.capture(this, UID, PKG))
private fun AccessCheckingService.current(token: InstallerGeneration) = token.unchanged(this, UID, PKG)
private fun AccessCheckingService.snapshot() = getState { state }
private fun AccessState.owner() = checkNotNull(userStates[0])
private fun AccessCheckingService.change(byUid: Boolean, mode: Int, expected: Boolean = true) {
    mutateState {
        val changed = if (byUid) with(policy.uid) { setAppOpMode(UID, 0, OP, mode) }
                      else with(policy.pkg) { setAppOpMode(PKG, 0, OP, mode) }
        check(changed == expected)
    }
}

fun copy() = with(service()) {
    check(android.app.AppOpsManager.opToDefaultMode(OP) == MODE_DEFAULT)
    val empty = token()
    check(current(empty))
    change(false, MODE_ALLOWED)
    check(!current(empty))
    val start = snapshot()
    val allowed = token()
    change(false, MODE_ALLOWED, false)
    check(snapshot() !== start && current(allowed))
    mutateState { newState.mutateUserState(0)!!.mutatePackageVersions().put(PKG, 99) }
    check(snapshot().owner() !== start.owner() && current(allowed))
    mutateState { with(policy.uid) { check(setAppOpMode(UID, 10, OP, MODE_ERRORED)) } }
    check(current(allowed))
    mutateState { with(policy.pkg) { check(setAppOpMode("fixture.other", 0, OP, MODE_ERRORED)) } }
    check(!current(allowed)) // Same-user false invalidation is deliberate.
}

fun binding() = with(service()) {
    val t = token()
    for (bad in listOf(-1, 0, 1000, 99000, UID + 100000)) {
        check(InstallerGeneration.capture(this, bad, PKG) == null)
    }
    check(InstallerGeneration.capture(this, UID, " ") == null)
    check(!t.unchanged(this, UID + 1, PKG) && !t.unchanged(this, UID, "fixture.other"))
    check(!service().current(t))
    mutateState { newState.mutateUserStatesNoWrite().remove(0) }
    check(InstallerGeneration.capture(this, UID, PKG) == null && !current(t))
    mutateState { newState.mutateUserStatesNoWrite().put(0, MutableUserState()) }
    check(!current(t))
}

fun transitions() {
    for (byUid in listOf(false, true)) with(service()) {
        change(byUid, MODE_ALLOWED)
        val granted = token()
        val old = snapshot().owner()
        change(byUid, MODE_ERRORED)
        check(!current(granted))
        val denied = token()
        change(byUid, MODE_ALLOWED)
        check(!current(granted) && !current(denied))
        val restored = token()
        change(byUid, MODE_DEFAULT)
        check(!current(restored))
        val now = snapshot().owner()
        check(now.appIdAppOpModes.isEmpty() && now.packageAppOpModes.isEmpty())
        check(if (byUid) old.appIdAppOpModes[UID]?.get(OP) == MODE_ALLOWED
              else old.packageAppOpModes[PKG]?.get(OP) == MODE_ALLOWED)
        val pruned = token()
        change(byUid, MODE_DEFAULT, false)
        check(current(pruned))
    }
}

fun removals() {
    for (byUid in listOf(false, true)) with(service()) {
        change(!byUid, MODE_ALLOWED)
        val initial = token()
        change(byUid, MODE_ERRORED)
        val denied = token()
        for (expected in listOf(true, false)) {
            val before = token()
            mutateState {
                val removed = if (byUid) with(policy.uid) { removeAppOpModes(UID, 0) }
                              else with(policy.pkg) { removeAppOpModes(PKG, 0) }
                check(removed == expected)
            }
            check(current(before) != expected)
        }
        // Same raw modes as initial, including one missing key.
        check(!current(initial) && !current(denied))
        val remaining = token()
        mutateState {
            if (byUid) with(policy.pkg) { onPackageRemoved(PKG, UID) }
            else with(policy.uid) { onAppIdRemoved(UID) }
        }
        check(!current(remaining))
        check(snapshot().owner().let { it.packageAppOpModes.isEmpty() && it.appIdAppOpModes.isEmpty() })
    }
}

fun batch() = with(service()) {
    val initial = token()
    mutateState {
        with(policy.uid) {
            check(setAppOpMode(UID, 0, OP, MODE_ERRORED))
            check(setAppOpMode(UID, 0, OP, MODE_DEFAULT))
        }
    }
    check(!current(initial) && snapshot().owner().appIdAppOpModes.isEmpty())
}

private class Injected : RuntimeException()

fun failure() = with(service()) {
    change(false, MODE_ALLOWED)
    val old = snapshot()
    val before = token()
    for (duringWrite in listOf(false, true)) {
        persistence.beforePublish = { throw Injected() }
        try {
            mutateState {
                with(policy.pkg) { check(setAppOpMode(PKG, 0, OP, MODE_ERRORED)) }
                if (!duringWrite) throw Injected()
            }
            error("missing failure")
        } catch (_: Injected) {
            check(snapshot() === old && current(before))
            check(old.owner().packageAppOpModes[PKG]?.get(OP) == MODE_ALLOWED)
        }
    }
    persistence.beforePublish = {}
    policy.pkg.addOnAppOpModeChangedListener(object : PackageAppOpPolicy.OnAppOpModeChangedListener() {
        override fun onAppOpModeChanged(packageName:String, userId:Int, appOpName:String,
                                        oldMode:Int, newMode:Int) {}
        override fun onStateMutated() { throw Injected() }
    })
    try {
        change(false, MODE_ERRORED)
        error("missing failure")
    } catch (_: Injected) {
        check(snapshot() !== old && !current(before))
        check(snapshot().owner().packageAppOpModes[PKG]?.get(OP) == MODE_ERRORED)
    }
}

// Pause the writer on either side of the volatile assignment while a second thread reads.
fun publication() = with(service()) {
    change(false, MODE_ALLOWED)
    val before = token()
    val writing = CountDownLatch(1)
    val publish = CountDownLatch(1)
    val listener = CountDownLatch(1)
    val finish = CountDownLatch(1)
    persistence.beforePublish = {
        check(it.owner().packageAppOpModes[PKG]?.get(OP) == MODE_ERRORED)
        writing.countDown()
        check(publish.await(5, SECONDS))
    }
    policy.pkg.addOnAppOpModeChangedListener(object : PackageAppOpPolicy.OnAppOpModeChangedListener() {
        override fun onAppOpModeChanged(packageName:String, userId:Int, appOpName:String,
                                        oldMode:Int, newMode:Int) {}
        override fun onStateMutated() {
            check(Thread.holdsLock(stateLock))
            listener.countDown()
            check(finish.await(5, SECONDS))
        }
    })
    val writer = FutureTask { change(false, MODE_ERRORED) }
    Thread(writer).start()
    try {
        check(writing.await(5, SECONDS))
        check(current(before) && snapshot().owner().packageAppOpModes[PKG]?.get(OP) == MODE_ALLOWED)
        publish.countDown()
        check(listener.await(5, SECONDS))
        check(!current(before) && snapshot().owner().packageAppOpModes[PKG]?.get(OP) == MODE_ERRORED)
    } finally {
        publish.countDown()
        finish.countDown()
        writer.get(6, SECONDS)
    }
}
