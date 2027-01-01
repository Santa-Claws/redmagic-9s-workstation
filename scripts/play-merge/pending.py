"""Stage guarded Store confirmation handling in the disposable companion build."""
from pathlib import Path
import sys

helper = Path(__file__).with_name('Pending.kt.in').read_text()


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Unexpected Store prompt source: ' + old)
    return text.replace(old, new)


def adapt(text):
    role = '        requireRole(ctx, PACKAGE_PLAY_STORE)\n'
    start = text.index('    override fun onPlayStorePendingUserAction(')
    end = text.index('    override fun maybeGetBinderDef(', start)
    first, second = text[start:end].split('    override fun maybeGetPlayStorePendingUserActionIntent()')
    if any(body.splitlines(keepends=True)[1] != role for body in (first, second)):
        raise ValueError('Expected Store role checks first')
    first = once(first, role, role + '''        val prompt = try {
            StorePrompt.parse(actionIntent, pkgName)
        } catch (_: RuntimeException) {
            null // Malformed parcel or URI.
        } ?: return
        val (confirmation, verifiedTarget) = prompt.confirmation(ctx) ?: return
''')
    first = once(first, 'startActivityIfVisible(actionIntent)', 'startActivityIfVisible(confirmation)')
    first = once(first, 'when (pkgName)', 'when (verifiedTarget)')
    first = once(first, 'getLaunchIntentForPackage(PACKAGE_PLAY_STORE)',
                 'getLaunchIntentForPackage(PACKAGE_PLAY_STORE) ?: return')
    begin = first.index('        Notifications.builder(')
    finish = first.index('        synchronized(playStorePendingUserActionIntents)')
    notify = ''.join('    ' + line for line in first[begin:finish].rstrip().splitlines(True))
    first = first[:begin] + '''        synchronized(storePrompts) {
            if (storePrompts.size >= 32) return
            storePrompts.addLast(prompt)
''' + notify + '''
        }
    }

'''
    second = '''    override fun maybeGetPlayStorePendingUserActionIntent(): Intent? {
''' + role + '''        repeat(32) {
            val next = synchronized(storePrompts) {
                val prompt = storePrompts.removeLastOrNull() ?: return null
                if (storePrompts.isEmpty()) {
                    Notifications.cancel(Notifications.ID_PLAY_STORE_PENDING_USER_ACTION)
                }
                prompt
            }
            next.confirmation(ctx)?.let { return it.first }
        }
        return null
    }

'''
    return once(text[:start], 'val playStorePendingUserActionIntents = ArrayDeque<Intent>()',
                'private val storePrompts = ArrayDeque<StorePrompt>()') + first + second + text[end:]


def tests():
    print(helper.split('// BEGIN pure checks')[1].split('// END pure checks')[0])
    print("""fun main() {
    fun handler(remove: Boolean = false, pkg: String = INSTALLER, app: String = INSTALLER,
        name: String = "$INSTALLER.InstallStart", alias: String? = null,
        enabled: Boolean = true, exported: Boolean = true, privileged: Boolean = true,
        system: Boolean = true) = validHandler(remove, pkg, app, name, alias,
            enabled, exported, privileged, system)
    val uninstall = "$INSTALLER.UninstallerActivity"
    check(handler() && handler(remove = true, name = uninstall))
    check(!handler(remove = true) && !handler(name = uninstall))
    check(!handler(pkg = "other.app") && !handler(app = "other.app"))
    check(!handler(name = "$INSTALLER.Other") && !handler(alias = uninstall))
    check(!handler(enabled = false) && !handler(exported = false))
    check(!handler(privileged = false) && !handler(system = false))
    fun eligible(id: Int = 42, actual: Int = id, uid: Int = 5, store: Boolean = true,
        sameUser: Boolean = true, pre: Boolean = false, approval: Boolean = false,
        sealed: Boolean = true, committed: Boolean = true, target: String? = "example.app",
        claimed: String? = null) = validSession(id, actual, 5, uid, store, sameUser,
            pre, approval, sealed, committed, target, claimed)
    check(eligible() && eligible(claimed = "example.app"))
    check(eligible(pre = true, approval = true, committed = false, sealed = false))
    check(!eligible(id = 0) && !eligible(actual = 43) && !eligible(uid = 6))
    check(!eligible(store = false) && !eligible(sameUser = false))
    check(!eligible(pre = true, approval = true) && !eligible(pre = true, committed = false))
    check(!eligible(sealed = false) && !eligible(committed = false))
    check(!eligible(target = null) && !eligible(claimed = "other.app"))
    check(!validTarget("example.app#suffix") && !validTarget("example.app/other"))
    check(!validTarget("example..app") && !validTarget("a".repeat(256)))
    println("Store prompt session checks passed")
}""")


if __name__ == '__main__':
    if sys.argv[1:] == ['--tests']:
        tests()
    else:
        root = Path.cwd()
        folder = root / 'src/app/grapheneos/gmscompat'
        source = folder / 'BinderGms2Gca.kt'
        if (sys.argv[1:] or not root.name.startswith('companion.') or
                source.resolve() != source or source.stat().st_nlink != 1 or
                not (folder / 'Role.kt').is_file()):
            raise ValueError('Expected a disposable guarded companion stage')
        result = adapt(source.read_text())
        with (folder / 'StorePrompt.kt').open('x') as output:
            output.write(helper)
        source.write_text(result)
