package android.content;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;

public final class Context {
    private final byte[] data;
    public final long longVersionCode = 1009;
    public Context(byte[] data) { this.data = data; }
    public Context getApplicationInfo() { return this; }
    public Context getAssets() { return this; }
    public InputStream open(String name) throws IOException {
        if (!name.equals("gmscompat_config")) throw new AssertionError(name);
        if (data == null) throw new IOException("missing asset");
        return new ByteArrayInputStream(data);
    }
}
