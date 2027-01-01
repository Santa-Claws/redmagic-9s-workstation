// SPDX-License-Identifier: Apache-2.0
package com.android.server.pm;

import android.content.pm.PackageManager;
import android.content.pm.ProviderInfo;
import android.content.pm.Signature;
import android.content.pm.SigningDetails;
import android.content.pm.parsing.ApkLiteParseUtils;
import android.content.pm.parsing.result.ParseTypeImpl;
import android.content.res.TypedArray;
import android.os.Parcel;
import com.android.internal.pm.parsing.pkg.PackageImpl;
import com.android.internal.pm.pkg.parsing.ParsingPackage;
import com.android.internal.pm.pkg.parsing.ParsingPackageUtils;
import com.android.server.pm.parsing.PackageInfoUtils;
import com.android.server.pm.pkg.PackageUserStateInternal;
import java.io.File;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.UUID;

/** A read-only package scan in the guest. The fixture never constructs an APK class loader. */
public final class Cluster {
    static final String CORE = "com.google.android.gms";
    static final String ROUTER = CORE + ".chimera.container.router.SingletonComponentRouterProvider";
    static final String AUTHORITY = "com.google.android.chimera.router.singleton";
    static final int UID = 10255; // Synthetic installed metadata. Neither guest process has this UID.

    static final class Parser implements ParsingPackageUtils.Callback {
        public boolean hasFeature(String name) { return false; }
        public Set<String> getHiddenApiWhitelistedApps() { return Set.of(); }
        public Set<String> getInstallConstraintsAllowlist() { return Set.of(); }
        public ParsingPackage startParsingPackage(String pkg, String base, String path,
                TypedArray values, boolean core) {
            return PackageImpl.forParsing(pkg, base, path, values, core, this);
        }
    }

    static void check(boolean ok) {
        if (!ok) throw new AssertionError();
    }

    static void certificate(Signature sig, String expected) throws Exception {
        byte[] digest = java.security.MessageDigest.getInstance("SHA-256").digest(sig.toByteArray());
        StringBuilder text = new StringBuilder();
        for (byte b : digest) text.append(String.format(Locale.ROOT, "%02x", b & 255));
        check(text.toString().equals(expected));
    }

    static void signer(SigningDetails signing) throws Exception {
        Signature[] history = signing.getPastSigningCertificates();
        check(history.length == 3 && signing.getSignatures().length == 1);
        check(signing.getSignatures()[0].equals(history[2]));
        certificate(history[0], "f0fd6c5b410f25cb25c3b53346c8972fae30f8ee7411df910480ad6b2d60db83");
        certificate(history[1], "7ce83c1b71f3d572fed04c8d40c5cb10ff75e6d87d9df6fbd53f0468c2905053");
        certificate(history[2], "5f2391277b1dbd489000467e4c2fa6af802430080457dce2f618992e9dfb5402");
    }

    static void provider(ProviderInfo info) {
        check(info != null && CORE.equals(info.packageName) && CORE.equals(info.processName));
        check(ROUTER.equals(info.name) && AUTHORITY.equals(info.authority));
        check(info.applicationInfo.uid == UID && info.applicationInfo.longVersionCode == 264032035L);
        check(info.enabled && !info.exported && !info.directBootAware && !info.grantUriPermissions);
        check(!info.forceUriPermissions && !info.multiprocess && !info.isSyncable && info.initOrder == 0);
        check(info.flags == ProviderInfo.FLAG_SINGLE_USER);
        check(info.readPermission == null && info.writePermission == null);
        check(info.pathPermissions.length == 0);
        check(info.uriPermissionPatterns == null || info.uriPermissionPatterns.length == 0);
    }

    public static void run() throws Exception {
        File dir = new File("/candidate", CORE);
        System.out.println("PM START");
        var lite = ApkLiteParseUtils.parseClusterPackageLite(
                ParseTypeImpl.forParsingWithoutPlatformCompat(), dir, 0);
        check(lite.isSuccess() && lite.getResult().getSplitNames().length == 11);
        System.out.println("PM LITE");
        var result = ParsingPackageUtils.parseDefault(ParseTypeImpl.forParsingWithoutPlatformCompat(),
                dir, 0, List.of(), false, new Parser());
        if (!result.isSuccess()) throw new AssertionError("package parse", result.getException());
        PackageImpl parsed = (PackageImpl) result.getResult();
        check(CORE.equals(parsed.getPackageName()) && parsed.getLongVersionCode() == 264032035L);
        check(parsed.getSplitCodePaths().length == 11);
        System.out.println("PM PARSED");
        var verified = ParsingPackageUtils.getSigningDetails(
                ParseTypeImpl.forParsingWithoutPlatformCompat(), parsed, false /* skipVerify */);
        if (!verified.isSuccess()) throw new AssertionError("verification", verified.getException());
        SigningDetails sd = verified.getResult();
        signer(sd);
        System.out.println("PM SIGNED");
        parsed.setUid(UID);
        parsed.setSigningDetails(sd);
        ScanPackageUtils.applyPolicy(parsed, 0, null, false);
        parsed.hideAsFinal();
        check(!parsed.isPrivileged() && !parsed.isSystem() && !parsed.isSignedWithPlatformKey());
        System.out.println("PM POLICY");
        var state = new PackageSetting(CORE, null, dir, 0, 0, new UUID(1, 2)).setAppId(UID)
                .setPkg(parsed).setSigningDetails(sd).setPrimaryCpuAbi("arm64-v8a");
        var owner = PackageUserStateInternal.DEFAULT;
        var installed = PackageInfoUtils.generate(parsed, null, PackageManager.GET_SIGNING_CERTIFICATES,
                1, 2, Set.of(), Set.of(), owner, 0, state);
        check(sd.getSignatures()[0].equals(installed.signingInfo.getApkContentsSigners()[0]));
        var matches = parsed.getProviders().stream().filter(r -> ROUTER.equals(r.getName())).toList();
        check(matches.size() == 1);
        var component = matches.get(0);
        check(!component.isExported() && component.getFlags() == ProviderInfo.FLAG_SINGLE_USER);
        var pi = PackageInfoUtils.generateProviderInfo(parsed, component,
                PackageManager.GET_URI_PERMISSION_PATTERNS, owner, installed.applicationInfo, 0, state);
        provider(pi);
        System.out.println("PM SINGLETON OK");
        Parcel p = Parcel.obtain();
        try {
            pi.writeToParcel(p, 0);
            p.setDataPosition(0);
            provider(ProviderInfo.CREATOR.createFromParcel(p));
            check(p.dataAvail() == 0);
        } finally {
            p.recycle();
        }
        System.out.println("PM PARCEL OK");
    }
}
