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
import android.net.RouteInfo;
import android.os.Handler;
import android.os.Looper;
import android.os.Process;

import androidx.preference.Preference;

import com.android.settings.R;

import java.net.Inet4Address;
import java.net.Inet6Address;

/** Only the current Owner app's default network, for the lifetime of this screen. */
final class TiroDefaultNetwork extends ConnectivityManager.NetworkCallback {
    private final ConnectivityManager manager;
    private Preference row;
    private Network current;
    private int label = R.string.tiro_default_unknown;
    private static final int DEFAULT = 1, LOW = 2, HIGH = 4, SPECIFIC = 8;
    private static final int THROW = 16, UNREACHABLE = 32;
    private static final int UNKNOWN = -1;
    private int ipv4 = UNKNOWN, ipv6 = UNKNOWN;
    private boolean blocked;
    private boolean vpnDataOff, vpnRequired;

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
        ipv4 = ipv6 = UNKNOWN;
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
        ipv4 = ipv6 = UNKNOWN;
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
        if (label != R.string.tiro_default_vpn) ipv4 = ipv6 = UNKNOWN;
        render();
    }

    @Override
    public void onLinkPropertiesChanged(Network network, LinkProperties links) {
        if (row == null || !network.equals(current) || label == R.string.tiro_default_non_vpn) {
            return;
        }
        // Keep only aggregate categories. A unicast /0 is the only platform default.
        int four = links.hasIpv4DefaultRoute() ? DEFAULT : 0;
        int six = links.hasIpv6DefaultRoute() ? DEFAULT : 0;
        for (RouteInfo route : links.getRoutes()) {
            final var dest = route.getDestination();
            final var address = dest.getAddress();
            final int flag;
            switch (route.getType()) {
                case RouteInfo.RTN_THROW:
                    flag = THROW;
                    break;
                case RouteInfo.RTN_UNREACHABLE:
                    flag = UNREACHABLE;
                    break;
                case RouteInfo.RTN_UNICAST:
                    if (dest.getPrefixLength() == 0) continue;
                    // Two routes in the same half never make a complementary pair.
                    flag = dest.getPrefixLength() == 1
                            ? (address.getAddress()[0] < 0 ? HIGH : LOW) : SPECIFIC;
                    break;
                default:
                    flag = UNKNOWN;
            }
            if (address instanceof Inet4Address) four |= flag;
            else if (address instanceof Inet6Address) six |= flag;
        }
        ipv4 = four;
        ipv6 = six;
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
        ipv4 = ipv6 = UNKNOWN;
        render();
    }

    private static String family(Context context, int flags) {
        final int kind;
        if ((flags & DEFAULT) != 0) kind = R.string.tiro_prefix_default;
        else if ((flags & (LOW | HIGH)) == (LOW | HIGH)) kind = R.string.tiro_prefix_split;
        else if ((flags & (LOW | HIGH | SPECIFIC)) != 0) kind = R.string.tiro_prefix_specific;
        else kind = R.string.tiro_prefix_none;
        final String value = context.getString(kind);
        switch (flags & (THROW | UNREACHABLE)) {
            case THROW: return context.getString(R.string.tiro_prefix_throw, value);
            case UNREACHABLE: return context.getString(R.string.tiro_prefix_unreachable, value);
            case THROW | UNREACHABLE: return context.getString(R.string.tiro_prefix_both, value);
            default: return value;
        }
    }

    // Use the same policy snapshot as the switches. Neither implies actual packet delivery.
    void updatePolicy(boolean hasInternet, boolean restrictAll, boolean restrictCellular,
            boolean restrictVpn, boolean restrictWifi) {
        if (row == null) return;
        final boolean enabled = hasInternet && !restrictAll;
        final boolean bothRestricted = restrictCellular && restrictWifi;
        vpnDataOff = enabled && restrictVpn && !bothRestricted;
        vpnRequired = enabled && !restrictVpn && bothRestricted;
        render();
    }

    private static boolean hasWideRoute(int flags) {
        return (flags & DEFAULT) != 0 || (flags & (LOW | HIGH)) == (LOW | HIGH);
    }

    private void render() {
        if (blocked || label != R.string.tiro_default_vpn || ipv4 == UNKNOWN || ipv6 == UNKNOWN) {
            row.setSummary(blocked ? R.string.tiro_default_blocked : label);
            return;
        }
        final boolean limited = vpnRequired && !hasWideRoute(ipv4) && !hasWideRoute(ipv6);
        if (!vpnDataOff && !limited && ((ipv4 | ipv6) & ~DEFAULT) == 0) {
            if (ipv4 == DEFAULT) {
                row.setSummary(ipv6 == DEFAULT ? R.string.tiro_default_vpn_both
                        : R.string.tiro_default_vpn_ipv4);
            } else {
                row.setSummary(ipv6 == DEFAULT ? R.string.tiro_default_vpn_ipv6
                        : R.string.tiro_default_vpn_neither);
            }
        } else {
            final Context context = row.getContext();
            final String routes = context.getString(R.string.tiro_prefix_summary,
                    family(context, ipv4), family(context, ipv6));
            if (vpnDataOff) row.setSummary(context.getString(R.string.tiro_hint_direct, routes));
            else if (limited) row.setSummary(context.getString(R.string.tiro_hint_limited, routes));
            else row.setSummary(routes);
        }
    }
}
