package org.redmagicworkstation.input;

/** Match internal Linux scan codes and their Android function keys on tiro. */
public final class Shoulder {
    private Shoulder() {}

    public static int identify(String name, boolean external, boolean virtual, int scan, int function) {
        if (external || virtual) return -1;
        // InputReader may merge the SAR devices with the fingerprint input node.
        boolean grouped = "goodix_fp".equals(name);
        if (scan == 65 && function == 7 && (grouped || "nubia_tgk_aw_sar0_ch0".equals(name))) return 0;
        if (scan == 66 && function == 8 && (grouped || "nubia_tgk_aw_sar1_ch0".equals(name))) return 1;
        return -1;
    }
}
