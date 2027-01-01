"""Reduce a freshly extracted, pinned GmsCompat tree for a host build. Never edit a donor."""
import hashlib
import sys
from pathlib import Path
from zipfile import ZipFile

PIN = 'e848dc308448578a5b5f221cdac6ff5980ee9abe83dde11c9a46eaada0773244'
ASSET = Path('assets/gmscompat_config')
PKG = Path('src/app/grapheneos/gmscompat')


def check(value, what):
    if not value:
        raise ValueError(what)


def once(text, old, new=''):
    check(text.count(old) == 1, 'ambiguous replacement ' + old)
    return text.replace(old, new)


def cut(text, start, end, new=''):
    begin = text.index(start)
    finish = text.index(end, begin)
    return once(text, text[begin:finish], new)


def unimport(text, *imports):
    for imp in imports:
        text = once(text, 'import ' + imp + '\n')
    return text


def trim_permissions():
    ui = PKG/'configui'
    path = ui/'BaseGosConfigFragment.kt'
    text = unimport(path.read_text(), 'android.content.pm.GosPackageState',
                    'android.permission.PermissionManager', 'androidx.preference.SwitchPreferenceCompat')
    text = once(text, '    protected val pkgFlagPrefs = mutableMapOf<Int, SwitchPreferenceCompat>()\n')
    text = once(text, 'for [GosPackageState] preferences and app dependency preferences',
                'for app dependency preferences')
    text = once(text, 'other than [GosPackageState] preferences and app', 'other than app')
    text = cut(text, ' * Use [addPkgFlagPerm]', ' * To display potential issues')
    text = cut(text, '    protected fun addPkgFlagPerm(', '    protected fun createAppInfoIntent(')
    text = cut(text, '        val ps = GosPackageState.get', '        packagePrefs.entries.forEach')
    text = cut(text, '    protected fun GosPackageState.Editor.applyOrPressBack()', "    // it's not clear")
    path.write_text(text)
    path = ui/'gmscore/GmsCoreConfig.kt'
    text = unimport(path.read_text(), 'android.app.compat.gms.GmsCorePackageFlag')
    path.write_text(cut(text, '        screen.addCategory(R.string.permissions_category)',
                        '        screen.addCategory(R.string.rcs_activation_category)'))
    path = ui/'aauto/AndroidAutoConfig.kt'
    text = unimport(path.read_text(), 'android.app.compat.gms.AndroidAutoPackageFlag')
    path.write_text(cut(text, '            addPkgFlagPerm(',
                        '            addPref(getText(R.string.aauto_app_info_title))'))
    path = Path('AndroidManifest.xml')
    text = path.read_text()
    text = once(text, '        android:name=".App"\n',
                '        android:name=".App"\n        android:allowBackup="false"\n')
    text = once(text, '    <!-- needed for config fragments for updating permissions for Android Auto, etc. -->\n')
    for perm in ['app.grapheneos.logviewer.SHOW_ERROR_REPORT',
                 'android.permission.UPDATE_AND_INVALIDATE_PERMISSION_STATE']:
        text = once(text, f'    <uses-permission android:name="{perm}" />\n')
    for pkg in ['app.grapheneos.gmscompat.config', 'app.grapheneos.gmscompat.config.dev',
                'app.grapheneos.apps']:
        text = once(text, f'        <package android:name="{pkg}" />\n')
    path.write_text(text)
    path = Path('res/values/strings.xml')
    text = once(path.read_text(), 'Tap to see the details', 'Tap to open app info')
    path.write_text(once(text, 'Google Play services may need permission to do ICC authentication with device identifiers',
                         'ICC authentication with device identifiers is unavailable on this build'))


