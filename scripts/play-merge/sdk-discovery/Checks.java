// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.discovery;

import android.content.pm.*;
import android.os.IBinder;
import java.lang.reflect.Proxy;
import java.security.MessageDigest;
import java.util.List;
import java.util.function.Consumer;
import static org.redmagicworkstation.discovery.OrdinaryDiscovery.*;

final class Checks {
    private static final Signature GOOD = new Signature(new byte[]{1,2,3});
    private static final Signature OTHER = new Signature(new byte[]{4});
    private static final String ID = "com.android.internal.gmscompat.IClientOfGmsCore2Gca";

    private static ApplicationInfo app() {
        var a = new ApplicationInfo();
        a.flags = ApplicationInfo.FLAG_INSTALLED | ApplicationInfo.FLAG_HAS_CODE;
        a.packageName = a.processName = PACKAGE;
        a.sourceDir = "/fixture/base.apk";
        a.uid = 10123;
        a.enabled = true;
        return a;
    }

    private static ProviderInfo provider() {
        var p = new ProviderInfo();
        p.enabled = p.exported = p.directBootAware = true;
        p.authority = p.name = AUTHORITY;
        p.packageName = p.processName = PACKAGE;
        p.applicationInfo = app();
        return p;
    }

    int self = 10124;
    String[] peers = {PACKAGE};
    ProviderInfo resolved = provider();
    PackageInfo pkg = new PackageInfo();
    byte[] pin;

    Checks() throws Exception {
        pkg.packageName = PACKAGE;
        pkg.setLongVersionCode(1009);
        pkg.applicationInfo = app();
        pkg.providers = new ProviderInfo[]{provider()};
        pkg.signingInfo = new SigningInfo(3, List.of(GOOD), null, null);
        pin = MessageDigest.getInstance("SHA-256").digest(GOOD.toByteArray());
    }

    boolean valid() { return authentic(pkg, resolved, peers, self, pin); }

    static void deny(Consumer<Checks> change) throws Exception {
        var fixture = new Checks();
        change.accept(fixture);
        if (fixture.valid()) throw new AssertionError("identity");
    }

    static IBinder peer(String descriptor, boolean alive, boolean ping) {
        return (IBinder) Proxy.newProxyInstance(Checks.class.getClassLoader(), new Class[]{IBinder.class},
                (proxy, method, args) -> switch (method.getName()) {
                    case "isBinderAlive" -> alive;
                    case "pingBinder" -> ping;
                    case "getInterfaceDescriptor" -> descriptor;
                    case "queryLocalInterface" -> null;
                    default -> throw new AssertionError(method.getName());
                });
    }

    public static void main(String[] args) throws Exception {
        Visibility.verify();
        if (ready(null) || !new Checks().valid()) throw new AssertionError("baseline");
        deny(c -> c.pin = null);
        deny(c -> c.pin[0]++);
        deny(c -> c.pkg = null);
        deny(c -> c.pkg.sharedUserId = "shared");
        deny(c -> c.pkg.packageName = "other");
        deny(c -> c.pkg.setLongVersionCode(1011));
        deny(c -> c.pkg.splitNames = new String[]{"extra"});
        deny(c -> c.pkg.applicationInfo.enabled = false);
        deny(c -> c.pkg.applicationInfo.isArchived = true);
        deny(c -> c.pkg.applicationInfo.flags |= ApplicationInfo.FLAG_DEBUGGABLE);
        deny(c -> c.pkg.applicationInfo.flags |= ApplicationInfo.FLAG_SYSTEM);
        deny(c -> c.pkg.applicationInfo.uid = c.resolved.applicationInfo.uid =
                c.pkg.providers[0].applicationInfo.uid = 110123);
        deny(c -> c.self = 10123);
        deny(c -> c.self = 99000);
        deny(c -> c.peers = new String[]{PACKAGE, "other"});
        deny(c -> c.resolved = null);
        deny(c -> c.resolved.authority = "wrong");
        deny(c -> c.resolved.applicationInfo.sourceDir = "/other");
        deny(c -> c.resolved.applicationInfo.uid++);
        deny(c -> c.resolved.processName += ":other");
        deny(c -> c.pkg.providers[0].exported = false);
        deny(c -> c.pkg.providers[0].readPermission = "permission");
        deny(c -> c.pkg.providers = new ProviderInfo[]{provider(), provider()});
        deny(c -> c.pkg.signingInfo = null);
        deny(c -> c.pkg.signingInfo = new SigningInfo(3, List.of(GOOD, OTHER), null, null));
        deny(c -> c.pkg.signingInfo = new SigningInfo(3, List.of(GOOD), null, List.of(OTHER, GOOD)));
        if (remote(null) || remote(peer(ID, false, true)) || remote(peer(ID, true, false))
                || remote(peer("different", true, true)) || !remote(peer(ID, true, true))) {
            throw new AssertionError("remote shape");
        }
        System.out.println("PASS frozen visibility predicates, synthetic peer identity and mock Binder shape.");
    }
}
