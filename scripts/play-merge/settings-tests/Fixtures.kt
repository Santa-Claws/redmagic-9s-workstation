package app.grapheneos.gmscompat

import java.util.concurrent.FutureTask
import java.util.concurrent.TimeUnit

object Context { const val MODE_PRIVATE = 0 }
object App {
    val files = HashMap<String, Prefs>()
    fun deviceProtectedStorageContext() = this
    fun getSharedPreferences(name: String, mode: Int): Prefs {
        check(mode == 0)
        return files.getOrPut(name) { Prefs() }
    }
}
class Prefs {
    val all = HashMap<String, String>()
    fun getString(key: String, default: String?) = all[key] ?: default
    fun edit() = Editor(this)
    class Editor(private val prefs: Prefs) {
        private val changes = HashMap<String, String?>()
        fun putString(key: String, value: String?) { changes[key] = value }
        fun commit(): Boolean {
            for ((key, value) in changes) {
                if (value == null) prefs.all.remove(key) else prefs.all[key] = value
            }
            return true
        }
    }
}
open class RemoteException : Exception()
class DeadObjectException : RemoteException()
class IBinder {
    interface DeathRecipient { fun binderDied() }
    val links = HashSet<DeathRecipient>()
    var dead = false
    fun linkToDeath(recipient: DeathRecipient, flags: Int) {
        if (dead) throw DeadObjectException()
        check(flags == 0 && links.add(recipient))
    }
    fun unlinkToDeath(recipient: DeathRecipient, flags: Int) {
        check(flags == 0)
        if (!links.remove(recipient)) throw NoSuchElementException()
    }
    fun die() {
        dead = true
        links.toList().forEach { it.binderDied() }
        links.clear()
    }
}
class Uri(val path: String) { companion object { fun parse(path: String) = Uri(path) } }
object Settings {
    const val AUTHORITY = "settings"
    object NameValueTable { fun getUriFor(base: Uri, key: String) = Uri(base.path + "/" + key) }
}
object Process {
    fun myUserHandle() = this
    const val identifier = 0
}
class IContentObserver(val token: IBinder = IBinder()) {
    var hook: () -> Unit = {}
    val events = ArrayList<String>()
    fun asBinder() = token
    fun onChangeEtc(self: Boolean, uris: Array<Uri>, flags: Int, user: Int) {
        check(!self && flags == 0 && user == 0)
        events.add(uris.single().path)
        hook()
    }
}
private fun denied(block: () -> Unit) {
    try { block() } catch (_: SecurityException) { return }
    error("Expected rejection")
}

fun main() {
    val a = Registry()
    val b = Registry()
    val shared = IContentObserver()
    a.owner = "core"
    b.owner = "store"
    a.privSettingsRegisterObserver("global", "a", shared)
    a.privSettingsRegisterObserver("global", "a", IContentObserver(shared.token))
    b.privSettingsUnregisterObserver(shared)
    check(a.privSettingsPutString("global", "a", "core-only"))
    check(b.privSettingsGetString("global", "a") == null)
    check(b.privSettingsPutString("global", "a", "store-only"))
    check(a.privSettingsGetString("global", "a") == "core-only")
    check(a.privSettingsGetString("secure", "a") == null)
    check(a.privSettingsPutString("config:ns", "a:b", "nested"))
    check(a.privSettingsGetString("config:ns", "a") == null)
    check(b.privSettingsGetString("config:ns", "a:b") == null)
    check(shared.events == listOf("content://settings/global/a"))
    a.owner = "store"
    check(a.privSettingsGetString("global", "a") == "store-only")
    a.privSettingsUnregisterObserver(shared)
    check(shared.token.links.size == 1)
    a.owner = "core"
    // Callback can obtain the registration and storage locks from another thread.
    shared.hook = {
        val task = FutureTask {
            check(a.privSettingsGetString("global", "a") == null)
            a.privSettingsUnregisterObserver(shared)
        }
        Thread(task).apply { isDaemon = true }.start()
        task.get(3, TimeUnit.SECONDS)
    }
    val stale = shared.token.links.single()
    check(a.privSettingsPutString("global", "a", null))
    check(shared.token.links.isEmpty())
    shared.hook = {}
    a.privSettingsRegisterObserver("global", "a", shared)
    stale.binderDied()
    check(a.privSettingsPutString("global", "a", "updated"))
    check(shared.events.size == 3)
    shared.token.die()
    a.privSettingsUnregisterObserver(shared)
    check(a.privSettingsPutString("global", "a", "no callback"))
    check(shared.events.size == 3)
    val observer = IContentObserver()
    repeat(64) { a.privSettingsRegisterObserver("secure", "key$it", observer) }
    a.privSettingsRegisterObserver("secure", "key0", observer)
    denied { a.privSettingsRegisterObserver("secure", "overflow", observer) }
    repeat(127) { a.privSettingsRegisterObserver("global", "a", IContentObserver()) }
    denied { a.privSettingsRegisterObserver("global", "a", IContentObserver()) }
    observer.token.links.clear()
    a.privSettingsUnregisterObserver(observer)
    a.privSettingsRegisterObserver("global", "a", IContentObserver())

    a.owner = "third"
    repeat(128) { check(a.privSettingsGetString("config:n$it", "a") == null) }
    repeat(64) { check(a.privSettingsPutString("config:n$it", "a", "x")) }
    check(!a.privSettingsPutString("config:extra", "a", "x"))
    check(a.privSettingsPutString("config:n1", "a", null))
    check(a.privSettingsPutString("config:extra", "a", "x"))
    check(!PrivSettings("third").putString("config:restart", "a", "x"))

    a.owner = "fourth"
    val keys = Array(128) { "k$it" }
    val values = Array(128) { "v" }
    check(a.privSettingsPutStrings("config:n0", keys, values))
    check(!a.privSettingsPutString("config:n0", "k128", "overflow"))
    for (i in 1..7) check(a.privSettingsPutStrings("config:n$i", keys, values))
    check(!a.privSettingsPutString("config:more", "a", "v"))
    check(!a.privSettingsPutStrings("config:n0", arrayOf("k0", "new"), arrayOf("bad", "v")))
    check(a.privSettingsGetString("config:n0", "k0") == "v")
    @Suppress("UNCHECKED_CAST")
    val deletion = arrayOf(null, "new") as Array<String>
    check(a.privSettingsPutStrings("config:n0", arrayOf("k0", "new"), deletion))
    check(a.privSettingsGetString("config:n0", "k0") == null)
    a.owner = "fifth"
    repeat(31) { check(a.privSettingsPutString("secure", "a$it", "x".repeat(8192))) }
    check(!a.privSettingsPutString("secure", "oversized", "x".repeat(8192)))
    denied { a.privSettingsPutString("secure", "bad/path", "no") }
    a.owner = "sixth"
    denied { a.privSettingsGetString("secure", "a") }
    check(App.files.size == 5)
    println("Host emulated settings checks passed")
}
