package org.redmagicworkstation.contactpicker;

/** No Android objects or personal data cross the two measurements. */
final class Trial {
    static final long[] IDS = {2L, 4L};
    static final String[] NUMBERS = {"2025550101", "2025550102"};
    static final long TIMEOUT_MS = 5000;
    static final int NONE = 0, READ = 1, WRITE = 2;
    enum Result { MATCH, DENIED, OTHER }
    interface Access {
        boolean limited();
        int grants(int index);
        Result probe(int index);
        long now();
        void pause();
    }

    static boolean eligible(int sdk, String hardware, String product, String type, String abi,
                            boolean owner) {
        return sdk == 36 && "ranchu".equals(hardware) && "sdk_phone64_x86_64".equals(product)
                && "userdebug".equals(type) && "x86_64".equals(abi) && owner
                && IDS[0] > 0 && IDS[1] > 0 && IDS[0] != IDS[1];
    }

    private static boolean denied(Access a, int i) {
        return a.grants(i) == NONE && a.probe(i) == Result.DENIED && a.grants(i) == NONE;
    }

    static boolean baseline(Access a) {
        return a.limited() && denied(a, 0) && denied(a, 1) && a.limited();
    }

    static boolean selected(Access a, int i) {
        return (i == 0 || i == 1) && a.limited() && a.grants(i) == READ
                && a.probe(i) == Result.MATCH && denied(a, 1 - i)
                && a.grants(i) == READ && a.limited();
    }

    // Measure an upper bound from just before finish through both denial checks.
    static long expiry(Access a, int i, long start) {
        if ((i != 0 && i != 1) || start < 0) return -1;
        for (int tries = 0; tries <= 100; tries++) {
            long elapsed = a.now() - start;
            if (elapsed < 0 || elapsed >= TIMEOUT_MS || !a.limited()
                    || a.grants(1 - i) != NONE) return -1;
            int mode = a.grants(i);
            if (mode == NONE) {
                if (!baseline(a)) return -1;
                long end = a.now() - start;
                return end >= elapsed && end < TIMEOUT_MS ? end : -1;
            }
            if (mode != READ) return -1;
            a.pause();
        }
        return -1;
    }
}
