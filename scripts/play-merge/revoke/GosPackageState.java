package android.content.pm;

import java.util.concurrent.ConcurrentHashMap;

// Stand-in for a completed package-manager update. Never uses a phone.
public final class GosPackageState {
    private record Key(String pkg, int user) {}
    private static final ConcurrentHashMap<Key, GosPackageState> states = new ConcurrentHashMap<>();
    public final int derivedFlags;
    public final byte[] storageScopes;
    private final boolean enabled;

    public GosPackageState(boolean enabled, int flags, byte[] data) {
        this.enabled = enabled;
        derivedFlags = flags;
        storageScopes = data;
    }

    public boolean hasFlag(int flag) {
        if (flag != GosPackageStateFlag.STORAGE_SCOPES_ENABLED) throw new AssertionError();
        return enabled;
    }

    public static void set(String pkg, int user, GosPackageState state) {
        states.put(new Key(pkg, user), state);
    }

    public static GosPackageState get(String pkg, int user) {
        return states.get(new Key(pkg, user));
    }
}
