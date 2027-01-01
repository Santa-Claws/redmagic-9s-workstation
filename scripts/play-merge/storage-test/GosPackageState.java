package android.content.pm;

// Data-only fake for host tests. Android's parceling, PM and caches aren't involved.
public final class GosPackageState {
    public final long flagStorage1;
    public final byte[] storageScopes;
    public int derivedFlags;

    public GosPackageState(long flags, byte[] scopes) {
        flagStorage1 = flags;
        storageScopes = scopes;
    }

    public boolean hasFlag(int flag) { return (flagStorage1 & (1L << flag)) != 0; }
    public boolean hasDerivedFlag(int flag) { return (derivedFlags & flag) != 0; }
}
