package com.android.settings.datausage;

import static android.net.NetworkPolicyManager.POLICY_LOCKDOWN_VPN;
import static android.net.NetworkPolicyManager.POLICY_REJECT_ALL;
import static android.net.NetworkPolicyManager.POLICY_REJECT_VPN;
import static android.net.NetworkPolicyManager.POLICY_REJECT_CELLULAR;
import static android.net.NetworkPolicyManager.POLICY_REJECT_WIFI;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.AppOpsManager;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.net.NetworkPolicyManager;
import android.net.VpnManager;
import android.os.Process;
import android.os.UserManager;
import android.widget.Toast;

import androidx.preference.Preference;

import com.android.settings.R;

import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.function.BooleanSupplier;

/** Host prototype. Never clears a policy bit. Only the disposable fixture can be selected. */
final class TiroRequireVpn {
    private static final String TRIAL = "org.redmagicworkstation.routecheck";
    // No accepted release certificate. The host test substitutes a synthetic digest in memory.
    private static final byte[] TRIAL_PIN = {};

    private final Activity activity;
    private final Preference row;
    private final NetworkPolicyManager service;
    private final String name;
    private final int uid;
    private final BooleanSupplier current;
    private final Runnable refresh;
    private AlertDialog dialog;
    private boolean stopped;

    private record Target(String name, int uid, long install, long update, long version,
            Signature signer, int mask) {}

    TiroRequireVpn(Activity activity, Preference row, NetworkPolicyManager service,
            String name, int uid, BooleanSupplier current, Runnable refresh) {
        this.activity = activity;
        this.row = row;
        this.service = service;
        this.name = name;
        this.uid = uid;
        this.current = current;
        this.refresh = refresh;
        row.setOnPreferenceClickListener(p -> { prompt(); return true; });
    }

    private static boolean eligible(int mask) {
        return (mask & (POLICY_REJECT_ALL | POLICY_REJECT_VPN)) == 0
                && (mask & POLICY_LOCKDOWN_VPN) != POLICY_LOCKDOWN_VPN;
    }

    private static boolean ordinary(PackageInfo pkg, int uid, String name) {
        var app = pkg.applicationInfo;
        if (app == null || uid < Process.FIRST_APPLICATION_UID || uid > Process.LAST_APPLICATION_UID
                || app.uid != uid || !name.equals(app.packageName) || !name.equals(pkg.packageName)
                || pkg.sharedUserId != null || pkg.isApex || !app.enabled || app.isInstantApp()
                || app.isPrivilegedApp() || app.isSignedWithPlatformKey()
                || (app.flags & (ApplicationInfo.FLAG_SYSTEM | ApplicationInfo.FLAG_UPDATED_SYSTEM_APP
                        | ApplicationInfo.FLAG_SUSPENDED | ApplicationInfo.FLAG_INSTALLED))
                        != ApplicationInfo.FLAG_INSTALLED
                || pkg.firstInstallTime <= 0 || pkg.lastUpdateTime <= 0
                || pkg.requestedPermissions == null || !Arrays.asList(pkg.requestedPermissions)
                        .contains(Manifest.permission.INTERNET)) return false;
        if (pkg.services != null) {
            for (var s : pkg.services) {
                if (s == null || Manifest.permission.BIND_VPN_SERVICE.equals(s.permission)) return false;
            }
        }
        return true;
    }

