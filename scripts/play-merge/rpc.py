"""Produce the two guarded Binder implementations, provider and isolated host caller checks."""
import hashlib
from pathlib import Path
import re
import sys

src = Path(sys.argv[1])/'components/packages/apps/GmsCompat/src/app/grapheneos/gmscompat'
out = Path(sys.argv[2])
out.mkdir(mode=0o700)
transactions = out/'transactions'
transactions.mkdir()
pins = {
    'AbsContentProvider.java': '96adf49b7e1a03affe0ebe4a8687ad0a9a136726a27743153d1714170f5eb8a2',
    'RpcProvider.kt': 'ca719af0a814d338f4027979c2c45de59883fd458bdf1a43235d5cf500084fb5',
    'BinderGms2Gca.kt': 'bec59c31afbda6d7860fc1c395a624149649045797595a580c90b2b9b49778d9',
    'BinderClientOfGmsCore2Gca.kt': '86f3a3cab9c5d30102ba061739316765027201c8f77c7fe998c5a25437edd308',
}


def read(name):
    data = (src/name).read_bytes()
    if hashlib.sha256(data).hexdigest() != pins[name]:
        raise ValueError('Companion source mismatch for ' + name)
    return data.decode()


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Unexpected companion source for ' + old)
    return text.replace(old, new)


def guard(code, guards):
    """Require a one-to-one mapping, including the normally public client interface."""
    lines = code.splitlines(keepends=True)
    methods = re.findall(r'^    override fun (\w+)\(', code, re.MULTILINE)
    if len(methods) != len(guards) or set(methods) != set(guards):
        raise ValueError('Unexpected Binder methods ' + repr(set(methods) ^ set(guards)))
    for method, check in guards.items():
        index, = [i for i, line in enumerate(lines)
                  if line.startswith('    override fun ' + method + '(') and line.endswith(' {\n')]
        lines.insert(index + 1, ''.join('        ' + line + '\n' for line in check.splitlines()))
    return ''.join(lines)


(out/'AbsContentProvider.java').write_text(read('AbsContentProvider.java'))
provider = read('RpcProvider.kt')
check = '''val caller = callingPackage ?: throw SecurityException()
                requireRole(ctx, caller)'''
start = provider.index('                // WRITE_GSERVICES')
end = provider.index('                wrapBinder(BinderGms2Gca)', start)
provider = provider[:start] + '                ' + check + '\n' + provider[end:]
provider = once(provider, '                // any client of GMS Core is allowed to access this binder',
                '                requireClient(ctx, callingPackage ?: throw SecurityException())')
provider = once(provider, 'Integer.parseInt(whichStr)', 'whichStr.toIntOrNull()')
provider = once(provider, 'throw IllegalArgumentException(whichStr)', 'throw IllegalArgumentException()')
provider = once(provider, 'import android.app.compat.gms.GmsCompat\nimport android.content.pm.PackageManager\n', '')
if 'WRITE_GSERVICES' in provider or provider.count('wrapBinder(BinderGms2Gca)') != 1:
    raise ValueError('Unexpected provider dispatch')
(out/'RpcProvider.kt').write_text(provider)

# The host tests exercise the same guard code with synthetic manager results.
role = Path(__file__).with_name('Role.kt.in').read_text()
(out/'Role.kt').write_text(role)
template = Path(__file__).with_name('Caller.kt.in').read_text()
(out/'Caller.kt').write_text(once(template, '// CALLER_CHECK', check) + '\n'
                             + role[role.index('internal fun requireRole'):])

core = 'requireRole(ctx, PACKAGE_GMS_CORE)'
store = 'requireRole(ctx, PACKAGE_PLAY_STORE)'
own = 'requireRole(ctx, callerPkg)'
eligible = 'requireRole(ctx, null)'
restricted = {
    'connect': '''requireRole(ctx, pkg)
checkProcessRole(pkg, processName, PACKAGE_GMS_CORE, GmsHooks.PERSISTENT_GmsCore_PROCESS, PACKAGE_PLAY_STORE)''',
    'connectGmsCore': core + '\nif (fileProxyService != null) throw SecurityException()',
    'onPlayStorePendingUserAction': store,
    'maybeGetPlayStorePendingUserActionIntent': store,
    'showPlayStoreMissingObbPermissionNotification': store,
    'requestConfigUpdate': store,
    'maybeGetBinderDef': own,
    'showMissingPostNotifsPermissionNotification': own,
    'startActivityFromTheBackground': own + '''
checkActivity(callerPkg, intent.creatorPackage, intent.creatorUid, intent.isImmutable, intent.isActivity)''',
    'showGmsCoreMissingPermissionForNearbyShareNotification': core,
    'showGmsCoreMissingNearbyDevicesPermissionGeneric': core,
    'maybeShowContactsSyncNotification': core,
    'maybeShowGmsCoreRestrictedBackgroundDataNotif': core,
    'getMediaProjectionNotification': core,
    'maybeShowRcsRequirementsNotification': core,
    # Stock ApplicationErrorReport is preserved. No forwarding or crash payloads.
    'onUncaughtException': 'throw SecurityException()',
    'privSettingsGetString': eligible + '\ncheckSetting(ns, key)',
    'privSettingsPutString': eligible + '\ncheckSetting(ns, key, value)',
    'privSettingsPutStrings': eligible + '\ncheckBatch(ns, keys, values)',
    'privSettingsRegisterObserver': eligible + '\ncheckSetting(ns, key, observer = true)',
    'privSettingsUnregisterObserver': eligible,
    'raisePackageToForeground': '''val caller = requireRole(ctx, null)
if (!allowLift(caller, targetPkg, durationMs)) return''',
}
name = 'BinderGms2Gca.kt'
code = guard(read(name), restricted)
start = code.index('    override fun onUncaughtException(aer: ApplicationErrorReport) {\n')
end = code.index('    override fun requestConfigUpdate(', start)
if not code[start:end].splitlines()[1] == '        throw SecurityException()':
    raise ValueError('Crash forwarding must be disabled')
code = code[:start] + ''.join(code[start:].splitlines(keepends=True)[:2]) + '    }\n\n' + code[end:]
code = once(code, '''        if (fileProxyService != null) {
            gmsCoreFileProxyService = fileProxyService
        }
''', '')
code = once(code, 'TempServiceBinding.create(targetPkg, durationMs, reason, reasonCode)',
            'TempServiceBinding.create(targetPkg, durationMs, null, reasonCode)')
(transactions/name).write_text(code)

name = 'BinderClientOfGmsCore2Gca.kt'
code = once(read(name), 'IFileProxyService = BinderGms2Gca.gmsCoreFileProxyService!!',
            'IFileProxyService {\n        throw SecurityException()\n    }')
ordinary = {
    'maybeGetBinderDef': 'requireClient(App.ctx(), callerPkg)',
    'getGmsCoreFileProxyService': 'requireClient(App.ctx(), null)',
    'showMissingAppNotification': 'requireClient(App.ctx(), null)',
    'showPlayIntegrityNotification': 'requireClient(App.ctx(), pkgName)',
    'onGoogleIdCredentialOptionInit': 'requireClient(App.ctx(), null)',
}
code = guard(code, ordinary)
code = once(code, '        Log.d(TAG, "caller: $pkgName")\n', '')
(transactions/name).write_text(code)
print(f'Checked {len(restricted)} restricted and {len(ordinary)} ordinary Binder entry points')
