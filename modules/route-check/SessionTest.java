package org.redmagicworkstation.routecheck;

import java.net.*;
import java.util.concurrent.atomic.AtomicInteger;

/** Host only. The Python fixture binds an ephemeral port on loopback. */
public final class SessionTest {
    public static void main(String[] args) throws Exception {
        AtomicInteger replies = new AtomicInteger();
        try (Socket socket = new Socket(Proxy.NO_PROXY); Session test = new Session()) {
            socket.connect(new InetSocketAddress(InetAddress.getByAddress(new byte[]{127,0,0,1}),
                    Integer.parseInt(args[0])), 2000);
            String result = test.exchange(socket, n -> {
                if (n != replies.incrementAndGet()) throw new AssertionError();
                if ("cancel".equals(args[3])) test.close();
            }, 700, 1, () -> "deadline".equals(args[3]) && replies.get() > 0 ? 60000L : 0L);
            if (!result.equals(args[1]) || replies.get() != Integer.parseInt(args[2])) {
                throw new AssertionError(result);
            }
        }
    }
}
