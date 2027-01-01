"""Stage a narrow companion caller check outside the source tree."""
import hashlib
from pathlib import Path
import sys

src = Path(sys.argv[1])/'components/packages/apps/GmsCompat/src/app/grapheneos/gmscompat'
out = Path(sys.argv[2])
out.mkdir(mode=0o700)
for name, digest in {
    'AbsContentProvider.java': '96adf49b7e1a03affe0ebe4a8687ad0a9a136726a27743153d1714170f5eb8a2',
    'RpcProvider.kt': 'ca719af0a814d338f4027979c2c45de59883fd458bdf1a43235d5cf500084fb5',
}.items():
    data = (src/name).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('Companion source mismatch for ' + name)
    if name == 'RpcProvider.kt':
        start = data.index(b'                // WRITE_GSERVICES')
        end = data.index(b'                wrapBinder(BinderGms2Gca)', start)
        data = data[:start] + b"""                val caller = callingPackage ?: throw SecurityException()
                val uid = Binder.getCallingUid()
                val app = try {
                    ctx.packageManager.getApplicationInfo(caller, 0)
                } catch (_: PackageManager.NameNotFoundException) {
                    throw SecurityException()
                }
                if (app.uid != uid || !GmsCompat.isEnabledFor(app, false)) {
                    throw SecurityException()
                }

""" + data[end:]
    (out/name).write_bytes(data)

# Reuse the actual generated Kotlin branch, without Android dependencies.
source = (out/'RpcProvider.kt').read_text()
check = source[source.index('val caller ='):source.index('wrapBinder(BinderGms2Gca)')]
if 'WRITE_GSERVICES' in source or source.count('wrapBinder(BinderGms2Gca)') != 1:
    raise ValueError('Unexpected companion dispatch')
template = Path(__file__).with_name('Caller.kt.in').read_text()
(out/'Caller.kt').write_text(template.replace('// CALLER_CHECK', check))

# Keep the full transaction source separate from the inert provider dependencies.
transactions = (src/'BinderGms2Gca.kt').read_bytes()
if hashlib.sha256(transactions).hexdigest() != 'bec59c31afbda6d7860fc1c395a624149649045797595a580c90b2b9b49778d9':
    raise ValueError('Unexpected Binder implementation')
lines = transactions.decode().splitlines(keepends=True)
for method, role in {
    'connect': 'pkg',
    'connectGmsCore': 'PACKAGE_GMS_CORE',
    'onPlayStorePendingUserAction': 'PACKAGE_PLAY_STORE',
    'maybeGetPlayStorePendingUserActionIntent': 'PACKAGE_PLAY_STORE',
}.items():
    index, = [i for i, line in enumerate(lines)
              if line.startswith('    override fun ' + method + '(') and line.endswith(' {\n')]
    if method == "connect":
        lines.insert(index + 1, "        checkProcessRole(pkg, processName, PACKAGE_GMS_CORE, "
                     "GmsHooks.PERSISTENT_GmsCore_PROCESS, PACKAGE_PLAY_STORE)\n")
    lines.insert(index + 1, f'        requireRole(ctx, {role})\n')

(out/'transactions').mkdir()
(out/'transactions/BinderGms2Gca.kt').write_text(''.join(lines))
role_source = Path(__file__).with_name('Role.kt.in').read_text()
(out/'Role.kt').write_text(role_source)
with (out/'Caller.kt').open('a') as tests:
    tests.write('\n' + role_source[role_source.index('internal fun requireRole'):])
