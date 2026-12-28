package org.redmagicworkstation.triggermapper;

/** Convert a screen-space target center to a bounded overlay-local view origin. */
final class TargetPosition {
    static int local(float screen, int origin, int extent, int size) {
        return Math.max(0, Math.min(extent - size, Math.round(screen) - origin - size / 2));
    }
}