def embed_config():
    data = Path('gmscompat_config').read_bytes()
    check(len(data) == 12128 and hashlib.sha256(data).hexdigest() == PIN, 'unexpected config')
    ASSET.parent.mkdir()
    ASSET.write_bytes(data)
    path = Path('Android.bp')
    text = once(path.read_text(), '        "GmsCompatConfig",\n')
    path.write_text(once(text, '    resource_dirs: [', '    asset_dirs: ["assets"],\n    resource_dirs: ['))
    path = PKG/'GmsCompatConfigParser.java'
    text = unimport(path.read_text(), 'android.content.pm.ApplicationInfo;', 'java.util.Objects;',
                    'java.util.zip.ZipEntry;', 'java.util.zip.ZipFile;',
                    'static app.grapheneos.gmscompat.Const.IS_DEV_BUILD;')
    text = once(text, 'private final boolean strict = IS_DEV_BUILD && Build.VERSION.SDK_INT >= 33;',
                'private final boolean strict = true;')
    # Digest verified at staging and after resource linking. Only read the signed APK's own asset.
    text = cut(text, '    public static GmsCompatConfig exec(Context ctx)', '        GmsCompatConfig res = new GmsCompatConfig();',
               '''    public static GmsCompatConfig exec(Context ctx) {
        final long version = 170;
        final byte[] configBytes;
        try (InputStream in = ctx.getAssets().open("gmscompat_config")) {
            configBytes = in.readNBytes(12129);
            if (configBytes.length != 12128 || !java.util.Arrays.equals(
                    java.security.MessageDigest.getInstance("SHA-256").digest(configBytes),
                    java.util.HexFormat.of().parseHex("''' + PIN + '''"))) {
                throw new SecurityException("Invalid embedded config");
            }
        } catch (IOException | java.security.NoSuchAlgorithmException e) {
            throw new IllegalStateException("Could not verify embedded config", e);
        }
        ArrayList<String> lines = parseLines(new String(configBytes, java.nio.charset.StandardCharsets.UTF_8));
''')
    path.write_text(text)
    path = PKG/'App.java'
    path.write_text(once(path.read_text(), '\n            new ConfigUpdateReceiver(ctx);\n'))
    (PKG/'ConfigUpdateReceiver.java').unlink()


def trim_updates():
    path = PKG/'BinderGms2Gca.kt'
    text = unimport(path.read_text(), 'android.ext.LogViewerApp',
                    'app.grapheneos.gmscompat.GmsCompatConfigParser.configHolderInfo',
                    'java.util.concurrent.CountDownLatch', 'java.util.function.Consumer')
    text = once(text, '    @Volatile\n    private var config =', '    private val config =')
    text = cut(text, '        // Config holder update event', '        if (!persistentFgServiceLatch.await')
    text = cut(text, '    fun parseAndUpdateConfig()', '    @Volatile\n    var gmsCoreFileProxyService')
    text = once(text, '    @Volatile\n    var gmsCoreFileProxyService: IFileProxyService? = null\n')
    text = once(text, '        var checkForConfigUpdate = false\n')
    text = cut(text, '            if (ts - prevConfigUpdate', '            if (stackTraceId == prev')
    text = cut(text, '        if (checkForConfigUpdate)', '    private fun showAndroidAutoMissingBaselinePermsNotif()',
               '        if (showNotification) showGmsCrashNotification(aer)\n    }\n\n')
    text = once(text, '    private var prevConfigUpdateCheckTimestamp = 0L\n')
    text = cut(text, '        val TAG = "requestConfigUpdate"', '    private fun shouldIgnoreCrash',
               '        return config\n    }\n\n')
    text = once(text, '            Log.d(TAG, "showGmsCrashNotification: ignored $stackTrace")\n')
    text = cut(text, '        val intent = Intent(Intent.ACTION_APP_ERROR)',
               '        Notifications.builder(Notifications.CH_GMS_CRASHED).run {',
               '''        val intent = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                            Uri.fromParts("package", aer.packageName, null))

''')
    path.write_text(once(text, '            addAction(reportAction)\n'))


def main():
    if sys.argv[1:] == ['--verify']:
        with ZipFile('unsigned.apk') as apk:
            check(apk.namelist().count(str(ASSET)) == 1, 'missing or duplicate config')
            check(hashlib.sha256(apk.read(str(ASSET))).hexdigest() == PIN, 'linked asset mismatch')
        print('Verified embedded config 170 in unsigned resource fixture')
        return
    check(not sys.argv[1:] and Path.cwd().name.startswith('companion.')
          and (PKG/'Role.kt').is_file(), 'expected fresh private companion stage')
    trim_permissions()
    embed_config()
    trim_updates()
    for path in [Path('AndroidManifest.xml'), *PKG.rglob('*.kt'), *PKG.rglob('*.java')]:
        text = path.read_text()
        for token in ['ConfigUpdateReceiver', 'configHolderInfo', 'UPDATE_AND_INVALIDATE_PERMISSION_STATE',
                      'app.grapheneos.apps', 'LogViewerApp', 'addPkgFlagPerm', 'updatePermissionStateAndInvalidateCache(']:
            check(token not in text, f'unexpected {token} in {path}')


if __name__ == '__main__':
    main()
