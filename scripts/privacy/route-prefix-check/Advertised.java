package org.redmagicworkstation.routecheck;

import android.content.Context;
import android.net.IpPrefix;
import android.net.LinkProperties;
import android.net.RouteInfo;
import android.os.Build;

/** API 33+ caller's own link. Caller must pair it with current VPN capabilities. */
final class Advertised {
    static PrefixCheck.Result read(Context context, LinkProperties link, int bits) {
        if (context == null || link == null || (bits != 32 && bits != 128)
                || Build.VERSION.SDK_INT < 33
                || context.getApplicationInfo().targetSdkVersion < 33) return PrefixCheck.INVALID;
        PrefixCheck table = new PrefixCheck(bits);
        int count = 0;
        for (RouteInfo route : link.getRoutes()) {
            if (++count > PrefixCheck.MAX_ROUTES || route == null) return PrefixCheck.INVALID;
            IpPrefix prefix = route.getDestination();
            if (prefix == null || prefix.getAddress() == null) return PrefixCheck.INVALID;
            byte[] destination = prefix.getAddress().getAddress();
            if (destination.length != 4 && destination.length != 16) return PrefixCheck.INVALID;
            if (destination.length * 8 != bits) continue;
            int type;
            switch (route.getType()) {
                case RouteInfo.RTN_UNICAST: type = PrefixCheck.FORWARD; break;
                case RouteInfo.RTN_THROW: type = PrefixCheck.THROW; break;
                case RouteInfo.RTN_UNREACHABLE: type = PrefixCheck.UNREACHABLE; break;
                default: return PrefixCheck.INVALID;
            }
            table.add(type, destination, prefix.getPrefixLength());
        }
        return table.result();
    }
}
