package com.android.settings.datausage;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.AppOpsManager;
import android.content.pm.*;
import android.net.*;
import android.os.Build;
import android.os.Looper;
import android.os.Process;
import android.view.MotionEvent;
import android.widget.Button;
import androidx.preference.Preference;
import com.android.internal.net.VpnConfig;

import org.junit.*;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.*;
import org.robolectric.shadows.*;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 36, manifest = Config.NONE, shadows = RequireVpnTest.Ops.class)
@LooperMode(LooperMode.Mode.PAUSED)
@GraphicsMode(GraphicsMode.Mode.LEGACY)
@FixMethodOrder(org.junit.runners.MethodSorters.NAME_ASCENDING)
public class RequireVpnTest {
    static final String APP = "org.example.hostonly";
    static final int UID = 10234;
    static final int YES = AlertDialog.BUTTON_POSITIVE, NO = AlertDialog.BUTTON_NEGATIVE;

    @Implements(AppOpsManager.class)
    public static class Ops extends ShadowAppOpsManager {
        int mode = AppOpsManager.MODE_IGNORED;
        @Implementation
        protected int checkOpRawNoThrow(String op, int uid, String name, String tag) {
            assertEquals(APP, name);
            assertEquals(UID, uid);
            return mode;
        }
    }

    static class Policy extends INetworkPolicyManager.Default {
        int mask = 1, calls;
        @Override public int getUidPolicy(int uid) { assertEquals(UID, uid); return mask; }
        @Override public void addUidPolicy(int uid, int bits) {
            assertEquals(UID, uid);
            assertEquals(PolicyBits.POLICY_LOCKDOWN_VPN, bits);
            mask |= bits;
            calls++;
        }
    }
    static class Vpn extends IVpnManager.Default {
        VpnConfig config;
        String alwaysOn;
        @Override public String getAlwaysOnVpnPackage(int user) { return alwaysOn; }
        @Override public VpnConfig getVpnConfig(int user) { return config; }
    }
    public static class Page extends Activity {
        final Vpn vpn = new Vpn();
        TrialRequireVpn action;
        @Override public Object getSystemService(String name) {
            if (VPN_MANAGEMENT_SERVICE.equals(name)) return new VpnManager(this, vpn);
            return super.getSystemService(name);
        }
        @Override protected void onPause() {
            if (action != null) action.stop();
            super.onPause();
        }
    }

    ActivityController<Page> controller;
    Page page;
    Policy policy = new Policy();
    Preference row = new Preference();
    NetworkPolicyManager manager;
    ShadowPackageManager packages;
    boolean current = true;
    int refreshes;

    @Before public void setup() {
        assertEquals(36, Build.VERSION.SDK_INT);
        ShadowProcess.setUid(Process.SYSTEM_UID);
        controller = Robolectric.buildActivity(Page.class).setup();
        page = controller.get();
        manager = new NetworkPolicyManager(page, policy);
        packages = shadowOf(page.getPackageManager());
    }
    @After public void cleanup() { controller.close(); }

    PackageInfo ordinary(String name) {
        PackageInfo p = new PackageInfo();
        p.packageName = name;
        p.setLongVersionCode(3);
        p.firstInstallTime = 1;
        p.lastUpdateTime = 2;
        p.applicationInfo = new ApplicationInfo();
        p.applicationInfo.packageName = name;
        p.applicationInfo.uid = UID;
        p.applicationInfo.flags = ApplicationInfo.FLAG_INSTALLED;
        p.requestedPermissions = new String[]{Manifest.permission.INTERNET};
        p.requestedPermissionsFlags = new int[]{PackageInfo.REQUESTED_PERMISSION_GRANTED};
        p.signatures = new Signature[]{new Signature(new byte[]{7})};
        p.signingInfo = new SigningInfo();
        shadowOf(p.signingInfo).setSignatures(p.signatures);
        return p;
    }

    @Test public void a_disabledHelperNeverPrompts() {
        String name = "org.redmagicworkstation.routecheck";
        packages.installPackage(ordinary(name));
        var disabled = new TiroRequireVpn(page, row, manager, name, UID,
                () -> { throw new AssertionError("disabled lookup"); }, () -> fail("refresh"));
        disabled.update();
        assertFalse(row.visible);
        assertTrue(row.click());
        idle();
        assertNull(ShadowAlertDialog.getLatestAlertDialog());
        assertEquals(0, policy.calls);
        disabled.stop();
        assertFalse(row.click());
    }

    static void idle() { shadowOf(Looper.getMainLooper()).idle(); }

    AlertDialog open() {
        packages.installPackage(ordinary(APP));
        page.action = new TrialRequireVpn(page, row, manager, APP, UID,
                () -> current && page.isResumed(), () -> refreshes++);
        page.action.update();
        assertTrue("eligible neutral package", row.visible);
        assertTrue(row.click());
        idle();
        AlertDialog dialog = ShadowAlertDialog.getLatestAlertDialog();
        assertNotNull(dialog);
        assertTrue(dialog.isShowing());
        assertTrue(dialog.getButton(YES).getFilterTouchesWhenObscured());
        assertEquals(0, policy.calls);
        return dialog;
    }

    @Test public void b_positiveOnce() {
        AlertDialog d = open();
        Button yes = d.getButton(YES);
        assertTrue(yes.performClick());
        yes.performClick();
        idle();
        assertEquals(1, policy.calls);
        assertEquals(1 | PolicyBits.POLICY_LOCKDOWN_VPN, policy.mask);
        assertEquals(1, refreshes);
        assertFalse(d.isShowing());
        assertFalse(row.visible);
    }

