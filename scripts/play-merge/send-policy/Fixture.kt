// Minimal in-memory Android type doubles. Signer strings stand for digests, never real keys.
private const val CORE = "com.google.android.gms"
private const val STORE = "com.android.vending"
private const val RECEIVE = "com.google.android.c2dm.permission.RECEIVE"
private const val READ = "com.google.android.providers.gsf.permission.READ_GSERVICES"
private const val ID = 10041
private const val SEND = TiroSender.SEND
private const val OLD = "f0fd6c5b410f25cb25c3b53346c8972fae30f8ee7411df910480ad6b2d60db83"
private const val MAIN = "7ce83c1b71f3d572fed04c8d40c5cb10ff75e6d87d9df6fbd53f0468c2905053"
private const val CURRENT = "5f2391277b1dbd489000467e4c2fa6af802430080457dce2f618992e9dfb5402"

data class User(val isInstalled: Boolean = true, val isInstantApp: Boolean = false,
                val isHidden: Boolean = false)
data class Details(val signatures: List<String>? = listOf(CURRENT),
                   val pastSigningCertificates: List<String>? = listOf(OLD, MAIN, CURRENT))
data class App(val packageName: String = CORE, val longVersionCode: Long = 263234035L,
               val requestedPermissions: Set<String> = setOf(SEND),
               val signingDetails: Details = Details())
data class PackageState(val appId: Int = ID, val packageName: String = CORE,
                        val isSystem: Boolean = false, val isPrivileged: Boolean = false,
                        val shared: Boolean = false, val androidPackage: App? = App(),
                        val user: User? = User()) {
    fun hasSharedUser() = shared
    val userStates get() = mapOf(0 to user)
}
data class Permission(val isReconciled: Boolean = true, val type: Int = TYPE_MANIFEST,
                      val name: String = SEND, val packageName: String = CORE,
                      val appId: Int = ID, val protectionLevel: Int = 18) {
    companion object { const val TYPE_MANIFEST = 0 }
}
data class External(val appIdPackageNames: Map<Int, Set<String>>,
                    val packageStates: Map<String, PackageState>)
data class SystemState(val permissions: Map<String, Permission>)
data class State(val externalState: External, val systemState: SystemState)
data class GetStateScope(val state: State)

fun main() {
    val core = PackageState()
    var tests = 0
    fun test(ok: Boolean = false, owner: Permission? = Permission(), id: Int = ID,
             names: Set<String>? = setOf(CORE), pkg: PackageState? = core,
             observed: PackageState? = null, user: Int = 0,
             receive: Permission? = Permission(name = RECEIVE, protectionLevel = 0),
             read: Permission? = Permission(name = READ, protectionLevel = 0)) {
        val ext = External(names?.let { mapOf(id to it) }.orEmpty(),
                           pkg?.let { mapOf(CORE to it) }.orEmpty())
        val sys = SystemState(listOfNotNull(owner?.let { SEND to it }, receive?.let { RECEIVE to it },
                                          read?.let { READ to it }).toMap())
        val state = GetStateScope(State(ext, sys))
        tests++
        check(TiroSender.eligible(state, id, user, observed) == ok) { "failed case $tests" }
    }
    test(true)
    test(true, observed = core.copy())
    test(owner = null)
    test(pkg = null)
    test(receive = null)
    test(read = null)
    test(receive = Permission(name = RECEIVE, protectionLevel = 0, packageName = STORE))
    test(read = Permission(name = READ, protectionLevel = 0, appId = ID+1))
    test(names = null)
    test(names = setOf(CORE, STORE))
    test(names = setOf(STORE))
    test(user = 10)
    test(id = 1000, pkg = core.copy(appId = 1000), owner = Permission(appId = 1000))
    for (owner in listOf(Permission(false), Permission(type = 2), Permission(name = "other"),
            Permission(packageName = STORE), Permission(appId = ID+1), Permission(protectionLevel = 0),
            Permission(protectionLevel = 2))) test(owner = owner)
    val bad = mutableListOf(core.copy(user = null), core.copy(appId = ID+1), core.copy(packageName = STORE),
        core.copy(isSystem = true), core.copy(isPrivileged = true), core.copy(shared = true),
        core.copy(androidPackage = null), core.copy(user = User(false)),
        core.copy(user = User(isInstantApp = true)), core.copy(user = User(isHidden = true)),
        core.copy(androidPackage = App(STORE)), core.copy(androidPackage = App(longVersionCode = 1)),
        core.copy(androidPackage = App(requestedPermissions = emptySet())))
    for (details in listOf(Details(null), Details(listOf(MAIN)), Details(listOf(MAIN, CURRENT)),
            Details(pastSigningCertificates = null), Details(pastSigningCertificates = listOf(CURRENT)),
            Details(pastSigningCertificates = listOf(MAIN, OLD, CURRENT)))) {
        bad.add(core.copy(androidPackage = App(signingDetails = details)))
    }
    for (item in bad) {
        test(pkg = item)
        test(observed = item)
    }
    println("Kotlin policy cases passed: $tests (two eligible, remaining denied)")
}
