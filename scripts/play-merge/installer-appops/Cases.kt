package fixture

import fixture.AppOpsService.AppOpsManager.*
import fixture.AppOpsService.PackageManagerInternal.ExternalSourcesPolicy.*

private class Trial {
    val service = Service()
    val backend = Backend(service)
    val app = AppOpsService(backend)
    val queue = app.mHandler
    fun modes() = backend.getUidMode(UID, DEVICE, OP) to backend.getPackageMode(PKG, OP, 0)
    fun trust() = app.trust(UID, PKG)
    fun set(uidMode:Boolean, mode:Int) {
        if (uidMode) app.setUid(UID, mode) else app.setPackage(UID, PKG, mode)
    }
    fun allow(uidMode:Boolean = false) {
        set(uidMode, MODE_ALLOWED)
        queue.drain()
        check(trust() == USER_TRUSTED)
        check(app.observed == listOf(MODE_ALLOWED))
        app.observed.clear()
        app.deliveredUids.clear()
        app.packageMessages.clear()
    }
}

private fun matrix() {
    for (uid in 0..3) for (pkg in 0..3) with(Trial()) {
        set(false, pkg)
        set(true, uid)
        check(modes() == (uid to pkg))
        for (unified in listOf(false, true)) {
            app.unified = unified
            val expected = if (uid == MODE_DEFAULT) pkg else uid
            check(app.checkOperation(OP, UID, PKG) == expected)
            check(trust() == when (expected) {
                MODE_ALLOWED -> USER_TRUSTED
                MODE_ERRORED -> USER_BLOCKED
                else -> USER_DEFAULT
            })
        }
        queue.drain()
        val prior = invalidations
        set(true, uid)
        set(false, pkg)
        check(invalidations == prior && queue.isEmpty())
        set(true, MODE_DEFAULT)
        set(false, MODE_DEFAULT)
        val owner = service.state.userStates.getValue(0)
        check(owner.packageAppOpModes.isEmpty() && owner.appIdAppOpModes.isEmpty())
    }
    with(Trial()) {
        allow()
        app.present = false // Legacy lookup with no UID or op record in the service.
        app.unified = false
        check(trust() == USER_DEFAULT)
        app.unified = true
        check(trust() == USER_TRUSTED)
    }
}

private fun delayed(uidMode:Boolean) = with(Trial()) {
    allow(uidMode)
    val before = modes()
    val initial = invalidations
    val snapshot = service.state
    set(uidMode, MODE_ERRORED)
    check(trust() == USER_BLOCKED && service.state !== snapshot)
    check(app.kills == 1 && invalidations == initial + 1)
    set(uidMode, MODE_ALLOWED)
    check(before == modes() && trust() == USER_TRUSTED)
    check(app.kills == 1 && invalidations == initial + 2)
    check(queue.size == 2 && app.observed.isEmpty())
    repeat(2) { queue.one() }
    check(queue.size == 2 && app.observed.isEmpty())
    if (!uidMode) check(app.packageMessages == listOf(MODE_ERRORED, MODE_ALLOWED))
    queue.drain()
    check(app.observed == listOf(MODE_ALLOWED, MODE_ALLOWED))
    check(app.deliveredUids == listOf(UID, UID))
}

private fun coalesced() = with(Trial()) {
    allow()
    val seen = mutableListOf<Int>()
    val prior = service.state
    backend.packagePolicy.addOnAppOpModeChangedListener(
        object : PackageAppOpPolicy.OnAppOpModeChangedListener() {
            override fun onAppOpModeChanged(packageName:String, userId:Int, appOpName:String,
                                            oldMode:Int, newMode:Int) {
                check(Thread.holdsLock(service.stateLock) && service.state === prior)
                seen.add(newMode)
            }
            override fun onStateMutated() {
                check(Thread.holdsLock(service.stateLock) && service.state !== prior)
            }
        })
    val initial = invalidations
    service.mutateState {
        with(backend.packagePolicy) {
            check(setAppOpMode(PKG, 0, OPSTR_REQUEST_INSTALL_PACKAGES, MODE_ERRORED))
            check(setAppOpMode(PKG, 0, OPSTR_REQUEST_INSTALL_PACKAGES, MODE_ALLOWED))
        }
    }
    check(seen == listOf(MODE_ERRORED, MODE_ALLOWED))
    check(invalidations == initial + 1 && queue.size == 1)
    queue.drain()
    check(app.packageMessages == listOf(MODE_ALLOWED))
}

