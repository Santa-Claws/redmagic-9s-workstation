package org.redmagicworkstation.triggermapper;

/** Repeat suppression and key-up ownership, independent of framework and focus changes. */
final class Bindings {
    private final boolean[] taken = new boolean[2];

    static int sensor(String name, int function) {
        if (function == 7 && "nubia_tgk_aw_sar0_ch0".equals(name)) return 0;
        if (function == 8 && "nubia_tgk_aw_sar1_ch0".equals(name)) return 1;
        return -1;
    }

    boolean release(int side) {
        boolean handled = taken[side];
        taken[side] = false;
        return handled;
    }

    boolean down(int side, int repeats, java.util.function.BooleanSupplier action) {
        if (repeats == 0) taken[side] = action.getAsBoolean();
        return taken[side];
    }
}
