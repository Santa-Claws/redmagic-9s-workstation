package android.util;

public final class Log {
    public static void d(String tag, String message) { throw new AssertionError(message); }
    public static void d(String tag, String message, Throwable t) { throw new AssertionError(message, t); }
    public static void i(String tag, String message) { throw new AssertionError(message); }
    public static void e(String tag, String message, Throwable t) { throw new AssertionError(message, t); }
}