private fun removed() = with(Trial()) {
    val other = UserHandle.getUid(10, UID)
    allow()
    set(true, MODE_ERRORED)
    backend.setUidMode(other, DEVICE, OP, MODE_ERRORED)
    backend.setPackageMode(PKG, OP, MODE_ALLOWED, 10)
    queue.drain()
    val initial = invalidations
    check(trust() == USER_BLOCKED)
    backend.removeUid(UID)
    check(trust() == USER_TRUSTED) // Package allow uncovered by UID record removal.
    check(backend.removePackage(PKG, 0))
    check(!backend.removePackage(PKG, 0))
    check(trust() == USER_DEFAULT)
    check(backend.getPackageMode(PKG, OP, 10) == MODE_ALLOWED)
    check(backend.getUidMode(other, DEVICE, OP) == MODE_ERRORED)
    check(queue.isEmpty() && invalidations == initial)
}

private fun globalRemoval(last:Boolean) = with(Trial()) {
    for (user in listOf(0,10)) {
        backend.setUidMode(UserHandle.getUid(user, UID), DEVICE, OP, MODE_ERRORED)
        backend.setPackageMode(PKG, OP, MODE_ALLOWED, user)
    }
    queue.drain()
    val initial = invalidations
    service.mutateState { with(service.policy) { removed(PKG, UID, last) } }
    for (user in listOf(0,10)) {
        check(backend.getPackageMode(PKG, OP, user) == MODE_DEFAULT)
        val expected = if (last) MODE_DEFAULT else MODE_ERRORED
        check(backend.getUidMode(UserHandle.getUid(user, UID), DEVICE, OP) == expected)
    }
    check(queue.isEmpty() && invalidations == initial)
}

private fun sameUidReturn() = with(Trial()) {
    allow()
    val before = modes()
    val initial = invalidations
    check(backend.removePackage(PKG, 0))
    check(trust() == USER_DEFAULT && queue.isEmpty())
    set(false, MODE_ALLOWED)
    check(modes() == before && trust() == USER_TRUSTED)
    check(queue.size == 1 && invalidations == initial + 1)
    queue.drain()
    check(app.packageMessages == listOf(MODE_ALLOWED) && app.observed == listOf(MODE_ALLOWED))
}

private fun lateLookup() {
    for (replacement in listOf(-1, UID, UID + 1)) with(Trial()) {
        allow()
        set(false, MODE_ERRORED)
        check(backend.removePackage(PKG, 0))
        app.installedUid = replacement
        queue.drain()
        check(app.packageMessages == listOf(MODE_ERRORED))
        check(app.deliveredUids == listOf(replacement).filter { it != -1 })
    }
    with(Trial()) {
        allow()
        set(false, MODE_ERRORED)
        queue.one()
        check(backend.removePackage(PKG, 0))
        app.installedUid = UID + 1
        queue.drain()
        check(app.deliveredUids == listOf(UID))
    }
}

fun main() {
    matrix()
    for (flag in listOf(false,true)) {
        delayed(flag)
        globalRemoval(flag)
    }
    coalesced()
    removed()
    sameUidReturn()
    lateLookup()
    println("PASS 16 mode pairs × 2 lookup paths, no-op and default pruning")
    println("PASS UID/package revoke then allow, synchronous storage signal, delayed reread, batch coalescing")
    println("PASS per-user removals, global package and last app ID removal, 4 lookup schedules")
}
