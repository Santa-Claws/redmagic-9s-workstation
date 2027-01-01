package com.android.settings.datausage;

import android.Manifest;
import android.content.Context;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.net.ConnectivityManager;
import android.net.LinkProperties;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.os.Handler;
import android.os.Looper;
import android.os.Process;

import androidx.preference.Preference;

import com.android.settings.R;

/** Only the current Owner app's default network, for the lifetime of this screen. */
final class TiroDefaultNetwork extends ConnectivityManager.NetworkCallback {
    private final ConnectivityManager manager;
    private Preference row;
    private Network current;
    private int label = R.string.tiro_default_unknown;
    private int vpnLabel = R.string.tiro_default_vpn;
    private boolean blocked;

    private TiroDefaultNetwork(ConnectivityManager manager, Preference row) {
        this.manager = manager;
        this.row = row;
    }

    static TiroDefaultNetwork start(Context context, Preference row, int uid, String name) {
        if (row == null) return null;
        row.setVisible(false);
        row.setSummary(null);
        // Settings runs as the system UID. Only observe an ordinary Owner application.
        if (context == null || name == null || Process.myUid() != Process.SYSTEM_UID
                || uid < Process.FIRST_APPLICATION_UID || uid > Process.LAST_APPLICATION_UID) {
            return null;
        }
        try {
            final PackageManager pm = context.getPackageManager();
            final String[] packages = pm.getPackagesForUid(uid);
            if (packages == null || packages.length != 1 || !name.equals(packages[0])) return null;
            final PackageInfo pkg = pm.getPackageInfo(name, 0);
            final ApplicationInfo app = pkg.applicationInfo;
            if (app == null || uid != app.uid || !name.equals(pkg.packageName)
                    || pkg.sharedUserId != null || app.isInstantApp()
                    || (app.flags & ApplicationInfo.FLAG_INSTALLED) == 0
                    || (app.flags & (ApplicationInfo.FLAG_SYSTEM
                            | ApplicationInfo.FLAG_UPDATED_SYSTEM_APP)) != 0
                    || pm.checkPermission(Manifest.permission.INTERNET, name)
                            != PackageManager.PERMISSION_GRANTED) return null;
            final ConnectivityManager cm = context.getApplicationContext()
                    .getSystemService(ConnectivityManager.class);
            if (cm == null) return null;
            row.setSummary(R.string.tiro_default_unknown);
            row.setVisible(true);
            final TiroDefaultNetwork listener = new TiroDefaultNetwork(cm, row);
            try {
                cm.registerDefaultNetworkCallbackForUid(uid, listener,
                        new Handler(Looper.getMainLooper()));
                return listener;
            } catch (RuntimeException | LinkageError unavailable) {
                // No fallback to Settings' own default. That can differ from this app.
                listener.row = null;
                row.setSummary(R.string.tiro_default_unavailable);
            }
        } catch (PackageManager.NameNotFoundException | RuntimeException | LinkageError gone) {
            row.setVisible(false);
        }
        return null;
    }

    void stop() {
        if (row == null) return;
        // Invalidate callbacks already queued on the main thread before unregistering.
        row.setVisible(false);
        row.setSummary(null);
        row = null;
        current = null;
        try {
            manager.unregisterNetworkCallback(this);
        } catch (RuntimeException | LinkageError unavailable) {
            // The callback no longer holds the screen or the target network.
        }
    }

    @Override
    public void onAvailable(Network network) {
        if (row == null) return;
        current = network;
        blocked = false;
        label = R.string.tiro_default_unknown;
        vpnLabel = R.string.tiro_default_vpn;
        render();
    }

    @Override
    public void onCapabilitiesChanged(Network network, NetworkCapabilities caps) {
        if (row == null || !network.equals(current)) return;
        // VPNs can also advertise their underlying Wi-Fi or cellular transports.
        final boolean vpn = caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN);
        final boolean nonVpn = caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN);
        label = vpn == nonVpn ? R.string.tiro_default_unknown
                : vpn ? R.string.tiro_default_vpn : R.string.tiro_default_non_vpn;
        if (label != R.string.tiro_default_vpn) vpnLabel = R.string.tiro_default_vpn;
        render();
    }

    @Override
    public void onLinkPropertiesChanged(Network network, LinkProperties links) {
        if (row == null || !network.equals(current) || label == R.string.tiro_default_non_vpn) {
            return;
        }
        // The platform helpers count only unicast /0 routes. Keep no addresses or link objects.
        final boolean v4 = links.hasIpv4DefaultRoute();
        final boolean v6 = links.hasIpv6DefaultRoute();
        if (v4) {
            vpnLabel = v6 ? R.string.tiro_default_vpn_both : R.string.tiro_default_vpn_ipv4;
        } else {
            vpnLabel = v6 ? R.string.tiro_default_vpn_ipv6 : R.string.tiro_default_vpn_neither;
        }
        render();
    }

    @Override
    public void onBlockedStatusChanged(Network network, boolean isBlocked) {
        if (row == null || !network.equals(current)) return;
        blocked = isBlocked;
        render();
    }

    @Override
    public void onLost(Network network) {
        if (row == null || !network.equals(current)) return;
        current = null;
        blocked = false;
        label = R.string.tiro_default_unknown;
        vpnLabel = R.string.tiro_default_vpn;
        render();
    }

    private void render() {
        final int summary = label == R.string.tiro_default_vpn ? vpnLabel : label;
        row.setSummary(blocked ? R.string.tiro_default_blocked : summary);
    }
}
