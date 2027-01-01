package org.redmagicworkstation.share;

import java.io.ByteArrayInputStream;
import java.io.FileNotFoundException;
import java.util.Arrays;

public class HostTest {
    static void check(boolean ok) {
        if (!ok) throw new AssertionError();
    }

    public static void main(String[] args) throws Exception {
        byte[] bytes = Marker.bytes(Marker.ONE);
        check(Marker.matches(new ByteArrayInputStream(bytes)));
        for (int i = 0; i < bytes.length; ++i) {
            byte[] tampered = bytes.clone();
            tampered[i] ^= 1;
            check(!Marker.matches(new ByteArrayInputStream(tampered)));
        }
        for (byte[] other : new byte[][]{Marker.bytes(Marker.TWO), Marker.bytes(Marker.CHILD),
                Arrays.copyOf(bytes, bytes.length + 1), Arrays.copyOf(bytes, bytes.length - 1)})
            check(!Marker.matches(new ByteArrayInputStream(other)));
        for (String altered : new String[]{"", Marker.ONE + "/", Marker.ONE + "?x", Marker.TWO + "#f",
                Marker.ONE + "/%63hild", Marker.ONE.replace("one", "ONE")}) {
            try {
                Marker.bytes(altered);
                throw new AssertionError();
            } catch (IllegalArgumentException expected) {}
        }
        check(Marker.denied(() -> { throw new SecurityException(); }));
        check(!Marker.denied(() -> { throw new SecurityException() {}; }));
        check(!Marker.denied(() -> null));
        boolean[] closed = new boolean[1];
        check(!Marker.denied(() -> () -> closed[0] = true) && closed[0]);
        try {
            Marker.denied(() -> () -> { throw new SecurityException(); });
            throw new AssertionError();
        } catch (SecurityException expected) {}
        try {
            Marker.denied(() -> { throw new FileNotFoundException(); });
            throw new AssertionError();
        } catch (FileNotFoundException expected) {}
        System.out.println("Exact markers and denial controls passed");
    }
}
