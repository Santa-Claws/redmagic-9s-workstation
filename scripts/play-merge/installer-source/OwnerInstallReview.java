// SPDX-License-Identifier: Apache-2.0
package com.android.server.am;

import android.Manifest;
import android.content.pm.ApplicationInfo;
import android.util.PackageUtils;

import com.android.server.pm.Computer;

import java.io.IOException;
import java.lang.ref.WeakReference;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

/** Offline comparison only. No grant, synthetic request, install decision or Binder method. */
final class OwnerInstallReview {
    private static final String STORE = "com.android.vending";
    private static final long VERSION = 85354840L;
    // SHA-256 over seven raw SHA-256 digests in the exact split order required by OwnerSnapshot.
    private static final String PIN =
            "1DA71828FEB19EFD578B56B2E05046CF43E6A46E12BD57ECA3420326FE564CFC";

    enum Finding { STALE, MISSING_DECLARATION, DECLARED_ONLY }

    // A trusted producer must retire this object on every policy mutation, including ABA.
    // A listener eventually observing the final mode is insufficient. No live producer exists.
    record Policy(int uid, boolean exclusiveOwner, boolean unlocked, boolean optedIn,
            boolean ordinaryGrants, boolean sourcePolicyPresent, boolean restricted,
            boolean trustedSource) {
        boolean usable(int caller) {
            return caller == uid && exclusiveOwner && unlocked && optedIn
                    && ordinaryGrants && sourcePolicyPresent && !restricted;
        }
    }

    interface State {
        // The real equivalent must use snapshotComputer(false), outside all package locks.
        Computer snapshot();
        Policy policy();
    }

    private final WeakReference<Computer> publication;
    private final int version;
    private final Policy policy;
    private final OwnerPackages identity;
    private final int uid;
    private final String base;
    private final String[] splits;
    private final boolean declaration;

    private OwnerInstallReview(Computer view, Policy policy, OwnerPackages identity,
            ApplicationInfo app, boolean declaration) {
        publication = new WeakReference<>(view);
        version = view.getVersion();
        this.policy = policy;
        this.identity = identity;
        this.uid = app.uid;
        base = app.sourceDir;
        splits = app.splitSourceDirs.clone();
        this.declaration = declaration;
    }

    private boolean consistent(Computer view, ApplicationInfo app) {
        if (view == null || publication.get() != view || view.getVersion() != version
                || !identity.stillMatches(app)
                || view.getPackageUidInternal(STORE, 0, 0, uid) != uid
                || view.isInstantAppInternal(STORE, 0, android.os.Process.SYSTEM_UID)) return false;
        var states = view.getPackageStates();
        if (!identity.reviewMaps(states, view.getDisabledSystemPackageStates(), view.getSharedUsers()))
            return false;
        var current = states.get(STORE);
        if (current != view.getPackageStateFiltered(STORE, uid, 0)
                || current.getUserStates().size() != 1) return false;
        var pkg = current.getAndroidPackage();
        return declaration == pkg.getRequestedPermissions().contains(Manifest.permission.REQUEST_INSTALL_PACKAGES)
                && pkg.getRequestedPermissions().contains(Manifest.permission.INSTALL_PACKAGES);
    }

    private boolean same(State state, Computer view) {
        return view != null && publication.get() == view && view.getVersion() == version
                && state.policy() == policy && state.snapshot() == view
                && view.getVersion() == version && state.policy() == policy;
    }

    // Operates only on the read-only, authenticated private APK mount in the host test.
    // A production package would require separate stable-file evidence outside all PM locks.
    static boolean measured(String base, String[] splits) throws IOException, NoSuchAlgorithmException {
        if (splits.length != 6) return false;
        var sha = MessageDigest.getInstance("SHA-256");
        byte[] all = new byte[7 * 32], buffer = new byte[65536];
        for (int i = 0; i <= splits.length; i++) {
            Path file = Path.of(i == 0 ? base : splits[i - 1]);
            if (!file.equals(file.toRealPath()) || !Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS))
                return false;
            try (var in = Files.newInputStream(file, LinkOption.NOFOLLOW_LINKS)) {
                long size = 0;
                for (int n; (n = in.read(buffer)) != -1;) {
                    if ((size += n) > 128L * 1024 * 1024) return false;
                    sha.update(buffer, 0, n);
                }
            }
            System.arraycopy(sha.digest(), 0, all, i * 32, 32);
        }
        return PIN.equalsIgnoreCase(PackageUtils.computeSha256Digest(all));
    }

    // Input app is a system-generated PackageInfo view, never a caller parcel.
    static OwnerInstallReview inspect(State state, int caller, ApplicationInfo app) {
        try {
            Policy policy = state.policy();
            if (policy == null || !policy.usable(caller) || app == null || app.longVersionCode != VERSION)
                return null;
            var captured = OwnerPackages.capture(caller, STORE, app);
            if (captured == null) return null;
            var view = state.snapshot();
            var item = view.getPackageStateFiltered(STORE, caller, 0);
            if (item == null) return null;
            boolean declared = item.getAndroidPackage().getRequestedPermissions()
                    .contains(Manifest.permission.REQUEST_INSTALL_PACKAGES);
            var result = new OwnerInstallReview(view, policy, captured, app, declared);
            if (!result.consistent(view, app) || !result.same(state, view) || !measured(result.base, result.splits)
                    || !result.consistent(view, app) || !result.same(state, view)) return null;
            return result;
        } catch (RuntimeException | IOException | NoSuchAlgorithmException invalid) {
            return null;
        }
    }

    Finding observe(State state, int caller, ApplicationInfo app) {
        try {
            if (caller != uid || state.policy() != policy) return Finding.STALE;
            var view = state.snapshot();
            if (!consistent(view, app) || !same(state, view)) return Finding.STALE;
            return declaration ? Finding.DECLARED_ONLY : Finding.MISSING_DECLARATION;
        } catch (RuntimeException invalid) {
            return Finding.STALE;
        }
    }
}
