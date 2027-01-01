package android.content;

import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;

public final class Context {
    private final ApplicationInfo self = new ApplicationInfo();
    public final ApplicationInfo holder = new ApplicationInfo();
    public ApplicationInfo getApplicationInfo() { return self; }
    public PackageManager getPackageManager() { return new PackageManager(holder); }
}
