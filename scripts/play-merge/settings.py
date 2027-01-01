"""Isolate the emulated settings of each verified package in a disposable companion stage."""
from hashlib import sha256
from pathlib import Path
import sys

PIN = '568de5044b447b7ebce32f9e5c76acf9ea673510afd23fb4271588fa982e8854'
PKG = Path('src/app/grapheneos/gmscompat')

# One preferences file per signed role. Read misses never allocate per-namespace
# state. All quotas are checked on final contents, including after restarts.
IMPLEMENTATION = '''package app.grapheneos.gmscompat

import android.content.Context
import android.database.IContentObserver
import android.net.Uri
import android.os.DeadObjectException
import android.os.IBinder
import android.os.Process
import android.os.RemoteException
import android.provider.Settings

internal class PrivSettings(owner: String) {
    private val prefs by lazy {
        App.deviceProtectedStorageContext().getSharedPreferences(
            "emulated.v1.$owner", Context.MODE_PRIVATE)
    }

    // Role.kt forbids '/' in either segment. Null values remove keys.
    fun getString(ns: String, key: String): String? =
        synchronized(this) { prefs.getString("$ns/$key", null) }

    fun putString(ns: String, key: String, value: String?): Boolean =
        write(ns, arrayOf(key), arrayOf(value))

    fun putStrings(ns: String, keys: Array<String>, values: Array<String>): Boolean =
        write(ns, keys, values)

    private fun write(ns: String, keys: Array<String>, values: Array<out String?>): Boolean {
        if (keys.isEmpty()) return true
        synchronized(this) {
            val sizes = HashMap<String, Int>()
            for ((path, value) in prefs.all) {
                sizes[path] = (value as? String ?: return false).length
            }
            for (i in keys.indices) {
                val path = "$ns/${keys[i]}"
                val value = values[i]
                if (value == null) sizes.remove(path) else sizes[path] = value.length
            }
            if (sizes.size > 1024) return false
            var units = 0
            val counts = HashMap<String, Int>()
            for ((path, size) in sizes) {
                units += path.length + size
                if (units > 262144) return false
                val space = path.substringBefore('/')
                val count = (counts[space] ?: 0) + 1
                if (count > 128) return false
                counts[space] = count
            }
            if (counts.size > 64) return false

            val edit = prefs.edit()
            for (i in keys.indices) edit.putString("$ns/${keys[i]}", values[i])
            if (!edit.commit()) return false
        }
        // Only global and secure allow observers. DeviceConfig batches cannot fan out.
        if (ns == "global" || ns == "secure") keys.forEach { notifyObservers(ns, it) }
        return true
    }

    private val observers = HashMap<IBinder, Subscription>()

    private inner class Subscription(val token: IBinder, val callback: IContentObserver)
            : IBinder.DeathRecipient {
        val keys = HashSet<String>()
        override fun binderDied() {
            synchronized(observers) {
                // A stale death callback must never evict a later registration.
                if (observers[token] === this) observers.remove(token)
            }
        }
    }

    fun addObserver(ns: String, key: String, observer: IContentObserver) {
        val token = observer.asBinder()
        val path = "$ns/$key"
        synchronized(observers) {
            var sub = observers[token]
            if (sub == null) {
                if (observers.size >= 128) throw SecurityException()
                sub = Subscription(token, observer)
                try {
                    token.linkToDeath(sub, 0)
                } catch (_: RemoteException) {
                    return
                }
                observers[token] = sub
            }
            if (sub.keys.size >= 64 && path !in sub.keys) throw SecurityException()
            sub.keys.add(path)
        }
    }

    fun removeObserver(observer: IContentObserver) {
        val token = observer.asBinder()
        val sub = synchronized(observers) { observers.remove(token) } ?: return
        try {
            token.unlinkToDeath(sub, 0)
        } catch (_: NoSuchElementException) {
            // Concurrent death or prior unlink.
        }
    }

    private fun notifyObservers(ns: String, key: String) {
        val path = "$ns/$key"
        val snapshot = synchronized(observers) { observers.values.filter { path in it.keys } }
        if (snapshot.isEmpty()) return
        val base = Uri.parse("content://${Settings.AUTHORITY}/$ns")
        val uri = Settings.NameValueTable.getUriFor(base, key)
        val user = Process.myUserHandle().identifier
        for (sub in snapshot) {
            try {
                sub.callback.onChangeEtc(false, arrayOf(uri), 0, user)
            } catch (_: DeadObjectException) {
                sub.binderDied()
            } catch (_: RemoteException) {
                // A transient delivery failure must not suppress unrelated callbacks.
            }
        }
    }
}
'''

REGISTRY = '''    private val settingsOwners = HashMap<String, PrivSettings>()

    private fun callerSettings(): PrivSettings {
        val owner = requireRole(ctx, null)
        return synchronized(settingsOwners) {
            settingsOwners.getOrPut(owner) {
                // The reviewed production framework enables five verified package IDs.
                if (settingsOwners.size >= 5) throw SecurityException()
                PrivSettings(owner)
            }
        }
    }
'''


def transform(text):
    old = '    private val privSettings = PrivSettings()\n'
    if text.count(old) != 1:
        raise ValueError('Unexpected settings registry')
    text = text.replace(old, REGISTRY)
    methods = ('GetString', 'PutString', 'PutStrings', 'RegisterObserver', 'UnregisterObserver')
    for suffix in methods:
        start = text.index('    override fun privSettings' + suffix + '(')
        end = text.index('\n    }', start)
        body = text[start:end]
        guard = '        requireRole(ctx, null)'
        if body.splitlines()[1] != guard or body.count('privSettings.') != 1:
            raise ValueError('Unexpected guarded settings entry point')
        text = text[:start] + body.replace(guard, '        val privSettings = callerSettings()') + text[end:]
    if text.count('override fun privSettings') != len(methods):
        raise ValueError('Unreviewed settings method')
    return text


def main():
    binder = PKG / 'BinderGms2Gca.kt'
    settings = PKG / 'PrivSettings.kt'
    if sys.argv[1:] or not Path.cwd().name.startswith('companion.'):
        raise ValueError('Expected disposable companion stage')
    for path in (binder, settings):
        if path.resolve() != Path.cwd() / path or path.stat().st_nlink != 1:
            raise ValueError('Expected a fresh private copy')
    if sha256(settings.read_bytes()).hexdigest() != PIN or not (PKG / 'Role.kt').is_file():
        raise ValueError('Expected pinned companion with caller guards')
    result = transform(binder.read_text())
    settings.write_text(IMPLEMENTATION)
    binder.write_text(result)


if __name__ == '__main__':
    main()
