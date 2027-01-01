package org.redmagicworkstation.share;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

final class Marker {
    static final String DONOR = "org.redmagicworkstation.share.donor";
    static final String READER = "org.redmagicworkstation.share.reader";
    static final String AUTHORITY = DONOR + ".markers";
    static final String ONE = "content://" + AUTHORITY + "/one";
    static final String TWO = "content://" + AUTHORITY + "/two";
    static final String CHILD = ONE + "/child";

    static byte[] bytes(String exact) {
        if (ONE.equals(exact)) return "trial-one".getBytes(StandardCharsets.US_ASCII);
        if (TWO.equals(exact)) return "trial-two".getBytes(StandardCharsets.US_ASCII);
        if (CHILD.equals(exact)) return "trial-child".getBytes(StandardCharsets.US_ASCII);
        throw new IllegalArgumentException();
    }

    static boolean matches(InputStream in) throws IOException {
        for (byte b : bytes(ONE)) if (in.read() != b) return false;
        return in.read() == -1;
    }

    interface Open { AutoCloseable attempt() throws Exception; }

    static boolean denied(Open open) throws Exception {
        AutoCloseable file;
        try {
            file = open.attempt();
        } catch (SecurityException e) {
            return e.getClass() == SecurityException.class;
        }
        if (file != null) file.close();
        return false;
    }
}
