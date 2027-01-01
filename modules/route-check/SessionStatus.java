package org.redmagicworkstation.routecheck;

/** One session. The socket worker records progress even when UI callbacks are delayed. */
final class SessionStatus {
    private final boolean requested;
    private int replies;
    private boolean done;
    private boolean firstHandled;

    SessionStatus(boolean requested) { this.requested = requested; }

    synchronized void echo(int count) { replies = count; }
    synchronized void finish() { done = true; }

    synchronized boolean enterOnFirstEcho(int count, boolean resumed) {
        if (!requested || done || replies == 0 || count != 1 || firstHandled) return false;
        firstHandled = true;
        return resumed;
    }

    synchronized String report(boolean pinned) {
        return "replies=" + replies + " done=" + done + " pip=" + pinned;
    }

    synchronized String finalLabel() { return "Ended\n" + replies + " / 45"; }
}
