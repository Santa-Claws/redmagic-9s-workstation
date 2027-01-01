// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.holderparser;

import android.content.Context;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

// Test only. No app metadata or policy state survives a read.
final class Live {
    private static final ThreadLocal<Live> WORKER = new ThreadLocal<>();
    private final long timeoutMillis;
    private CountDownLatch release;
    private boolean resumed, selected;
    private String action;
    private String state = "NEW";

    Live(long timeoutMillis) { this.timeoutMillis = timeoutMillis; }

    synchronized String status() { return state; }

    synchronized void signal(Context ctx, String next) {
        if ("RELEASE".equals(next) && (state.equals("HOLD_CONTROL") || state.equals("HOLD_RACE"))) {
            state = "RUNNING";
            release.countDown();
            return;
        }
        String allowed = switch (state) {
            case "NEW" -> "BEGIN";
            case "AUTHORIZED" -> "CHANGED";
            case "REJECTED" -> "RESTORE";
            case "RESTORED" -> "CONTROL";
            case "CONTROL_PASS" -> "RACE";
            case "RACE_DENIED" -> "CHECK";
            case "CONFIRMED" -> "RECOVER";
            default -> "";
        };
        if (allowed.isEmpty() || !allowed.equals(next)) {
            state = state.equals("NEW") ? "RESTART_OR_ORDER" : "ORDER";
            if (release != null) release.countDown();
            return;
        }
        action = next;
        state = "RUNNING";
        resumed = selected = false;
        release = null;
        new Thread(() -> {
            WORKER.set(this);
            String result;
            try {
                result = inspect(ctx);
            } catch (RuntimeException | LinkageError e) {
                result = "FAIL";
            } finally {
                WORKER.remove();
            }
            synchronized (this) {
                if (state.equals("RUNNING")) state = result;
            }
        }).start();
    }

    static void selected() {
        Live s = WORKER.get();
        if (s != null) s.selected = true;
    }

    // Inserted immediately before initial.recheck(pm), after authenticated parsing.
    static void beforeRecheck() throws Exception {
        Live s = WORKER.get();
        if (s == null) return; // prior uncoordinated host smoke tests
        CountDownLatch latch;
        synchronized (s) {
            if (!s.state.equals("RUNNING")) throw new IllegalStateException();
            if (!s.action.equals("CONTROL") && !s.action.equals("RACE")) return;
            if (s.release != null) throw new IllegalStateException();
            s.release = latch = new CountDownLatch(1);
            s.state = "HOLD_" + s.action;
        }
        boolean ok = latch.await(s.timeoutMillis, TimeUnit.MILLISECONDS);
        synchronized (s) {
            if (!ok) {
                s.state = "TIMEOUT";
                throw new IllegalStateException();
            }
            if (!s.state.equals("RUNNING")) throw new IllegalStateException();
            s.resumed = true;
        }
    }

    private String inspect(Context ctx) {
        byte[] data;
        try {
            data = PinnedHolder.readSnapshot(ctx);
        } catch (SecurityException rejected) {
            return switch (action) {
                case "CHANGED" -> selected ? "REJECTED" : "EARLY_FAILURE";
                case "RACE" -> resumed ? "RACE_DENIED" : "EARLY_FAILURE";
                case "CHECK" -> selected ? "CONFIRMED" : "EARLY_FAILURE";
                default -> "FAIL";
            };
        }
        if (!"PASS".equals(Probe.test(data))) return "FAIL";
        return switch (action) {
            case "BEGIN" -> "AUTHORIZED";
            case "RESTORE" -> "RESTORED";
            case "CONTROL" -> resumed ? "CONTROL_PASS" : "FAIL";
            case "RECOVER" -> "PASS";
            case "RACE" -> "STALE_ACCEPT";
            default -> "UNEXPECTED_ACCEPT";
        };
    }
}
