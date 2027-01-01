// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.holderparser;

import android.content.Context;
import android.content.pm.*;
import java.nio.file.*;
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;

final class Smoke {
    static final Path BASE = Path.of("base.apk");
    static byte[] signer;
    static int rejected;

    static void check(boolean ok) {
        if (!ok) throw new AssertionError("delivery case " + rejected);
    }

    static Context fresh() {
        Context ctx = new Context();
        ctx.pm.info.signingInfo = new SigningInfo(signer);
        return ctx;
    }

    static void clean() throws Exception {
        try (var entries = Files.list(Path.of("cache"))) {
            check(entries.findAny().isEmpty());
        }
    }

    static void reject(Context ctx, int reads, int archives) throws Exception {
        try {
            PinnedHolder.readSnapshot(ctx);
            throw new AssertionError("unexpected delivery " + rejected);
        } catch (SecurityException expected) {
            check(expected.getCause() == null && ctx.pm.reads == reads && ctx.pm.archives == archives);
        }
        clean();
        rejected++;
    }

    public static void main(String[] args) throws Exception {
        Files.createDirectory(Path.of("cache"));
        byte[] original = Files.readAllBytes(Path.of("holder.apk"));
        Files.write(BASE, original);
        signer = PackageManager.getVerifiedSigningInfo("base.apk", 2).certs[0].toByteArray();
        Context valid = fresh();
        byte[] bytes = PinnedHolder.readSnapshot(valid);
        check(Arrays.equals(bytes, Files.readAllBytes(Path.of("179"))));
        check("PASS".equals(Probe.test(bytes)) && valid.pm.reads == 2 && valid.pm.archives == 1);
        clean();
        // A successful read must never become fallback data after removal.
        valid.pm.info = null;
        reject(valid, 3, 1);

        android.os.Process.owner = 10;
        reject(fresh(), 0, 0);
        android.os.Process.owner = 0;
        for (var alter : List.<Consumer<PackageManager>>of(
                p -> p.info = null, p -> p.info.packageName += ".other",
                p -> p.info.applicationInfo.packageName += ".other", p -> p.info.sharedUserId = "shared",
                p -> p.uid++, p -> p.uid = p.info.applicationInfo.uid = 1000,
                p -> p.uid = p.info.applicationInfo.uid = 10005,
                p -> p.uid = p.info.applicationInfo.uid = 110006,
                p -> p.names = null, p -> p.names = new String[]{"different"},
                p -> p.names = new String[]{PackageManager.NAME, "other"}, p -> p.instant = true,
                p -> p.info.applicationInfo.enabled = false,
                p -> p.info.applicationInfo.flags = 0, p -> p.info.applicationInfo.flags |= 1,
                p -> p.info.applicationInfo.flags |= 128, p -> p.info.applicationInfo.flags |= 0x40000000,
                p -> p.info.applicationInfo.publicSourceDir = "unexpected",
                p -> p.info.applicationInfo.sourceDir = null, p -> p.info.applicationInfo.splitSourceDirs = new String[]{"s"},
                p -> p.info.applicationInfo.splitPublicSourceDirs = new String[]{"s"})) {
            var ctx = fresh();
            alter.accept(ctx.pm);
            reject(ctx, 1, 0);
        }
        for (var alter : List.<Consumer<PackageInfo>>of(
                p -> p.version = 178, p -> p.version = 180, p -> p.version += 1L << 32,
                p -> p.versionName = "0179", p -> p.applicationInfo.minSdkVersion++,
                p -> p.applicationInfo.targetSdkVersion--, p -> p.applicationInfo.flags |= 4,
                p -> p.splitNames = new String[]{"feature"}, p -> p.requestedPermissions = new String[]{"permission"},
                p -> p.signingInfo = null, p -> p.signingInfo = new SigningInfo(new byte[]{0}),
                p -> p.signingInfo.scheme = 1, p -> p.signingInfo.past = true, p -> p.signingInfo.multi = true,
                p -> p.signingInfo.certs = new Signature[0],
                p -> p.signingInfo.certs = new Signature[]{new Signature(signer), new Signature(signer)})) {
            Context before = fresh(), archive = fresh(), after = fresh();
            alter.accept(before.pm.info);
            archive.pm.archive = alter;
            after.pm.change = alter;
            reject(before, 1, 0);
            reject(archive, 1, 1);
            reject(after, 2, 1);
        }
        for (var alter : List.<Consumer<PackageManager>>of(
                p -> p.removed = true, p -> p.change = i -> i.firstInstallTime++,
                p -> p.change = i -> i.lastUpdateTime++, p -> p.change = i -> i.applicationInfo.enabled = false,
                p -> p.change = i -> p.uid = i.applicationInfo.uid = 10007,
                p -> p.change = i -> i.applicationInfo.sourceDir = i.applicationInfo.publicSourceDir =
                        Path.of("other/base.apk").toAbsolutePath().toString())) {
            var ctx = fresh();
            alter.accept(ctx.pm);
            reject(ctx, 2, 1);
        }
        for (int n : new int[]{0, original.length - 1, original.length, original.length + 1}) {
            byte[] changed = Arrays.copyOf(original, n);
            if (n == original.length) changed[0] ^= 1;
            Files.write(BASE, changed);
            reject(fresh(), 1, 0);
        }
        // Exercise the real certificate verifier independently of the earlier digest gate.
        byte[] tampered = original.clone();
        tampered[256] ^= 1;
        Files.write(BASE, tampered);
        try {
            PackageManager.getVerifiedSigningInfo("base.apk", 2);
            throw new AssertionError("apksig accepted tampered holder");
        } catch (SecurityException expected) {
            System.out.println("V2 integrity control rejected");
        }
        Files.delete(BASE);
        reject(fresh(), 1, 0);
        Files.createSymbolicLink(BASE, Path.of("holder.apk"));
        reject(fresh(), 1, 0);
        System.out.println("Verified installed selection model, exact parser data, 6 parser controls, "
                + rejected + " delivery rejections");
    }
}
