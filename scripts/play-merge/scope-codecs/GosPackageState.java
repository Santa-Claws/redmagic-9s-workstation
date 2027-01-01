package android.content.pm;

// Data-only fixture avoids Android's IPC cache initializer on a host JVM.
public final class GosPackageState {
    public final long flagStorage1, packageFlagStorage;
    public final byte[] storageScopes, contactScopes;

    public GosPackageState(long flags, long extra, byte[] storage, byte[] contacts) {
        flagStorage1 = flags;
        packageFlagStorage = extra;
        storageScopes = storage;
        contactScopes = contacts;
    }
}
