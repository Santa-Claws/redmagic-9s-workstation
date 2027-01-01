package org.redmagicworkstation.routecheck;

/** One family of an already assembled route snapshot. Discard after summary. */
final class PrefixCheck {
    enum Scope { ALL, PARTIAL, NONE, AMBIGUOUS, UNKNOWN }

    // Outcomes on at least one non-empty region of the address space.
    static final int FORWARD = 1, THROW = 2, UNREACHABLE = 4, UNMATCHED = 8;
    // Extra flags for overlapping, equal-length winners with different types.
    static final int FORWARD_TIE = 16, EXCLUSION_TIE = 32;

    static final class Result {
        final int mask;

        Result(int mask) { this.mask = mask; }

        // The platform helper uses the first matching route on a tie.
        Scope firstWins() {
            if (mask == 0) return Scope.UNKNOWN;
            if ((mask & FORWARD) == 0) return Scope.NONE;
            return (mask & (THROW | UNREACHABLE | UNMATCHED)) == 0
                    ? Scope.ALL : Scope.PARTIAL;
        }

        Scope conservative() {
            return (mask & FORWARD_TIE) != 0 ? Scope.AMBIGUOUS : firstWins();
        }
    }

    static final Result INVALID = new Result(0);
    static final int MAX_ROUTES = 8192;
    private static final int MAX_NODES = 65536;

    private static final class Node {
        Node zero, one;
        int winner, types;
    }

    private final Node root = new Node();
    private final int bits;
    private int nodes = 1, routes;
    private boolean invalid;

    PrefixCheck(int bits) {
        if (bits != 32 && bits != 128) throw new IllegalArgumentException();
        this.bits = bits;
    }

    void add(int type, byte[] destination, int prefix) {
        if (invalid) return;
        if (++routes > MAX_ROUTES || destination == null || destination.length != bits / 8
                || prefix < 0 || prefix > bits
                || (type != FORWARD && type != THROW && type != UNREACHABLE)) {
            invalid = true;
            return;
        }
        Node n = root;
        for (int i = 0; i < prefix; ++i) {
            boolean high = (destination[i / 8] & (128 >>> (i % 8))) != 0;
            Node next = high ? n.one : n.zero;
            if (next == null) {
                if (++nodes > MAX_NODES) {
                    invalid = true;
                    return;
                }
                next = new Node();
                if (high) n.one = next;
                else n.zero = next;
            }
            n = next;
        }
        if (n.winner == 0) n.winner = type;
        n.types |= type;
        if ((n.types & FORWARD) != 0 && n.types != FORWARD) n.winner |= FORWARD_TIE;
        if ((n.types & (THROW | UNREACHABLE)) == (THROW | UNREACHABLE)) n.winner |= EXCLUSION_TIE;
    }

    Result result() {
        return invalid ? INVALID : new Result(collect(root, UNMATCHED));
    }

    // A missing branch inherits the nearest winner. A fully shadowed entry
    // contributes neither its type nor any ties at that prefix.
    private static int collect(Node node, int inherited) {
        if (node == null) return inherited;
        int best = node.winner == 0 ? inherited : node.winner;
        return collect(node.zero, best) | collect(node.one, best);
    }
}
