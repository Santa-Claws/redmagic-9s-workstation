package app.grapheneos.gmscompat;

import android.content.Context;
import com.android.internal.gmscompat.flags.GmsFlag;
import java.io.InvalidObjectException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Set;

class App {
    static Context ctx() { return new Context(null); }
}

public class ParserTest {
    static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    static void reject(byte[] data) {
        try {
            GmsCompatConfigParser.exec(new Context(data));
            throw new AssertionError("accepted invalid asset");
        } catch (SecurityException expected) {
            check("Invalid embedded config".equals(expected.getMessage()), "unexpected exception");
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] bytes = Files.readAllBytes(Path.of(args[0]));
        var c = GmsCompatConfigParser.exec(new Context(bytes));
        check(c.version == 170 && c.maxGmsCoreVersion == 245099999 &&
            c.maxPlayStoreVersion == 84459999, "unexpected version caps");
        check(c.gmsServiceBrokerPermissionBypasses.size() == 1 &&
            c.gmsServiceBrokerPermissionBypasses.get(25).equals(Set.of("android.permission.READ_PHONE_STATE")),
            "unexpected broker permissions");
        var permissions = c.spoofSelfPermissionChecksMap;
        check(permissions.size() == 1 && permissions.get("com.google.android.projection.gearhead")
            .equals(java.util.List.of("android.permission.ACCESS_COARSE_LOCATION",
                "android.permission.ACCESS_FINE_LOCATION", "android.permission.ASSOCIATE_COMPANION_DEVICES",
                "android.permission.BLUETOOTH_CONNECT", "android.permission.BLUETOOTH_SCAN",
                "android.permission.CALL_PHONE", "android.permission.MANAGE_USB",
                "android.permission.READ_PHONE_STATE", "android.permission.READ_PRIVILEGED_PHONE_STATE",
                "android.permission.RECORD_AUDIO")), "unexpected self-permission map");
        check(c.stubs.size() == 34 && !c.stubs.containsKey("android.content.ContextWrapper"),
            "unexpected stub set " + c.stubs.size());
        check(c.stubs.values().stream().mapToInt(m -> m.size()).sum() == 105, "stub count");
        try {
            GmsCompatConfigParser.checkStubDef("android.app.ActivityManager", "missingHostProbe",
                c.stubs.get("android.app.ActivityManager").get("getPackageImportance"));
            throw new AssertionError("accepted nonexistent platform method");
        } catch (InvalidObjectException expected) {
            check(expected.getMessage().contains("missingHostProbe"), "unexpected missing method");
        }
        var contacts = c.flags.get("com.google.android.gms.people")
            .get("AccountCategoriesFeature__use_cp2_sim_account_settings");
        check(contacts.permissionCheckMode == GmsFlag.PERMISSION_CHECK_MODE_NONE_OF
            && Arrays.equals(contacts.permissions, new String[]{"android.permission.READ_CONTACTS"})
            && contacts.type == GmsFlag.TYPE_BOOL && !contacts.boolArg, "contacts flag");
        reject(Arrays.copyOf(bytes, bytes.length - 1));
        reject(Arrays.copyOf(bytes, bytes.length + 1));
        var corrupt = bytes.clone();
        corrupt[0] ^= 1;
        reject(corrupt);
        var stale = new String(bytes, java.nio.charset.StandardCharsets.UTF_8)
            .replace("245099999", "245099998").getBytes(java.nio.charset.StandardCharsets.UTF_8);
        check(stale.length == bytes.length && !Arrays.equals(stale, bytes), "bad stale fixture");
        reject(stale);
        try {
            GmsCompatConfigParser.exec(new Context(null));
            throw new AssertionError("missing asset accepted");
        } catch (IllegalStateException expected) {
            check(expected.getCause() instanceof java.io.IOException, "unexpected exception");
        }
        System.out.println("Strict API 36 host parser passed config 170, version caps, permission maps and asset rejection checks");
    }
}