    @Test public void c_negativeDismisses() {
        AlertDialog d = open();
        assertTrue(d.getButton(NO).performClick());
        idle();
        assertFalse(d.isShowing());
        assertEquals(0, policy.calls);
        assertEquals(0, refreshes);
    }

    @Test public void d_pauseCancelsQueuedClick() {
        AlertDialog d = open();
        d.getButton(YES).performClick();
        controller.pause();
        idle();
        assertFalse(d.isShowing());
        assertFalse(row.click());
        assertEquals(0, policy.calls);
    }

    private void rejected(AlertDialog dialog) {
        assertTrue(dialog.getButton(YES).performClick());
        idle();
        assertFalse(dialog.isShowing());
        assertFalse(row.visible);
        assertEquals(0, policy.calls);
        assertEquals(1, refreshes);
    }

    @Test public void e_newVersionSameUidSameSigner() {
        AlertDialog d = open();
        PackageInfo update = ordinary(APP);
        update.setLongVersionCode(4);
        packages.installPackage(update);
        rejected(d);
    }

    @Test public void f_newSigningIdentity() {
        AlertDialog d = open();
        PackageInfo update = ordinary(APP);
        update.signatures = new Signature[]{new Signature(new byte[]{8})};
        shadowOf(update.signingInfo).setSignatures(update.signatures);
        packages.installPackage(update);
        rejected(d);
    }

    @Test public void g_uidReassigned() {
        AlertDialog d = open();
        packages.removePackage(APP);
        packages.installPackage(ordinary("org.example.replacement"));
        rejected(d);
    }

    @Test public void h_sharedUid() {
        AlertDialog d = open();
        packages.setPackagesForUid(UID, APP, "org.example.shared");
        rejected(d);
    }

    @Test public void i_disabledVpnService() {
        AlertDialog d = open();
        PackageInfo update = ordinary(APP);
        ServiceInfo service = new ServiceInfo();
        service.applicationInfo = update.applicationInfo;
        service.packageName = APP;
        service.name = APP + ".Provider";
        service.enabled = false;
        service.permission = Manifest.permission.BIND_VPN_SERVICE;
        update.services = new ServiceInfo[]{service};
        packages.installPackage(update);
        rejected(d);
    }

    @Test public void j_alwaysOnOwner() {
        AlertDialog d = open();
        page.vpn.alwaysOn = APP;
        rejected(d);
    }

    @Test public void k_changedPolicy() {
        AlertDialog d = open();
        policy.mask = 0;
        rejected(d);
    }

    @Test public void l_changedTarget() {
        AlertDialog d = open();
        current = false;
        rejected(d);
    }

    @Test public void m_obscuredTouchRejected() {
        AlertDialog d = open();
        Button yes = d.getButton(YES);
        var prop = new MotionEvent.PointerProperties();
        prop.id = 0;
        prop.toolType = MotionEvent.TOOL_TYPE_FINGER;
        var coord = new MotionEvent.PointerCoords();
        coord.x = coord.y = 2;
        MotionEvent event = MotionEvent.obtain(1, 2, MotionEvent.ACTION_DOWN, 1,
                new MotionEvent.PointerProperties[]{prop}, new MotionEvent.PointerCoords[]{coord},
                0, 0, 1, 1, 0, 0, android.view.InputDevice.SOURCE_TOUCHSCREEN,
                MotionEvent.FLAG_WINDOW_IS_OBSCURED);
        try {
            assertEquals(MotionEvent.FLAG_WINDOW_IS_OBSCURED, event.getFlags());
            assertFalse(yes.onFilterTouchEventForSecurity(event));
        } finally {
            event.recycle();
        }
        d.cancel();
        idle();
        assertEquals(0, policy.calls);
    }

    @Test public void n_negativeThenStaleQueuedClick() {
        AlertDialog d = open();
        d.getButton(NO).performClick();
        d.getButton(YES).performClick();
        idle();
        assertFalse(d.isShowing());
        assertEquals(0, policy.calls);
    }

    @Test public void o_dismissBeforeQueuedPositive() {
        AlertDialog d = open();
        d.getButton(YES).performClick();
        d.cancel();
        idle();
        assertFalse(d.isShowing());
        assertEquals(0, policy.calls);
    }

    @Test public void p_activeProvider() {
        AlertDialog d = open();
        page.vpn.config = new VpnConfig();
        page.vpn.config.user = APP;
        rejected(d);
    }

    @Test public void q_authorizedVpnApp() {
        AlertDialog d = open();
        Ops ops = org.robolectric.shadow.api.Shadow.extract(page.getSystemService(AppOpsManager.class));
        ops.mode = AppOpsManager.MODE_ALLOWED;
        rejected(d);
    }

    @Test public void r_internetRemoved() {
        AlertDialog d = open();
        PackageInfo update = ordinary(APP);
        update.requestedPermissions = new String[0];
        update.requestedPermissionsFlags = new int[0];
        packages.installPackage(update);
        rejected(d);
    }

    // Same queue as n, with the previous (hash-checked) callback logic.
    @Test public void z_oldCallbacksExposeStaleWrite() {
        packages.installPackage(ordinary(APP));
        var old = new OldRequireVpn(page, row, manager, APP, UID,
                () -> current && page.isResumed(), () -> refreshes++);
        old.update();
        assertTrue(row.visible);
        assertTrue(row.click());
        idle();
        AlertDialog d = ShadowAlertDialog.getLatestAlertDialog();
        assertTrue(d.isShowing());
        assertEquals(0, policy.calls);
        d.getButton(NO).performClick();
        d.getButton(YES).performClick();
        idle();
        assertFalse(d.isShowing());
        assertEquals("old callbacks must reproduce the stale write", 1, policy.calls);
        old.stop();
    }
}
