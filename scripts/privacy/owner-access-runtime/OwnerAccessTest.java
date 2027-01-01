package com.android.settings.applications;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

import android.app.*;
import android.content.pm.*;
import android.content.res.Configuration;
import android.net.Uri;
import android.os.*;
import android.view.View;
import java.util.*;
import org.junit.*;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.*;
import org.robolectric.shadows.*;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 36, manifest = Config.NONE, shadows = OwnerAccessTest.Service.class)
@LooperMode(LooperMode.Mode.PAUSED)
@GraphicsMode(GraphicsMode.Mode.LEGACY)
public class OwnerAccessTest {
    static final int YES = AlertDialog.BUTTON_POSITIVE, NO = AlertDialog.BUTTON_NEGATIVE;
    static final String APP = "com.instagram.android", OTHER = "example.unrelated";
    static final String AUTH = "example.files";
    static final String ANOTHER = "10/" + APP;
    static final String TARGET = "0/" + APP;
    static final String PEER = "0/" + OTHER;

    static class Grants extends IUriGrantsManager.Default {
        Set<String> saved = new HashSet<>(List.of(TARGET, PEER, ANOTHER));
        Set<String> temp = new HashSet<>(saved);
        List<String> clears = new ArrayList<>(), reads = new ArrayList<>();
        @Override public ParceledListSlice<GrantedUriPermission> getGrantedUriPermissions(
                String pkg, int user) {
            String key = user + "/" + pkg;
            reads.add(key);
            List<GrantedUriPermission> rows = new ArrayList<>();
            if (saved.contains(key)) {
                for (int n = 1; n <= 2; n++) {
                    rows.add(new GrantedUriPermission(Uri.parse("content://" + AUTH + "/" + n), pkg));
                }
            }
            return new ParceledListSlice<>(rows);
        }
        @Override public void clearGrantedUriPermissions(String pkg, int user) {
            String key = user + "/" + pkg;
            clears.add(key);
            saved.remove(key);
            temp.remove(key);
        }
    }
    @Implements(UriGrantsManager.class)
    public static class Service {
        @Implementation public static IUriGrantsManager getService() {return grants;}
    }
    static Grants grants;
    ActivityController<Activity> controller;
    Screen page;
    static void idle() {shadowOf(Looper.getMainLooper()).idle();}

