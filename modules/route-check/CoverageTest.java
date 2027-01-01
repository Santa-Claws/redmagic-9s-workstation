package org.redmagicworkstation.routecheck;

import static android.net.RouteInfo.RTN_THROW;
import static android.net.RouteInfo.RTN_UNICAST;
import static android.net.RouteInfo.RTN_UNREACHABLE;

/** Uses SDK integer constants, no Android runtime or sockets. */
final class CoverageTest {
    private static int checks;
    private static void expect(Coverage routes, String value) {
        if (!routes.summary().equals(value)) throw new AssertionError(routes.summary());
        checks++;
    }

    public static void main(String[] args) {
        for (int bits : new int[]{32, 128}) {
            byte[] low = new byte[bits / 8], high = low.clone();
            high[0] = (byte) 0x80;
            Coverage split = new Coverage(bits);
            expect(split, "no unicast");
            split.add(RTN_UNICAST, high, 1);
            split.add(RTN_UNICAST, high, 1);
            expect(split, "unicast one /1");
            split.add(RTN_UNICAST, low, 1);
            expect(split, "unicast both /1 halves");
            split.add(RTN_THROW, low, 10);
            split.add(RTN_UNREACHABLE, high, bits);
            expect(split, "unicast both /1 halves, throw specific, unreachable specific");

            Coverage regular = new Coverage(bits);
            regular.add(RTN_UNICAST, low, 0);
            expect(regular, "unicast default /0");
            regular.add(RTN_UNICAST, high, 2);
            regular.add(RTN_THROW, low, 0);
            expect(regular, "unicast default /0 + specific routes, throw /0");
            regular.add(RTN_UNICAST, low, 1);
            regular.add(RTN_UNICAST, high, 1);
            expect(regular, "unicast default /0 + both /1 halves + specific routes, throw /0");

            Coverage exclusions = new Coverage(bits);
            exclusions.add(RTN_UNREACHABLE, low, 0);
            expect(exclusions, "no unicast, unreachable /0");
            exclusions.add(RTN_THROW, low, 1);
            exclusions.add(RTN_UNICAST, high, 1);
            expect(exclusions, "unicast one /1, throw specific, unreachable /0");
            exclusions.add(RTN_UNREACHABLE, high, bits);
            exclusions.add(RTN_THROW, low, 0);
            expect(exclusions, "unicast one /1, throw /0 + specific, unreachable /0 + specific");

            Coverage specific = new Coverage(bits);
            specific.add(RTN_UNICAST, low, bits);
            expect(specific, "unicast specific routes");
            specific.add(-1, high, 1);
            expect(specific, "unknown");
            regular.add(RTN_UNICAST, new byte[3], 0);
            expect(regular, "unknown");
            split.add(RTN_UNICAST, low, bits+1);
            expect(split, "unknown");
        }
        System.out.println("PASS " + checks + " passive prefix checks");
    }
}
