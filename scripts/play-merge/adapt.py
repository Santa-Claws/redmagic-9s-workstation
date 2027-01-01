"""Bounded transformations for the exact reviewed three-way merge results."""
import hashlib

PINS = {
    'GmsCompatLib.java': '8ae8ce30d82ef43362dc45f6cb0ab57e58a9472b48e27764a9d200b2af8d078e',
    'ExternalStorageProvider.java': 'c2b547f1004e93833d0de7b4fbf63ac3e04ad795565a637e0242ed06c62fa22c',
    'AppsFilterImpl.java': '2a946a6fd40e02e68e2856e372f2f1f32d081047519241157cbf2efe2a376223',
    'DownloadProvider.java': '72caf2ef3c1f3b4a47d36199d39332f103e2e542ca11ff4f2f6a907eaa376de4',
    'GosPackageStatePermissions.java': 'cb70e5923d28276868d5d334c134d4e8e80723baf9c1ca39a4a3a22df3d906d0',
    'GmsCoreHooks.java': '99393745497ed53f9a9ac87e2496ff5e3da78fe2b5b93e3448280169ffe7ce48',
    'GmsCompat.java': 'da265e84a52c7a0c9317218c1fa7b5ced86c70f6a14f50b300de2062f82077bc',
}


def replace_range(data, start, stop, replacement=b''):
    pos = data.index(start)
    return data[:pos] + replacement + data[data.index(stop, pos):]


def adapt(name, data):
    if hashlib.sha256(data).hexdigest() != PINS[name]:
        raise ValueError('Review changed merge input for ' + name)
    if name == 'GmsCompatLib.java':
        anchor = b'        IGmsCompatLib lib;'
        guard = b"""        // Only load code from the factory library on the verified ROM image.
        android.content.pm.ApplicationInfo info = libCtx.getApplicationInfo();
        if (!"app.grapheneos.gmscompat.lib".equals(info.packageName)
                || !info.isSystemApp() || info.isUpdatedSystemApp() || !info.enabled) {
            throw new SecurityException("Expected factory GmsCompatLib");
        }

"""
        before = b'            int flags = Context.CONTEXT_INCLUDE_CODE'
        preflight = b"""            android.content.pm.ApplicationInfo candidate = appContext.getPackageManager()
                    .getApplicationInfo("app.grapheneos.gmscompat.lib", 0);
            if (!candidate.isSystemApp() || candidate.isUpdatedSystemApp() || !candidate.enabled) {
                throw new SecurityException("Expected factory GmsCompatLib");
            }
"""
        data = data.replace(before, preflight + before)
        return 'restricted', data.replace(anchor, guard + anchor)
    if name == 'DownloadProvider.java':
        # Preserve the local ContentValues checks in their entirety.
        return 'local-kept', None
    if name in ('AppsFilterImpl.java', 'ExternalStorageProvider.java'):
        start, block = data.split(b'<<<<<<< Lineage\n')
        ours, block = block.split(b'||||||| base\n')
        base, block = block.split(b'=======\n')
        theirs, end = block.split(b'>>>>>>> donor\n')
        if base:
            raise ValueError('Expected adjacent additions')
        return 'resolved', start + ours + theirs + end
    if name == 'GosPackageStatePermissions.java':
        data = replace_range(data, b'        grantedPermissions.put(Process.SHELL_UID',
                             b'        Computer computer = pm.snapshotComputer();')
        data = data.replace(b'        registerDevModeReceiver(pm);\n', b'')
        data = replace_range(data, b'    private static void registerDevModeReceiver',
                             b'    private static GosPackageStatePermission.Builder builder()')
    elif name == 'GmsCoreHooks.java':
        data = replace_range(data, b'        if (android.os.Build.IS_ENG)', b'        int flag = 0;')
    elif name == 'GmsCompat.java':
        data = replace_range(data, b'        String testPkgs =', b'    }\n', b'        return false;\n')
    else:
        raise ValueError(name)
    return 'restricted', data