    @Before public void setup() {
        assertEquals(36, Build.VERSION.SDK_INT);
        ShadowProcess.setUid(android.os.Process.SYSTEM_UID);
        grants = new Grants();
        controller = Robolectric.buildActivity(Activity.class).setup();
        var pm = shadowOf(controller.get().getPackageManager());
        for (String name : List.of(APP, OTHER)) {
            PackageInfo p = new PackageInfo();
            p.packageName = name;
            p.firstInstallTime = 10;
            p.lastUpdateTime = 20;
            p.applicationInfo = new ApplicationInfo();
            p.applicationInfo.packageName = name;
            p.applicationInfo.uid = name.equals(APP) ? 10032 : 10033;
            p.applicationInfo.flags = ApplicationInfo.FLAG_INSTALLED;
            pm.installPackage(p);
        }
        ProviderInfo provider = new ProviderInfo();
        provider.authority = AUTH;
        provider.packageName = "example.provider";
        provider.name = "example.provider.Files";
        provider.exported = true;
        provider.enabled = true;
        provider.applicationInfo = new ApplicationInfo();
        provider.applicationInfo.packageName = provider.packageName;
        provider.applicationInfo.nonLocalizedLabel = "Example";
        pm.addOrUpdateProvider(provider);
    }
    @After public void teardown() {
        controller.close();
        grants = null;
    }
    void start(String pkg) {
        page = new Screen();
        Bundle args = new Bundle();
        args.putString("pkg", pkg);
        page.setArguments(args);
        controller.get().getFragmentManager().beginTransaction()
                .add(android.R.id.content, page, "page").commitNow();
        idle();
        assertTrue(page.isResumed());
        assertEquals(List.of("0/" + pkg), grants.reads);
    }
    void attach(String pkg) {
        start(pkg);
        assertEquals(2, page.mUri.getPreferenceCount());
        assertEquals("2", page.mUri.getPreference(1).summary);
        assertTrue(page.mClearUriButton.isShown());
    }
    AlertDialog review() {
        attach(APP);
        assertTrue(page.mClearUriButton.performClick());
        idle();
        AlertDialog d = ShadowAlertDialog.getLatestAlertDialog();
        assertNotNull(d);
        assertTrue(d.isShowing());
        assertTrue(d.getButton(YES).getFilterTouchesWhenObscured());
        assertTrue(grants.clears.isEmpty());
        return d;
    }
    void unchanged() {
        idle();
        assertEquals(List.of(), grants.clears);
        assertEquals(Set.of(TARGET, PEER, ANOTHER), grants.saved);
        assertEquals(grants.saved, grants.temp);
    }
    void clearedOnly(String target) {
        idle();
        assertEquals(List.of(target), grants.clears);
        assertEquals(List.of(target, target), grants.reads);
        assertEquals(Set.of(ANOTHER, target.equals(TARGET) ? PEER : TARGET), grants.saved);
        assertEquals(grants.saved, grants.temp);
        assertEquals(1, page.mUri.getPreferenceCount());
        assertSame(page.mClearUri, page.mUri.getPreference(0));
        assertEquals(View.GONE, page.mClearUriButton.getVisibility());
    }
    @Test public void confirmsOnceAndRefreshes() {
        var d = review();
        var yes = d.getButton(YES);
        yes.performClick();
        yes.performClick();
        clearedOnly(TARGET);
        assertFalse(d.isShowing());
    }
    @Test public void ordinaryAppRetainsStockFlow() {
        attach(OTHER);
        page.mClearUriButton.performClick();
        clearedOnly(PEER);
        assertNull(ShadowAlertDialog.getLatestAlertDialog());
    }
    @Test public void cancelAndReopen() {
        var d = review();
        d.getButton(NO).performClick();
        unchanged();
        assertFalse(d.isShowing());
        page.mClearUriButton.performClick();
        idle();
        var again = ShadowAlertDialog.getLatestAlertDialog();
        assertNotSame(d, again);
        again.getButton(YES).performClick();
        clearedOnly(TARGET);
    }
    @Test public void pauseInvalidatesPendingConfirmation() {
        var d = review();
        d.getButton(YES).performClick();
        controller.pause();
        unchanged();
        assertFalse(d.isShowing());
    }
    @Test public void recreateInvalidatesOldButton() {
        var d = review();
        var old = d.getButton(YES);
        controller.recreate();
        old.performClick();
        unchanged();
        assertFalse(d.isShowing());
        var restored = (Screen) controller.get().getFragmentManager().findFragmentByTag("page");
        assertNotSame(page, restored);
        assertTrue(restored.mClearUriButton.isShown());
    }
    @Test public void cancelBeforePositiveRuns() {
        var d = review();
        d.getButton(YES).performClick();
        d.cancel();
        unchanged();
    }
    @Test public void negativeThenStalePositive() {
        var d = review();
        d.getButton(NO).performClick();
        d.getButton(YES).performClick();
        unchanged();
    }
    @Test public void rotateWhileOpen() {
        var d = review();
        var old = d.getButton(YES);
        Configuration config = new Configuration(controller.get().getResources().getConfiguration());
        config.orientation = config.orientation == Configuration.ORIENTATION_LANDSCAPE
                ? Configuration.ORIENTATION_PORTRAIT : Configuration.ORIENTATION_LANDSCAPE;
        controller.configurationChange(config).visible();
        old.performClick();
        unchanged();
        assertFalse(d.isShowing());
        var restored = (Screen) controller.get().getFragmentManager().findFragmentByTag("page");
        assertNotSame(page, restored);
        assertTrue(restored.mClearUriButton.isShown());
    }
    @Test public void restrictionChangedWhileOpen() {
        var d = review();
        shadowOf(page.mUserManager).setUserRestriction(UserHandle.SYSTEM,
                UserManager.DISALLOW_APPS_CONTROL, true);
        assertTrue(page.mUserManager.hasUserRestriction(UserManager.DISALLOW_APPS_CONTROL));
        d.getButton(YES).performClick();
        unchanged();
    }
    @Test public void packageUpdatedWhileOpen() throws Exception {
        var d = review();
        PackageInfo changed = page.mPm.getPackageInfo(APP, 0);
        changed.lastUpdateTime++;
        shadowOf(page.mPm).installPackage(changed);
        d.getButton(YES).performClick();
        unchanged();
    }
    @Test public void temporaryOnlyHidesAction() {
        grants.saved.remove(TARGET);
        start(APP);
        assertEquals(1, page.mUri.getPreferenceCount());
        assertEquals(View.GONE, page.mClearUriButton.getVisibility());
        page.mClearUriButton.performClick();
        idle();
        assertNull(ShadowAlertDialog.getLatestAlertDialog());
        assertTrue(grants.clears.isEmpty());
        assertTrue(grants.temp.contains(TARGET));
    }
    @Test public void rejectStaleButtonAfterDismissAndReopen() {
        var d = review();
        var old = d.getButton(YES);
        d.dismiss();
        unchanged();
        page.mClearUriButton.performClick();
        idle();
        var next = ShadowAlertDialog.getLatestAlertDialog();
        assertNotSame(d, next);
        old.performClick();
        unchanged();
        assertTrue(next.isShowing());
        next.getButton(YES).performClick();
        clearedOnly(TARGET);
    }
}
