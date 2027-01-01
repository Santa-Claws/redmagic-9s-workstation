package android.content.pm;

public final class PackageManager {
    public static final int COMPONENT_ENABLED_STATE_DEFAULT = 0,
        COMPONENT_ENABLED_STATE_ENABLED = 1, COMPONENT_ENABLED_STATE_DISABLED = 2;
    public static final class NameNotFoundException extends Exception {}
    public record ApplicationInfoFlags(long value) {
        public static ApplicationInfoFlags of(long value) { return new ApplicationInfoFlags(value); }
    }
    private final ApplicationInfo holder;
    public PackageManager(ApplicationInfo holder) { this.holder = holder; }
    public ApplicationInfo getApplicationInfo(String name, ApplicationInfoFlags flags) throws NameNotFoundException {
        if (!name.equals("app.grapheneos.gmscompat.config") || flags.value() != 0)
            throw new AssertionError();
        return holder;
    }
}
