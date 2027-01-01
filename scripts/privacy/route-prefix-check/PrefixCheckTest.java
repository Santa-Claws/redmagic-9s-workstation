package org.redmagicworkstation.routecheck;

import static org.redmagicworkstation.routecheck.PrefixCheck.*;
import static org.redmagicworkstation.routecheck.PrefixCheck.Scope.*;

import java.util.Random;

public final class PrefixCheckTest {
    private static int checks;

    private static void check(PrefixCheck table, int mask, Scope ordered, Scope conservative) {
        Result got = table.result();
        ++checks;
        if (got.mask != mask || got.firstWins() != ordered || got.conservative() != conservative)
            throw new AssertionError("case " + checks + " expected " + mask + "/" + ordered
                    + "/" + conservative + " got " + got.mask + "/" + got.firstWins()
                    + "/" + got.conservative());
    }

    private static byte[] address(int bits, int head) {
        byte[] a = new byte[bits / 8];
        a[0] = (byte) head;
        return a;
    }

    private static void cases(int bits) {
        PrefixCheck table = new PrefixCheck(bits);
        check(table, UNMATCHED, NONE, NONE);
        for (int i = 0; i < 3; i++) table.add(FORWARD, address(bits, i * 64), 2);
        table.add(FORWARD, address(bits, 63), 2); // same prefix
        check(table, UNMATCHED | FORWARD, PARTIAL, PARTIAL);
        table.add(FORWARD, address(bits, 192), 2);
        check(table, FORWARD, ALL, ALL);
        table.add(THROW, address(bits, 0), 0);
        table.add(FORWARD, address(bits, 0), 0); // fully shadowed conflict
        check(table, FORWARD, ALL, ALL);

        table = new PrefixCheck(bits);
        table.add(FORWARD, address(bits, 0), 1);
        table.add(FORWARD, address(bits, 128), 1);
        byte[] host = address(bits, 180);
        table.add(THROW, host, bits - 1);
        table.add(UNREACHABLE, host, bits);
        check(table, FORWARD | THROW | UNREACHABLE, PARTIAL, PARTIAL);
        host[host.length - 1] = 1;
        table.add(FORWARD, host, bits);
        check(table, FORWARD | UNREACHABLE, PARTIAL, PARTIAL);

        table = new PrefixCheck(bits);
        table.add(FORWARD, host, 0);
        table.add(THROW, address(bits, 0), 1);
        table.add(UNREACHABLE, address(bits, 128), 1);
        check(table, THROW | UNREACHABLE, NONE, NONE);
        table.add(FORWARD, host, bits);
        check(table, THROW | UNREACHABLE | FORWARD, PARTIAL, PARTIAL);

        table = new PrefixCheck(bits);
        table.add(THROW, host, 0);
        table.add(UNREACHABLE, host, 0);
        check(table, THROW | EXCLUSION_TIE, NONE, NONE);
        table.add(FORWARD, host, 0);
        check(table, THROW | EXCLUSION_TIE | FORWARD_TIE, NONE, AMBIGUOUS);
        table = new PrefixCheck(bits);
        table.add(FORWARD, host, 0);
        table.add(THROW, host, 0);
        check(table, FORWARD | FORWARD_TIE, ALL, AMBIGUOUS);

        for (int length : new int[] {-1, bits + 1}) {
            table = new PrefixCheck(bits);
            table.add(FORWARD, host, 0);
            table.add(THROW, host, length);
            check(table, 0, UNKNOWN, UNKNOWN);
        }
        for (byte[] bad : new byte[][] {null, address(160 - bits, 0)}) {
            table = new PrefixCheck(bits);
            table.add(FORWARD, bad, 0);
            check(table, 0, UNKNOWN, UNKNOWN);
        }
        table = new PrefixCheck(bits);
        table.add(31, host, 0);
        table.add(FORWARD, host, 0);
        check(table, 0, UNKNOWN, UNKNOWN);
        table = new PrefixCheck(bits);
        for (int i = 0; i < MAX_ROUTES; i++) table.add(FORWARD, host, 0);
        check(table, FORWARD, ALL, ALL);
        table.add(THROW, host, bits);
        check(table, 0, UNKNOWN, UNKNOWN);
        table = new PrefixCheck(bits);
        Random random = new Random(bits);
        for (int i = 0; i < 5000; i++) {
            random.nextBytes(host);
            table.add(FORWARD, host, bits);
        }
        check(table, 0, UNKNOWN, UNKNOWN);
    }

    // Every address in the family is equivalent to one of these 256 heads
    // for tables containing only /0 through /8. Scan each row in input order.
    private static void differential(int bits) {
        Random random = new Random(312 + bits);
        for (int trial = 0; trial < 1000; trial++) {
            PrefixCheck table = new PrefixCheck(bits);
            int n = random.nextInt(48);
            int[] heads = new int[n], lengths = new int[n], types = new int[n];
            for (int i = 0; i < n; i++) {
                heads[i] = random.nextInt(256);
                lengths[i] = random.nextInt(9);
                types[i] = 1 << random.nextInt(3);
                table.add(types[i], address(bits, heads[i]), lengths[i]);
            }
            int expected = 0;
            for (int dst = 0; dst < 256; dst++) {
                int best = -1, first = UNMATCHED, seen = 0;
                for (int i = 0; i < n; i++) {
                    int len = lengths[i];
                    if (len < best || (dst ^ heads[i]) >= (256 >> len)) continue;
                    if (len > best) {
                        first = types[i];
                        best = len;
                        seen = 0;
                    }
                    seen |= types[i];
                }
                expected |= first;
                if (seen == 3 || seen == 5 || seen == 7) expected |= FORWARD_TIE;
                if (seen == 6 || seen == 7) expected |= EXCLUSION_TIE;
            }
            int kinds = expected & 15;
            Scope ordered = kinds == FORWARD ? ALL : (kinds & FORWARD) == 0 ? NONE : PARTIAL;
            check(table, expected, ordered, (expected & FORWARD_TIE) != 0 ? AMBIGUOUS : ordered);
        }
    }

    public static void main(String[] args) {
        for (int bits : new int[] {32, 128}) {
            cases(bits);
            differential(bits);
        }
        System.out.println("PASS " + checks + " prefix checks");
    }
}
