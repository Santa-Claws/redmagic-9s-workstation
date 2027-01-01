package org.redmagicworkstation.routecheck;

public final class PeerTest {
    public static void main(String[] args) {
        for (String valid : new String[]{"100.64.0.0", "100.127.255.255"}) {
            if (!valid.equals(Peer.parse(valid).getHostAddress())) throw new AssertionError();
        }
        for (String invalid : new String[]{null, "", "100.63.255.255", "100.128.0.0",
                "100.64.0.256", "100.064.1.2", "100.64.1.2.", "localhost", "::1", "127.0.0.1"}) {
            if (Peer.parse(invalid) != null) throw new AssertionError();
        }
    }
}
