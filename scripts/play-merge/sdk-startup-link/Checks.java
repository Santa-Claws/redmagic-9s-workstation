// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.startupclient;

import android.content.pm.ApplicationInfo;
import android.content.pm.ProviderInfo;

import java.util.function.Consumer;

final class Checks {
    private static final String SERVER = "org.redmagicworkstation.holderparser";
    private static int controls;

    private static ProviderInfo provider() {
        ProviderInfo p = new ProviderInfo();
        p.applicationInfo = new ApplicationInfo();
        p.applicationInfo.enabled = p.enabled = p.exported = true;
        p.applicationInfo.packageName = p.applicationInfo.processName = SERVER;
        p.authority = SERVER + ".startup";
        p.name = SERVER + ".StartupProvider";
        p.packageName = p.processName = SERVER;
        return p;
    }

    private static void deny(Consumer<ProviderInfo> mutation) {
        ProviderInfo p = provider();
        mutation.accept(p);
        if (StartupLink.matches(p)) throw new AssertionError("provider " + controls);
        ++controls;
    }

    // Simulate identity observations and transport failures. No Android Binder calls.
    private static final class Script extends StartupLink.Attempt {
        private final StringBuilder trace = new StringBuilder();
        private final String fault;
        private int reads;

        Script(String fault) { this.fault = fault; }

        @Override int authenticatedUid() {
            trace.append(++reads);
            if (fault.equals("denied" + reads)) throw new SecurityException();
            if (fault.equals("system")) return 1000;
            return fault.equals("replaced" + reads) ? 10222 : 10111;
        }

        @Override boolean acquire() { trace.append('a'); return !fault.equals("absent"); }
        @Override boolean discover() { trace.append('d'); return !fault.equals("invalid"); }
        @Override long connect() {
            trace.append('c');
            if (fault.equals("dead")) throw new IllegalStateException();
            return fault.equals("corrupt") ? 0 : 0x696e7fd320000021L;
        }
        @Override boolean intact() { trace.append('i'); return !fault.equals("touched"); }
        @Override public void close() {
            trace.append('x');
            if (fault.equals("release")) throw new IllegalStateException();
        }
    }

    private static void check(String fault, String expected) {
        Script s = new Script(fault);
        if (s.perform() != fault.isEmpty() || !expected.contentEquals(s.trace)) {
            throw new AssertionError(fault + " " + s.trace);
        }
        if (!fault.isEmpty()) ++controls;
    }

    public static void main(String[] args) {
        if (StartupLink.measure(null) || StartupLink.matches(null)
                || !StartupLink.matches(provider())) throw new AssertionError();
        deny(p -> p.packageName += ".other");
        deny(p -> p.processName += ":other");
        deny(p -> p.authority += ";other");
        deny(p -> p.name = null);
        deny(p -> p.enabled = false);
        deny(p -> p.exported = false);
        deny(p -> p.grantUriPermissions = true);
        deny(p -> p.multiprocess = true);
        deny(p -> p.readPermission = "private");
        deny(p -> p.writePermission = "private");
        deny(p -> p.applicationInfo = null);
        deny(p -> p.applicationInfo.packageName += ".other");
        deny(p -> p.applicationInfo.processName = null);
        deny(p -> p.applicationInfo.enabled = false);
        check("", "1a2d3c4ix");
        check("system", "1x");
        check("denied1", "1x");
        check("absent", "1ax");
        check("denied2", "1a2x");
        check("replaced2", "1a2x");
        check("invalid", "1a2dx");
        check("denied3", "1a2d3x");
        check("replaced3", "1a2d3x");
        check("dead", "1a2d3cx");
        check("denied4", "1a2d3c4x");
        check("replaced4", "1a2d3c4x");
        check("touched", "1a2d3c4ix");
        check("corrupt", "1a2d3c4ix");
        check("release", "1a2d3c4ix");
        System.out.println("PASS provider shape and simulated call order, " + controls + " refusals.");
    }
}
