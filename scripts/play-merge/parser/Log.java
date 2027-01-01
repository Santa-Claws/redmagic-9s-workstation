package android.util;
public final class Log {
    public static void d(String tag, String msg) { System.err.println(msg); }
    public static void d(String tag, String msg, Throwable t) { System.err.println(msg + t); }
    public static void i(String tag, String msg) { System.err.println(msg); }
}
