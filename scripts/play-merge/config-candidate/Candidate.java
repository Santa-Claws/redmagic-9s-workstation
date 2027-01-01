package app.grapheneos.gmscompat;

import com.android.internal.gmscompat.GmsCompatConfig;
import com.android.internal.gmscompat.StubDef;
import com.android.internal.gmscompat.flags.GmsFlag;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

import static app.grapheneos.gmscompat.ParserTest.check;

final class Candidate {
    static final String CORE = "com.google.android.gms";

    // Exercise only the syntax and strict validation stage on a host JVM.
    // The actual asset entry point must reject every byte sequence except 170.
    static GmsCompatConfig parse(String text, boolean valid) throws Exception {
        var type = GmsCompatConfigParser.class;
        var ctor = type.getDeclaredConstructor();
        var parse = type.getDeclaredMethod("parse", ArrayList.class, GmsCompatConfig.class);
        var invalid = type.getDeclaredField("invalid");
        ctor.setAccessible(true);
        parse.setAccessible(true);
        invalid.setAccessible(true);
        var parser = ctor.newInstance();
        var result = new GmsCompatConfig();
        parse.invoke(parser, GmsCompatConfigParser.parseLines(text), result);
        check(invalid.getBoolean(parser) != valid, "unexpected validation result");
        return result;
    }

    static void flag(GmsCompatConfig c, String ns, String key) {
        var f = c.flags.get(CORE + "." + ns).get(key);
        check(f.type == GmsFlag.TYPE_BOOL && !f.boolArg, key);
    }

    public static void main(String[] args) throws Exception {
        ParserTest.reject(Files.readAllBytes(Path.of("179")));
        var old = parse(Files.readString(Path.of("170")), true);
        String text = Files.readString(Path.of("179"));
        var c = parse(text, true);
        check(c.maxGmsCoreVersion == 245099999 && c.maxPlayStoreVersion == 84459999, "caps");
        check(c.gmsServiceBrokerPermissionBypasses.equals(old.gmsServiceBrokerPermissionBypasses),
            "broker changed");
        check(c.spoofSelfPermissionChecksMap.remove(CORE)
            .equals(List.of("android.permission.ACCESS_MEDIA_LOCATION"))
            && c.spoofSelfPermissionChecksMap.equals(old.spoofSelfPermissionChecksMap), "self check");
        check(c.forceComponentEnabledSettingsMap.get(CORE)
            .remove(CORE + ".gestureexchange.service.GestureExchangeService") == 2
            && c.forceComponentEnabledSettingsMap.equals(old.forceComponentEnabledSettingsMap), "component");
        flag(c, "backup", "PhotosReliability__log_bbg1_backup_state_from_scheduled_task");
        flag(c, "gestureexchange#" + CORE, "45751209");
        flag(c, "personalsafety", "AutoLockSettings__enable_theft_protection_default_on_notification");
        flag(c, "nearby", "45789685");
        flag(c, "auth_account", "Webauthn__use_webauthn_in_webview");
        flag(c, "octarine", "45823215");
        check(c.stubs.size() == 37 && c.stubs.values().stream().mapToInt(m -> m.size()).sum() == 109,
            "stub count");
        check(c.stubs.get("android.app.role.RoleManager").get("getRoleHolders").type == StubDef.EMPTY_LIST
            && c.stubs.get("android.app.usage.UsageStatsManager").get("queryEvents").type == StubDef.NULL
            && c.stubs.get("android.location.HookedLocationManager").get("getLastKnownLocation").type == StubDef.NULL
            && c.stubs.get("android.telephony.SmsManager").get("injectSmsPdu").type == StubDef.VOID, "stubs");
        parse(text.replace("injectSmsPdu void", "missingHostProbe void"), false);
        parse(text.replace("ACCESS_MEDIA_LOCATION", "MISSING_HOST_PERMISSION"), false);
        parse(text.replace("45823215 false", "45823215 unknown_action"), false);
        parse(text.replace("disable " + CORE + ".gestureexchange", "bad_mode " + CORE + ".gestureexchange"), false);
        System.out.println("179 host syntax passed, embedded entry rejected 179 as required. "
            + "6 flags, 4 stubs, 1 disabled component and 1 emulated self check added. "
            + "4 malformed controls rejected. Version caps unchanged.");
    }
}
