package org.redmagicworkstation.media;

/** Outcomes for the unselected control only. A missing row is inconclusive. */
final class Probe {
    enum Result { DENIED, EXPOSED, UNKNOWN }

    interface Open { AutoCloseable readOnly() throws Exception; }

    static Result attempt(boolean noGrants, Open open) {
        if (!noGrants) return Result.UNKNOWN;
        AutoCloseable descriptor;
        try {
            descriptor = open.readOnly();
        } catch (SecurityException e) {
            return e.getClass() == SecurityException.class ? Result.DENIED : Result.UNKNOWN;
        } catch (Exception e) {
            return Result.UNKNOWN;
        }
        if (descriptor == null) return Result.UNKNOWN;
        try {
            descriptor.close();
        } catch (Exception e) {
            // An open already succeeded. A subsequent close failure cannot undo that.
        }
        return Result.EXPOSED;
    }

    static boolean bound(String caller, String recipient, int expectedUid, int callerUid,
                         int selfUid, long control, boolean plain) {
        return plain && control > 0 && expectedUid >= 10000 && callerUid == expectedUid
                && callerUid != selfUid && "org.redmagicworkstation.media.producer".equals(caller)
                && caller.equals(recipient);
    }
}
