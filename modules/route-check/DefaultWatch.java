package org.redmagicworkstation.routecheck;

import android.net.ConnectivityManager;
import android.net.LinkProperties;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.RouteInfo;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.widget.TextView;

import java.net.Inet4Address;
import java.net.Inet6Address;

/** Passive check of this UID only. Only categorical results reach the screen or dump. */
final class DefaultWatch extends ConnectivityManager.NetworkCallback {
    private final ConnectivityManager cm;
    private TextView label;
    private Network current;
    private String transport, access, ipv4, ipv6, routes4, routes6;
    private PrefixCheck.Scope scope4, scope6;
    private boolean registered;

    DefaultWatch(ConnectivityManager cm, TextView label) {
        this.cm = cm;
        this.label = label;
        reset(null);
        try {
            cm.registerDefaultNetworkCallback(this, new Handler(Looper.getMainLooper()));
            registered = true;
        } catch (RuntimeException denied) {
            label.setText("Live network status unavailable");
        }
    }

    void stop() {
        label = null;
        current = null;
        if (!registered) return;
        registered = false;
        try {
            cm.unregisterNetworkCallback(this);
        } catch (RuntimeException ignored) {
            // A late callback has no target.
        }
    }

    private void reset(Network network) {
        current = network;
        clearRoutes();
        transport = access = "unknown";
        update();
    }

    private void update() {
        if (label == null) return;
        if (current == null) {
            label.setText("Waiting for Android’s default network");
            return;
        }
        String details = Build.VERSION.SDK_INT >= 33
                ? "\nIPv4  ·  " + describe(scope4) + "\n" + routes4
                        + "\nIPv6  ·  " + describe(scope6) + "\n" + routes6
                : "\nDefault routes  ·  IPv4 " + ipv4 + "  ·  IPv6 " + ipv6;
        label.setText("This app  ·  " + transport + "  ·  " + access + details);
    }

    static String describe(PrefixCheck.Scope scope) {
        switch (scope) {
            case ALL: return "All addresses covered";
            case PARTIAL: return "Some addresses covered";
            case NONE: return "No addresses covered";
            case AMBIGUOUS: return "Conflicting routes";
            default: return "Coverage unknown";
        }
    }

    static String kind(NetworkCapabilities caps) {
        if (caps == null) return "unknown";
        boolean vpn = caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN);
        boolean direct = caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN);
        if (vpn == direct) return "unknown";
        return vpn ? "VPN" : "non-VPN";
    }

    @Override public void onAvailable(Network network) {
        if (label != null) reset(network);
    }

    @Override public void onLost(Network network) {
        if (network.equals(current)) reset(null);
    }

    @Override public void onCapabilitiesChanged(Network network, NetworkCapabilities caps) {
        if (!network.equals(current)) return;
        transport = kind(caps);
        update();
    }

    @Override public void onBlockedStatusChanged(Network network, boolean blocked) {
        if (!network.equals(current)) return;
        access = blocked ? "blocked" : "unblocked";
        update();
    }

    @Override public void onLinkPropertiesChanged(Network network, LinkProperties links) {
        if (!network.equals(current)) return;
        if (label == null) return;
        try {
            summarize(links);
        } catch (RuntimeException unavailable) {
            clearRoutes();
        }
        update();
    }

    private void clearRoutes() {
        scope4 = scope6 = PrefixCheck.Scope.UNKNOWN;
        ipv4 = ipv6 = routes4 = routes6 = "unknown";
    }

    private void summarize(LinkProperties links) {
        if (links == null || links.getRoutes().size() > PrefixCheck.MAX_ROUTES) {
            clearRoutes();
            return;
        }
        Coverage v4 = new Coverage(32), v6 = new Coverage(128);
        ipv4 = ipv6 = "no";
        for (RouteInfo route : links.getRoutes()) {
            java.net.InetAddress address = route.getDestination().getAddress();
            boolean four = address instanceof Inet4Address;
            if (!four && !(address instanceof Inet6Address)) continue;
            if (route.isDefaultRoute()) {
                if (four) ipv4 = "yes";
                else ipv6 = "yes";
            }
            if (Build.VERSION.SDK_INT >= 33) {
                (four ? v4 : v6).add(route.getType(), address.getAddress(),
                        route.getDestination().getPrefixLength());
            }
        }
        routes4 = Build.VERSION.SDK_INT >= 33 ? v4.summary() : "unsupported";
        routes6 = Build.VERSION.SDK_INT >= 33 ? v6.summary() : "unsupported";
        scope4 = Advertised.read(label.getContext(), links, 32).conservative();
        scope6 = Advertised.read(label.getContext(), links, 128).conservative();
    }

    String coverage() {
        return registered ? "v4=" + scope4 + " v6=" + scope6 : "unavailable";
    }

    String prefixes() {
        if (!registered) return "unavailable";
        return "v4=[" + routes4 + "] v6=[" + routes6 + "]";
    }

    // Called on a separate activity dump request, never in a network callback.
    String report() {
        if (!registered) return "unavailable";
        String sample;
        try {
            Network now = cm.getActiveNetwork();
            sample = now == null ? "none" : !now.equals(current) ? "changed"
                    : kind(cm.getNetworkCapabilities(now));
        } catch (RuntimeException denied) {
            sample = "unavailable";
        }
        return transport + " " + access + " v4=" + ipv4 + " v6=" + ipv6 + " sample=" + sample;
    }
}
