package org.redmagicworkstation.routecheck;

import java.net.InetAddress;
import java.net.UnknownHostException;

final class Peer {
    static InetAddress parse(String value) {
        if (value == null || !value.matches("100[.][0-9]{1,3}[.][0-9]{1,3}[.][0-9]{1,3}")) return null;
        String[] parts = value.split("[.]");
        byte[] address = new byte[4];
        for (int i = 0; i < address.length; i++) {
            int n = Integer.parseInt(parts[i]);
            if (n > 255 || !Integer.toString(n).equals(parts[i])) return null;
            address[i] = (byte)n;
        }
        if ((address[1] & 0xc0) != 64) return null;
        try {
            return InetAddress.getByAddress(address);
        } catch (UnknownHostException e) {
            throw new AssertionError(e);
        }
    }
}
