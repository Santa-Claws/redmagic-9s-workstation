"""Host-only regression for the shared Owner App info policy and SPA wiring."""
from hashlib import sha256
from pathlib import Path
from runpy import run_path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
LEGACY = HERE.parent / 'owner-settings'
overlay = run_path(str(HERE / 'stage.py'))


def require(test, label):
    if not test:
        raise AssertionError(label)


def check_wiring(dest):
    info = (dest / overlay['INFO']).read_text()
    storage = (dest / overlay['STORAGE']).read_text()
    for item in (
        'AppPermissionPreference(app)\n            val owner = ownerRows(app)\n'
        '            OwnerPermissionRows(app, owner)',
        'AppStoragePreference(app, owner?.showSavedAccess == true)',
        'if (!OwnerPrivacy.candidate(app)) return null',
        'key(context, lifecycle, app, app.uid, app.packageName, app.sourceDir, app.longVersionCode)',
        'repeatOnLifecycle(Lifecycle.State.RESUMED)',
        'context.permissionsChangedFlow(app)',
        'opModeFlow(AppOpsManager.OP_MANAGE_EXTERNAL_STORAGE, app)',
        'withContext(Dispatchers.IO) { OwnerPrivacy.read(context, app) }',
        'finally {\n                    value = null',
        'rows.allFiles?.let { OwnerPermissionRow(R.string.tiro_owner_all_files, it) }',
    ):
        require(info.count(item) == 1, item)
    for group, flag in [('contacts', 'true'), ('media', 'false')]:
        item = (f'rows.{group}?.let {{\n        OwnerPermissionRow(R.string.tiro_owner_{group}, it) '
                f'{{ OwnerPrivacy.open(context, app, {flag}) }}')
        require(info.count(item) == 1, item)
    for item in ('singleLineSummary = !showSavedAccess',
                 'getSummary(context, app, showSavedAccess)',
                 'if (showSavedAccess) context.getString(R.string.tiro_owner_saved_access, summary)'):
        require(storage.count(item) == 1, item)


def fixture(policy):
    # Reuse the existing host doubles. Exercise the complete staged Java body,
    # including the click handler that the older FilesFixture test omits.
    replace = overlay['replace']
    prefix = (LEGACY / 'FilesFixture.java.in').read_text().split('@@METHODS@@')[0]
    prefix = prefix[prefix.index('package '):]
    prefix = replace(prefix, 'final class FilesFixture {', '''import android.Manifest;
final class SpaFixture {
    static final String INSTAGRAM = "com.instagram.android";''')
    prefix = replace(prefix, 'final String NAME = "example.files"', 'String NAME = INSTAGRAM')
    prefix = replace(prefix, 'static final class ApplicationInfo {', '''static final class ApplicationInfo {
        static final int FLAG_INSTALLED = android.content.pm.ApplicationInfo.FLAG_INSTALLED;
        static final int FLAG_SYSTEM = android.content.pm.ApplicationInfo.FLAG_SYSTEM;
        static final int FLAG_UPDATED_SYSTEM_APP = android.content.pm.ApplicationInfo.FLAG_UPDATED_SYSTEM_APP;
        long longVersionCode = 17;
        String sourceDir = "/fixture/base.apk";''')
    prefix = replace(prefix, 'final PackageInfo info = new PackageInfo();', '''
        final PackageInfo info = new PackageInfo();
        String controller = "fixture.controller";
        String getPermissionControllerPackageName() { return controller; }
        boolean gone;
        int lookups;''')
    prefix = replace(prefix, '            return info;', '''            lookups++;
            if (gone) throw new NameNotFoundException();
            return info;''')
    prefix = replace(prefix, 'static final class Activity {', '''static final class Activity extends Context {}
    static class Context {
        Intent sent;
        boolean fail;
        int warnings;
        void startActivity(Intent i) {
            if (fail) throw new SecurityException();
            if (sent != null) throw new AssertionError("duplicate launch");
            sent = i;
        }''')
    prefix = replace(prefix, '''void setOnPreferenceClickListener(Object listener) {
            if (listener != null) throw new AssertionError();
        }''', '''interface Click { boolean click(Preference pref); }
        Click action;
        void setOnPreferenceClickListener(Click listener) { action = listener; }''')
    body = policy[policy.index('public final class OwnerPrivacy {'):]
    return prefix + '    static ' + body + (HERE / 'SpaFixture.java.in').read_text()


def check(settings, tmp):
    dest = tmp / 'overlay'
    overlay['stage'](settings, dest)
    check_wiring(dest)
    prebuilts = settings.parents[2] / 'prebuilts'
    framework = prebuilts / 'misc/common/robolectric/android-all/android-all-16-robolectric-13921718.jar'
    aar = prebuilts / ('sdk/current/androidx/m2repository/androidx/preference/preference/'
                       '1.3.0-alpha01/preference-1.3.0-alpha01.aar')
    for path, digest in (
        (framework, '8b74a0a137330658d2f33f0dc715d42734f74ba8b2d7014fc2e95aa40d3f682d'),
        (aar, '72881d00299ebabd4243a1fc2b0dabd9ba08186eb4c5e098b7b33c108336f533'),
    ):
        require(sha256(path.read_bytes()).hexdigest() == digest, path.name)
    pref = tmp / 'preference.jar'
    with ZipFile(aar) as apk:
        pref.write_bytes(apk.read('classes.jar'))
    names = sorted(s.attrib['name'] for s in ET.parse(LEGACY / 'tiro_owner_privacy.xml').iter('string'))
    r = tmp / 'R.java'
    r.write_text('package com.android.settings; public class R { public static class string {'
                 + ''.join(f'public static final int {name}={n};' for n, name in enumerate(names, 1)) + '}}')
    policy = dest / overlay['POLICY']
    host = tmp / 'SpaFixture.java'
    host.write_text(fixture(policy.read_text()))
    classes = tmp / 'classes'
    javac = ['javac', '-proc:none', '--release', '17', '-classpath', f'{framework}:{pref}',
             '-d', classes, r, LEGACY / 'OwnerGrantSummary.java', policy, host]
    subprocess.run(javac, check=True, cwd=tmp, timeout=60)
    subprocess.run(['java', '-ea', '-cp', classes, 'com.android.settings.applications.appinfo.SpaFixture'],
                   check=True, cwd=tmp, timeout=15)
    print('Staged Java compiled against Android 16 framework and AndroidX. SPA source wiring verified.')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('usage: test.py FROZEN_SETTINGS')
    with tempfile.TemporaryDirectory() as scratch:
        check(Path(sys.argv[1]).resolve(), Path(scratch))
