package org.redmagicworkstation.routecheck;

import static android.net.RouteInfo.RTN_THROW;
import static android.net.RouteInfo.RTN_UNICAST;
import static android.net.RouteInfo.RTN_UNREACHABLE;

/** Constant-space inventory of one family's advertised prefixes. No route selection. */
final class Coverage {
    private final int bits;
    private boolean full, narrower, invalid;
    private int halves, throwsSeen, unreachable;

    Coverage(int bits) {
        if (bits != 32 && bits != 128) throw new IllegalArgumentException();
        this.bits = bits;
    }

    // A /1 is identified by the high bit, regardless of family or gateway.
    void add(int type, byte[] address, int length) {
        if (length < 0 || length > bits || address.length * 8 != bits) {
            invalid = true;
            return;
        }
        int scope = length == 0 ? 1 : 2;
        switch (type) {
            case RTN_UNICAST:
                if (length == 0) full = true;
                else if (length == 1) halves |= address[0] < 0 ? 2 : 1;
                else narrower = true;
                break;
            case RTN_THROW:
                throwsSeen |= scope;
                break;
            case RTN_UNREACHABLE:
                unreachable |= scope;
                break;
            default:
                invalid = true;
        }
    }

    private static String scope(int mask, String kind) {
        if (mask == 0) return "";
        return ", " + kind + (mask == 1 ? " /0" : mask == 2 ? " specific" : " /0 + specific");
    }

    String summary() {
        if (invalid) return "unknown";
        String value = full ? "unicast default /0" : "no unicast";
        if (halves != 0 || narrower) {
            value = full ? value + " + " : "unicast ";
            if (halves != 0) value += halves == 3 ? "both /1 halves" : "one /1";
            if (narrower) value += (halves != 0 ? " + " : "") + "specific routes";
        }
        return value + scope(throwsSeen, "throw") + scope(unreachable, "unreachable");
    }
}
