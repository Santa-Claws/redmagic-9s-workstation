package org.redmagicworkstation.routecheck;

import java.io.*;
import java.net.*;
import java.util.function.IntConsumer;
import java.util.function.LongSupplier;

/** A single TCP flow. Never reconnect, resolve names or fall back to another target. */
final class Session implements Closeable {
    private static final int PORT = 43871;
    private final Socket socket = new Socket(Proxy.NO_PROXY);
    private volatile boolean stopped;
    private int replies;

    String run(String value, IntConsumer tick, LongSupplier clock) {
        try (Socket s = socket) {
            InetAddress address = Peer.parse(value);
            if (address == null) return "Invalid tailnet IPv4";
            if (stopped) return "Stopped";
            s.connect(new InetSocketAddress(address, PORT), 3500);
            return exchange(s, tick, 3000, 1000, clock);
        } catch (IOException | SecurityException e) {
            return stopped ? "Stopped" : "Could not connect";
        }
    }

    // Connected socket and timing injectable for host loopback tests only.
    String exchange(Socket s, IntConsumer tick, int timeout, int interval, LongSupplier clock) {
        long start = clock.getAsLong();
        try {
            s.setSoTimeout(timeout);
            InputStream in = s.getInputStream();
            OutputStream out = s.getOutputStream();
            // Wait for the cooperative listener. Avoid sending payload to unrelated services.
            for (int b : new int[]{'T', 'R', 'C', 1}) {
                if (in.read() != b) return "Wrong or missing listener";
            }
            while (replies < 45) {
                if (stopped) return "Stopped";
                if (clock.getAsLong() - start >= 60000) return "Inconclusive, deadline reached";
                int next = replies + 1;
                out.write(next);
                int echoed = in.read();
                if (echoed == -1) throw new EOFException();
                if (echoed != next) return "Unexpected reply after " + replies;
                tick.accept(++replies);
                if (replies != 45) Thread.sleep(interval);
            }
            return "Complete, 45 replies";
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return "Stopped";
        } catch (IOException | SecurityException e) {
            if (stopped) return "Stopped";
            String reason = e instanceof SocketTimeoutException ? "Timed out" : "Connection lost";
            return replies == 0 ? "No established baseline" : reason + " after " + replies + " replies";
        }
    }

    @Override public void close() {
        stopped = true;
        try { socket.close(); } catch (IOException ignored) {}
    }
}
