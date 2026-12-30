package org.redmagicworkstation.triggermapper;

final class Slider {
    static int direction(String name, boolean external, boolean virtual,
                         int scan, boolean red, boolean green) {
        if (external || virtual || !"gpio-keys_nubia".equals(name)) return -1;
        if (scan == 398 && red && !green) return 1;
        if (scan == 399 && green && !red) return 0;
        return -1;
    }
}
