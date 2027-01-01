package app.grapheneos.gmscompat;

import android.content.Context;

import com.android.internal.gmscompat.GmsCompatConfig;
import com.android.internal.gmscompat.StubDef;
import com.android.internal.gmscompat.flags.GmsFlag;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.stream.Collectors;

/** Host tool. Only a previously authenticated, strictly parsed config may reach this class. */
final class Emit {
    private static String q(String text) {
        if (text == null) return "null";
        // All fields in the reviewed input are plain ASCII. No escaping or substitutions.
        if (text.length() > 512 || text.chars().anyMatch(c -> c < 32 || c > 126 || c == '"' || c == '\\')) {
            throw new IllegalArgumentException("unexpected literal");
        }
        return "\"" + text + "\"";
    }

    private static String array(String[] values) {
        if (values == null) return "null";
        return Arrays.stream(values).map(Emit::q).collect(Collectors.joining(", ", "new String[] {", "}"));
    }

    private static void line(String text) {
        System.out.println("        " + text);
    }

    private static void flag(String space, String key, GmsFlag f) {
        if (!key.equals(f.name) || f.action != 0 || f.integerArg != 0 || f.floatArg != 0.0 || f.bytesArg != null
                || (space == null ? f.type != GmsFlag.TYPE_STRING : f.type != GmsFlag.TYPE_BOOL)) {
            throw new IllegalArgumentException("flag type");
        }
        line("f = new GmsFlag(" + q(key) + ");");
        line("f.type = " + f.type + ";");
        line("f.action = " + f.action + ";");
        line("f.boolArg = " + f.boolArg + ";");
        line("f.stringArg = " + q(f.stringArg) + ";");
        line("f.permissions = " + array(f.permissions) + ";");
        line("f.permissionCheckMode = " + f.permissionCheckMode + ";");
        line(space == null ? "r.addGservicesFlag(f);" : "r.addFlag(" + q(space) + ", f);");
    }

    private static void stub(String method, StubDef d) {
        if (d.doubleVal != 0.0) throw new IllegalArgumentException("stub type");
        line("d = new StubDef();");
        line("d.type = " + d.type + ";");
        line("d.integerVal = " + d.integerVal + "L;");
        line("d.stringVal = " + q(d.stringVal) + ";");
        line("m.put(" + q(method) + ", d);");
    }

    public static void main(String[] args) throws Exception {
        GmsCompatConfig c = GmsCompatConfigParser.exec(new Context(Files.readAllBytes(Path.of(args[0]))));
        if (c.version != 170 || c.maxGmsCoreVersion != 245099999 || c.maxPlayStoreVersion != 84459999
                || c.spoofSelfPermissionChecksMap.size() != 1 || c.gmsServiceBrokerPermissionBypasses.size() != 1) {
            throw new IllegalArgumentException("unexpected policy");
        }
        System.out.println("""
                package com.android.internal.gmscompat;

                import android.util.ArrayMap;
                import android.util.ArraySet;
                import com.android.internal.gmscompat.flags.GmsFlag;
                import java.util.ArrayList;

                // Private host projection. No automatic registration, entry point or policy publication.
                final class ReviewedPolicy {
                    static GmsCompatConfig build(String target) {
                        if (!"com.google.android.gms".equals(target) && !"com.android.vending".equals(target)) {
                            throw new SecurityException();
                        }
                        GmsCompatConfig r = new GmsCompatConfig();
                        GmsFlag f;
                        StubDef d;
                        ArrayMap<String, StubDef> m;
                        ArrayList<String> defaults;
                        ArrayMap<String, Integer> components;""");
        line("r.version = " + c.version + "L;");
        line("r.maxGmsCoreVersion = " + c.maxGmsCoreVersion + "L;");
        line("r.maxPlayStoreVersion = " + c.maxPlayStoreVersion + "L;");
        c.flags.forEach((ns, flags) -> flags.forEach((name, f) -> flag(ns, name, f)));
        c.gservicesFlags.forEach((name, f) -> flag(null, name, f));
        c.stubs.forEach((cls, stubs) -> {
            line("m = new ArrayMap<>();");
            stubs.forEach(Emit::stub);
            line("r.stubs.put(" + q(cls) + ", m);");
        });
        c.forceDefaultFlagsMap.forEach((ns, list) -> {
            line("defaults = new ArrayList<>();");
            for (String value : list) line("defaults.add(" + q(value) + ");");
            line("r.forceDefaultFlagsMap.put(" + q(ns) + ", defaults);");
        });
        c.forceComponentEnabledSettingsMap.forEach((pkg, entries) -> {
            if (!"com.google.android.gms".equals(pkg)) throw new IllegalArgumentException("unexpected component");
            line("components = new ArrayMap<>();");
            entries.forEach((name, mode) -> {
                if (!name.startsWith(pkg + ".") || mode != 2) throw new IllegalArgumentException("component mode");
                line("components.put(" + q(name) + ", " + mode + ");");
            });
            line("r.forceComponentEnabledSettingsMap.put(" + q(pkg) + ", components);");
        });
        // No self-permission substitutions or broker exceptions, including for the two supported names.
        line("r.spoofSelfPermissionChecks = new ArraySet<>(new String[0]);");
        line("return r;");
        System.out.println("    }\n}");
    }
}
