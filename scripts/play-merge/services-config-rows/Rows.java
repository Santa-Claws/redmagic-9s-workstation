package app.grapheneos.gmscompat;

import android.content.Context;

interface Const { boolean IS_DEV_BUILD = false; }
interface ConfigUpdateReceiver {
    String CONFIG_HOLDER_PACKAGE = "app.grapheneos.gmscompat.config";
    String CONFIG_HOLDER_PACKAGE_DEV = CONFIG_HOLDER_PACKAGE + ".dev";
}
final class App {
    static final Context SELF = new Context();
    static Context ctx() { return SELF; }
}

final class Rows {
    static void check(long self, String path, long version, long core, long store) {
        Context ctx = App.ctx();
        ctx.getApplicationInfo().longVersionCode = self;
        ctx.holder.publicSourceDir = path;
        ctx.holder.longVersionCode = version;
        var cfg = GmsCompatConfigParser.exec(ctx);
        if (cfg.version != version || cfg.maxGmsCoreVersion != core || cfg.maxPlayStoreVersion != store)
            throw new AssertionError(path + " at companion " + self);
    }
    public static void main(String[] args) {
        for (int version : new int[] {170, 179}) {
            String path = version == 170 ? "170.zip" : "holder.apk";
            check(999, path, version, 0, 0);
            for (int self : new int[] {1000, 1007})
                check(self, path, version, 242199999, 84459999);
            for (long self : new long[] {1008, 1009, 1011, 1L << 32})
                check(self, path, version, 245099999, 84459999);
        }
        // Synthetic row order and holder identity isolate the two version sources.
        check(1011, "order.zip", 1012, 21, 22);
        check(1012, "order.zip", 179, 31, 32);
        System.out.println("16 version-map checks passed");
    }
}