    private Target snapshot() {
        if (stopped || TRIAL_PIN.length != 32 || !TRIAL.equals(name)) return null;
        try {
            if (activity.isFinishing() || activity.isDestroyed() || activity.getUserId() != 0
                    || Process.myUid() != Process.SYSTEM_UID || !current.getAsBoolean()
                    || activity.getSystemService(UserManager.class)
                            .hasUserRestriction(UserManager.DISALLOW_CONFIG_VPN)) return null;
            var pm = activity.getPackageManager();
            var pkg = pm.getPackageInfo(name, PackageManager.GET_PERMISSIONS
                    | PackageManager.GET_SERVICES | PackageManager.MATCH_DISABLED_COMPONENTS
                    | PackageManager.MATCH_DIRECT_BOOT_AWARE | PackageManager.MATCH_DIRECT_BOOT_UNAWARE
                    | PackageManager.GET_SIGNING_CERTIFICATES);
            if (!ordinary(pkg, uid, name)
                    || !Arrays.equals(new String[]{name}, pm.getPackagesForUid(uid))
                    || pm.checkPermission(Manifest.permission.INTERNET, name)
                            != PackageManager.PERMISSION_GRANTED
                    || pkg.signingInfo == null || pkg.signingInfo.hasMultipleSigners()
                    || pkg.signingInfo.hasPastSigningCertificates()) return null;
            var signers = pkg.signingInfo.getApkContentsSigners();
            if (signers == null || signers.length != 1 || !MessageDigest.isEqual(TRIAL_PIN,
                    MessageDigest.getInstance("SHA-256").digest(signers[0].toByteArray()))) return null;
            var vpn = activity.getSystemService(VpnManager.class);
            var config = vpn.getVpnConfig(0);
            if ((config != null && (config.user == null || config.user.isEmpty()
                    || name.equals(config.user))) || name.equals(vpn.getAlwaysOnVpnPackageForUser(0))) {
                return null;
            }
            var ops = activity.getSystemService(AppOpsManager.class);
            for (String op : new String[]{AppOpsManager.OPSTR_ACTIVATE_VPN,
                    AppOpsManager.OPSTR_ACTIVATE_PLATFORM_VPN}) {
                if (ops.checkOpRawNoThrow(op, uid, name, null) != AppOpsManager.MODE_IGNORED) return null;
            }
            return new Target(name, uid, pkg.firstInstallTime, pkg.lastUpdateTime,
                    pkg.getLongVersionCode(), signers[0], service.getUidPolicy(uid));
        } catch (RuntimeException | LinkageError | PackageManager.NameNotFoundException
                | NoSuchAlgorithmException unavailable) {
            return null;
        }
    }

    void update() {
        Target target = snapshot();
        row.setVisible(target != null && eligible(target.mask()));
    }

    private void prompt() {
        if (stopped || dialog != null) return;
        Target target = snapshot();
        if (target == null || !eligible(target.mask())) {
            row.setVisible(false);
            return;
        }
        int restore = switch (target.mask() & POLICY_LOCKDOWN_VPN) {
            case POLICY_REJECT_WIFI -> R.string.tiro_require_restore_mobile;
            case POLICY_REJECT_CELLULAR -> R.string.tiro_require_restore_wifi;
            default -> R.string.tiro_require_restore_both;
        };
        dialog = new AlertDialog.Builder(activity)
                .setTitle(R.string.tiro_require_title)
                .setMessage(activity.getString(R.string.tiro_require_message, name,
                        activity.getString(restore)))
                .setNegativeButton(android.R.string.cancel, (d, which) -> {
                    if (d == dialog) dialog = null;
                })
                .setPositiveButton(R.string.tiro_require_title, (d, which) -> {
                    // Button and dismissal callbacks can already be queued after Cancel.
                    if (!stopped && dialog != null && d == dialog && dialog.isShowing()) {
                        dialog = null;
                        confirm(target);
                    }
                }).create();
        dialog.setOnDismissListener(d -> { if (d == dialog) dialog = null; });
        dialog.show();
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setFilterTouchesWhenObscured(true);
    }

    private void confirm(Target expected) {
        boolean saved = false;
        try {
            if (eligible(expected.mask()) && expected.equals(snapshot())) {
                service.addUidPolicy(uid, POLICY_LOCKDOWN_VPN);
                saved = new Target(name, uid, expected.install(), expected.update(), expected.version(),
                        expected.signer(), expected.mask() | POLICY_LOCKDOWN_VPN).equals(snapshot());
            }
        } catch (RuntimeException | LinkageError failure) {
            // A failed request can still have changed the stored policy. Never retry or undo.
        }
        row.setVisible(false);
        Toast.makeText(activity, saved ? R.string.tiro_require_saved : R.string.tiro_require_unknown,
                Toast.LENGTH_LONG).show();
        try {
            refresh.run();
        } catch (RuntimeException | LinkageError unavailable) {
            stop();
        }
    }

    void stop() {
        stopped = true;
        row.setVisible(false);
        row.setOnPreferenceClickListener(null);
        if (dialog != null) dialog.dismiss();
        dialog = null;
    }
}
